"""SQLite storage for persons, attendance and settings."""
import hashlib
import hmac
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import datetime

import numpy as np
import pandas as pd

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "attendance.db")
DEFAULT_TOLERANCE = 0.5
DEFAULT_START_TIME = "09:30"


@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:  # commits on success, rolls back on error
            yield conn
    finally:
        conn.close()


def init_db():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS persons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            email TEXT,
            encodings BLOB NOT NULL,
            registered_on TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            person_id INTEGER NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            UNIQUE (person_id, date)
        );
        CREATE TABLE IF NOT EXISTS calendar (date TEXT PRIMARY KEY, kind TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS performance (
            logged_at TEXT, result TEXT, distance REAL, brightness REAL, milliseconds REAL);
        CREATE TABLE IF NOT EXISTS periods (
            name TEXT PRIMARY KEY COLLATE NOCASE, start TEXT NOT NULL, end TEXT NOT NULL,
            grace INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS period_attendance (
            person_id INTEGER NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
            date TEXT NOT NULL, period TEXT NOT NULL, time TEXT NOT NULL, status TEXT NOT NULL,
            UNIQUE (person_id, date, period));
        CREATE TABLE IF NOT EXISTS faculty (username TEXT PRIMARY KEY, password TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS audit (at TEXT, actor TEXT, action TEXT, detail TEXT);
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        person_columns = [row[1] for row in c.execute("PRAGMA table_info(persons)")]
        for column in ("roll_no", "department"):
            if column not in person_columns:
                c.execute(f"ALTER TABLE persons ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
        if "approved" not in person_columns:
            c.execute("ALTER TABLE persons ADD COLUMN approved INTEGER NOT NULL DEFAULT 1")
        # upgrade databases created before late marking was added
        columns = [row[1] for row in c.execute("PRAGMA table_info(attendance)")]
        if "status" not in columns:
            c.execute("ALTER TABLE attendance ADD COLUMN status TEXT NOT NULL DEFAULT 'Present'")
        if "checkout" not in columns:
            c.execute("ALTER TABLE attendance ADD COLUMN checkout TEXT")


# ---------- persons ----------
def add_person(name, email, encodings, roll_no="", department="", approved=True):
    blob = np.asarray(encodings, dtype=np.float64).tobytes()
    with connect() as c:
        c.execute(
            "INSERT INTO persons (name, email, encodings, registered_on, roll_no, department, approved) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name, email or None, blob, datetime.now().strftime("%Y-%m-%d"), roll_no, department,
             int(approved)),
        )


def get_persons(pending=False):
    """Approved people by default; pending=True gives those waiting for approval."""
    with connect() as c:
        rows = c.execute(
            "SELECT id, name, email, encodings, registered_on, roll_no, department "
            "FROM persons WHERE approved = ? ORDER BY name", (0 if pending else 1,)
        ).fetchall()
    return [
        {"id": i, "name": n, "email": e, "registered_on": r, "roll_no": roll, "department": dept,
         "encodings": np.frombuffer(b, dtype=np.float64).reshape(-1, 128)}
        for i, n, e, b, r, roll, dept in rows
    ]


def update_person(person_id, name, email, roll_no, department, encodings=None):
    """Change details, and the face data if new encodings are given. Attendance is kept."""
    with connect() as c:
        c.execute("UPDATE persons SET name = ?, email = ?, roll_no = ?, department = ? WHERE id = ?",
                  (name, email or None, roll_no, department, person_id))
        if encodings is not None:
            blob = np.asarray(encodings, dtype=np.float64).tobytes()
            c.execute("UPDATE persons SET encodings = ? WHERE id = ?", (blob, person_id))


def approve_person(person_id):
    with connect() as c:
        c.execute("UPDATE persons SET approved = 1, registered_on = ? WHERE id = ?",
                  (datetime.now().strftime("%Y-%m-%d"), person_id))


def delete_person(person_id):
    with connect() as c:
        c.execute("DELETE FROM persons WHERE id = ?", (person_id,))


# ---------- attendance ----------
def mark_attendance(person_id, when=None):
    """Mark the day and, if a period is running, that period.

    Return True if either was new, False if both were already marked."""
    when = when or datetime.now()
    status = "Late" if when.strftime("%H:%M") > get_start_time() else "Present"
    with connect() as c:
        cur = c.execute(
            "INSERT OR IGNORE INTO attendance (person_id, date, time, status) VALUES (?, ?, ?, ?)",
            (person_id, when.strftime("%Y-%m-%d"), when.strftime("%H:%M:%S"), status),
        )
        new = cur.rowcount == 1
    period = current_period(when)
    if period:
        with connect() as c:
            cur = c.execute(
                "INSERT OR IGNORE INTO period_attendance VALUES (?, ?, ?, ?, ?)",
                (person_id, when.strftime("%Y-%m-%d"), period["name"],
                 when.strftime("%H:%M:%S"), period_status(period, when)))
            new = new or cur.rowcount == 1
    return new


# ---------- periods ----------
def _minutes(text):
    return int(text[:2]) * 60 + int(text[3:5])


def get_periods():
    with connect() as c:
        rows = c.execute("SELECT name, start, end, grace FROM periods ORDER BY start").fetchall()
    return [dict(zip(("name", "start", "end", "grace"), row)) for row in rows]


def add_period(name, start, end, grace):
    """Times are HH:MM. Return an error message, or None if saved."""
    if start >= end:
        return "The end time must be after the start time."
    for p in get_periods():
        if p["name"].lower() == name.lower():
            return "A period with that name already exists."
        if start < p["end"] and p["start"] < end:
            return f"The time overlaps with {p['name']}."
    with connect() as c:
        c.execute("INSERT INTO periods VALUES (?, ?, ?, ?)", (name, start, end, int(grace)))


def delete_period(name):
    """Past records of the period are kept."""
    with connect() as c:
        c.execute("DELETE FROM periods WHERE name = ?", (name,))


def current_period(when=None):
    now = (when or datetime.now()).strftime("%H:%M")
    return next((p for p in get_periods() if p["start"] <= now < p["end"]), None)


def period_status(period, when):
    late_after = _minutes(period["start"]) + period["grace"]
    return "Late" if _minutes(when.strftime("%H:%M")) > late_after else "Present"


def get_period_attendance():
    with connect() as c:
        return pd.read_sql_query(
            """SELECT p.name AS Name, a.date AS Date, a.period AS Period, a.time AS Time,
                      a.status AS Status
               FROM period_attendance a JOIN persons p ON p.id = a.person_id
               ORDER BY a.date DESC, a.time DESC""", c)


def add_manual_period(person_id, when, period):
    with connect() as c:
        cur = c.execute("INSERT OR IGNORE INTO period_attendance VALUES (?, ?, ?, ?, 'Manual')",
                        (person_id, when.strftime("%Y-%m-%d"), period, when.strftime("%H:%M:%S")))
        return cur.rowcount == 1


# ---------- faculty logins and audit trail ----------
def add_faculty(username, password):
    """Return False if the username is taken."""
    salt = os.urandom(16)
    with connect() as c:
        cur = c.execute("INSERT OR IGNORE INTO faculty VALUES (?, ?)",
                        (username.lower(), f"{salt.hex()}:{_hash(password, salt)}"))
        return cur.rowcount == 1


def get_faculty():
    with connect() as c:
        return [row[0] for row in c.execute("SELECT username FROM faculty ORDER BY username")]


def check_faculty(username, password):
    with connect() as c:
        row = c.execute("SELECT password FROM faculty WHERE username = ?",
                        (username.lower(),)).fetchone()
    if not row:
        return False
    salt, digest = row[0].split(":")
    return hmac.compare_digest(digest, _hash(password, bytes.fromhex(salt)))


def delete_faculty(username):
    with connect() as c:
        c.execute("DELETE FROM faculty WHERE username = ?", (username,))


def add_audit(actor, action, detail=""):
    with connect() as c:
        c.execute("INSERT INTO audit VALUES (?, ?, ?, ?)",
                  (datetime.now().isoformat(sep=" ", timespec="seconds"), actor, action, detail))


def get_audit():
    with connect() as c:
        return pd.read_sql_query("SELECT at AS 'When', actor AS 'Who', action AS Action, "
                                 "detail AS Detail FROM audit ORDER BY at DESC, rowid DESC", c)


def get_attendance():
    with connect() as c:
        records = pd.read_sql_query(
            """SELECT p.name AS Name, a.date AS Date, a.time AS Time, a.status AS Status,
                      a.checkout AS "Check Out", p.roll_no AS "Roll No",
                      p.department AS Department
               FROM attendance a JOIN persons p ON p.id = a.person_id
               ORDER BY a.date DESC, a.time DESC""", c)
    spent = (pd.to_datetime(records["Check Out"], format="%H:%M:%S")
             - pd.to_datetime(records["Time"], format="%H:%M:%S"))
    records["Hours"] = (spent.dt.total_seconds() / 3600).round(2)
    records["Check Out"] = records["Check Out"].fillna("")
    return records


def check_out(person_id, when=None):
    """Return 'done', 'already' or 'no check-in' for today."""
    when = when or datetime.now()
    day = when.strftime("%Y-%m-%d")
    with connect() as c:
        row = c.execute("SELECT checkout FROM attendance WHERE person_id = ? AND date = ?",
                        (person_id, day)).fetchone()
        if row is None:
            return "no check-in"
        if row[0]:
            return "already"
        c.execute("UPDATE attendance SET checkout = ? WHERE person_id = ? AND date = ?",
                  (when.strftime("%H:%M:%S"), person_id, day))
    return "done"


# ---------- performance log (no names or images) ----------
def log_performance(result, distance, brightness, milliseconds):
    with connect() as c:
        c.execute("INSERT INTO performance VALUES (?, ?, ?, ?, ?)",
                  (datetime.now().isoformat(timespec="seconds"), result,
                   distance, brightness, milliseconds))


def get_performance():
    with connect() as c:
        return pd.read_sql_query("SELECT * FROM performance ORDER BY logged_at DESC", c)


# ---------- calendar ----------
def set_days(days, kind):
    """kind is 'Class', 'Holiday' or None (remove the setting)."""
    with connect() as c:
        for day in days:
            if kind:
                c.execute("INSERT OR REPLACE INTO calendar (date, kind) VALUES (?, ?)",
                          (day.isoformat(), kind))
            else:
                c.execute("DELETE FROM calendar WHERE date = ?", (day.isoformat(),))


def get_calendar():
    with connect() as c:
        return dict(c.execute("SELECT date, kind FROM calendar ORDER BY date"))


def backup_bytes():
    """A consistent copy of the whole database."""
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "backup.db")
        target = sqlite3.connect(path)
        with connect() as c:
            c.backup(target)
        target.close()
        with open(path, "rb") as f:
            return f.read()


def add_manual(person_id, when):
    """Admin correction. Return False if that day already has an entry."""
    with connect() as c:
        cur = c.execute(
            "INSERT OR IGNORE INTO attendance (person_id, date, time, status) VALUES (?, ?, ?, 'Manual')",
            (person_id, when.strftime("%Y-%m-%d"), when.strftime("%H:%M:%S")),
        )
        return cur.rowcount == 1


# ---------- settings and admin ----------
def get_setting(key, default=None):
    with connect() as c:
        row = c.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row[0] if row else default


def set_setting(key, value):
    with connect() as c:
        c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))


def get_tolerance():
    return float(get_setting("tolerance", DEFAULT_TOLERANCE))


def get_start_time():
    """Arrivals after this time (HH:MM) are marked Late."""
    return get_setting("start_time", DEFAULT_START_TIME)


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000).hex()


def has_admin():
    return get_setting("admin") is not None


def set_admin_password(password):
    salt = os.urandom(16)
    set_setting("admin", f"{salt.hex()}:{_hash(password, salt)}")


def check_admin_password(password):
    salt, digest = get_setting("admin").split(":")
    return hmac.compare_digest(digest, _hash(password, bytes.fromhex(salt)))

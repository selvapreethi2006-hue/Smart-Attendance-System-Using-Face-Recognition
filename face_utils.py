import sqlite3
import numpy as np
import face_recognition
import pandas as pd
import io
from datetime import date, datetime
import smtplib
from email.mime.text import MIMEText
import config

DB_PATH = "attendance.db"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS persons (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        encoding BLOB NOT NULL
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        date TEXT NOT NULL,
        time TEXT NOT NULL,
        UNIQUE(name, date)
    )""")
    conn.commit()
    conn.close()


def _encode_from_bytes(image_bytes):
    img = face_recognition.load_image_file(io.BytesIO(image_bytes))
    encodings = face_recognition.face_encodings(img)
    return encodings[0] if encodings else None


def register_person(name, image_bytes):
    enc = _encode_from_bytes(image_bytes)
    if enc is None:
        return False, "No face detected. Try a clearer, well-lit photo."
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO persons (name, encoding) VALUES (?, ?)",
              (name, enc.tobytes()))
    conn.commit()
    conn.close()
    return True, f"Registered {name} successfully."


def get_known():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT name, encoding FROM persons")
    rows = c.fetchall()
    conn.close()
    names = [r[0] for r in rows]
    encodings = [np.frombuffer(r[1], dtype=np.float64) for r in rows]
    return names, encodings


def recognize(image_bytes, tolerance=None):
    tol = tolerance if tolerance is not None else config.TOLERANCE
    enc = _encode_from_bytes(image_bytes)
    if enc is None:
        return None, "No face detected in the photo."
    names, known = get_known()
    if not known:
        return None, "No one is registered yet."
    distances = face_recognition.face_distance(known, enc)
    best = int(np.argmin(distances))
    if distances[best] <= tol:
        return names[best], None
    return "Unknown", None


def mark_attendance(name):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    today = date.today().isoformat()
    now = datetime.now().strftime("%H:%M:%S")
    try:
        c.execute("INSERT INTO attendance (name, date, time) VALUES (?, ?, ?)",
                  (name, today, now))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def get_today_attendance():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(
        "SELECT name, date, time FROM attendance WHERE date = ? ORDER BY time",
        conn, params=(date.today().isoformat(),))
    conn.close()
    return df


def get_all_attendance():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(
        "SELECT name, date, time FROM attendance ORDER BY date DESC, time DESC",
        conn)
    conn.close()
    return df


def get_attendance_between(start_date, end_date):
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(
        "SELECT name, date, time FROM attendance WHERE date BETWEEN ? AND ? ORDER BY date, time",
        conn, params=(str(start_date), str(end_date)))
    conn.close()
    return df


def delete_person(name):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM persons WHERE name = ?", (name,))
    conn.commit()
    conn.close()


def attendance_percentage(start_date, end_date):
    df = get_attendance_between(start_date, end_date)
    names, _ = get_known()
    all_names = sorted(set(names))
    total_days = pd.date_range(start=start_date, end=end_date).nunique()
    rows = []
    for n in all_names:
        present = len(df[df["name"] == n])
        pct = (present / total_days * 100) if total_days else 0
        rows.append({"name": n, "present_days": present,
                     "total_days": total_days,
                     "percentage": round(pct, 2)})
    return pd.DataFrame(rows)


def send_email_report(df, receiver):
    if not config.EMAIL_ENABLED:
        return False, "Email disabled in config.py"
    body = df.to_html(index=False)
    msg = MIMEText(body, "html")
    msg["Subject"] = f"Attendance Report {date.today()}"
    msg["From"] = config.EMAIL_SENDER
    msg["To"] = receiver
    try:
        server = smtplib.SMTP(config.SMTP_SERVER, config.SMTP_PORT)
        server.starttls()
        server.login(config.EMAIL_SENDER, config.EMAIL_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True, "Email sent"
    except Exception as e:
        return False, str(e)

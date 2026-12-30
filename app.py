"""Streamlit web interface. Run with: streamlit run app.py"""
import hashlib
import html
import os
import re
import time
from datetime import datetime, timedelta

import plotly.express as px
import streamlit as st

import database as db
import face_utils
import group
import insights
import notifier
import reports

st.set_page_config(page_title="Smart Attendance", layout="wide")
db.init_db()
# A hosted copy sets this secret, so a visitor cannot claim the admin account after a restart.
if os.environ.get("ADMIN_PASSWORD") and not db.has_admin():
    db.set_admin_password(os.environ["ADMIN_PASSWORD"])

ORG_NAME = "Face Recognition Attendance"  # put your college name here
COLOURS = {"success": "#15803d", "late": "#b45309", "info": "#1d4ed8",
           "error": "#b91c1c", "warning": "#b45309"}

st.markdown("""<style>
.stApp {background: #f5f3ff;}
[data-testid="stSidebar"] {background: #ede9fe;}
[data-testid="stHeader"] {background: transparent;}

.banner {background: linear-gradient(120deg, #312e81, #7c3aed 60%, #db2777); color: white;
         text-align: center; padding: 2rem 1.5rem; border-radius: 22px; margin-bottom: 1rem;
         box-shadow: 0 10px 28px rgba(76,29,149,.28);}
.banner h1 {color: white; font-size: 2.3rem; margin: 0; padding: 0;}

.steps {display: flex; flex-wrap: wrap; gap: .8rem; margin-bottom: 1rem;}
.steps div {flex: 1 1 180px; background: white; color: #1e1b4b; text-align: center; padding: 1rem;
            border-radius: 16px; border-bottom: 5px solid #7c3aed;
            box-shadow: 0 4px 14px rgba(76,29,149,.12);}
.steps b {display: block; font-size: 1.1rem;}

[data-testid="stMetric"] {background: white; border-radius: 16px; padding: 1rem;
    border-top: 5px solid #7c3aed; box-shadow: 0 4px 14px rgba(76,29,149,.12); transition: transform .2s;}
[data-testid="stMetric"]:hover {transform: translateY(-4px);}

.card {background: white; color: #1e1b4b; border-left: 8px solid; border-radius: 16px;
       padding: 1rem 1.25rem; margin-bottom: .75rem; box-shadow: 0 4px 14px rgba(76,29,149,.12);
       animation: slide .4s ease-out;}
.card b {font-size: 1.4rem; display: block;}
@keyframes slide {from {opacity: 0; transform: translateY(10px);} to {opacity: 1; transform: none;}}

.stButton button, .stDownloadButton button, .stFormSubmitButton button {
    background: white; border: 2px solid #7c3aed; border-radius: 999px; font-weight: 600;}

[role="tablist"] {gap: .25rem;}
[role="tab"] {background: white; border-radius: 12px; padding: 0 .5rem;
    box-shadow: 0 2px 8px rgba(76,29,149,.10);}
[role="tab"] p {font-size: .95rem; font-weight: 700;}
[role="tab"][aria-selected="true"] {background: #ede9fe;}
</style>""", unsafe_allow_html=True)
st.markdown(f'<div class="banner"><h1>🎓 Smart Attendance System</h1>{html.escape(ORG_NAME)}</div>'
            '<div class="steps">'
            '<div><b>📝 1. Register</b>Add your photos</div>'
            '<div><b>✅ 2. Get approved</b>Your teacher checks your details</div>'
            '<div><b>📸 3. Mark attendance</b>Look at the camera</div>'
            '</div>', unsafe_allow_html=True)


def card(kind, title, detail):
    st.markdown(f'<div class="card" style="border-color:{COLOURS[kind]}">'
                f'<b>{html.escape(title)}</b>{html.escape(detail)}</div>', unsafe_allow_html=True)


# ---------- login (sidebar) ----------
MAX_PHOTOS = 20
ANGLES = ["straight ahead", "slightly left", "slightly right", "slightly up", "slightly down"]


def is_staff():
    return bool(st.session_state.get("admin") or st.session_state.get("faculty"))


def audit(action, detail=""):
    """Record who changed what."""
    who = "admin" if st.session_state.get("admin") else st.session_state.get("faculty", "student")
    db.add_audit(who, action, detail)


def admin_sidebar():
    with st.sidebar:
        st.header("Staff login")
        faculty = st.session_state.get("faculty")
        if faculty and faculty not in db.get_faculty():  # account was removed
            faculty = st.session_state.pop("faculty") and None
        if is_staff():
            st.success(f"Logged in as {faculty or 'admin'}")
            if st.button("Log out"):
                st.session_state["admin"] = False
                st.session_state.pop("faculty", None)
                st.rerun()
            return
        first_run = not db.has_admin()
        with st.form("login"):
            username = "" if first_run else st.text_input(
                "Faculty username (leave empty for admin)").strip().lower()
            label = "Create admin password" if first_run else "Password"
            password = st.text_input(label, type="password")
            if st.form_submit_button("Save" if first_run else "Log in"):
                if first_run and len(password) < 8:
                    st.error("Use at least 8 characters.")
                    return
                if first_run:
                    db.set_admin_password(password)
                if username and db.check_faculty(username, password):
                    st.session_state["faculty"] = username
                elif not username and db.check_admin_password(password):
                    st.session_state["admin"] = True
                else:
                    st.error("Wrong username or password.")
                    return
                audit("Logged in")
                st.rerun()


def need_admin():
    if not st.session_state.get("admin"):
        st.info("Log in as admin (sidebar) to use this tab.")
        return True
    return False


def need_staff():
    if not is_staff():
        st.info("Log in as staff (sidebar) to use this tab.")
        return True
    return False


# ---------- tabs ----------
def home_tab():
    persons, records = db.get_persons(), db.get_attendance()
    today = records[records["Date"] == datetime.now().strftime("%Y-%m-%d")]
    absent = [p["name"] for p in persons if p["name"] not in set(today["Name"])]
    st.subheader(datetime.now().strftime("Today, %A %d %B %Y"))
    cols = st.columns(5)
    cols[0].metric("Registered", len(persons))
    cols[1].metric("Present", len(today))
    cols[2].metric("Late", int((today["Status"] == "Late").sum()))
    if db.get_calendar().get(datetime.now().strftime("%Y-%m-%d")) == "Holiday":
        st.info("Today is a holiday. It does not count towards percentages.")
        absent = []
    cols[3].metric("Absent", len(absent))
    cols[4].metric("Attendance", f"{100 * len(today) / len(persons):.0f}%" if persons else "-")

    period = db.current_period()
    if period:
        st.info(f"Current period: {period['name']} ({period['start']}–{period['end']})")
    is_admin = is_staff()
    if not is_admin:
        st.caption("Log in as admin to see names.")

    left, right = st.columns(2)
    if is_admin:
        left.markdown("**Present today**")
        left.dataframe(today[["Name", "Time", "Status"]], hide_index=True)
        right.markdown("**Not yet marked**")
        right.dataframe({"Name": absent}, hide_index=True)

    if records.empty:
        return
    left, right = st.columns(2)
    left.markdown("**Last 7 attendance days**")
    days = sorted(records["Date"].unique())[-7:]
    trend = records[records["Date"].isin(days)].groupby("Date").size().reset_index(name="Present")
    chart = px.line(trend, x="Date", y="Present", markers=True)
    chart.update_xaxes(type="category")
    chart.update_yaxes(rangemode="tozero")
    left.plotly_chart(chart)

    if not is_admin:
        return
    right.markdown("**Top attendance**")
    top = reports.summary(persons, records, calendar=db.get_calendar()).sort_values("Attendance %", ascending=False).head(5)
    for medal, (_, row) in zip(["🥇", "🥈", "🥉", "🏅", "🏅"], top.iterrows()):
        right.progress(int(row["Attendance %"]), text=f"{medal} {row['Name']}: {row['Attendance %']}%")


def register_tab():
    if not st.session_state.get("admin"):
        st.info("Register yourself here. Your teacher must approve it before you can mark attendance.")
    st.session_state.setdefault("photos", [])
    st.session_state.setdefault("round", 0)
    n = st.session_state["round"]  # changing the keys clears the form
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))

    name = st.text_input("Full name", key=f"name{n}").strip()
    email = st.text_input("Email (optional)", key=f"email{n}").strip()
    roll_no = st.text_input("Roll number (optional)", key=f"roll{n}").strip()
    department = st.text_input("Department (optional)", key=f"dept{n}").strip().upper()
    source = st.radio("Photo source", ["Webcam", "Upload"], horizontal=True)

    if source == "Webcam":
        count = len(st.session_state["photos"])
        st.info(f"Photo {count + 1}: look {ANGLES[count % len(ANGLES)]}. "
                "5 or more angles are recommended.")
        shot = st.camera_input(f"Take 2–{MAX_PHOTOS} photos, one at a time", key=f"reg_cam{n}")
        if st.button("Add this photo", disabled=shot is None or count >= MAX_PHOTOS):
            data = shot.getvalue()
            if data in st.session_state["photos"]:
                st.warning("Already added. Take a new photo.")
            elif len(face_utils.detect(face_utils.load_image(shot))[1]) != 1:
                st.warning("Exactly one face must be visible. Turn a little less and retake.")
            else:
                st.session_state["photos"].append(data)
                st.rerun()
        photos = list(st.session_state["photos"])
        if photos:
            st.image(photos, width=150)
            if st.button("Clear photos"):
                st.session_state["photos"] = []
                st.rerun()
    else:
        files = st.file_uploader(f"Upload 2–{MAX_PHOTOS} photos from different angles", type=["jpg", "jpeg", "png"],
                                 accept_multiple_files=True, key=f"reg_up{n}")
        photos = [f.getvalue() for f in files or []]

    st.caption(f"{len(photos)} photo(s) selected")
    if st.button("Register", type="primary"):
        register(name, email, photos, roll_no, department)


def check_details(name, email, roll_no, department, persons):
    """Return an error message, or None if the details are acceptable."""
    if not re.fullmatch(r"[^\W\d_][\w .'-]{1,59}", name):
        return "Enter a name of 2–60 characters that starts with a letter."
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return "That email address is not valid."
    for label, value in (("Roll number", roll_no), ("Department", department)):
        if value and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ./&-]{0,29}", value):
            return f"{label}: use up to 30 letters, numbers, spaces or . / & -"
    if any(p["name"].lower() == name.lower() for p in persons):
        return "That name is already registered. Add an initial to tell them apart."
    if roll_no and any(p["roll_no"].lower() == roll_no.lower() for p in persons):
        return "That roll number is already in use."


def encode_photos(photos, others):
    """Return (encodings, None), or (None, error message)."""
    import io
    encodings = []
    for i, data in enumerate(photos, 1):
        _, found = face_utils.detect(face_utils.load_image(io.BytesIO(data)))
        if len(found) != 1:
            return None, f"Photo {i} has {len(found)} faces. Each photo needs exactly one."
        other, _ = face_utils.match(found[0], others, db.get_tolerance())
        if other:
            return None, f"This face is already registered as {other['name']}."
        encodings.append(found[0])
    return encodings, None


def register(name, email, photos, roll_no="", department=""):
    persons = db.get_persons() + db.get_persons(pending=True)
    admin = st.session_state.get("admin", False)
    error = check_details(name, email, roll_no, department, persons)
    if error:
        return st.error(error)
    if not 2 <= len(photos) <= MAX_PHOTOS:
        return st.error(f"Provide 2 to {MAX_PHOTOS} photos.")
    with st.spinner("Processing photos..."):
        encodings, error = encode_photos(photos, persons)
    if error:
        if not admin and error.startswith("This face is already registered"):
            error = "This face is already registered. Please see your teacher."
        return st.error(error)
    db.add_person(name, email, encodings, roll_no, department, approved=admin)
    audit("Registered person", f"{name} ({len(encodings)} photos)")
    if admin:
        notifier.welcome(name, email)
    st.session_state["photos"] = []
    st.session_state["round"] += 1
    st.session_state["flash"] = (f"Registered {name}." if admin else
                                 f"Thanks {name}. Waiting for your teacher's approval.")
    st.rerun()


def mark_tab():
    action = st.radio("Action", ["Check in", "Check out"], horizontal=True)
    shot = st.camera_input("Look at the camera", key="mark_cam")
    if shot:
        digest = action + hashlib.sha256(shot.getvalue()).hexdigest()
        if st.session_state.get("last_shot") != digest:  # process each photo once
            st.session_state["last_shot"] = digest
            st.session_state["results"] = recognise(shot, action)
        for result in st.session_state["results"]:
            card(*result)

    st.subheader("Today's attendance")
    records = db.get_attendance()
    today = records[records["Date"] == datetime.now().strftime("%Y-%m-%d")]
    st.metric("Present today", len(today))
    if is_staff():
        st.dataframe(today, hide_index=True)


def recognise(shot, action="Check in"):
    persons = db.get_persons()
    image = face_utils.load_image(shot)
    brightness = float(image.mean())
    started = time.perf_counter()
    _, encodings = face_utils.detect(image)
    detect_ms = 1000 * (time.perf_counter() - started)
    if not encodings:
        db.log_performance("no face", None, brightness, detect_ms)
        return [("warning", "No face found", "Try again with better light.")]
    results = []
    for encoding in encodings:
        tolerance = db.get_tolerance()
        person, distance = face_utils.match(encoding, persons, tolerance)
        db.log_performance("recognised" if person else "unknown",
                           distance if persons else None, brightness, detect_ms)
        if person is None:
            results.append(("error", "Unknown face", "Attendance not marked."))
            continue
        if action == "Check out":
            outcome = db.check_out(person["id"])
            kind, text = {"done": ("success", "Checked out. See you next time."),
                          "already": ("info", "Already checked out today."),
                          "no check-in": ("warning", "Check in first.")}[outcome]
            results.append((kind, person["name"], text))
            continue
        score = f" · Match score {face_utils.match_score(distance, tolerance)}%"
        period = db.current_period()
        new = db.mark_attendance(person["id"])
        records = db.get_attendance()
        row = records[(records["Name"] == person["name"])
                      & (records["Date"] == datetime.now().strftime("%Y-%m-%d"))].iloc[0]
        if period:
            mine = db.get_period_attendance()
            mine = mine[(mine["Name"] == person["name"]) & (mine["Period"] == period["name"])
                        & (mine["Date"] == datetime.now().strftime("%Y-%m-%d"))]
            if not mine.empty:  # show the period's time and status
                row = mine.iloc[0]
                score = f" · {period['name']}{score}"
        if new:
            notifier.notify(person)
            kind = "late" if row["Status"] == "Late" else "success"
            results.append((kind, person["name"], f"Marked {row['Status']} at {row['Time']}{score}"))
        else:
            results.append(("info", person["name"],
                            f"Already marked at {row['Time']} ({row['Status']}){score}"))
    return results


def student_tab():
    st.write("Take a photo to see your own attendance.")
    shot = st.camera_input("Look at the camera", key="me_cam")
    if not shot:
        return
    persons = db.get_persons()
    _, encodings = face_utils.detect(face_utils.load_image(shot))
    if len(encodings) != 1:
        return st.warning("Make sure exactly one face is in the photo.")
    person, _ = face_utils.match(encodings[0], persons, db.get_tolerance())
    if person is None:
        return st.error("Face not recognised.")
    records = db.get_attendance()
    mine = records[records["Name"] == person["name"]]
    row = reports.summary([person], records, calendar=db.get_calendar()).iloc[0]
    st.subheader(person["name"])
    cols = st.columns(4)
    for col, label in zip(cols, ["Present", "Late", "Absent"]):
        col.metric(label, int(row[label]))
    cols[3].metric("Attendance", f"{row['Attendance %']}%")
    estimate = insights.forecast([person], records, db.get_calendar())
    if not estimate.empty:
        st.info(f"Predicted: {estimate.iloc[0]['Predicted %']}%. "
                f"For 75%: {estimate.iloc[0]['To reach the limit']}.")
    st.dataframe(mine.drop(columns="Name"), hide_index=True)
    periods = db.get_period_attendance()
    periods = periods[periods["Name"] == person["name"]]
    if not periods.empty:
        st.markdown("**By period**")
        st.dataframe(periods.drop(columns="Name"), hide_index=True)


def calendar_editor():
    st.subheader("Class and holiday calendar")
    with st.form("calendar"):
        start = st.date_input("From")
        end = st.date_input("To")
        kind = st.radio("Set as", ["Holiday", "Class", "Remove setting"], horizontal=True)
        skip = st.checkbox("Skip Sundays", value=True)
        if st.form_submit_button("Apply"):
            if end < start or (end - start).days > 366:
                st.error("Choose an end date from the start date up to one year later.")
            else:
                days = [start + timedelta(n) for n in range((end - start).days + 1)]
                days = [d for d in days if not (skip and d.weekday() == 6)]
                db.set_days(days, None if kind == "Remove setting" else kind)
                audit("Changed calendar", f"{kind}: {start} to {end}")
                st.success(f"Updated {len(days)} day(s).")
    calendar = db.get_calendar()
    if calendar:
        st.dataframe({"Date": list(calendar), "Type": list(calendar.values())}, hide_index=True)


def group_tab():
    st.write("Upload today's class photo to mark everyone at once.")
    file = st.file_uploader("Class photo", type=["jpg", "jpeg", "png"], key="group_file")
    if not file:
        return
    digest = hashlib.sha256(file.getvalue()).hexdigest()
    if st.session_state.get("group_digest") != digest:  # analyse each photo once
        with st.spinner("Recognising faces..."):
            rgb = group.load_photo(file)
            results = group.recognise_group(rgb, db.get_persons(), db.get_tolerance())
        st.session_state["group_digest"] = digest
        st.session_state["group_result"] = (group.draw(rgb, results), results)

    picture, results = st.session_state["group_result"]
    if not results:
        return st.warning("No faces found. Try a clearer photo taken closer to the class.")
    st.image(picture)
    found = {p["id"]: p for _, p in results if p}
    st.write(f"Faces: {len(results)} · Recognised: {len(found)} · "
             f"Unknown: {len(results) - len(found)}")
    if not found:
        return
    by_name = {p["name"]: p for p in found.values()}
    chosen = st.multiselect("Check the names, and remove any that are wrong", list(by_name),
                            default=list(by_name), key=f"group_{digest}")
    if st.button("Mark attendance", type="primary", disabled=not chosen):
        new = [name for name in chosen if db.mark_attendance(by_name[name]["id"])]
        for name in new:
            notifier.notify(by_name[name])
        if new:
            audit("Group photo attendance", ", ".join(new))
        st.success(f"Marked {len(new)}. Already marked today: {len(chosen) - len(new)}.")


def daily_report():
    st.subheader("Daily present / absent report")
    day = st.date_input("Report date", max_value=datetime.now().date()).isoformat()
    persons = db.get_persons()
    table = reports.daily(persons, db.get_attendance(), day)
    if db.get_calendar().get(day) == "Holiday":
        return st.info("This date is a holiday.")
    if table.empty:
        return st.caption("Nobody was registered on this date.")
    absent = table[table["Status"] == "Absent"]
    st.write(f"Present: {len(table) - len(absent)} · Absent: {len(absent)}")
    st.dataframe(table, hide_index=True)
    st.download_button("Download daily PDF", reports.to_pdf(f"Attendance on {day}", table),
                       f"daily_{day}.pdf", "application/pdf")
    st.download_button("Download daily Excel", reports.to_excel({day: table}), f"daily_{day}.xlsx")

    if absent.empty:
        return
    if not notifier.is_configured():
        return st.caption("Set the SMTP variables to email absentees.")
    sure = st.checkbox(f"Send a warning email for {day} to {len(absent)} absent person(s)",
                       key=f"warn_ok_{day}")
    if st.button("Email absentees", disabled=not sure):
        with st.spinner("Sending..."):
            sent, failed = notifier.warn_absent(
                [p for p in persons if p["name"] in set(absent["Name"])], day)
        st.success(f"Sent {sent} email(s).")
        if failed:
            st.warning("Not sent (no email address or send error): " + ", ".join(failed))


def period_report():
    st.subheader("Period-wise report")
    records = db.get_period_attendance()
    names = sorted({p["name"] for p in db.get_periods()} | set(records["Period"]))
    if not names:
        return st.caption("No periods yet. The admin can add them in Manage.")
    left, right = st.columns(2)
    day = left.date_input("Day", max_value=datetime.now().date(), key="period_day").isoformat()
    period = right.selectbox("Period", names)
    if db.get_calendar().get(day) == "Holiday":
        return st.info("This date is a holiday.")
    chosen = records[(records["Date"] == day) & (records["Period"] == period)]
    table = reports.daily(db.get_persons(), chosen, day)
    if table.empty:
        return st.caption("Nobody was registered on this date.")
    absent = int((table["Status"] == "Absent").sum())
    st.write(f"Present: {len(table) - absent} · Absent: {absent}")
    st.dataframe(table, hide_index=True)
    st.download_button("Download period PDF", reports.to_pdf(f"{period} on {day}", table),
                       f"period_{day}.pdf", "application/pdf")


def log_tab():
    if need_staff():
        return
    daily_report()
    period_report()
    st.subheader("All records")
    records = db.get_attendance()
    if records.empty:
        return st.info("No attendance recorded yet.")
    left, right = st.columns(2)
    names = left.multiselect("Name", sorted(records["Name"].unique()))
    day = right.date_input("Date", value=None)
    departments = st.multiselect("Department", sorted(set(records["Department"]) - {""}), key="log_dept")
    if departments:
        records = records[records["Department"].isin(departments)]
    if names:
        records = records[records["Name"].isin(names)]
    if day:
        records = records[records["Date"] == day.isoformat()]
    st.dataframe(records, hide_index=True)
    if is_staff():
        st.download_button("Download CSV", records.to_csv(index=False).encode("utf-8-sig"),
                           "attendance.csv", "text/csv")
        st.download_button("Download Excel", reports.to_excel({"Attendance": records}),
                           "attendance.xlsx")
    else:
        st.caption("Log in as admin to export.")


def analytics_tab():
    if need_staff():
        return
    persons, records = db.get_persons(), db.get_attendance()
    if not persons or records.empty:
        return st.info("Register people and mark attendance to see analytics.")
    months = sorted({d[:7] for d in records["Date"]}, reverse=True)
    choice = st.selectbox("Period", ["All time"] + months)
    month = None if choice == "All time" else choice
    department = st.selectbox("Department", ["All"] + sorted({p["department"] for p in persons} - {""}))
    if department != "All":
        persons = [p for p in persons if p["department"] == department]
    table = reports.summary(persons, records, month, db.get_calendar())

    st.subheader("Attendance percentage")
    st.dataframe(table, hide_index=True)
    st.caption("Present includes late arrivals.")
    limit = st.number_input("Low attendance limit (%)", 0, 100, 75)
    low = table[(table["Working Days"] > 0) & (table["Attendance %"] < limit)]
    if low.empty:
        st.success(f"Nobody is below {limit}%.")
    else:
        st.warning(f"{len(low)} below {limit}%: " + ", ".join(
            f"{r['Name']} ({r['Attendance %']}%)" for _, r in low.iterrows()))
    insights_section(persons, records, limit)
    left, right = st.columns(2)
    left.plotly_chart(px.bar(table, x="Name", y="Attendance %", range_y=[0, 100]))
    totals = [table["Present"].sum(), table["Absent"].sum()]
    right.plotly_chart(px.pie(names=["Present", "Absent"], values=totals, title="Present vs absent"))

    if month:
        st.subheader(f"Monthly report: {month}")
        detail = records[records["Date"].str.startswith(month)
                         & records["Name"].isin(table["Name"])]
        if is_staff():
            st.download_button("Download monthly report",
                               reports.to_excel({"Summary": table, "Records": detail}),
                               f"report_{month}.xlsx")
            rolls = {p["name"]: p["roll_no"] for p in persons}
            printable = table.copy()
            printable.insert(1, "Roll No", printable["Name"].map(rolls))
            title = f"Attendance report {month}" + ("" if department == "All" else f" - {department}")
            st.download_button("Download PDF report", reports.to_pdf(title, printable),
                               f"report_{month}.pdf", "application/pdf")
        else:
            st.caption("Log in as admin to download the report.")
    else:
        st.caption("Pick a month to generate its report.")


def insights_section(persons, records, limit):
    calendar = db.get_calendar()
    st.subheader("Attendance anomalies")
    found = insights.anomalies(persons, records, calendar)
    if found.empty:
        st.success("No anomalies found.")
    else:
        st.dataframe(found, hide_index=True)
    st.subheader("Attendance prediction")
    st.caption("An estimate from past attendance and the future Class days in the calendar.")
    st.dataframe(insights.forecast(persons, records, calendar, limit), hide_index=True)


def manual_entry():
    st.subheader("Add a missed attendance")
    persons = {p["name"]: p["id"] for p in db.get_persons()}
    if not persons:
        return st.caption("Register someone first.")
    with st.form("manual", clear_on_submit=True):
        name = st.selectbox("Name", list(persons))
        day = st.date_input("Date", max_value=datetime.now().date())
        at = st.time_input("Time", datetime.strptime(db.get_start_time(), "%H:%M").time())
        period = st.selectbox("Period (optional)", ["Day only"] + [p["name"] for p in db.get_periods()])
        if st.form_submit_button("Add entry"):
            when = datetime.combine(day, at)
            if when > datetime.now():
                st.error("That time is in the future.")
            else:
                added = db.add_manual(persons[name], when)
                if period != "Day only":
                    added = db.add_manual_period(persons[name], when, period) or added
                if added:
                    audit("Manual attendance", f"{name}, {when:%Y-%m-%d %H:%M}, {period}")
                    st.success(f"Added {name}. It is shown as Manual in the log.")
                else:
                    st.info(f"{name} already has that entry.")


def performance_section():
    st.subheader("Recognition performance")
    log = db.get_performance()
    if log.empty:
        return st.caption("Nothing recorded yet. Attempts in Mark Attendance are logged here.")
    cols = st.columns(4)
    cols[0].metric("Attempts", len(log))
    cols[1].metric("Recognised", f"{100 * (log['result'] == 'recognised').mean():.0f}%")
    cols[2].metric("Avg time", f"{log['milliseconds'].mean():.0f} ms")
    cols[3].metric("Dim images", int((log["brightness"] < face_utils.DARK).sum()))
    st.download_button("Download performance log", log.to_csv(index=False).encode("utf-8"),
                       "performance.csv", "text/csv")


def edit_person():
    st.subheader("Edit a person")
    persons = db.get_persons()
    if not persons:
        return st.caption("Nobody is registered.")
    by_name = {p["name"]: p for p in persons}
    person = by_name[st.selectbox("Person to edit", list(by_name))]
    others = [p for p in persons + db.get_persons(pending=True) if p["id"] != person["id"]]
    key = person["id"]
    with st.form(f"edit{key}"):
        name = st.text_input("Full name", person["name"], key=f"en{key}").strip()
        email = st.text_input("Email", person["email"] or "", key=f"ee{key}").strip()
        roll_no = st.text_input("Roll number", person["roll_no"], key=f"er{key}").strip()
        department = st.text_input("Department", person["department"], key=f"ed{key}").strip().upper()
        files = st.file_uploader(f"New photos (optional, 2–{MAX_PHOTOS})", type=["jpg", "jpeg", "png"],
                                 accept_multiple_files=True, key=f"ep{key}")
        if not st.form_submit_button("Save changes"):
            return
    error = check_details(name, email, roll_no, department, others)
    encodings = None
    if not error and files:
        if not 2 <= len(files) <= MAX_PHOTOS:
            error = f"Provide 2 to {MAX_PHOTOS} photos."
        else:
            encodings, error = encode_photos([f.getvalue() for f in files], others)
    if error:
        return st.error(error)
    db.update_person(key, name, email, roll_no, department, encodings)
    audit("Edited person", f"{person['name']} -> {name}" + (", new face data" if encodings else ""))
    st.success(f"Saved {name}.")


def approvals():
    st.subheader("Student registrations waiting for approval")
    waiting = db.get_persons(pending=True)
    if not waiting:
        return st.caption("None.")
    st.caption("Approve only if you know the person is who they say they are.")
    for p in waiting:
        info, yes, no = st.columns([4, 1, 1])
        info.write(f"**{p['name']}** · {p['roll_no'] or 'no roll number'} · "
                   f"{p['department'] or 'no department'}")
        if yes.button("Approve", key=f"yes{p['id']}"):
            db.approve_person(p["id"])
            audit("Approved student", p["name"])
            notifier.welcome(p["name"], p["email"])
            st.rerun()
        if no.button("Reject", key=f"no{p['id']}"):
            db.delete_person(p["id"])
            audit("Rejected student", p["name"])
            st.rerun()


def period_settings():
    st.subheader("Lecture periods")
    with st.form("period", clear_on_submit=True):
        name = st.text_input("Subject or period name").strip()
        left, middle, right = st.columns(3)
        start = left.time_input("Starts", datetime.strptime("09:00", "%H:%M").time())
        end = middle.time_input("Ends", datetime.strptime("10:00", "%H:%M").time())
        grace = right.number_input("Late after (minutes)", 0, 60, 10)
        if st.form_submit_button("Add period"):
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .&-]{0,29}", name):
                st.error("Use up to 30 letters, numbers, spaces or . & -")
            else:
                times = f"{start:%H:%M}", f"{end:%H:%M}"
                error = db.add_period(name, *times, grace)
                if error:
                    st.error(error)
                else:
                    audit("Added period", f"{name} {times[0]}-{times[1]}")
    periods = db.get_periods()
    if periods:
        st.dataframe(periods, hide_index=True)
        choice = st.selectbox("Period to remove", [p["name"] for p in periods])
        if st.button("Remove period"):
            db.delete_period(choice)
            audit("Removed period", choice)
            st.rerun()


def faculty_settings():
    st.subheader("Faculty logins")
    with st.form("faculty", clear_on_submit=True):
        username = st.text_input("New username").strip().lower()
        password = st.text_input("New password", type="password")
        if st.form_submit_button("Add faculty"):
            if not re.fullmatch(r"[a-z0-9._-]{3,30}", username) or username == "admin":
                st.error("Username: 3–30 letters, numbers, . _ or -, and not 'admin'.")
            elif len(password) < 8:
                st.error("Use at least 8 characters.")
            elif db.add_faculty(username, password):
                audit("Added faculty", username)
                st.success(f"Added {username}.")
            else:
                st.error("That username already exists.")
    accounts = db.get_faculty()
    if accounts:
        choice = st.selectbox("Faculty to remove", accounts)
        if st.button("Remove faculty"):
            db.delete_faculty(choice)
            audit("Removed faculty", choice)
            st.rerun()


def audit_section():
    st.subheader("Audit trail")
    log = db.get_audit()
    st.dataframe(log.head(200), hide_index=True)
    st.download_button("Download audit trail", log.to_csv(index=False).encode("utf-8-sig"),
                       "audit.csv", "text/csv")


def corrections_tab():
    """What faculty may change."""
    if need_staff():
        return
    manual_entry()
    calendar_editor()


def manage_tab():
    if need_admin():
        return
    approvals()

    st.subheader("Recognition tolerance")
    value = st.slider("Lower is stricter", 0.30, 0.70, db.get_tolerance(), 0.01)
    if st.button("Save tolerance"):
        db.set_setting("tolerance", value)
        audit("Changed tolerance", f"{value:.2f}")
        st.success("Saved.")

    st.subheader("Late marking")
    current = datetime.strptime(db.get_start_time(), "%H:%M").time()
    start = st.time_input("Arrivals after this time are marked Late", current)
    if st.button("Save start time"):
        db.set_setting("start_time", start.strftime("%H:%M"))
        audit("Changed start time", start.strftime("%H:%M"))
        st.success("Saved.")

    period_settings()
    faculty_settings()
    edit_person()
    manual_entry()
    calendar_editor()
    performance_section()
    audit_section()

    st.subheader("Backup")
    st.caption("The file holds face data and emails. Keep it private.")
    st.download_button("Download database backup", db.backup_bytes(),
                       f"attendance_backup_{datetime.now():%Y%m%d}.db")

    st.subheader("Delete a person")
    persons = {p["name"]: p["id"] for p in db.get_persons()}
    if not persons:
        return st.info("Nobody is registered.")
    name = st.selectbox("Person", list(persons))
    sure = st.checkbox(f"Permanently delete {name} and their attendance records",
                       key=f"sure_{persons[name]}")
    if st.button("Delete", disabled=not sure):
        db.delete_person(persons[name])
        audit("Deleted person", name)
        st.rerun()
    st.caption("Email notifications: " + ("on" if notifier.is_configured() else "off (SMTP not set)"))


admin_sidebar()
if st.session_state.get("faculty"):
    tabs = st.tabs(["🏠 Home", "📸 Mark Attendance", "👥 Group Photo", "📋 Attendance Log",
                    "📊 Analytics", "✏️ Corrections"])
    for tab, render in zip(tabs, [home_tab, mark_tab, group_tab, log_tab, analytics_tab,
                                  corrections_tab]):
        with tab:
            render()
    st.stop()
if not st.session_state.get("admin"):
    st.caption("Student area. Staff: log in from the sidebar.")
    tabs = st.tabs(["📝 Student Registration", "📸 Mark Attendance", "🎓 My Dashboard"])
    for tab, render in zip(tabs, [register_tab, mark_tab, student_tab]):
        with tab:
            render()
    st.stop()
tabs = st.tabs(["🏠 Home", "📝 Register", "📸 Mark Attendance", "👥 Group Photo", "📋 Attendance Log", "📊 Analytics", "🎓 My Attendance", "⚙️ Manage"])
for tab, render in zip(tabs, [home_tab, register_tab, mark_tab, group_tab, log_tab, analytics_tab, student_tab, manage_tab]):
    with tab:
        render()

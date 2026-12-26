"""Streamlit web interface. Run with: streamlit run app.py"""
import hashlib
import html
import re
from datetime import datetime, timedelta

import plotly.express as px
import streamlit as st

import database as db
import face_utils
import insights
import notifier
import reports

st.set_page_config(page_title="Smart Attendance", layout="wide")
db.init_db()

ORG_NAME = "Face Recognition Attendance"  # put your college name here
COLOURS = {"success": "#15803d", "late": "#b45309", "info": "#1d4ed8",
           "error": "#b91c1c", "warning": "#b45309"}

st.markdown("""<style>
.banner {background: linear-gradient(90deg, #1e3a8a, #2563eb); color: white;
         padding: 1.2rem 1.5rem; border-radius: 14px; margin-bottom: 1rem;}
.banner h1 {color: white; font-size: 1.8rem; margin: 0; padding: 0;}
.card {border-left: 8px solid; border-radius: 12px; background: #f1f5f9; color: #0f172a;
       padding: 1rem 1.25rem; margin-bottom: .75rem;}
.card b {font-size: 1.4rem; display: block;}
[data-testid="stMetric"] {background: white; border-radius: 14px; padding: 1rem;
    border-top: 5px solid #2563eb; box-shadow: 0 4px 14px rgba(15,23,42,.10); transition: transform .2s;}
[data-testid="stMetric"]:hover {transform: translateY(-4px);}
.stApp {background: linear-gradient(180deg, #eff6ff 0%, #ffffff 45%);}
.stButton button, .stDownloadButton button {border-radius: 999px; font-weight: 600;}
button[data-baseweb="tab"] p {font-size: 1.05rem; font-weight: 600;}
.card {animation: slide .4s ease-out;}
@keyframes slide {from {opacity: 0; transform: translateY(10px);} to {opacity: 1; transform: none;}}
</style>""", unsafe_allow_html=True)
st.markdown(f'<div class="banner"><h1>Smart Attendance System</h1>{html.escape(ORG_NAME)}</div>',
            unsafe_allow_html=True)


def card(kind, title, detail):
    st.markdown(f'<div class="card" style="border-color:{COLOURS[kind]}">'
                f'<b>{html.escape(title)}</b>{html.escape(detail)}</div>', unsafe_allow_html=True)


# ---------- admin login (sidebar) ----------
def admin_sidebar():
    with st.sidebar:
        st.header("Admin")
        if st.session_state.get("admin"):
            st.success("Logged in")
            if st.button("Log out"):
                st.session_state["admin"] = False
                st.rerun()
            return
        first_run = not db.has_admin()
        with st.form("login"):
            label = "Create admin password" if first_run else "Password"
            password = st.text_input(label, type="password")
            if st.form_submit_button("Save" if first_run else "Log in"):
                if first_run and len(password) < 8:
                    st.error("Use at least 8 characters.")
                elif first_run:
                    db.set_admin_password(password)
                    st.session_state["admin"] = True
                    st.rerun()
                elif db.check_admin_password(password):
                    st.session_state["admin"] = True
                    st.rerun()
                else:
                    st.error("Wrong password.")


def need_admin():
    if not st.session_state.get("admin"):
        st.info("Log in as admin (sidebar) to use this tab.")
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

    left, right = st.columns(2)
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

    right.markdown("**Top attendance**")
    top = reports.summary(persons, records, calendar=db.get_calendar()).sort_values("Attendance %", ascending=False).head(5)
    for medal, (_, row) in zip(["🥇", "🥈", "🥉", "🏅", "🏅"], top.iterrows()):
        right.progress(int(row["Attendance %"]), text=f"{medal} {row['Name']}: {row['Attendance %']}%")


def register_tab():
    if need_admin():
        return
    st.session_state.setdefault("photos", [])
    st.session_state.setdefault("round", 0)
    n = st.session_state["round"]  # changing the keys clears the form
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))

    name = st.text_input("Full name", key=f"name{n}").strip()
    email = st.text_input("Email (optional)", key=f"email{n}").strip()
    source = st.radio("Photo source", ["Webcam", "Upload"], horizontal=True)

    if source == "Webcam":
        shot = st.camera_input("Take 2–3 photos, one at a time", key=f"reg_cam{n}")
        if st.button("Add this photo", disabled=shot is None or len(st.session_state["photos"]) >= 3):
            data = shot.getvalue()
            if data in st.session_state["photos"]:
                st.warning("Already added. Take a new photo.")
            else:
                st.session_state["photos"].append(data)
        photos = list(st.session_state["photos"])
        if photos:
            st.image(photos, width=150)
            if st.button("Clear photos"):
                st.session_state["photos"] = []
                st.rerun()
    else:
        files = st.file_uploader("Upload 2–3 photos", type=["jpg", "jpeg", "png"],
                                 accept_multiple_files=True, key=f"reg_up{n}")
        photos = [f.getvalue() for f in files or []]

    st.caption(f"{len(photos)} photo(s) selected")
    if st.button("Register", type="primary"):
        register(name, email, photos)


def register(name, email, photos):
    import io
    if not re.fullmatch(r"[^\W\d_][\w .'-]{1,59}", name):
        return st.error("Enter a name of 2–60 characters that starts with a letter.")
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return st.error("That email address is not valid.")
    if not 2 <= len(photos) <= 3:
        return st.error("Provide 2 or 3 photos.")
    persons = db.get_persons()
    if any(p["name"].lower() == name.lower() for p in persons):
        return st.error("That name is already registered. Add a roll number to tell them apart.")

    encodings = []
    for i, data in enumerate(photos, 1):
        _, found = face_utils.detect(face_utils.load_image(io.BytesIO(data)))
        if len(found) != 1:
            return st.error(f"Photo {i} has {len(found)} faces. Each photo needs exactly one.")
        other, _ = face_utils.match(found[0], persons, db.get_tolerance())
        if other:
            return st.error(f"This face is already registered as {other['name']}.")
        encodings.append(found[0])

    db.add_person(name, email, encodings)
    st.session_state["photos"] = []
    st.session_state["round"] += 1
    st.session_state["flash"] = f"Registered {name}."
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
    st.dataframe(today, hide_index=True)


def recognise(shot, action="Check in"):
    persons = db.get_persons()
    _, encodings = face_utils.detect(face_utils.load_image(shot))
    if not encodings:
        return [("warning", "No face found", "Try again with better light.")]
    results = []
    for encoding in encodings:
        tolerance = db.get_tolerance()
        person, distance = face_utils.match(encoding, persons, tolerance)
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
        new = db.mark_attendance(person["id"])
        records = db.get_attendance()
        row = records[(records["Name"] == person["name"])
                      & (records["Date"] == datetime.now().strftime("%Y-%m-%d"))].iloc[0]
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
                st.success(f"Updated {len(days)} day(s).")
    calendar = db.get_calendar()
    if calendar:
        st.dataframe({"Date": list(calendar), "Type": list(calendar.values())}, hide_index=True)


def log_tab():
    if need_admin():
        return
    records = db.get_attendance()
    if records.empty:
        return st.info("No attendance recorded yet.")
    left, right = st.columns(2)
    names = left.multiselect("Name", sorted(records["Name"].unique()))
    day = right.date_input("Date", value=None)
    if names:
        records = records[records["Name"].isin(names)]
    if day:
        records = records[records["Date"] == day.isoformat()]
    st.dataframe(records, hide_index=True)
    if st.session_state.get("admin"):
        st.download_button("Download CSV", records.to_csv(index=False).encode("utf-8-sig"),
                           "attendance.csv", "text/csv")
        st.download_button("Download Excel", reports.to_excel({"Attendance": records}),
                           "attendance.xlsx")
    else:
        st.caption("Log in as admin to export.")


def analytics_tab():
    if need_admin():
        return
    persons, records = db.get_persons(), db.get_attendance()
    if not persons or records.empty:
        return st.info("Register people and mark attendance to see analytics.")
    months = sorted({d[:7] for d in records["Date"]}, reverse=True)
    choice = st.selectbox("Period", ["All time"] + months)
    month = None if choice == "All time" else choice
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
        detail = records[records["Date"].str.startswith(month)]
        if st.session_state.get("admin"):
            st.download_button("Download monthly report",
                               reports.to_excel({"Summary": table, "Records": detail}),
                               f"report_{month}.xlsx")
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
        if st.form_submit_button("Add entry"):
            when = datetime.combine(day, at)
            if when > datetime.now():
                st.error("That time is in the future.")
            elif db.add_manual(persons[name], when):
                st.success(f"Added {name}. It is shown as Manual in the log.")
            else:
                st.info(f"{name} already has an entry on that date.")


def manage_tab():
    if need_admin():
        return
    st.subheader("Recognition tolerance")
    value = st.slider("Lower is stricter", 0.30, 0.70, db.get_tolerance(), 0.01)
    if st.button("Save tolerance"):
        db.set_setting("tolerance", value)
        st.success("Saved.")

    st.subheader("Late marking")
    current = datetime.strptime(db.get_start_time(), "%H:%M").time()
    start = st.time_input("Arrivals after this time are marked Late", current)
    if st.button("Save start time"):
        db.set_setting("start_time", start.strftime("%H:%M"))
        st.success("Saved.")

    manual_entry()
    calendar_editor()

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
        st.rerun()
    st.caption("Email notifications: " + ("on" if notifier.is_configured() else "off (SMTP not set)"))


admin_sidebar()
tabs = st.tabs(["🏠 Home", "📝 Register", "📸 Mark Attendance", "📋 Attendance Log", "📊 Analytics", "🎓 My Attendance", "⚙️ Manage"])
for tab, render in zip(tabs, [home_tab, register_tab, mark_tab, log_tab, analytics_tab, student_tab, manage_tab]):
    with tab:
        render()

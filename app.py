"""Streamlit web interface. Run with: streamlit run app.py"""
import hashlib
import re
from datetime import datetime

import plotly.express as px
import streamlit as st

import database as db
import face_utils
import notifier
import reports

st.set_page_config(page_title="Smart Attendance", layout="wide")
db.init_db()
st.title("Smart Attendance System")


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
    shot = st.camera_input("Look at the camera", key="mark_cam")
    if shot:
        digest = hashlib.sha256(shot.getvalue()).hexdigest()
        if st.session_state.get("last_shot") != digest:  # process each photo once
            st.session_state["last_shot"] = digest
            st.session_state["results"] = recognise(shot)
        for kind, text in st.session_state["results"]:
            getattr(st, kind)(text)

    st.subheader("Today's attendance")
    records = db.get_attendance()
    today = records[records["Date"] == datetime.now().strftime("%Y-%m-%d")]
    st.metric("Present today", len(today))
    st.dataframe(today, hide_index=True)


def recognise(shot):
    persons = db.get_persons()
    _, encodings = face_utils.detect(face_utils.load_image(shot))
    if not encodings:
        return [("warning", "No face found. Try again with better light.")]
    results = []
    for encoding in encodings:
        person, _ = face_utils.match(encoding, persons, db.get_tolerance())
        if person is None:
            results.append(("error", "Unknown face. Attendance not marked."))
        elif db.mark_attendance(person["id"]):
            notifier.notify(person)
            results.append(("success", f"Attendance marked for {person['name']}."))
        else:
            results.append(("info", f"{person['name']} is already marked today."))
    return results


def log_tab():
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
    persons, records = db.get_persons(), db.get_attendance()
    if not persons or records.empty:
        return st.info("Register people and mark attendance to see analytics.")
    months = sorted({d[:7] for d in records["Date"]}, reverse=True)
    choice = st.selectbox("Period", ["All time"] + months)
    month = None if choice == "All time" else choice
    table = reports.summary(persons, records, month)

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
tabs = st.tabs(["Register", "Mark Attendance", "Attendance Log", "Analytics", "Manage"])
for tab, render in zip(tabs, [register_tab, mark_tab, log_tab, analytics_tab, manage_tab]):
    with tab:
        render()

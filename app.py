import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, date
import config
from face_utils import (init_db, register_person, recognize,
                        mark_attendance, get_today_attendance,
                        get_all_attendance, get_attendance_between,
                        delete_person, get_known, attendance_percentage,
                        send_email_report)

st.set_page_config(page_title="Smart Attendance System",
                   page_icon="📸", layout="wide")
init_db()

st.title("📸 Smart Attendance System Using Face Recognition")

# ---- Admin login ----
if "admin" not in st.session_state:
    st.session_state.admin = False

with st.sidebar:
    st.header("🔐 Admin Login")
    if not st.session_state.admin:
        pw = st.text_input("Password", type="password")
        if st.button("Login"):
            if pw == config.ADMIN_PASSWORD:
                st.session_state.admin = True
                st.success("Logged in")
            else:
                st.error("Wrong password")
    else:
        st.success("Admin logged in")
        if st.button("Logout"):
            st.session_state.admin = False

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["📝 Register", "✅ Mark Attendance", "📊 Attendance Log",
     "📈 Analytics", "⚙️ Manage"]
)

with tab1:
    st.subheader("Register a new person")
    name = st.text_input("Full name", key="reg_name")
    photo = st.camera_input("Take a photo", key="reg_cam")
    if st.button("Register", key="reg_btn"):
        if not name.strip():
            st.warning("Enter a name first.")
        elif photo is None:
            st.warning("Capture a photo first.")
        else:
            ok, msg = register_person(name.strip(), photo.getvalue())
            st.success(msg) if ok else st.error(msg)

with tab2:
    st.subheader("Mark attendance")
    tol = st.slider("Recognition tolerance", 0.3, 0.9, config.TOLERANCE, 0.05)
    photo = st.camera_input("Look at the camera and capture", key="att_cam")
    if st.button("Recognize & Mark", key="att_btn"):
        if photo is None:
            st.warning("Capture a photo first.")
        else:
            name, err = recognize(photo.getvalue(), tolerance=tol)
            if err:
                st.error(err)
            elif name == "Unknown":
                st.error("❌ Unknown face — not registered.")
            else:
                if mark_attendance(name):
                    now = datetime.now().strftime("%H:%M:%S")
                    st.success(f"✅ {name} marked present at {now}")
                else:
                    st.info(f"ℹ️ {name} is already marked present today.")
    st.markdown("### Today's attendance")
    st.dataframe(get_today_attendance(), use_container_width=True)

with tab3:
    st.subheader("Full attendance log")
    df = get_all_attendance()
    search = st.text_input("Search by name")
    if search:
        df = df[df["name"].str.contains(search, case=False, na=False)]
    st.dataframe(df, use_container_width=True)
    st.download_button("⬇️ Download CSV",
                       df.to_csv(index=False).encode("utf-8"),
                       "attendance.csv", "text/csv")

with tab4:
    st.subheader("📈 Analytics")
    col1, col2 = st.columns(2)
    with col1:
        start = st.date_input("Start date", value=date.today())
    with col2:
        end = st.date_input("End date", value=date.today())

    if st.button("Generate reports"):
        pct_df = attendance_percentage(start, end)
        st.markdown("### Attendance Percentage")
        st.dataframe(pct_df, use_container_width=True)

        st.markdown("### Attendance by Day")
        att_df = get_attendance_between(start, end)
        if not att_df.empty:
            counts = att_df.groupby("date").size().reset_index(name="count")
            fig = px.bar(counts, x="date", y="count", title="Daily Attendance")
            st.plotly_chart(fig, use_container_width=True)

            pie = att_df.groupby("name").size().reset_index(name="count")
            fig2 = px.pie(pie, names="name", values="count",
                          title="Attendance Share")
            st.plotly_chart(fig2, use_container_width=True)

            st.download_button("⬇️ Monthly Report CSV",
                               pct_df.to_csv(index=False).encode("utf-8"),
                               f"report_{start}_{end}.csv", "text/csv")

            if config.EMAIL_ENABLED:
                if st.button("📧 Email this report"):
                    ok, msg = send_email_report(pct_df, config.EMAIL_RECEIVER)
                    st.success(msg) if ok else st.error(msg)
            else:
                st.caption("Email disabled — set EMAIL_ENABLED=True in config.py")

with tab5:
    st.subheader("Manage persons")
    if not st.session_state.admin:
        st.warning("Admin login required (sidebar).")
    else:
        names, _ = get_known()
        unique = sorted(set(names))
        if unique:
            st.write("Registered persons:", ", ".join(unique))
            to_delete = st.selectbox("Delete a person", unique)
            if st.button("Delete"):
                delete_person(to_delete)
                st.success(f"Deleted {to_delete}. Refresh to update.")
        else:
            st.info("No one registered yet.")

# 🎓 Smart Attendance System

**Your face is your roll call.** A web app that marks attendance from a webcam or a class photo.

### 🌐 [Open the live website](https://face-attendance-capstone.streamlit.app/)

The website is live on Streamlit Community Cloud. Because it uses free hosting, saved data can be erased when it restarts, and the live blink check runs only on a local computer. Register only yourself or people who have agreed.

> Built with Python, Streamlit, face_recognition and SQLite

[Why](#-why-this-project) · [How it works](#-how-it-works) · [Who can do what](#-who-can-do-what) · [Quick start](#-quick-start) · [Test results](#-what-we-measured) · [Progress](#-weekly-progress)

## 💡 Why this project

| The classroom problem | What this system does |
|---|---|
| Roll calls take teaching time | Marks one face, or a whole class from one photo |
| Friends answer for each other | Live mode asks for a blink and a head turn |
| Absences are noticed late | Flags patterns and can email absentees |
| Students don't know their percentage | Gives each student a personal dashboard |

## 🔄 How it works

```mermaid
flowchart LR
    A[Student registers] --> B{Admin approves?}
    B -- Yes --> C[Camera or class photo]
    B -- No --> X[Removed]
    C --> D[Face becomes 128 numbers]
    D --> E{Match found?}
    E -- Yes --> F[Present or Late saved]
    E -- No --> G[Unknown, not marked]
    F --> H[Reports and alerts]
```

## 👥 Who can do what

**Students (no login)**
- Register with 2-20 photos from different angles
- Check in and check out
- See their own attendance, percentage and prediction

**Faculty (own login)**
- Take group photo attendance and correct missed entries
- Set class days and holidays, and view reports and analytics

**Admin**
- Approve, edit and remove students
- Take group photo attendance and add missed entries
- Set class days, holidays and the late time
- View daily and monthly reports, charts and anomalies
- Export to CSV, Excel and PDF, and back up the database

## ⚡ Quick start

```bash
py -m venv venv
venv\Scripts\activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

On macOS or Linux, use `python3 -m venv venv` and `source venv/bin/activate` .

For the live camera with anti-spoofing: `python live_detect.py --mark`

Create the admin password in the sidebar on first use. For email, set `SMTP_HOST`, `SMTP_USER` and `SMTP_PASSWORD`.

## 📊 What we measured

We tested two recognition models on 20 people from the public LFW dataset (Huang et al., 2007):

| Model | Tolerance | Correct | Strangers accepted | Test photos |
|---|---|---|---|---|
| dlib | 0.50 | 91.11% | 0% | 90 |
| dlib | 0.60 | 98.89% | 23.33% | 90 |
| SFace | 1.05 | 98.75% | 0% | 80 |
| SFace | 1.128 | 100% | 5% | 80 |

These figures come from a small set of mostly clear news photos. The two models were tested on
different numbers of photos, and the tolerances were compared on the test data itself, so the
results are only indicative. Testing in a real classroom is still pending.


Repeat it with `python evaluate.py dataset --model both`.

## ⚠️ Honest limits

| Limit | What it means |
|---|---|
| Web and group photo modes have no liveness check | A photo can fool them, so supervise marking |
| The blink and head-turn check is basic | Not designed to stop masks, deepfakes or prepared videos |
| Poor light and side angles | Recognition may fail |
| Prediction and anomalies | Statistical rules, not a trained model |

**Privacy:** face data is collected only with consent. The database and backups stay off GitHub.

## 🗓 Weekly progress

### Week 1: Building the core system

| Area | What we did |
|---|---|
| Face recognition | Registered people with 2-3 photos, recognised faces and rejected unknown ones |
| Attendance | Added one mark per day, late marking, check-out, holiday calendar and manual entry |
| Web app | Built the Streamlit interface with a dashboard, result cards and admin login |
| Reports | Added percentages, charts, anomaly detection, prediction and CSV, Excel and PDF export |
| Live camera | Added green and red boxes, blink and head-turn check and voice greeting |
| Testing | Measured dlib and SFace accuracy on 20 people from the LFW dataset |

📄 [Full Week 1 report](weekly%20report/week1-report.md)

### Week 2: Students and class features ✅ Completed

| Area | What we did |
|---|---|
| Student area | Added self-registration, admin approval and a personal dashboard |
| Class attendance | Added group photo attendance with a name check before saving |
| Daily report | Added a present and absent list with PDF and Excel download |
| Email | Added registration confirmation and warning emails to absentees |
| Staff tools | Added period-wise attendance, faculty logins, an audit trail and multi-angle registration |
| New design | Added a purple theme, a centred banner and three step cards |
| Deployment | Published the [live website](https://face-attendance-capstone.streamlit.app/) on Streamlit Community Cloud |
| Testing | All 10 functional test cases passed |

📄 [Full Week 2 report](weekly%20report/week2-report.md)

## 🛠 Tech stack

| Purpose | Tools |
|---|---|
| Web app | Python, Streamlit |
| Face recognition | face_recognition (dlib), SFace for comparison |
| Camera and images | OpenCV, Pillow |
| Database | SQLite |
| Charts and reports | pandas, Plotly, Matplotlib, openpyxl, fpdf2 |

## 📁 Project structure

```text
├── app.py             Web app for students and admin
├── live_detect.py     Live camera with anti-spoofing
├── face_utils.py      Face detection and matching
├── liveness.py        Blink and head-turn check
├── group.py           Group photo attendance
├── database.py        SQLite storage
├── reports.py         Reports and exports
├── insights.py        Anomalies and prediction
├── notifier.py        Email
├── evaluate.py        Accuracy testing
├── sface.py           Comparison model
├── face_recognition/  Bundled face recognition library (MIT licence)
├── requirements.txt   Packages to install
└── weekly report/     Weekly progress reports
```

## ✨ What makes it special

- **One photo, whole class:** mark many students together, after checking the names
- **Two areas:** students help themselves while the teacher stays in control
- **Period-wise attendance:** each lecture is recorded with its own late rule
- **Audit trail:** shows who changed what, and when
- **Looks ahead:** estimates each student's attendance percentage
- **Tested, not assumed:** compares two recognition models on the same public dataset

---
Made by **Selva Preethi J**

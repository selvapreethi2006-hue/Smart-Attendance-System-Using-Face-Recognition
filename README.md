# Smart Attendance System Using Face Recognition

A Python web application that marks attendance by recognising faces from a webcam. Each face is
converted into a 128-number encoding with `face_recognition` (built on dlib), compared with the
registered people, and recorded in a SQLite database.

## Features

### Recognition
- Registration with 2-3 photos per person, with a check against registering a face twice
- Unknown faces are rejected, and each person is marked once per day
- Adjustable tolerance and a match score for each recognition
- Enhancement of dim images before detection
- Anti-spoofing in the live script: a blink and a head turn in random order

### Attendance
- Check-in, check-out and hours spent
- Late marking after a start time you set
- Class and holiday calendar
- Manual entry for missed attendance, shown as "Manual"

### Reports
- Home dashboard with today's counts, a trend chart and top attendance
- Attendance percentage, bar and pie charts, low attendance alert
- Anomaly detection and attendance prediction
- CSV and Excel export, monthly report

### Other
- Student view: a person sees their own record after face recognition
- Admin login, person deletion and database backup
- Voice greeting in the live script
- Optional email notification

## Tech stack
Python, Streamlit, face_recognition (dlib), OpenCV, SQLite, pandas, Plotly, pyttsx3

## Setup
Windows:

    py -m venv venv
    venv\Scripts\activate
    python -m pip install -r requirements.txt
    python -m pip install --no-deps face_recognition

macOS / Linux:

    python3 -m venv venv
    source venv/bin/activate
    python -m pip install -r requirements.txt
    python -m pip install --no-deps face_recognition

On macOS or Linux, dlib is compiled during installation, so you need CMake and a C++ compiler.

## Run
    python -m streamlit run app.py
    python live_detect.py            (display only; press q to quit)
    python live_detect.py --mark     (mark attendance with the anti-spoofing check)

## First use
1. Create the admin password in the sidebar. Do this before anyone else can reach the app.
2. Register each person with 2-3 clear, front-facing photos.
3. In the Manage tab, set the start time and the class and holiday dates.
4. Mark attendance in the web app or with the live script.

Restart `live_detect.py` after registering people or changing the tolerance.

## Web app tabs
| Tab | Purpose | Admin login |
|---|---|---|
| Home | Today's summary and charts | Yes |
| Register | Add a person | Students and admin |
| Mark Attendance | Check in or check out | Students and admin |
| Group Photo | Mark a whole class from one photo | Yes |
| Attendance Log | View and export records | Yes |
| Analytics | Percentages, charts, anomalies, prediction | Yes |
| My Attendance | A person's own record | Students and admin |
| Manage | Tolerance, start time, calendar, manual entry, backup, delete | Yes |

## Files
| File | Purpose |
|---|---|
| app.py | Web interface |
| live_detect.py | Real-time webcam script |
| database.py | SQLite tables, settings, calendar, backup |
| face_utils.py | Detection, matching, low-light enhancement |
| liveness.py | Blink and head-turn challenge |
| reports.py | Percentages and Excel export |
| insights.py | Anomaly detection and prediction |
| notifier.py | Email |

## How percentage is calculated
Days present / working days x 100. A working day is a past or current Class day in the calendar,
or any day on which someone was marked. Holidays never count. Days before a person registered
are not counted against them.

## Email (optional)
Set these environment variables before starting: `SMTP_HOST`, `SMTP_PORT` (default 587),
`SMTP_USER`, `SMTP_PASSWORD`. For Gmail use an app password.

## Limitations
- Anti-spoofing runs only in `live_detect.py --mark`. The web app, including My Attendance,
  accepts a photo of a registered person.
- The anti-spoofing check is not designed to stop masks, deepfakes or a prepared interactive video.
- Accuracy drops with very poor light, masks or side angles.
- The match score comes from face distance and is not a probability.
- Anomaly detection and prediction use statistical rules, not a trained model.
- Students can register, mark attendance and view their dashboard without a login; new registrations
  need admin approval. `live_detect.py` needs no login.
- Face encodings are biometric data. Get consent, and keep `attendance.db` and backups private.

## Daily Work Log

### 22.12.2026: First version
- Built the Streamlit app with five tabs: Register, Mark, Log, Analytics, Manage
- Integrated face_recognition (dlib) with a SQLite database
- Added the OpenCV live detection script and admin login
- Added CSV export, attendance charts and an email report option

### 24.12.2026: Improvements and integration
- Changed registration to require 2-3 photos per person
- Restructured the code into separate database, recognition, report and email modules
- Replaced the fixed admin password with a hashed password set on first use
- Added checks against registering the same face twice

### 25.12.2026: Improvements and integration
- Added Excel export and monthly report download
- Linked the saved tolerance setting to both the web app and live detection
- Updated the GitHub repository and added setup instructions
- Added late marking, a low attendance alert and a blink check for live detection

### 26.12.2026: Improvements and integration
- Added a blue theme, a Home dashboard and result cards after marking
- Added manual attendance correction, a trend chart, a top attendance list and new styling
- Added a class/holiday calendar, check-out time, student view, database backup and voice greeting
- Made the Attendance Log and Analytics tabs admin-only
- Added head-turn anti-spoofing, low-light enhancement, match score, anomaly detection and prediction

### 27.12.2026: Evaluation
- Added `evaluate.py` to measure accuracy and false accepts at different tolerances
- Added performance logging (result, face distance, brightness, detection time)

## Accuracy evaluation
Put photos in `dataset/<person name>/` and run `python evaluate.py dataset`. Use photos only
with each person's permission. The `dataset` and `results` folders are not uploaded to GitHub.
- Added roll number and department, editing of a person, a PDF report and hidden names for students
- Added an SFace model option to compare recognition accuracy with dlib

## Model comparison
Run `python evaluate.py dataset --model both`. SFace and the YuNet detector come from the OpenCV Zoo
(Apache 2.0 and MIT) and are downloaded into `models/` on first use. The web app still uses dlib.
The two models have different distance scales, so their tolerances are not interchangeable.

### 28.12.2026: Group photo attendance
- Added a Group Photo tab that recognises many faces in one picture, with a review step before marking

Group photo attendance has no liveness check, so the admin should upload only a photo taken in that class.
- Added a daily present/absent report, absentee warning emails and a registration email
- Added a student area with self-registration, admin approval, marking and a personal dashboard

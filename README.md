# Smart Attendance System Using Face Recognition

## Setup (Python 3.10 or 3.11 recommended)
    python -m venv venv
    venv\Scripts\activate          (Windows)
    source venv/bin/activate       (macOS / Linux)
    pip install -r requirements.txt
    pip install --no-deps face_recognition

The last command is separate so that pip does not try to rebuild dlib on Windows.
On macOS or Linux, dlib is compiled during install: you need CMake and a C++ compiler,
and it can take several minutes.

## Run
    streamlit run app.py
    python live_detect.py            (add --mark to record attendance)

## First use
1. Create the admin password in the sidebar. Do this before anyone else can reach the app.
2. Register each person with 2-3 clear, front-facing photos.
3. Open Mark Attendance and take a photo.

Restart live_detect.py after registering people or changing the tolerance.

## Email (optional)
Set these environment variables before starting: SMTP_HOST, SMTP_PORT (default 587),
SMTP_USER, SMTP_PASSWORD. For Gmail use an app password.

## Files
| File | Purpose |
|---|---|
| app.py | Web interface (5 tabs) |
| live_detect.py | Real-time webcam script |
| database.py | SQLite tables, settings, admin password |
| face_utils.py | Detection and matching |
| reports.py | Percentages and Excel export |
| notifier.py | Email |

## Other features
- Late marking: arrivals after the start time (Manage tab, default 09:30) are marked Late.
- Low attendance alert: the Analytics tab lists people below a chosen percentage (default 75).
- Blink check: `python live_detect.py --mark` records a person only after they blink.

## How percentage is calculated
Days present / working days x 100. A working day is any day on which at least one person
was marked, counted from the person's registration date.

## Limitations
- The blink check runs only in live_detect.py --mark. The web app still accepts a photo of a
  registered person, and a video replay can pass the blink check.
- Accuracy drops with poor light, masks or side angles.
- Face encodings are biometric data. Get consent, and protect attendance.db.
- Marking by camera does not need a login; admin login covers registration, deletion, settings and exports.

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
  
## 25.12.2026: Improvements and integration
- Added Excel export and monthly report download
- Linked the saved tolerance setting to both the web app and live detection
- Updated the GitHub repository and added setup instructions
- Added late marking, a low attendance alert and a blink check for live detection
  
 ## 26.12.2026: Improvements and integration
- Added a blue theme, a Home dashboard and result cards after marking
- Added manual attendance correction, a trend chart, a top attendance list and new styling
- Added a class/holiday calendar, check-out time, student view, database backup and voice greeting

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

## How percentage is calculated
Days present / working days x 100. A working day is any day on which at least one person
was marked, counted from the person's registration date.

## Limitations
- No liveness check: a photo of a registered person can be accepted.
- Accuracy drops with poor light, masks or side angles.
- Face encodings are biometric data. Get consent, and protect attendance.db.
- Marking by camera does not need a login; admin login covers registration, deletion, settings and exports.

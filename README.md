# Smart Attendance System
### A Web-Based Attendance System Using Face Recognition

Smart Attendance System is a Python web application that records attendance by recognising faces
from a webcam or a photo, replacing manual roll calls.

The application follows a **Register → Detect → Recognise → Record → Report** workflow.

## 1. Project Overview

Manual attendance takes class time, is prone to mistakes and allows proxy entries. This system
converts each face into a 128-number encoding, compares it with registered people and saves the
attendance with date and time in a SQLite database.

**Project objective:** Build a fast, contactless attendance system for classrooms and offices,
with clear reports and honest handling of its security limits.

## 2. Key Objectives

- Register people with 2-3 face photos.
- Recognise faces and reject unknown ones.
- Mark attendance once per day and prevent duplicates.
- Provide separate areas for students and the admin.
- Generate reports, charts and exports.
- Reduce photo spoofing in the live camera mode.
- Measure recognition accuracy instead of assuming it.

## 3. Application Workflow

1. **Register:** A student submits details and photos, and the admin approves them.
2. **Detect:** Faces are located in the camera image or group photo.
3. **Recognise:** Each face is compared with the saved encodings.
4. **Record:** Attendance is saved as Present or Late, with check-out if used.
5. **Report:** Students view their own record; the admin views and exports all records.

## 4. Recognition Results

| Result | Meaning | Application behaviour |
|---|---|---|
| Recognised | Face distance is within the tolerance. | Attendance is recorded once for the day. |
| Unknown | No registered face is close enough. | Attendance is not recorded. |
| No face | No face was detected. | The user is asked to try again. |

**Important:** A recognised result is not proof that a live person was present. Only the live script
checks for a blink and head turn.

## 5. Features

| Area | Features |
|---|---|
| Student area | Self-registration, check-in, check-out, personal dashboard |
| Admin area | Approval, editing, deletion, manual entry, calendar, backup |
| Attendance | Single face, group photo, late marking |
| Reports | Daily and monthly reports, charts, anomalies, prediction |
| Export | CSV, Excel, PDF |
| Notifications | Optional email for registration, attendance and absence; voice greeting |

## 6. Technology Stack

| Component | Technology |
|---|---|
| Language | Python |
| Web interface | Streamlit |
| Face recognition | face_recognition (dlib), SFace for comparison |
| Image processing | OpenCV, Pillow |
| Database | SQLite |
| Data and charts | pandas, Plotly, Matplotlib |
| Reports | openpyxl, fpdf2 |
| Version control | Git and GitHub |

## 7. System Architecture

```text
Student / Admin
      |
      v
Streamlit Web App            live_detect.py
      |                            |
      v                            v
Face Detection and Encoding   Blink and Head-Turn Check
      |                            |
      +------------+---------------+
                   v
            Face Matching
                   |
                   v
            SQLite Database
                   |
                   v
     Reports, Exports and Notifications
```

## 8. Setup and Run

    py -m venv venv
    venv\Scripts\activate
    python -m pip install -r requirements.txt
    python -m pip install --no-deps face_recognition
    python -m streamlit run app.py

On macOS or Linux use `python3 -m venv venv` and `source venv/bin/activate`. dlib is then compiled
during installation, so CMake and a C++ compiler are needed.

    python live_detect.py            (display only; press q to quit)
    python live_detect.py --mark     (mark attendance with the liveness check)

Create the admin password in the sidebar on first use, before anyone else can reach the app.

**Email (optional):** set `SMTP_HOST`, `SMTP_PORT` (default 587), `SMTP_USER` and `SMTP_PASSWORD`.

## 9. Privacy and Security Principles

- Face encodings are biometric data and are collected only with consent.
- The admin password is stored as a salted hash.
- Student registrations need admin approval.
- `attendance.db`, test photos and results are not uploaded to GitHub.
- Backups contain face data and must be kept private.

## 10. Testing and Evaluation

A test on 20 people from the public LFW dataset (Huang et al., 2007):

| Model | Tolerance | Correct | Strangers accepted | Test photos |
|---|---|---|---|---|
| dlib | 0.50 | 91.11% | 0% | 90 |
| dlib | 0.60 | 98.89% | 23.33% | 90 |
| SFace | 1.05 | 98.75% | 0% | 80 |
| SFace | 1.128 | 100% | 5% | 80 |

These figures come from a small set of mostly clear news photos. The two models were tested on
different numbers of photos, and the tolerances were compared on the test data itself, so the
results are only indicative. Testing in a real classroom is still pending.

To repeat it, put photos in `dataset/<person name>/` and run
`python evaluate.py dataset --model both`.

## 11. Limitations

- The web app and group photo mode can be fooled by a photo.
- The liveness check is not designed to stop masks, deepfakes or a prepared video.
- Poor light, masks and side angles reduce accuracy.
- Anomaly detection and prediction use statistical rules, not a trained model.

## 12. Weekly Progress Reports

| Week | Reporting Period | Report |
|---|---|---|
| Week 1 | 21–27 December 2026 | [Week 1 – Core System and Features](weekly%20report/week1-report.md) |
| Week 2 | 28 December 2026 – 3 January 2027 | [Week 2 – Student Area and Reports](weekly%20report/week2-report.md) |
| Week 3 | 4–10 January 2027 | To be added |
| Week 4 | 11–17 January 2027 | To be added |

## 13. Future Scope

- Period-wise attendance for each subject.
- Liveness checking in the web app.
- Testing with a larger, locally collected dataset.
- Mobile application.

These are possibilities and are not completed features.

## 14. Project Disclaimer

Recognition results are indicative and can be wrong. Attendance should be reviewed by a teacher
before it is used for any decision.

## Author

Selva Preethi J

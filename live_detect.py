import cv2
import face_recognition
import numpy as np
import config
...
if distances[best] <= config.TOLERANCE:
from face_utils import get_known, mark_attendance, init_db

init_db()
names, known_encodings = get_known()

if not known_encodings:
    print("No registered persons found. Register someone in app.py first.")
    exit()

print(f"Loaded {len(known_encodings)} known face(s): {sorted(set(names))}")
print("Press 'q' to quit.")

video_capture = cv2.VideoCapture(0)
FRAME_SKIP = 2
frame_count = 0
last_results = []

while True:
    ret, frame = video_capture.read()
    if not ret:
        break

    frame_count += 1

    if frame_count % FRAME_SKIP == 0:
        small = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)
        rgb_small = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)

        locations = face_recognition.face_locations(rgb_small)
        encodings = face_recognition.face_encodings(rgb_small, locations)

        results = []
        for (top, right, bottom, left), enc in zip(locations, encodings):
            top, right, bottom, left = top * 4, right * 4, bottom * 4, left * 4

            distances = face_recognition.face_distance(known_encodings, enc)
            best = int(np.argmin(distances))

            if distances[best] <= 0.6:
                name = names[best]
                if mark_attendance(name):
                    print(f"Marked present: {name}")
            else:
                name = "Unknown"

            results.append((name, (top, right, bottom, left)))

        last_results = results

    for name, (top, right, bottom, left) in last_results:
        color = (0, 200, 0) if name != "Unknown" else (0, 0, 255)
        cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
        cv2.rectangle(frame, (left, bottom - 35), (right, bottom), color, cv2.FILLED)
        cv2.putText(frame, name, (left + 6, bottom - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

    cv2.imshow("Smart Attendance - Live", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

video_capture.release()
cv2.destroyAllWindows()

"""Real-time webcam demo. Green box = registered, red box = unknown.

python live_detect.py          display only
python live_detect.py --mark   also mark attendance
Press q to quit.
"""
import argparse

import cv2

import database as db
import face_utils
import notifier

SCALE = 0.5  # detect on a smaller frame for speed
CONFIRM = 3  # processed frames in a row needed before marking


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mark", action="store_true", help="mark attendance")
    parser.add_argument("--camera", type=int, default=0)
    args = parser.parse_args()

    db.init_db()
    persons, tolerance = db.get_persons(), db.get_tolerance()
    camera = cv2.VideoCapture(args.camera)
    if not camera.isOpened():
        raise SystemExit("Could not open the webcam.")

    boxes, streak, frame_no = [], {}, 0
    while True:
        ok, frame = camera.read()
        if not ok:
            break
        if frame_no % 3 == 0:  # recognise every third frame
            small = cv2.cvtColor(cv2.resize(frame, None, fx=SCALE, fy=SCALE), cv2.COLOR_BGR2RGB)
            locations, encodings = face_utils.detect(small)
            boxes, seen = [], {}
            for location, encoding in zip(locations, encodings):
                person, _ = face_utils.match(encoding, persons, tolerance)
                boxes.append(([int(v / SCALE) for v in location], person))
                if person:
                    seen[person["id"]] = streak.get(person["id"], 0) + 1
                    if args.mark and seen[person["id"]] == CONFIRM and db.mark_attendance(person["id"]):
                        notifier.notify(person)
                        print("Marked:", person["name"])
            streak = seen
        frame_no += 1

        for (top, right, bottom, left), person in boxes:
            colour = (0, 255, 0) if person else (0, 0, 255)  # BGR
            label = person["name"] if person else "Unknown"
            cv2.rectangle(frame, (left, top), (right, bottom), colour, 2)
            cv2.putText(frame, label, (left, max(top - 10, 20)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, colour, 2)

        cv2.imshow("Live detection (q to quit)", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    camera.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

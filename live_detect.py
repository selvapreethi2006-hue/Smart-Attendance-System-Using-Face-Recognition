"""Real-time webcam demo. Green box = registered, red box = unknown.

python live_detect.py          display only
python live_detect.py --mark   also mark attendance (each person must blink and turn their head)
python live_detect.py --mark --no-blink   mark without the liveness check
Press q to quit.
"""
import argparse
import subprocess
import sys
import time

import cv2

import database as db
import face_utils
import liveness
import notifier

SCALE = 0.5  # detect on a smaller frame for speed
CONFIRM = 3  # processed frames in a row needed before marking


SPEAK = "import sys, pyttsx3; e = pyttsx3.init(); e.say(sys.argv[1]); e.runAndWait()"


def greet(name):
    """Speak in a separate process so the video does not freeze."""
    subprocess.Popen([sys.executable, "-c", SPEAK, f"Welcome {name}"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def mark(person):
    if db.mark_attendance(person["id"]):
        greet(person["name"])
        notifier.notify(person)
        print("Marked:", person["name"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mark", action="store_true", help="mark attendance")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--no-blink", action="store_true", help="skip the liveness check")
    args = parser.parse_args()
    check_blink = args.mark and not args.no_blink

    db.init_db()
    persons, tolerance = db.get_persons(), db.get_tolerance()
    camera = cv2.VideoCapture(args.camera)
    if not camera.isOpened():
        raise SystemExit("Could not open the webcam.")

    boxes, streak, frame_no = [], {}, 0
    checks, last_seen, marked = {}, {}, set()
    period_name = None
    while True:
        ok, frame = camera.read()
        if not ok:
            break
        if frame_no % 3 == 0:  # recognise every third frame
            small = cv2.cvtColor(cv2.resize(frame, None, fx=SCALE, fy=SCALE), cv2.COLOR_BGR2RGB)
            locations, encodings = face_utils.detect(small)
            boxes, seen = [], {}
            for location, encoding in zip(locations, encodings):
                person, distance = face_utils.match(encoding, persons, tolerance)
                score = face_utils.match_score(distance, tolerance) if person else 0
                boxes.append(([int(v / SCALE) for v in location], person, score))
                if person:
                    seen[person["id"]] = streak.get(person["id"], 0) + 1
                    if args.mark and not check_blink and seen[person["id"]] == CONFIRM:
                        mark(person)
            streak = seen
            for i in seen:
                last_seen[i] = time.monotonic()
            # forget a challenge once the person has been out of view for 1.5 seconds
            checks = {i: c for i, c in checks.items() if time.monotonic() - last_seen[i] < 1.5}
        frame_no += 1
        if frame_no % 30 == 0:  # a new lecture period means everyone can be marked again
            period = db.current_period()
            if (period and period["name"]) != period_name:
                period_name = period and period["name"]
                marked.clear()
                checks.clear()
                streak = {}

        if check_blink:  # every frame, because a blink is very short
            rgb = face_utils.brighten(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            for location, person, _ in boxes:
                if person and person["id"] not in marked:
                    now = time.monotonic()
                    check = checks.setdefault(person["id"], liveness.Challenge(now))
                    if check.update(liveness.measure(rgb, tuple(location)), now):
                        mark(person)
                        marked.add(person["id"])

        for (top, right, bottom, left), person, score in boxes:
            colour = (0, 255, 0) if person else (0, 0, 255)  # BGR
            label = f"{person['name']} {score}%" if person else "Unknown"
            if check_blink and person and person["id"] not in marked and person["id"] in checks:
                label += f" - {checks[person['id']].prompt}"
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

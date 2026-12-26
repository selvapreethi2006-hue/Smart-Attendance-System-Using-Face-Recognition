"""Anti-spoofing: a blink and a head turn, asked in random order."""
import math
import random

import face_recognition

CLOSED = 0.75  # eyes count as closed below this fraction of their open size
REOPENED = 0.9
TURNED = 0.12  # how far the nose must move from centre, as a share of face width
TIME_LIMIT = 10  # seconds before a new challenge is picked


def _ratio(eye):
    """Eye height divided by width, from the six landmark points."""
    height = math.dist(eye[1], eye[5]) + math.dist(eye[2], eye[4])
    return height / (2 * math.dist(eye[0], eye[3]))


def measure(rgb, location):
    """Return (eye openness, nose position across the face from 0 to 1), or None."""
    marks = face_recognition.face_landmarks(rgb, [location])
    if not marks:
        return None
    m = marks[0]
    eyes = (_ratio(m["left_eye"]) + _ratio(m["right_eye"])) / 2
    left, right = m["chin"][0][0], m["chin"][-1][0]
    nose = m["nose_bridge"][-1][0]
    return eyes, (nose - left) / max(right - left, 1)


class Challenge:
    """Feed one measurement per frame. done becomes True when both steps pass."""

    def __init__(self, now):
        self._start(now)

    def _start(self, now):
        self.steps = ["blink", random.choice(["left", "right"])]
        random.shuffle(self.steps)
        self.began = now
        self.done = False
        self._reset_step()

    def _reset_step(self):
        self.open_level = 0.0
        self.closed = False
        self.centred = False
        self.held = 0

    @property
    def prompt(self):
        if self.done:
            return ""
        return "blink" if self.steps[0] == "blink" else f"turn head {self.steps[0]}"

    def update(self, values, now):
        if self.done:
            return True
        if now - self.began > TIME_LIMIT:
            self._start(now)
        if values is None:
            return False
        eyes, nose = values
        passed = False
        if self.steps[0] == "blink":
            if abs(nose - 0.5) > TURNED:  # a turned head distorts the eyes
                return False
            if self.closed:
                passed = eyes > self.open_level * REOPENED
            elif eyes < self.open_level * CLOSED:
                self.closed = True
            else:
                self.open_level = max(eyes, self.open_level * 0.98)
        elif not self.centred:  # must start facing the camera
            self.centred = abs(nose - 0.5) < TURNED / 2
        else:
            # the frame is not mirrored: the person's left is the right of the image
            moved = nose - 0.5 if self.steps[0] == "left" else 0.5 - nose
            self.held = self.held + 1 if moved > TURNED else 0
            passed = self.held >= 2
        if passed:
            self.steps.pop(0)
            self._reset_step()
            self.done = not self.steps
        return self.done

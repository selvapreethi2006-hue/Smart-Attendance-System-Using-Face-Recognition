"""Blink detection, so that a still photo cannot mark attendance."""
import math

import face_recognition

CLOSED = 0.75  # eyes count as closed below this fraction of their open size
REOPENED = 0.9


def _ratio(eye):
    """Eye height divided by width, from the six landmark points."""
    height = math.dist(eye[1], eye[5]) + math.dist(eye[2], eye[4])
    return height / (2 * math.dist(eye[0], eye[3]))


def eye_openness(rgb, location):
    marks = face_recognition.face_landmarks(rgb, [location])
    if not marks:
        return None
    return (_ratio(marks[0]["left_eye"]) + _ratio(marks[0]["right_eye"])) / 2


class Blink:
    """Feed one value per frame. Becomes True after open, closed, open."""

    def __init__(self):
        self.open_level = 0.0
        self.closed = False
        self.done = False

    def update(self, value):
        if value is None or self.done:
            return self.done
        if self.closed:
            self.done = value > self.open_level * REOPENED
        elif value < self.open_level * CLOSED:
            self.closed = True
        else:
            self.open_level = max(value, self.open_level * 0.98)
        return self.done

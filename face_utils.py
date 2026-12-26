"""Face detection, encoding and matching."""
import face_recognition
import numpy as np
from PIL import Image, ImageOps


def load_image(file):
    """Open an uploaded or captured photo as an RGB array (honours phone rotation)."""
    img = ImageOps.exif_transpose(Image.open(file)).convert("RGB")
    img.thumbnail((1000, 1000))
    return np.array(img)


def detect(rgb):
    """Return (locations, encodings) for every face in the image."""
    locations = face_recognition.face_locations(rgb)
    return locations, face_recognition.face_encodings(rgb, locations)


def match(encoding, persons, tolerance):
    """Return (person, distance) for the closest match, or (None, distance)."""
    best, best_distance = None, float("inf")
    for person in persons:
        distance = float(np.linalg.norm(person["encodings"] - encoding, axis=1).min())
        if distance < best_distance:
            best, best_distance = person, distance
    if best_distance > tolerance:
        return None, best_distance
    return best, best_distance

"""Face detection, encoding and matching."""
import cv2
import face_recognition
import numpy as np
from PIL import Image, ImageOps


def load_image(file):
    """Open an uploaded or captured photo as an RGB array (honours phone rotation)."""
    img = ImageOps.exif_transpose(Image.open(file)).convert("RGB")
    img.thumbnail((1000, 1000))
    return np.array(img)


DARK = 90  # average brightness (0-255) below which a frame is enhanced


def brighten(rgb):
    """Improve dim images by equalising local contrast. Bright images are unchanged."""
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    light, a, b = cv2.split(lab)
    if light.mean() >= DARK:
        return rgb
    light = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(light)
    return cv2.cvtColor(cv2.merge((light, a, b)), cv2.COLOR_LAB2RGB)


def match_score(distance, tolerance):
    """Face distance as a 0-100 score (50 is the acceptance line). Not a probability."""
    if distance <= tolerance:
        return round(100 - 50 * distance / tolerance)
    return max(0, round(50 * (1 - distance) / (1 - tolerance)))


def detect(rgb):
    """Return (locations, encodings) for every face in the image."""
    rgb = brighten(rgb)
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

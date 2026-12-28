"""Recognise everyone in one class photo."""
import face_recognition
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

import face_utils


def load_photo(file):
    """Keep more detail than a single portrait needs, so small faces are found."""
    img = ImageOps.exif_transpose(Image.open(file)).convert("RGB")
    img.thumbnail((2000, 2000))
    return np.array(img)


def recognise_group(rgb, persons, tolerance):
    """Return a list of (location, person or None). Each person is matched at most once."""
    image = face_utils.brighten(rgb)
    locations = face_recognition.face_locations(image, number_of_times_to_upsample=2)
    encodings = face_recognition.face_encodings(image, locations)
    matches = [face_utils.match(e, persons, tolerance) for e in encodings]
    results = [(location, None) for location in locations]
    used = set()
    for i in sorted(range(len(matches)), key=lambda i: matches[i][1]):  # closest first
        person = matches[i][0]
        if person and person["id"] not in used:
            used.add(person["id"])
            results[i] = (locations[i], person)
    return results


def draw(rgb, results):
    """Green box and name for registered people, red box for unknown faces."""
    img = Image.fromarray(rgb)
    pen = ImageDraw.Draw(img)
    size = max(14, img.width // 70)
    font = ImageFont.load_default(size=size)
    for (top, right, bottom, left), person in results:
        colour = (22, 163, 74) if person else (220, 38, 38)
        pen.rectangle((left, top, right, bottom), outline=colour, width=max(2, img.width // 400))
        label = person["name"] if person else "Unknown"
        box = pen.textbbox((left, max(top - size - 6, 0)), label, font=font)
        pen.rectangle((box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3), fill=colour)
        pen.text((left, max(top - size - 6, 0)), label, fill="white", font=font)
    return img

"""SFace recognition (OpenCV Zoo), used to compare against the dlib model.

SFace is a lightweight model trained with a sigmoid-constrained loss; it is not ArcFace.
The model files are downloaded once from the official OpenCV Zoo and checked.
Licences: SFace Apache 2.0, YuNet face detector MIT.
"""
import hashlib
import os
import urllib.request

import cv2
import numpy as np

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
BASE = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
FILES = {
    "face_detection_yunet/face_detection_yunet_2023mar.onnx":
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    "face_recognition_sface/face_recognition_sface_2021dec.onnx":
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
}
THRESHOLD = 1.128  # OpenCV's recommended limit for the distance used here


def _fetch(name):
    path = os.path.join(FOLDER, os.path.basename(name))
    if not os.path.exists(path):
        os.makedirs(FOLDER, exist_ok=True)
        print("Downloading", os.path.basename(name))
        with urllib.request.urlopen(BASE + name, timeout=120) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != FILES[name]:
            raise SystemExit(f"{name}: the download does not match the expected file.")
        with open(path, "wb") as f:
            f.write(data)
    return path


class SFace:
    def __init__(self):
        detector, recogniser = (_fetch(name) for name in FILES)
        self.detector = cv2.FaceDetectorYN.create(detector, "", (320, 320), 0.8)
        self.recogniser = cv2.FaceRecognizerSF.create(recogniser, "")

    def encode(self, rgb):
        """Return one unit-length feature vector per face."""
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        self.detector.setInputSize((bgr.shape[1], bgr.shape[0]))
        _, faces = self.detector.detect(bgr)
        features = []
        for face in faces if faces is not None else []:
            feature = self.recogniser.feature(self.recogniser.alignCrop(bgr, face)).flatten()
            features.append(feature / np.linalg.norm(feature))
        return features

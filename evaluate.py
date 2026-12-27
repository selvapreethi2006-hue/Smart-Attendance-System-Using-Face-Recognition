"""Measure recognition accuracy on your own labelled photos.

Folder layout:  dataset/<person name>/<photos>.jpg
Run:            python evaluate.py dataset

The first photos of each person (by file name) register them; the rest test them.
Each test photo is also checked against everyone else, as if its owner were not
registered, to measure how often a stranger would be accepted.
"""
import argparse
import os
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import face_utils

EXTENSIONS = (".jpg", ".jpeg", ".png")


def load_dataset(folder, enrol):
    """Return (gallery, tests, skipped file names, seconds per tested photo)."""
    gallery, tests, skipped, times = {}, [], [], []
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if not os.path.isdir(path):
            continue
        encodings = []
        for file in sorted(os.listdir(path)):
            if not file.lower().endswith(EXTENSIONS):
                continue
            start = time.perf_counter()
            _, found = face_utils.detect(face_utils.load_image(os.path.join(path, file)))
            elapsed = time.perf_counter() - start
            if len(found) != 1:
                skipped.append(f"{name}/{file} ({len(found)} faces)")
                continue
            encodings.append(found[0])
            if len(encodings) > enrol:
                tests.append((name, found[0]))
                times.append(elapsed)
        if len(encodings) >= enrol:
            gallery[name] = np.array(encodings[:enrol])
    return gallery, tests, skipped, times


def evaluate(gallery, tests, thresholds):
    """One row of rates (in %) per tolerance."""
    genuine, impostor = [], []  # (nearest is right person, distance), distance
    for name, encoding in tests:
        distances = {n: np.linalg.norm(g - encoding, axis=1).min() for n, g in gallery.items()}
        nearest = min(distances, key=distances.get)
        genuine.append((nearest == name, distances[nearest]))
        impostor.append(min(d for n, d in distances.items() if n != name))
    rows = []
    for t in thresholds:
        correct = np.mean([right and d <= t for right, d in genuine])
        wrong = np.mean([not right and d <= t for right, d in genuine])
        rows.append({"Tolerance": round(float(t), 2),
                     "Correct %": 100 * correct,
                     "Wrong person %": 100 * wrong,
                     "False reject %": 100 * (1 - correct - wrong),
                     "False accept (stranger) %": 100 * np.mean([d <= t for d in impostor])})
    return pd.DataFrame(rows).round(2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset")
    parser.add_argument("--enrol", type=int, default=3, help="photos used to register")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()
    if not os.path.isdir(args.dataset):
        raise SystemExit(f"Folder not found: {args.dataset}")
    if args.enrol < 1:
        raise SystemExit("--enrol must be at least 1.")

    gallery, tests, skipped, times = load_dataset(args.dataset, args.enrol)
    if len(gallery) < 2 or not tests:
        raise SystemExit(f"Need at least 2 people with {args.enrol} usable photos, "
                         "plus extra photos to test.")
    table = evaluate(gallery, tests, np.arange(0.35, 0.701, 0.05))
    os.makedirs(args.out, exist_ok=True)
    table.to_csv(os.path.join(args.out, "accuracy.csv"), index=False)

    plt.figure(figsize=(7, 4.5))
    for column in ["Correct %", "False reject %", "False accept (stranger) %"]:
        plt.plot(table["Tolerance"], table[column], marker="o", label=column[:-2])
    plt.xlabel("Tolerance")
    plt.ylabel("Percentage of test photos")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(args.out, "accuracy.png"), dpi=200)

    print(f"People: {len(gallery)}   Test photos: {len(tests)}   Skipped: {len(skipped)}")
    for item in skipped:
        print("  skipped", item)
    print(f"Average time per photo: {1000 * np.mean(times):.0f} ms\n")
    print(table.to_string(index=False))
    print(f"\nSaved accuracy.csv and accuracy.png in {args.out}")


if __name__ == "__main__":
    main()

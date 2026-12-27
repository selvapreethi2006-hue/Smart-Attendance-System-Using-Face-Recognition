"""Measure recognition accuracy on your own labelled photos.

Folder layout:  dataset/<person name>/<photos>.jpg
Run:            python evaluate.py dataset                  dlib model
                python evaluate.py dataset --model sface    SFace model
                python evaluate.py dataset --model both     compare the two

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


def dlib_encode(rgb):
    return face_utils.detect(rgb)[1]


def load_dataset(folder, enrol, encode=dlib_encode):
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
            found = encode(face_utils.load_image(os.path.join(path, file)))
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


def run(model, args):
    """Evaluate one model, save its table and graph, and return a summary row."""
    if model == "dlib":
        encode, default, thresholds = dlib_encode, 0.6, np.arange(0.35, 0.701, 0.05)
    else:
        from sface import SFace, THRESHOLD
        encode, default, thresholds = SFace().encode, THRESHOLD, np.arange(0.90, 1.351, 0.05)

    gallery, tests, skipped, times = load_dataset(args.dataset, args.enrol, encode)
    if len(gallery) < 2 or not tests:
        raise SystemExit(f"Need at least 2 people with {args.enrol} usable photos, "
                         "plus extra photos to test.")
    table = evaluate(gallery, tests, thresholds)
    table.to_csv(os.path.join(args.out, f"accuracy_{model}.csv"), index=False)

    plt.figure(figsize=(7, 4.5))
    for column in ["Correct %", "False reject %", "False accept (stranger) %"]:
        plt.plot(table["Tolerance"], table[column], marker="o", label=column[:-2])
    plt.title(model)
    plt.xlabel("Tolerance")
    plt.ylabel("Percentage of test photos")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(args.out, f"accuracy_{model}.png"), dpi=200)
    plt.close()

    print(f"\n=== {model} ===")
    print(f"People: {len(gallery)}   Test photos: {len(tests)}   Skipped: {len(skipped)}")
    for item in skipped:
        print("  skipped", item)
    print(table.to_string(index=False))

    at_default = evaluate(gallery, tests, [default]).iloc[0].to_dict()
    at_default["Tolerance"] = default
    return {"Model": model, **at_default, "Test photos": len(tests),
            "Skipped": len(skipped), "ms per photo": round(1000 * np.mean(times))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset")
    parser.add_argument("--enrol", type=int, default=3, help="photos used to register")
    parser.add_argument("--model", choices=["dlib", "sface", "both"], default="dlib")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()
    if not os.path.isdir(args.dataset):
        raise SystemExit(f"Folder not found: {args.dataset}")
    if args.enrol < 1:
        raise SystemExit("--enrol must be at least 1.")
    os.makedirs(args.out, exist_ok=True)

    models = ["dlib", "sface"] if args.model == "both" else [args.model]
    summary = pd.DataFrame([run(model, args) for model in models])
    summary.to_csv(os.path.join(args.out, "comparison.csv"), index=False)
    print("\n=== At each model's default tolerance ===")
    print(summary.to_string(index=False))
    print(f"\nSaved tables and graphs in {args.out}")


if __name__ == "__main__":
    main()

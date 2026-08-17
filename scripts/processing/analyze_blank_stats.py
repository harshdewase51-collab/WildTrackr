from pathlib import Path
import csv
import cv2
import numpy as np

INPUT_DIR = Path("data/raw/wcs_first_500")
OUTPUT = Path("data/reports/blank_image_statistics.csv")

rows = []

for path in sorted(INPUT_DIR.glob("*")):
    if not path.is_file():
        continue

    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)

    if image is None:
        continue

    mean = float(np.mean(image))
    std = float(np.std(image))

    edges = cv2.Canny(image, 50, 150)
    edge_density = float(np.count_nonzero(edges) / edges.size)

    rows.append({
        "file": path.name,
        "mean": round(mean, 4),
        "std": round(std, 4),
        "edge_density": round(edge_density, 6),
    })

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=["file", "mean", "std", "edge_density"]
    )
    writer.writeheader()
    writer.writerows(rows)

print("Images analyzed:", len(rows))
print("Statistics saved:", OUTPUT)
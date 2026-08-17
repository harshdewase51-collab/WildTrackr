from pathlib import Path
import json
import shutil

import cv2
import numpy as np


# ============================================================
# WILDTRACKR - PHASE 2
# BLANK / EMPTY IMAGE TRIAGE
# ============================================================

INPUT_DIR = Path("data/raw/test_500")

OUTPUT_DIR = Path("data/processed/test_500")
VALID_DIR = OUTPUT_DIR / "valid"
QUARANTINE_DIR = OUTPUT_DIR / "quarantine"
REPORT_DIR = Path("data/reports")

VALID_DIR.mkdir(parents=True, exist_ok=True)
QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)


SUPPORTED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
}

# Conservative thresholds.
MIN_STD = 8.0
MIN_EDGE_DENSITY = 0.001


def analyze_image(image_path: Path):
    image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)

    if image is None:
        return {
            "status": "invalid",
            "reason": "image_could_not_be_read",
            "std": None,
            "edge_density": None,
        }

    std = float(np.std(image))

    edges = cv2.Canny(image, 50, 150)

    edge_density = float(
        np.count_nonzero(edges) / edges.size
    )

    is_blank = (
        std < MIN_STD
        and edge_density < MIN_EDGE_DENSITY
    )

    if is_blank:
        status = "blank"
        reason = "low_variation"
    else:
        status = "valid"
        reason = "content_detected"

    return {
        "status": status,
        "reason": reason,
        "std": round(std, 4),
        "edge_density": round(edge_density, 6),
    }


def main():

    if not INPUT_DIR.exists():
        print("ERROR: Input directory does not exist:")
        print(INPUT_DIR)
        return

    images = [
        p
        for p in INPUT_DIR.rglob("*")
        if p.is_file()
        and p.suffix.lower() in SUPPORTED_EXTENSIONS
    ]

    print("================================")
    print("WILDTRACKR - BLANK IMAGE TRIAGE")
    print("================================")
    print("Input directory :", INPUT_DIR)
    print("Input images    :", len(images))
    print()

    results = []

    blank_count = 0
    valid_count = 0
    invalid_count = 0

    for index, image_path in enumerate(images, 1):

        result = analyze_image(image_path)

        relative_path = image_path.relative_to(INPUT_DIR)

        if result["status"] == "blank":

            destination = QUARANTINE_DIR / relative_path
            blank_count += 1

        elif result["status"] == "valid":

            destination = VALID_DIR / relative_path
            valid_count += 1

        else:

            destination = QUARANTINE_DIR / relative_path
            invalid_count += 1

        destination.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        # COPY only.
        # Original raw image is never deleted or moved.
        shutil.copy2(
            image_path,
            destination
        )

        results.append({
            "file": str(relative_path),
            **result,
        })

        print(
            f"[{index}/{len(images)}] "
            f"{result['status'].upper():7} "
            f"{relative_path}"
        )

    report = {
        "phase": "Phase 2 - Blank Image Triage",
        "input_directory": str(INPUT_DIR),
        "summary": {
            "total_images": len(images),
            "valid_images": valid_count,
            "blank_images": blank_count,
            "invalid_images": invalid_count,
        },
        "thresholds": {
            "minimum_std": MIN_STD,
            "minimum_edge_density": MIN_EDGE_DENSITY,
        },
        "results": results,
    }

    report_path = (
        REPORT_DIR /
        "blank_filter_test_500_report.json"
    )

    with open(
        report_path,
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(
            report,
            f,
            indent=2
        )

    print()
    print("================================")
    print("BLANK FILTER COMPLETE")
    print("================================")
    print("Total images :", len(images))
    print("Valid        :", valid_count)
    print("Blank        :", blank_count)
    print("Invalid      :", invalid_count)
    print("Report       :", report_path)
    print("================================")


if __name__ == "__main__":
    main()
from pathlib import Path
import json
import csv
from collections import Counter


METADATA = Path("data/raw/wcs_metadata/wcs_camera_traps.json")
MANIFEST = Path("data/metadata/wcs_first_500_manifest.json")
OUTPUT = Path("data/reports/wcs_first_500_ground_truth.csv")


def main():
    with open(METADATA, "r", encoding="utf-8") as f:
        data = json.load(f)

    with open(MANIFEST, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    # First 500 WCS records
    first_500 = manifest["records"]

    # Category lookup
    category_by_id = {
        category["id"]: category["name"]
        for category in data["categories"]
    }

    # Annotation lookup by image_id
    annotations_by_image = {}

    for annotation in data["annotations"]:
        image_id = annotation.get("image_id")

        if image_id:
            annotations_by_image.setdefault(
                image_id, []
            ).append(annotation)

    rows = []

    for index, image in enumerate(first_500, start=1):

        image_id = image["id"]

        annotations = annotations_by_image.get(
            image_id,
            []
        )

        categories = []

        for annotation in annotations:
            category_id = annotation.get("category_id")

            category_name = category_by_id.get(
                category_id,
                "unknown"
            )

            categories.append(category_name)

        # No annotation = unknown
        if not categories:
            categories = ["unknown"]

        # Unique categories while preserving order
        categories = list(dict.fromkeys(categories))

        # Empty is considered blank ground truth.
        is_blank = "empty" in categories

        rows.append({
            "index": index,
            "image_id": image_id,
            "wcs_id": image.get("wcs_id"),
            "file_name": image.get("file_name"),
            "local_path": f"data/raw/wcs_first_500/image_{index:04d}.jpg",
            "categories": "|".join(categories),
            "ground_truth": "blank" if is_blank else "non_blank",
        })

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        OUTPUT,
        "w",
        newline="",
        encoding="utf-8"
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=[
                "index",
                "image_id",
                "wcs_id",
                "file_name",
                "local_path",
                "categories",
                "ground_truth",
            ]
        )

        writer.writeheader()
        writer.writerows(rows)

    counts = Counter(
        row["ground_truth"]
        for row in rows
    )

    print("========================================")
    print("WCS FIRST 500 GROUND TRUTH")
    print("========================================")
    print("Records:", len(rows))
    print("Blank:", counts["blank"])
    print("Non-blank:", counts["non_blank"])
    print("Report:", OUTPUT)
    print("========================================")


if __name__ == "__main__":
    main()
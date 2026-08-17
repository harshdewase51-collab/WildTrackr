import json
from pathlib import Path
from PIL import Image

METADATA_PATH = Path("data/raw/wcs_metadata/wcs_camera_traps.json")
IMAGE_ROOT = Path("data/raw/images")

OUTPUT_DIR = Path("data/metadata")
MANIFEST_PATH = OUTPUT_DIR / "dataset_manifest.json"

MAX_IMAGES = 20


print("Reading WCS metadata...")

with open(METADATA_PATH, "r", encoding="utf-8") as file:
    data = json.load(file)

categories = {
    category["id"]: category["name"]
    for category in data["categories"]
}

annotations = {
    annotation["image_id"]: annotation["category_id"]
    for annotation in data["annotations"]
}

tiger_images = []

for image in data["images"]:
    category_id = annotations.get(image["id"])
    category_name = categories.get(category_id)

    if category_name == "panthera tigris":
        tiger_images.append(image)

selected_images = tiger_images[:MAX_IMAGES]

records = []

missing = 0
corrupt = 0
valid = 0

for image in selected_images:

    file_name = image["file_name"]
    local_path = IMAGE_ROOT / file_name

    status = "valid"

    if not local_path.exists():
        status = "missing"
        missing += 1

    else:
        try:
            with Image.open(local_path) as img:
                img.verify()

            valid += 1

        except Exception:
            status = "corrupt"
            corrupt += 1

    records.append({
        "wcs_id": image.get("wcs_id"),
        "image_id": image.get("id"),
        "file_name": file_name,
        "local_path": str(local_path),
        "datetime": image.get("datetime"),
        "location": image.get("location"),
        "width": image.get("width"),
        "height": image.get("height"),
        "frame_num": image.get("frame_num"),
        "seq_id": image.get("seq_id"),
        "country_code": image.get("country_code"),
        "status": status,
        "source": "WCS Camera Traps"
    })


OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

manifest = {
    "dataset": "WCS Camera Traps",
    "selection": {
        "species": "panthera tigris",
        "requested_images": MAX_IMAGES,
        "selected_images": len(selected_images)
    },
    "summary": {
        "metadata_records_selected": len(selected_images),
        "physical_images_found": len(selected_images) - missing,
        "valid_images": valid,
        "missing_files": missing,
        "corrupt_files": corrupt
    },
    "records": records
}

with open(MANIFEST_PATH, "w", encoding="utf-8") as file:
    json.dump(manifest, file, indent=2, ensure_ascii=False)

print("\n==============================")
print("WCS DATASET MANIFEST")
print("==============================")
print("Metadata selected :", len(selected_images))
print("Physical images   :", len(selected_images) - missing)
print("Valid images      :", valid)
print("Missing files     :", missing)
print("Corrupt files     :", corrupt)
print("==============================")
print(f"Manifest saved to: {MANIFEST_PATH}")
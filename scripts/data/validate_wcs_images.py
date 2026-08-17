from pathlib import Path
from PIL import Image

IMAGE_ROOT = Path("data/raw/images")

total = 0
valid = 0
corrupt = 0

print("Starting image validation...\n")

for image_path in IMAGE_ROOT.rglob("*"):
    if not image_path.is_file():
        continue

    total += 1

    try:
        with Image.open(image_path) as image:
            image.verify()

        valid += 1
        print("VALID  :", image_path)

    except Exception as error:
        corrupt += 1
        print("CORRUPT:", image_path)
        print("ERROR  :", error)

print("\n==============================")
print("IMAGE VALIDATION REPORT")
print("==============================")
print("Total files :", total)
print("Valid       :", valid)
print("Corrupt     :", corrupt)
print("==============================")
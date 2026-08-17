import json
import os
import urllib.request

# WCS metadata file
metadata_path = r".\data\raw\wcs_metadata\wcs_camera_traps.json"

# Where downloaded images will be stored
output_dir = r".\data\raw\images"

# WCS public image storage
base_url = "https://storage.googleapis.com/public-datasets-lila/wcs-unzipped/"

# Number of images to download for our first test
MAX_IMAGES = 20


print("Reading WCS metadata...")

with open(metadata_path, "r", encoding="utf-8") as file:
    data = json.load(file)

# Create category ID -> category name mapping
categories = {
    category["id"]: category["name"]
    for category in data["categories"]
}

# Create image ID -> category ID mapping
annotations = {
    annotation["image_id"]: annotation["category_id"]
    for annotation in data["annotations"]
}

# Find actual tiger images
tiger_images = []

for image in data["images"]:
    category_id = annotations.get(image["id"])
    category_name = categories.get(category_id)

    if category_name == "panthera tigris":
        tiger_images.append(image)

print("Tiger images found in metadata:", len(tiger_images))

# Select only first 20 for testing
selected_images = tiger_images[:MAX_IMAGES]

print("Images selected for download:", len(selected_images))

successful = 0
failed = 0

for number, image in enumerate(selected_images, start=1):

    file_name = image["file_name"]

    local_path = os.path.join(output_dir, file_name)

    # Create required folders
    os.makedirs(os.path.dirname(local_path), exist_ok=True)

    image_url = base_url + file_name

    print(f"\n[{number}/{len(selected_images)}] Downloading:")
    print(file_name)

    try:
        urllib.request.urlretrieve(image_url, local_path)

        if os.path.exists(local_path):
            file_size = os.path.getsize(local_path)

            if file_size > 0:
                successful += 1
                print("SUCCESS")
            else:
                failed += 1
                print("FAILED: empty file")
        else:
            failed += 1
            print("FAILED: file not created")

    except Exception as error:
        failed += 1
        print("FAILED:", error)

print("\n==============================")
print("DOWNLOAD SUMMARY")
print("==============================")
print("Selected :", len(selected_images))
print("Success  :", successful)
print("Failed   :", failed)
print("==============================")
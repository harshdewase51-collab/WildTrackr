from pathlib import Path
import json
import urllib.request
import time

MANIFEST = Path("data/metadata/test_500_manifest.json")
OUTPUT_DIR = Path("data/raw/test_500")

BASE_URL = "https://storage.googleapis.com/public-datasets-lila/wcs-unzipped/"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

with open(MANIFEST, "r", encoding="utf-8") as f:
    data = json.load(f)

records = data["records"]

downloaded = 0
skipped = 0
failed = 0

print("================================")
print("WCS 500 IMAGE DOWNLOADER")
print("================================")
print("Records:", len(records))
print()

for i, record in enumerate(records, 1):
    file_name = record["file_name"]

    destination = OUTPUT_DIR / file_name
    destination.parent.mkdir(parents=True, exist_ok=True)

    if destination.exists() and destination.stat().st_size > 0:
        skipped += 1
        print(f"[{i}/500] EXISTS  {file_name}")
        continue

    url = BASE_URL + file_name

    try:
        print(f"[{i}/500] DOWNLOAD {file_name}")

        urllib.request.urlretrieve(url, destination)

        if destination.exists() and destination.stat().st_size > 0:
            downloaded += 1
        else:
            failed += 1

    except Exception as e:
        failed += 1
        print("  FAILED:", e)

        if destination.exists():
            destination.unlink()

    time.sleep(0.05)

print()
print("================================")
print("DOWNLOAD COMPLETE")
print("================================")
print("Requested :", len(records))
print("Downloaded:", downloaded)
print("Skipped   :", skipped)
print("Failed    :", failed)
print("================================")
print("Output:", OUTPUT_DIR)
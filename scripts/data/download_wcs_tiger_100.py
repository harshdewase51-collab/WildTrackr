import json
import os
import sys
import time
import urllib.request
from pathlib import Path

# Paths
WCS_METADATA_PATH = Path("data/raw/wcs_metadata/wcs_camera_traps.json")
OUTPUT_DIR = Path("data/raw/wcs_tiger_first_100")
MANIFEST_PATH = Path("data/metadata/wcs_tiger_first_100_manifest.json")
DOWNLOAD_REPORT_PATH = Path("data/reports/wcs_tiger_first_100_download_report.json")

# Base WCS image URL
BASE_URL = "https://storage.googleapis.com/public-datasets-lila/wcs-unzipped/"

def download_image(url, dest_path, retries=3):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                url,
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
            )
            with urllib.request.urlopen(req, timeout=15) as response:
                if response.status != 200:
                    raise Exception(f"HTTP Status {response.status}")
                
                with open(dest_path, "wb") as f:
                    f.write(response.read())
                
                # Check size > 0
                if dest_path.exists() and dest_path.stat().st_size > 0:
                    return True
                else:
                    if dest_path.exists():
                        dest_path.unlink()
        except Exception:
            if dest_path.exists():
                try:
                    dest_path.unlink()
                except Exception:
                    pass
            time.sleep(0.5)
    return False

def main():
    print("========================================")
    print("WILDTRACKR - Phase 3A Tiger Image Downloader")
    print("========================================")

    if not WCS_METADATA_PATH.exists():
        print(f"ERROR: Metadata not found: {WCS_METADATA_PATH}")
        sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOWNLOAD_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    print("Loading WCS metadata...")
    with open(WCS_METADATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    print("Building category mapping...")
    categories = {cat["id"]: cat["name"] for cat in data.get("categories", [])}

    print("Building tiger annotations mapping...")
    # category_id 154 corresponds to panthera tigris
    tiger_annotations = {}
    for annot in data.get("annotations", []):
        if annot.get("category_id") == 154:
            img_id = annot["image_id"]
            # Save the full annotation info
            tiger_annotations[img_id] = annot

    print(f"Total tiger annotations found: {len(tiger_annotations)}")

    images_list = data.get("images", [])
    
    successful_downloads = []
    failed_downloads = []
    
    downloaded_count = 0
    
    for img in images_list:
        if downloaded_count >= 100:
            break
            
        img_id = img["id"]
        
        if img_id in tiger_annotations:
            annot = tiger_annotations[img_id]
            idx = downloaded_count + 1
            dest_filename = f"image_{idx:04d}.jpg"
            dest_path = OUTPUT_DIR / dest_filename
            url = BASE_URL + img["file_name"]
            
            print(f"Downloading tiger image {idx}/100: {img['file_name']} ...", end=" ")
            
            # Check if file already exists and is valid (to support resumes if needed)
            if dest_path.exists() and dest_path.stat().st_size > 0:
                print("EXISTS (SKIPPED)")
                successful_downloads.append({
                    "image_id": img["id"],
                    "wcs_id": img.get("wcs_id", ""),
                    "file_name": img["file_name"],
                    "annotation_information": annot,
                    "category_id": 154,
                    "category_name": "panthera tigris",
                    "datetime": img.get("datetime", ""),
                    "location": img.get("location", ""),
                    "width": img.get("width"),
                    "height": img.get("height"),
                    "local_path": f"data/raw/wcs_tiger_first_100/{dest_filename}"
                })
                downloaded_count += 1
                continue
                
            if download_image(url, dest_path):
                print("SUCCESS")
                successful_downloads.append({
                    "image_id": img["id"],
                    "wcs_id": img.get("wcs_id", ""),
                    "file_name": img["file_name"],
                    "annotation_information": annot,
                    "category_id": 154,
                    "category_name": "panthera tigris",
                    "datetime": img.get("datetime", ""),
                    "location": img.get("location", ""),
                    "width": img.get("width"),
                    "height": img.get("height"),
                    "local_path": f"data/raw/wcs_tiger_first_100/{dest_filename}"
                })
                downloaded_count += 1
            else:
                print("FAILED")
                failed_downloads.append({
                    "image_id": img["id"],
                    "wcs_id": img.get("wcs_id", ""),
                    "file_name": img["file_name"],
                    "error": "Failed to download after retries"
                })

    if downloaded_count < 100:
        print(f"ERROR: Could not retrieve 100 tiger images. Only got {downloaded_count}.")
        sys.exit(1)

    # Save manifest
    manifest_data = {
        "count": len(successful_downloads),
        "records": successful_downloads
    }
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)
    print(f"Manifest saved to: {MANIFEST_PATH}")

    # Save download report
    report_data = {
        "summary": {
            "requested_count": 100,
            "downloaded_count": downloaded_count,
            "failed_count": len(failed_downloads)
        },
        "failures": failed_downloads
    }
    with open(DOWNLOAD_REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report_data, f, indent=2)
    print(f"Download report saved to: {DOWNLOAD_REPORT_PATH}")

    print("\nPhase 3A Tiger dataset preparation completed!")
    print(f"TIGER MANIFEST: {len(successful_downloads)}")
    print(f"TIGER IMAGES DOWNLOADED: {downloaded_count}")
    print(f"FAILED: {len(failed_downloads)}")
    print("RANDOM: 0")
    print("EXTERNAL: 0")

if __name__ == "__main__":
    main()

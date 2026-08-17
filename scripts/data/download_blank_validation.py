import json
import os
import sys
import time
import urllib.request
from pathlib import Path

# Paths
WCS_METADATA_PATH = Path("data/raw/wcs_metadata/wcs_camera_traps.json")
OUTPUT_DIR = Path("data/raw/blank_validation")
MANIFEST_PATH = Path("data/metadata/blank_validation_manifest.json")

# Base URL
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
    print("WILDTRACKR - Create Blank Validation Dataset")
    print("========================================")
    
    if not WCS_METADATA_PATH.exists():
        print(f"ERROR: Metadata file not found: {WCS_METADATA_PATH}")
        sys.exit(1)
        
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    
    print("Loading WCS metadata...")
    with open(WCS_METADATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    print("Building category mapping...")
    categories = {cat["id"]: cat["name"] for cat in data.get("categories", [])}
    
    print("Building annotation mapping...")
    image_to_cat = {}
    for annot in data.get("annotations", []):
        img_id = annot["image_id"]
        cat_id = annot["category_id"]
        cat_name = categories.get(cat_id, "unknown")
        image_to_cat[img_id] = cat_name
        
    print("Scanning images sequentially for validation set...")
    
    empty_records = []
    non_empty_records = []
    
    images_list = data.get("images", [])
    
    for img in images_list:
        if len(empty_records) >= 100 and len(non_empty_records) >= 100:
            break
            
        img_id = img["id"]
        cat_name = image_to_cat.get(img_id)
        
        if cat_name is None:
            continue
            
        is_empty = (cat_name == "empty")
        
        if is_empty and len(empty_records) < 100:
            # Try downloading
            idx = len(empty_records) + 1
            dest_name = f"image_{idx:04d}.jpg"
            dest_path = OUTPUT_DIR / dest_name
            url = BASE_URL + img["file_name"]
            
            print(f"Downloading empty candidate {idx}/100: {img['file_name']} ...", end=" ")
            if download_image(url, dest_path):
                print("SUCCESS")
                empty_records.append({
                    "image_id": img["id"],
                    "original_wcs_id": img.get("wcs_id", ""),
                    "original_file_name": img["file_name"],
                    "category": cat_name,
                    "ground_truth": "blank",
                    "local_path": f"data/raw/blank_validation/{dest_name}"
                })
            else:
                print("FAILED (skipping to next candidate)")
                
        elif not is_empty and len(non_empty_records) < 100:
            # Try downloading
            idx = len(non_empty_records) + 101
            dest_name = f"image_{idx:04d}.jpg"
            dest_path = OUTPUT_DIR / dest_name
            url = BASE_URL + img["file_name"]
            
            print(f"Downloading non-empty candidate {idx - 100}/100: {img['file_name']} ({cat_name}) ...", end=" ")
            if download_image(url, dest_path):
                print("SUCCESS")
                non_empty_records.append({
                    "image_id": img["id"],
                    "original_wcs_id": img.get("wcs_id", ""),
                    "original_file_name": img["file_name"],
                    "category": cat_name,
                    "ground_truth": "non_blank",
                    "local_path": f"data/raw/blank_validation/{dest_name}"
                })
            else:
                print("FAILED (skipping to next candidate)")
                
    if len(empty_records) < 100 or len(non_empty_records) < 100:
        print(f"ERROR: Could not find/download required counts. Empty: {len(empty_records)}, Non-empty: {len(non_empty_records)}")
        sys.exit(1)
        
    # Combine and save manifest
    manifest_records = empty_records + non_empty_records
    manifest = {
        "count": len(manifest_records),
        "records": manifest_records
    }
    
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        
    print("\nValidation dataset creation complete!")
    print(f"Manifest saved to: {MANIFEST_PATH}")
    print(f"Validation images stored in: {OUTPUT_DIR}")

if __name__ == "__main__":
    main()

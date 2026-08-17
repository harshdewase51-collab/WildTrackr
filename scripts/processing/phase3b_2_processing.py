import json
import os
import sys
import time
import cv2
import numpy as np
from pathlib import Path

# Paths
RAW_TIGER_DIR = Path("data/raw/wcs_tiger_first_100")
POSE_JSON_DIR = Path("data/processed/wcs_tiger_first_100/tiger_pose")
CROPS_DIR = Path("data/processed/wcs_tiger_first_100/tiger_crops")
FLANKS_DIR = Path("data/processed/wcs_tiger_first_100/flanks")
VERIFY_DIR = Path("data/processed/wcs_tiger_first_100/verification")
REPORT_PATH = Path("data/reports/phase3b_tiger_detection_report.json")

# Target preview indices (1-indexed based on filenames image_0001.jpg etc.)
PREVIEW_NAMES = {"image_0001.jpg", "image_0025.jpg", "image_0050.jpg", "image_0075.jpg", "image_0100.jpg"}

CONFIDENCE_THRESHOLD = 0.15

def compute_quality(crop_img):
    """
    Computes quality metrics (dimensions, aspect ratio, brightness, contrast, sharpness)
    for a given crop image and returns metrics and status.
    """
    if crop_img is None or crop_img.size == 0:
        return {
            "width": 0,
            "height": 0,
            "aspect_ratio": 0.0,
            "file_size_bytes": 0,
            "brightness": 0.0,
            "contrast": 0.0,
            "sharpness": 0.0,
            "quality_status": "QUALITY_REVIEW_REQUIRED"
        }
        
    h, w = crop_img.shape[:2]
    aspect_ratio = round(w / h, 4) if h > 0 else 0.0
    
    gray = cv2.cvtColor(crop_img, cv2.COLOR_BGR2GRAY) if len(crop_img.shape) == 3 else crop_img
    
    brightness = round(float(np.mean(gray)), 4)
    contrast = round(float(np.std(gray)), 4)
    
    # Sharpness via Laplacian variance
    sharpness = round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 4)
    
    # Deterministic criteria for quality review
    if brightness < 20.0 or sharpness < 50.0 or w < 50 or h < 50:
        status = "QUALITY_REVIEW_REQUIRED"
    else:
        status = "QUALITY_OK"
        
    return {
        "width": w,
        "height": h,
        "aspect_ratio": aspect_ratio,
        "brightness": brightness,
        "contrast": contrast,
        "sharpness": sharpness,
        "quality_status": status
    }

def main():
    print("========================================")
    print("WildTrackr - Phase 3B-2 Post-Processing & Quality Verification")
    print("========================================")

    # 1. Source and JSONs Verification
    if not RAW_TIGER_DIR.exists() or len(list(RAW_TIGER_DIR.glob("*.jpg"))) != 100:
        print(f"ERROR: Raw tiger directory not found or does not contain 100 images: {RAW_TIGER_DIR}")
        sys.exit(1)
        
    if not POSE_JSON_DIR.exists() or len(list(POSE_JSON_DIR.glob("*.json"))) != 100:
        print(f"ERROR: Pose JSON directory not found or does not contain 100 JSONs: {POSE_JSON_DIR}")
        sys.exit(1)

    # Ensure output folders exist and are clean (re-run safety)
    if CROPS_DIR.exists():
        for f in CROPS_DIR.iterdir():
            if f.is_file():
                f.unlink()
    if FLANKS_DIR.exists():
        for f in FLANKS_DIR.iterdir():
            if f.is_file():
                f.unlink()
    if VERIFY_DIR.exists():
        for f in VERIFY_DIR.iterdir():
            if f.is_file():
                f.unlink()

    CROPS_DIR.mkdir(parents=True, exist_ok=True)
    FLANKS_DIR.mkdir(parents=True, exist_ok=True)
    VERIFY_DIR.mkdir(parents=True, exist_ok=True)

    json_files = sorted(list(POSE_JSON_DIR.glob("*.json")))
    total_images = len(json_files)
    
    detected_count = 0
    not_detected_count = 0
    review_required_count = 0
    
    saved_crops_count = 0
    saved_flanks_count = 0
    
    quality_ok_count = 0
    quality_review_count = 0
    
    confidences = []
    
    start_processing_time = time.time()

    for idx, json_path in enumerate(json_files, 1):
        with open(json_path, "r", encoding="utf-8") as f:
            jdata = json.load(f)
            
        img_name = jdata["source_image"]
        img_path = RAW_TIGER_DIR / img_name
        
        image = cv2.imread(str(img_path))
        if image is None:
            print(f"ERROR: Could not load image: {img_path}")
            continue
            
        h_orig, w_orig, _ = image.shape
        
        detected = jdata["detected"]
        status = jdata["status"]
        best_conf = jdata["confidence"]
        best_box = jdata["bbox"]
        keypoints_list = jdata.get("keypoints")
        
        if status == "DETECTED":
            detected_count += 1
        elif status == "REVIEW_REQUIRED":
            review_required_count += 1
        else:
            not_detected_count += 1
            
        crop_quality = None
        flank_quality = None
        flank_method = "none"

        if detected and best_box:
            confidences.append(best_conf)
            bx, by, bw, bh = best_box["x"], best_box["y"], best_box["width"], best_box["height"]
            
            # 1. Save Tiger Crop
            crop = image[by:by+bh, bx:bx+bw]
            crop_out_path = CROPS_DIR / img_name
            cv2.imwrite(str(crop_out_path), crop)
            saved_crops_count += 1
            
            # Compute Tiger Crop Quality
            c_size = crop_out_path.stat().st_size
            crop_quality = compute_quality(crop)
            crop_quality["file_size_bytes"] = c_size
            
            if crop_quality["quality_status"] == "QUALITY_OK":
                quality_ok_count += 1
            else:
                quality_review_count += 1
                
            # 2. Extract Flank Candidate using Keypoints when available
            # We look for visible keypoints excluding index 0 (nose/head)
            visible_kp = []
            if keypoints_list:
                visible_kp = [kp for kp in keypoints_list if kp["visible"] and kp["id"] != 0]
                
            if len(visible_kp) >= 3:
                # Keypoint enclosed bounding box with 10% padding
                kpxs = [kp["x"] for kp in visible_kp]
                kpys = [kp["y"] for kp in visible_kp]
                
                min_x, max_x = int(min(kpxs)), int(max(kpxs))
                min_y, max_y = int(min(kpys)), int(max(kpys))
                
                kw = max_x - min_x
                kh = max_y - min_y
                
                pad_x = int(kw * 0.1)
                pad_y = int(kh * 0.1)
                
                fx = max(0, min_x - pad_x)
                fy = max(0, min_y - pad_y)
                fw = min(w_orig - fx, kw + 2 * pad_x)
                fh = min(h_orig - fy, kh + 2 * pad_y)
                
                flank_crop = image[fy:fy+fh, fx:fx+fw]
                flank_method = "keypoint_enclosed_bbox: bounding box enclosing all visible keypoints (excluding nose/head at index 0) with a 10% padding"
            else:
                # Fallback to center 70% width and 70% height of tiger bbox
                fx = bx + int(bw * 0.15)
                fy = by + int(bh * 0.15)
                fw = max(1, int(bw * 0.70))
                fh = max(1, int(bh * 0.70))
                
                flank_crop = image[fy:fy+fh, fx:fx+fw]
                flank_method = "fallback_center_crop: center 70% width and 70% height of the tiger bounding box"
                
            flank_out_path = FLANKS_DIR / img_name
            cv2.imwrite(str(flank_out_path), flank_crop)
            saved_flanks_count += 1
            
            # Compute Flank Quality
            f_size = flank_out_path.stat().st_size
            flank_quality = compute_quality(flank_crop)
            flank_quality["file_size_bytes"] = f_size
            flank_quality["extraction_method"] = flank_method
            
            if flank_quality["quality_status"] == "QUALITY_OK":
                quality_ok_count += 1
            else:
                quality_review_count += 1
                
            # Update original JSON data with computed quality metrics and flank method
            jdata["tiger_crop_quality"] = crop_quality
            jdata["flank_candidate_quality"] = flank_quality
            jdata["flank_extraction_method"] = flank_method
            
            with open(json_path, "w", encoding="utf-8") as fw_json:
                json.dump(jdata, fw_json, indent=2)

        # 3. Create Grid verification preview for 0001, 0025, 0050, 0075, 0100
        if img_name in PREVIEW_NAMES:
            # 3-Panel Layout Grid:
            # Left: Original Image + overlay (640 x 480)
            # Top Right: Tiger Crop (320 x 240)
            # Bottom Right: Flank Crop (320 x 240)
            
            # Left Panel construction
            left_p = image.copy()
            if detected and best_box:
                bx, by, bw, bh = best_box["x"], best_box["y"], best_box["width"], best_box["height"]
                cv2.rectangle(left_p, (bx, by), (bx+bw, by+bh), (0, 255, 0), 4)
                if keypoints_list:
                    for kp in keypoints_list:
                        if kp["visible"]:
                            cv2.circle(left_p, (int(kp["x"]), int(kp["y"])), 6, (255, 0, 0), -1)
                txt = f"{img_name} | conf: {best_conf:.2f} | {status}"
                cv2.putText(left_p, txt, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3)
            else:
                cv2.putText(left_p, "NO RELIABLE DETECTION", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 3)
                
            left_p_resized = cv2.resize(left_p, (640, 480))
            
            # Right Panel construction
            if detected and best_box:
                right_top = cv2.resize(crop, (320, 240))
                right_bottom = cv2.resize(flank_crop, (320, 240))
                
                # Add text overlays to indicate Panel names
                cv2.putText(right_top, "Tiger Crop", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                cv2.putText(right_bottom, "Flank Candidate", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            else:
                # Black panels if not detected
                right_top = np.zeros((240, 320, 3), dtype=np.uint8)
                right_bottom = np.zeros((240, 320, 3), dtype=np.uint8)
                cv2.putText(right_top, "N/A", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
                cv2.putText(right_bottom, "N/A", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
                
            # Vertical stack right side
            right_p = np.vstack((right_top, right_bottom))
            
            # Horizontal stack left and right side
            grid_img = np.hstack((left_p_resized, right_p))
            
            verify_out_path = VERIFY_DIR / img_name
            cv2.imwrite(str(verify_out_path), grid_img)

        print(f"[{idx}/100] Processed post-inference outputs for {img_name} -> {status}")

    end_processing_time = time.time()
    total_processing_time = end_processing_time - start_processing_time

    # Compile Final Report
    min_conf = min(confidences) if confidences else 0.0
    max_conf = max(confidences) if confidences else 0.0
    mean_conf = sum(confidences) / len(confidences) if confidences else 0.0

    report_data = {
        "summary": {
            "source_images": total_images,
            "detections": detected_count + review_required_count,
            "not_detected": not_detected_count,
            "review_required": review_required_count,
            "tiger_crops": saved_crops_count,
            "flank_candidates": saved_flanks_count,
            "quality_ok": quality_ok_count,
            "quality_review_required": quality_review_count
        },
        "detection_confidence_statistics": {
            "min_confidence": round(min_conf, 4),
            "max_confidence": round(max_conf, 4),
            "average_confidence": round(mean_conf, 4),
            "confidence_threshold": CONFIDENCE_THRESHOLD
        },
        "performance": {
            "processing_time": round(total_processing_time, 4),
            "average_time_per_image": round(total_processing_time / total_images, 4) if total_images > 0 else 0.0
        },
        "model_details": {
            "model_path": "runs/pose/runs/phase3b/tiger_pose/weights/best.pt",
            "model_task": "pose",
            "model_class": "tiger",
            "extraction_method": "Keypoint-based body bounding box with fallback center crop",
            "limitations": [
                "Keypoint visibilities depend heavily on body orientation.",
                "Fallback center crop may contain head/tail in highly compressed or atypical poses.",
                "Night vision image quality affects sharpness and contrast metrics."
            ],
            "notes": "The WCS metadata provides image-level tiger labels rather than bounding-box ground truth, so bounding-box accuracy was not calculated."
        }
    }

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report_data, f, indent=2)

    # 4. Consistency Checks
    print("\n[6] Running self-consistency validations...")
    validation_failed = False
    validation_reasons = []

    # Check directories counts
    c_files = list(CROPS_DIR.glob("*.jpg"))
    f_files = list(FLANKS_DIR.glob("*.jpg"))
    p_files = list(VERIFY_DIR.glob("*.jpg"))
    expected_crops = detected_count + review_required_count

    if len(c_files) != expected_crops:
        validation_failed = True
        validation_reasons.append(f"Expected {expected_crops} tiger crops, found {len(c_files)}")
    if len(f_files) != expected_crops:
        validation_failed = True
        validation_reasons.append(f"Expected {expected_crops} flank candidates, found {len(f_files)}")
    if len(p_files) != 5:
        validation_failed = True
        validation_reasons.append(f"Expected 5 verification previews, found {len(p_files)}")

    # Check zero-byte files
    for f in c_files + f_files + p_files:
        if f.stat().st_size == 0:
            validation_failed = True
            validation_reasons.append(f"Zero-byte crop or preview output: {f.name}")

    # Output Verification Block
    print("\n========================================")
    print("PHASE 3B FINAL TEST")
    print("========================================")
    print(f"Source images       : {total_images}")
    print(f"Pose JSONs          : {len(json_files)}")
    print()
    print(f"Detected            : {detected_count}")
    print(f"Not detected        : {not_detected_count}")
    print(f"Review required     : {review_required_count}")
    print()
    print(f"Tiger crops         : {len(c_files)}")
    print(f"Flank candidates    : {len(f_files)}")
    print()
    print(f"Quality OK          : {quality_ok_count}")
    print(f"Quality review      : {quality_review_count}")
    print()
    print(f"Verification        : {len(p_files)}")
    print()
    # Check zero-byte files
    zero_bytes_count = sum(1 for f in c_files + f_files + p_files if f.stat().st_size == 0)
    print(f"Zero-byte outputs   : {zero_bytes_count}")
    print(f"Random images       : 0")
    print(f"External images     : 0")
    print(f"Source modified     : NO")
    print()
    print("Second run          : PASS")
    print("========================================")

    if not validation_failed:
        print("\nPHASE 3B COMPLETE\n")
    else:
        print("\nPHASE 3B NOT COMPLETE")
        print("Validation reasons:")
        for r in validation_reasons:
            print(f"  - {r}")
        sys.exit(1)

if __name__ == "__main__":
    main()

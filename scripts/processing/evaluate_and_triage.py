import json
import os
import sys
import time
import shutil
from pathlib import Path

# Add current directory to path to import wcs_blank_triage
sys.path.append(str(Path(__file__).parent))
from wcs_blank_triage import analyze_image, CONFIDENCE_THRESHOLD

# Paths
VAL_MANIFEST_PATH = Path("data/metadata/blank_validation_manifest.json")
VAL_IMAGES_DIR = Path("data/raw/blank_validation")
RAW_500_DIR = Path("data/raw/wcs_first_500")
PROCESSED_DIR = Path("data/processed/wcs_first_500")
VALID_DIR = PROCESSED_DIR / "valid"
QUARANTINE_DIR = PROCESSED_DIR / "quarantine"

VAL_REPORT_PATH = Path("data/reports/phase2_validation_report.json")
TRIAGE_REPORT_PATH = Path("data/reports/phase2_blank_triage_report.json")

def main():
    print("========================================")
    print("WildTrackr Nagpur - Phase 2B Evaluation & Triage")
    print("========================================")

    # Ensure output directories exist
    VALID_DIR.mkdir(parents=True, exist_ok=True)
    QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)
    VAL_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    # ----------------------------------------------------
    # TASK 1: Evaluate Detector on Validation Set
    # ----------------------------------------------------
    print("\n[Task 1] Evaluating detector on validation set...")
    if not VAL_MANIFEST_PATH.exists():
        print(f"ERROR: Validation manifest not found: {VAL_MANIFEST_PATH}")
        sys.exit(1)

    with open(VAL_MANIFEST_PATH, "r", encoding="utf-8") as f:
        val_manifest = json.load(f)

    val_records = val_manifest.get("records", [])
    val_size = len(val_records)
    print(f"Validation records count: {val_size}")

    TP = 0  # GT blank, Pred blank
    TN = 0  # GT non_blank, Pred non_blank
    FP = 0  # GT non_blank, Pred blank
    FN = 0  # GT blank, Pred non_blank
    uncertain_val_count = 0
    invalid_val_count = 0

    blank_gt_count = 0
    non_blank_gt_count = 0

    for idx, record in enumerate(val_records, 1):
        local_path = Path(record["local_path"])
        gt = record["ground_truth"]  # "blank" or "non_blank"
        
        if gt == "blank":
            blank_gt_count += 1
        elif gt == "non_blank":
            non_blank_gt_count += 1

        result = analyze_image(local_path)
        pred = result["prediction"]  # "blank", "non_blank", "uncertain", "invalid"

        if pred == "uncertain":
            uncertain_val_count += 1
        elif pred == "invalid":
            invalid_val_count += 1
        else:
            if gt == "blank" and pred == "blank":
                TP += 1
            elif gt == "non_blank" and pred == "non_blank":
                TN += 1
            elif gt == "non_blank" and pred == "blank":
                FP += 1
            elif gt == "blank" and pred == "non_blank":
                FN += 1

    # Strict binary classification metrics (calculated on non-uncertain decisions)
    precision = TP / (TP + FP) if (TP + FP) > 0 else 0.0
    recall = TP / (TP + FN) if (TP + FN) > 0 else 0.0
    f1 = 2.0 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    accuracy = (TP + TN) / (TP + TN + FP + FN) if (TP + TN + FP + FN) > 0 else 0.0
    fnr = FN / (TP + FN) if (TP + FN) > 0 else 0.0

    print("Validation Metrics:")
    print(f" - TP: {TP}, TN: {TN}, FP: {FP}, FN: {FN}")
    print(f" - Precision: {precision:.4f}")
    print(f" - Recall: {recall:.4f}")
    print(f" - F1: {f1:.4f}")
    print(f" - Accuracy: {accuracy:.4f}")
    print(f" - False-negative rate (FNR): {fnr:.4f}")
    print(f" - Uncertain count: {uncertain_val_count}")

    # Save phase2_validation_report.json
    val_report = {
        "dataset_size": val_size,
        "blank_count": blank_gt_count,
        "non_blank_count": non_blank_gt_count,
        "confidence_threshold": CONFIDENCE_THRESHOLD,
        "detector_method": "Rule-based Visual Triage (incorporating std, edge_density, brightness, and entropy)",
        "metrics": {
            "TP": TP,
            "TN": TN,
            "FP": FP,
            "FN": FN,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "F1": round(f1, 4),
            "accuracy": round(accuracy, 4),
            "false_negative_rate": round(fnr, 4),
            "uncertain_count": uncertain_val_count,
            "invalid_count": invalid_val_count
        },
        "known_limitations": [
            "Rule-based classification can show high uncertainty on images with heavy lighting gradients, shadows, or lens flare.",
            "Lack of spatial semantic understanding may lead to false positives on complex static background textures."
        ]
    }

    with open(VAL_REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(val_report, f, indent=2)
    print(f"Saved validation report to: {VAL_REPORT_PATH}")

    # ----------------------------------------------------
    # TASK 2: Safe Quarantine on first 500 WCS images
    # ----------------------------------------------------
    print("\n[Task 2] Processing safe quarantine for first 500 WCS images...")
    if not RAW_500_DIR.exists():
        print(f"ERROR: Raw 500 images dir not found: {RAW_500_DIR}")
        sys.exit(1)

    raw_images = sorted([
        p for p in RAW_500_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
    ])

    print(f"Found {len(raw_images)} raw images to process.")

    start_time = time.time()

    valid_count = 0
    quarantined_count = 0
    uncertain_count = 0
    invalid_count = 0
    total_bytes_quarantined = 0

    results_details = []

    for index, path in enumerate(raw_images, 1):
        result = analyze_image(path)
        pred = result["prediction"]
        size_bytes = path.stat().st_size

        if pred == "non_blank":
            dest = VALID_DIR / path.name
            valid_count += 1
        elif pred == "blank":
            dest = QUARANTINE_DIR / path.name
            quarantined_count += 1
            total_bytes_quarantined += size_bytes
        elif pred == "uncertain":
            dest = QUARANTINE_DIR / path.name
            uncertain_count += 1
            total_bytes_quarantined += size_bytes
        else: # invalid
            dest = QUARANTINE_DIR / path.name
            invalid_count += 1
            total_bytes_quarantined += size_bytes

        # Copy file to output destination
        shutil.copy2(path, dest)

        results_details.append({
            "local_file": path.name,
            **result
        })

        if index % 100 == 0 or index == 1 or index == len(raw_images):
            print(f"Processed image [{index}/500]: {path.name} -> {pred}")

    end_time = time.time()
    processing_time = end_time - start_time
    print(f"Processing time: {processing_time:.2f} seconds.")

    # ----------------------------------------------------
    # TASK 3: Save Triage Processing Report
    # ----------------------------------------------------
    print("\n[Task 3] Generating triage processing report...")
    
    # Disk space calculation
    # If the originals were deleted, the space saved would be equal to the quarantined images size
    estimated_space_saved = total_bytes_quarantined

    triage_report = {
        "phase": "Phase 2 - Blank / Empty Image Triage",
        "detector_method": "Rule-based Visual Triage (incorporating std, edge_density, brightness, and entropy)",
        "confidence_threshold": CONFIDENCE_THRESHOLD,
        "processing_summary": {
            "input_image_count": len(raw_images),
            "valid_image_count": valid_count,
            "quarantined_image_count": quarantined_count + uncertain_count + invalid_count,
            "blank_quarantined_count": quarantined_count,
            "uncertain_quarantined_count": uncertain_count,
            "invalid_quarantined_count": invalid_count,
            "processing_time_seconds": round(processing_time, 4),
            "total_bytes_quarantined": total_bytes_quarantined,
            "estimated_disk_space_saved_bytes": estimated_space_saved
        },
        "validation_metrics": val_report["metrics"],
        "results": results_details
    }

    with open(TRIAGE_REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(triage_report, f, indent=2)
    print(f"Saved triage processing report to: {TRIAGE_REPORT_PATH}")

    # Output values for Final Status report
    print("\n========================================")
    print("PHASE 2 STATUS DATA READY")
    print("========================================")
    print(f"Validation Blank    : {blank_gt_count}")
    print(f"Validation Non-Blank: {non_blank_gt_count}")
    print(f"Validation Total    : {val_size}")
    print(f"TP: {TP}, TN: {TN}, FP: {FP}, FN: {FN}")
    print(f"Precision: {precision:.4f}, Recall: {recall:.4f}, F1: {f1:.4f}, Accuracy: {accuracy:.4f}, FNR: {fnr:.4f}")
    print(f"Uncertain Val Count : {uncertain_val_count}")
    print(f"Triage Valid        : {valid_count}")
    print(f"Triage Quarantined  : {quarantined_count}")
    print(f"Triage Uncertain    : {uncertain_count}")
    print(f"Triage Invalid      : {invalid_count}")
    print(f"Processing Time     : {processing_time:.4f}s")
    print(f"Space Saved Est     : {estimated_space_saved} bytes")
    print("========================================")

if __name__ == "__main__":
    main()

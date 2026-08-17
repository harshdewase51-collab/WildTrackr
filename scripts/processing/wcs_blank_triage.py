from pathlib import Path
import json
import shutil
import cv2
import numpy as np

# Input and output directories
INPUT_DIR = Path("data/raw/wcs_first_500")
OUTPUT_DIR = Path("data/processed/wcs_first_500")
VALID_DIR = OUTPUT_DIR / "valid"
QUARANTINE_DIR = OUTPUT_DIR / "quarantine"
REPORT_DIR = Path("data/reports")

VALID_DIR.mkdir(parents=True, exist_ok=True)
QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

SUPPORTED = {".jpg", ".jpeg", ".png", ".webp"}

# ==============================================================================
# CONFIGURATION SECTION - Rule-based Triage Thresholds
# ==============================================================================
# This is a rule-based visual triage detector. It is NOT a machine learning model.
# Visual metric thresholds for blank vs non-blank determination:

# 1. Standard Deviation (Contrast)
THRESH_STD_BLANK = 51.5
THRESH_STD_NON_BLANK = 54.0

# 2. Edge Density (Details/Texture)
THRESH_ED_BLANK = 0.08
THRESH_ED_NON_BLANK = 0.12

# 3. Shannon Entropy (Information Complexity)
THRESH_ENTROPY_BLANK = 7.45
THRESH_ENTROPY_NON_BLANK = 6.80  # Lower entropy is non-blank (e.g. bird on smoother bg)

# 4. Mean Brightness (Exposure)
THRESH_MEAN_MIN = 10.0
THRESH_MEAN_MAX = 245.0

# 5. Grid Std Difference (Spatial Contrast Variation)
THRESH_GRID_DIFF_BLANK = 40.0
THRESH_GRID_DIFF_NON_BLANK = 48.0

# Configurable Triage Confidence Threshold
# Predictions with confidence below this threshold will be marked as "uncertain"
CONFIDENCE_THRESHOLD = 0.65
# ==============================================================================

def analyze_image(path: Path):
    """
    Analyzes a single image using rule-based computer vision statistics.
    Returns prediction ('blank', 'non_blank', 'uncertain', 'invalid'),
    confidence (0 to 1), and reason/evidence.
    """
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)

    if image is None:
        return {
            "prediction": "invalid",
            "confidence": 1.0,
            "reason": "unreadable_image",
            "std": None,
            "edge_density": None,
            "mean_brightness": None,
            "entropy": None,
            "grid_max_diff": None
        }

    # Calculate statistics
    mean_brightness = float(np.mean(image))
    std = float(np.std(image))
    edges = cv2.Canny(image, 50, 150)
    edge_density = float(np.count_nonzero(edges) / edges.size)

    # Calculate Shannon Entropy using the image histogram
    hist = cv2.calcHist([image], [0], None, [256], [0, 256])
    hist = hist / hist.sum()
    entropy = -float(np.sum(hist * np.log2(hist + 1e-7)))

    # Calculate Grid Block Std Differences (4x4 grid)
    h, w = image.shape
    block_h = h // 4
    block_w = w // 4
    block_stds = []
    for r_idx in range(4):
        for c_idx in range(4):
            block = image[r_idx*block_h:(r_idx+1)*block_h, c_idx*block_w:(c_idx+1)*block_w]
            block_stds.append(float(np.std(block)))
    max_diff = float(max(block_stds) - min(block_stds))

    # Rule 1: Extreme brightness or darkness
    if mean_brightness < THRESH_MEAN_MIN:
        return {
            "prediction": "blank",
            "confidence": 1.0,
            "reason": f"extreme_underexposure (mean brightness {mean_brightness:.2f} < {THRESH_MEAN_MIN})",
            "std": round(std, 4),
            "edge_density": round(edge_density, 6),
            "mean_brightness": round(mean_brightness, 4),
            "entropy": round(entropy, 4),
            "grid_max_diff": round(max_diff, 4)
        }
    if mean_brightness > THRESH_MEAN_MAX:
        return {
            "prediction": "blank",
            "confidence": 1.0,
            "reason": f"extreme_overexposure (mean brightness {mean_brightness:.2f} > {THRESH_MEAN_MAX})",
            "std": round(std, 4),
            "edge_density": round(edge_density, 6),
            "mean_brightness": round(mean_brightness, 4),
            "entropy": round(entropy, 4),
            "grid_max_diff": round(max_diff, 4)
        }

    # Normalization helpers
    def normalize(val, blank_val, non_blank_val):
        if val <= blank_val:
            return 0.0
        if val >= non_blank_val:
            return 1.0
        return (val - blank_val) / (non_blank_val - blank_val)

    def normalize_inverse(val, blank_val, non_blank_val):
        if val >= blank_val:
            return 0.0
        if val <= non_blank_val:
            return 1.0
        return (blank_val - val) / (blank_val - non_blank_val)

    # Calculate sub-scores [0.0 = Blank, 1.0 = Non-Blank]
    std_score = normalize(std, THRESH_STD_BLANK, THRESH_STD_NON_BLANK)
    ed_score = normalize(edge_density, THRESH_ED_BLANK, THRESH_ED_NON_BLANK)
    entropy_score = normalize_inverse(entropy, THRESH_ENTROPY_BLANK, THRESH_ENTROPY_NON_BLANK)
    grid_score = normalize(max_diff, THRESH_GRID_DIFF_BLANK, THRESH_GRID_DIFF_NON_BLANK)

    # Combined score
    content_score = (std_score + ed_score + entropy_score + grid_score) / 4.0

    if content_score >= 0.5:
        # Candidate for non_blank
        raw_confidence = (content_score - 0.5) / 0.5
        if raw_confidence >= CONFIDENCE_THRESHOLD:
            prediction = "non_blank"
            confidence = raw_confidence
            reason = f"visual_content_detected (content score {content_score:.4f} >= 0.5)"
        else:
            prediction = "uncertain"
            confidence = 1.0 - raw_confidence  # relative uncertainty closeness
            reason = f"low_confidence_content (content score {content_score:.4f} is too close to decision boundary)"
    else:
        # Candidate for blank
        raw_confidence = (0.5 - content_score) / 0.5
        if raw_confidence >= CONFIDENCE_THRESHOLD:
            prediction = "blank"
            confidence = raw_confidence
            reason = f"low_visual_variation_detected (content score {content_score:.4f} < 0.5)"
        else:
            prediction = "uncertain"
            confidence = 1.0 - raw_confidence
            reason = f"low_confidence_blank (content score {content_score:.4f} is too close to decision boundary)"

    return {
        "prediction": prediction,
        "confidence": round(confidence, 4),
        "reason": reason,
        "std": round(std, 4),
        "edge_density": round(edge_density, 6),
        "mean_brightness": round(mean_brightness, 4),
        "entropy": round(entropy, 4),
        "grid_max_diff": round(max_diff, 4)
    }

def main():
    images = sorted(
        [
            p
            for p in INPUT_DIR.iterdir()
            if p.is_file()
            and p.suffix.lower() in SUPPORTED
        ]
    )

    print("========================================")
    print("WILDTRACKR - PHASE 2")
    print("BLANK / EMPTY IMAGE TRIAGE")
    print("========================================")
    print("Input images:", len(images))
    print()

    results = []

    blank_count = 0
    non_blank_count = 0
    uncertain_count = 0
    invalid_count = 0

    for index, image_path in enumerate(images, 1):
        result = analyze_image(image_path)

        if result["prediction"] == "blank":
            destination = QUARANTINE_DIR / image_path.name
            blank_count += 1
        elif result["prediction"] == "non_blank":
            destination = VALID_DIR / image_path.name
            non_blank_count += 1
        elif result["prediction"] == "uncertain":
            destination = QUARANTINE_DIR / image_path.name
            uncertain_count += 1
        else:
            destination = QUARANTINE_DIR / image_path.name
            invalid_count += 1

        shutil.copy2(image_path, destination)

        results.append({
            "local_file": image_path.name,
            **result,
        })

        print(
            f"[{index}/{len(images)}] "
            f"{result['prediction']:10} "
            f"({result['confidence']:.4f}) "
            f"{image_path.name}"
        )

    report = {
        "phase": "Phase 2 - Blank / Empty Image Triage",
        "input_directory": str(INPUT_DIR),
        "summary": {
            "total_images": len(images),
            "blank": blank_count,
            "non_blank": non_blank_count,
            "uncertain": uncertain_count,
            "invalid": invalid_count,
        },
        "thresholds": {
            "thresh_std_blank": THRESH_STD_BLANK,
            "thresh_std_non_blank": THRESH_STD_NON_BLANK,
            "thresh_ed_blank": THRESH_ED_BLANK,
            "thresh_ed_non_blank": THRESH_ED_NON_BLANK,
            "thresh_entropy_blank": THRESH_ENTROPY_BLANK,
            "thresh_entropy_non_blank": THRESH_ENTROPY_NON_BLANK,
            "thresh_mean_min": THRESH_MEAN_MIN,
            "thresh_mean_max": THRESH_MEAN_MAX,
            "thresh_grid_diff_blank": THRESH_GRID_DIFF_BLANK,
            "thresh_grid_diff_non_blank": THRESH_GRID_DIFF_NON_BLANK,
            "confidence_threshold": CONFIDENCE_THRESHOLD,
        },
        "results": results,
    }

    report_path = REPORT_DIR / "phase2_blank_triage_report.json"

    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print()
    print("========================================")
    print("PHASE 2 TRIAGE COMPLETE")
    print("========================================")
    print("Total    :", len(images))
    print("Blank    :", blank_count)
    print("Non-blank:", non_blank_count)
    print("Uncertain:", uncertain_count)
    print("Invalid  :", invalid_count)
    print("Report   :", report_path)
    print("========================================")

if __name__ == "__main__":
    main()
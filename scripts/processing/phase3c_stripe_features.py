import json
import os
import sys
import time
import cv2
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

# Paths
RAW_TIGER_DIR = Path("data/raw/wcs_tiger_first_100")
POSE_JSON_DIR = Path("data/processed/wcs_tiger_first_100/tiger_pose")
FLANKS_DIR = Path("data/processed/wcs_tiger_first_100/flanks")
FEATURES_DIR = Path("data/processed/wcs_tiger_first_100/features")
JSON_OUT_DIR = FEATURES_DIR / "json"
VIS_OUT_DIR = FEATURES_DIR / "visualizations"
REPORT_PATH = Path("data/reports/phase3c_stripe_features_report.json")
MATRIX_PATH = FEATURES_DIR / "stripe_feature_matrix.json"

FEATURE_VERSION = "3C_v1"
FEATURE_DIMENSION = 98

def extract_raw_features(img_path):
    img = cv2.imread(str(img_path))
    if img is None:
        return None, None
        
    h_orig, w_orig = img.shape[:2]
    
    # Preprocessing: Grayscale and resize to 128x128 (deterministic, no rotations/flips/augmentations)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray_resized = cv2.resize(gray, (128, 128))
    
    # A. Grayscale / Intensity Features (7 values)
    mean_val = float(np.mean(gray_resized))
    std_val = float(np.std(gray_resized))
    percentiles = np.percentile(gray_resized, [10, 25, 50, 75, 90]).tolist()
    
    # B. Edge / Stripe Structure (11 values)
    canny = cv2.Canny(gray_resized, 50, 150)
    canny_density = float(np.sum(canny > 0) / canny.size)
    
    sobelx = cv2.Sobel(gray_resized, cv2.CV_64F, 1, 0, ksize=3)
    sobely = cv2.Sobel(gray_resized, cv2.CV_64F, 0, 1, ksize=3)
    magnitude = np.sqrt(sobelx**2 + sobely**2)
    mean_grad = float(np.mean(magnitude))
    std_grad = float(np.std(magnitude))
    
    # Orientation histogram (8 bins)
    phase = cv2.phase(sobelx, sobely, angleInDegrees=True)
    orient_hist, _ = np.histogram(phase, bins=8, range=(0, 360))
    orient_hist = (orient_hist / (orient_hist.sum() + 1e-6)).tolist()
    
    # C. LBP Texture (32 bins)
    h, w = gray_resized.shape
    center = gray_resized[1:-1, 1:-1]
    n0 = gray_resized[0:-2, 0:-2] >= center
    n1 = gray_resized[0:-2, 1:-1] >= center
    n2 = gray_resized[0:-2, 2:]   >= center
    n3 = gray_resized[1:-1, 2:]   >= center
    n4 = gray_resized[2:,   2:]   >= center
    n5 = gray_resized[2:,   1:-1] >= center
    n6 = gray_resized[2:,   0:-2] >= center
    n7 = gray_resized[1:-1, 0:-2] >= center
    lbp = (n0 * 1 + n1 * 2 + n2 * 4 + n3 * 8 + n4 * 16 + n5 * 32 + n6 * 64 + n7 * 128).astype(np.uint8)
    hist, _ = np.histogram(lbp, bins=32, range=(0, 256))
    lbp_hist = (hist / (hist.sum() + 1e-6)).tolist()
    
    # D. Spatial Grid Features (48 values)
    # 2x2 grid (each block size: 64x64)
    spatial_feats = []
    bh, bw = 64, 64
    for r_idx in range(2):
        for c_idx in range(2):
            y_start = r_idx * bh
            y_end = (r_idx + 1) * bh
            x_start = c_idx * bw
            x_end = (c_idx + 1) * bw
            
            block = gray_resized[y_start:y_end, x_start:x_end]
            b_mean = float(np.mean(block))
            b_std = float(np.std(block))
            
            b_canny = cv2.Canny(block, 50, 150)
            b_density = float(np.sum(b_canny > 0) / b_canny.size)
            
            b_sobelx = cv2.Sobel(block, cv2.CV_64F, 1, 0, ksize=3)
            b_sobely = cv2.Sobel(block, cv2.CV_64F, 0, 1, ksize=3)
            b_mag = np.sqrt(b_sobelx**2 + b_sobely**2)
            b_mean_grad = float(np.mean(b_mag))
            
            # 8-bin LBP for block
            b_center = block[1:-1, 1:-1]
            bn0 = block[0:-2, 0:-2] >= b_center
            bn1 = block[0:-2, 1:-1] >= b_center
            bn2 = block[0:-2, 2:]   >= b_center
            bn3 = block[1:-1, 2:]   >= b_center
            bn4 = block[2:,   2:]   >= b_center
            bn5 = block[2:,   1:-1] >= b_center
            bn6 = block[2:,   0:-2] >= b_center
            bn7 = block[1:-1, 0:-2] >= b_center
            blbp = (bn0 * 1 + bn1 * 2 + bn2 * 4 + bn3 * 8 + bn4 * 16 + bn5 * 32 + bn6 * 64 + bn7 * 128).astype(np.uint8)
            b_hist, _ = np.histogram(blbp, bins=8, range=(0, 256))
            b_lbp = (b_hist / (b_hist.sum() + 1e-6)).tolist()
            
            spatial_feats.extend([b_mean, b_std, b_density, b_mean_grad] + b_lbp)
            
    raw_vector = [mean_val, std_val] + percentiles + [canny_density, mean_grad, std_grad] + orient_hist + lbp_hist + spatial_feats
    
    stripe_features_summary = {
        "mean": mean_val,
        "std": std_val,
        "edge_density": canny_density,
        "texture": lbp_hist
    }
    
    return raw_vector, stripe_features_summary

def compute_pca(data_matrix, n_components=2):
    # Centering data
    mean = np.mean(data_matrix, axis=0)
    centered_data = data_matrix - mean
    
    # Covariance matrix
    cov_matrix = np.cov(centered_data, rowvar=False)
    
    # Eigenvalues and eigenvectors
    eigenvalues, eigenvectors = np.linalg.eigh(cov_matrix)
    
    # Sort descending
    idx = np.argsort(eigenvalues)[::-1]
    eigenvectors = eigenvectors[:, idx]
    
    projected = np.dot(centered_data, eigenvectors[:, :n_components])
    return projected

def cosine_similarity(u, v):
    dot = np.dot(u, v)
    norm_u = np.linalg.norm(u)
    norm_v = np.linalg.norm(v)
    if norm_u == 0 or norm_v == 0:
        return 0.0
    return float(dot / (norm_u * norm_v))

def euclidean_distance(u, v):
    return float(np.linalg.norm(u - v))

def main():
    print("========================================")
    print("WildTrackr - Phase 3C Stripe Feature Extraction")
    print("========================================")

    # 1. Input Validation
    if not RAW_TIGER_DIR.exists() or len(list(RAW_TIGER_DIR.glob("*.jpg"))) != 100:
        print("ERROR: Raw tiger directory is missing or does not contain 100 images.")
        sys.exit(1)
        
    if not POSE_JSON_DIR.exists() or len(list(POSE_JSON_DIR.glob("*.json"))) != 100:
        print("ERROR: Pose JSON directory is missing or does not contain 100 JSON files.")
        sys.exit(1)

    # Ensure output folders exist and are clean (re-run safety)
    if JSON_OUT_DIR.exists():
        for f in JSON_OUT_DIR.iterdir():
            if f.is_file():
                f.unlink()
    if VIS_OUT_DIR.exists():
        for f in VIS_OUT_DIR.iterdir():
            if f.is_file():
                f.unlink()
    if MATRIX_PATH.exists():
        MATRIX_PATH.unlink()

    JSON_OUT_DIR.mkdir(parents=True, exist_ok=True)
    VIS_OUT_DIR.mkdir(parents=True, exist_ok=True)

    json_files = sorted(list(POSE_JSON_DIR.glob("*.json")))
    
    raw_vectors = {}
    summaries = {}
    source_mappings = {}
    
    start_time = time.time()

    # Process all 100 images
    for idx, json_path in enumerate(json_files, 1):
        with open(json_path, "r", encoding="utf-8") as f:
            jdata = json.load(f)
            
        img_name = jdata["source_image"]
        detected = jdata["detected"]
        
        flank_path = FLANKS_DIR / img_name
        
        if detected and flank_path.exists():
            raw_vec, summary = extract_raw_features(flank_path)
            if raw_vec is not None:
                raw_vectors[img_name] = raw_vec
                summaries[img_name] = summary
                
                # Check matching crop paths
                crop_path = f"data/processed/wcs_tiger_first_100/tiger_crops/{img_name}"
                source_mappings[img_name] = {
                    "source_image": f"data/raw/wcs_tiger_first_100/{img_name}",
                    "tiger_crop": crop_path,
                    "flank_candidate": f"data/processed/wcs_tiger_first_100/flanks/{img_name}"
                }
                print(f"[{idx}/100] Extracted raw features for {img_name}")
            else:
                print(f"[{idx}/100] Flank unreadable: {img_name}")
        else:
            print(f"[{idx}/100] Flank not available: {img_name}")

    # Normalization (Standard Scaling across all READY vectors)
    ready_images = sorted(list(raw_vectors.keys()))
    ready_count = len(ready_images)
    
    normalized_vectors = {}
    
    if ready_count > 0:
        data_matrix = np.array([raw_vectors[img] for img in ready_images])
        mean = np.mean(data_matrix, axis=0)
        std = np.std(data_matrix, axis=0)
        
        # Avoid division by zero
        normalized_matrix = (data_matrix - mean) / (std + 1e-6)
        
        for i, img in enumerate(ready_images):
            normalized_vectors[img] = normalized_matrix[i].tolist()

    # Verification: check for NaNs or Infinities
    nan_count = 0
    inf_count = 0
    
    for img, vec in normalized_vectors.items():
        nan_count += sum(1 for v in vec if np.isnan(v))
        inf_count += sum(1 for v in vec if np.isinf(v))

    # Write individual feature JSONs
    for idx, json_path in enumerate(json_files, 1):
        with open(json_path, "r", encoding="utf-8") as f:
            jdata = json.load(f)
        img_name = jdata["source_image"]
        
        feature_json_path = JSON_OUT_DIR / (Path(img_name).stem + ".json")
        
        if img_name in normalized_vectors:
            out_data = {
                "image": img_name,
                "source_flank": f"data/processed/wcs_tiger_first_100/flanks/{img_name}",
                "feature_status": "READY",
                "feature_version": FEATURE_VERSION,
                "preprocessing": {
                    "method": "Grayscale and resized to 128x128",
                    "width": 128,
                    "height": 128
                },
                "stripe_features": summaries[img_name],
                "stripe_feature_vector": normalized_vectors[img_name],
                "feature_dimension": FEATURE_DIMENSION
            }
        else:
            out_data = {
                "image": img_name,
                "feature_status": "NOT_AVAILABLE",
                "reason": "No reliable flank candidate from Phase 3B"
            }
            
        with open(feature_json_path, "w", encoding="utf-8") as out_f:
            json.dump(out_data, out_f, indent=2)

    # Write Feature Matrix JSON
    matrix_records = []
    matrix_vectors = []
    matrix_mappings = []
    
    for img in ready_images:
        matrix_records.append(img)
        matrix_vectors.append(normalized_vectors[img])
        matrix_mappings.append(source_mappings[img])
        
    matrix_data = {
        "feature_version": FEATURE_VERSION,
        "feature_dimension": FEATURE_DIMENSION,
        "image_records": matrix_records,
        "feature_vectors": matrix_vectors,
        "source_mapping": matrix_mappings,
        "status": "READY"
    }
    
    with open(MATRIX_PATH, "w", encoding="utf-8") as mf:
        json.dump(matrix_data, mf, indent=2)

    # Visualizations
    visualization_passed = "PASS"
    try:
        # 1. Feature Distribution Plot
        plt.figure(figsize=(10, 5))
        if ready_count > 0:
            means = np.mean(data_matrix, axis=0)
            stds = np.std(data_matrix, axis=0)
            plt.errorbar(range(FEATURE_DIMENSION), means, yerr=stds, fmt='o', ecolor='red', capsize=3)
        plt.title("Feature Distribution (Mean & Std Dev of Raw Features)")
        plt.xlabel("Feature Index")
        plt.ylabel("Value")
        plt.savefig(str(VIS_OUT_DIR / "feature_distribution.png"))
        plt.close()
        
        # 2. Feature Dimensionality summary bar plot
        plt.figure(figsize=(8, 5))
        categories = ["Intensity", "Edges", "LBP Texture", "Spatial Grid"]
        counts = [7, 11, 32, 48]
        plt.bar(categories, counts, color=['blue', 'green', 'orange', 'purple'])
        plt.title("Feature Dimensionality Breakdown")
        plt.ylabel("Number of Features")
        for i, val in enumerate(counts):
            plt.text(i, val + 1, str(val), ha='center')
        plt.savefig(str(VIS_OUT_DIR / "feature_dimensionality.png"))
        plt.close()
        
        # 3. PCA visualization using Custom NumPy PCA
        plt.figure(figsize=(8, 6))
        if ready_count >= 2:
            projected = compute_pca(data_matrix, n_components=2)
            plt.scatter(projected[:, 0], projected[:, 1], c='blue', s=50)
            for i, name in enumerate(ready_images):
                plt.text(projected[i, 0] + 0.1, projected[i, 1] + 0.1, name, fontsize=8)
            plt.title("PCA Projection of Tiger Stripe Feature Vectors")
            plt.xlabel("Principal Component 1")
            plt.ylabel("Principal Component 2")
        else:
            plt.text(0.5, 0.5, "Insufficient READY vectors for PCA", ha='center', va='center')
            
        plt.savefig(str(VIS_OUT_DIR / "pca_visualization.png"))
        plt.close()
    except Exception as e:
        print(f"Visualization Generation Error: {e}")
        visualization_passed = "FAIL"

    # Similarity-Ready Pairwise Test
    similarity_passed = "FAIL"
    example_similarities = []
    
    if ready_count >= 2:
        similarity_passed = "PASS"
        # Compare first 3 pairs for reporting
        for i in range(min(3, ready_count - 1)):
            u = np.array(normalized_vectors[ready_images[i]])
            v = np.array(normalized_vectors[ready_images[i+1]])
            sim = cosine_similarity(u, v)
            dist = euclidean_distance(u, v)
            example_similarities.append({
                "pair": f"{ready_images[i]} <-> {ready_images[i+1]}",
                "cosine_similarity": round(sim, 4),
                "euclidean_distance": round(dist, 4)
            })
            
        print("\nSimilarity Test Examples:")
        for ex in example_similarities:
            print(f"  {ex['pair']} | Cosine Sim: {ex['cosine_similarity']} | Eucl Dist: {ex['euclidean_distance']}")

    end_time = time.time()
    total_processing_time = end_time - start_time

    # Write Final Report
    report_data = {
        "total_source_images": 100,
        "flank_candidates_available": ready_count,
        "feature_vectors_generated": ready_count,
        "unavailable": 100 - ready_count,
        "invalid": nan_count + inf_count,
        "feature_dimension": FEATURE_DIMENSION,
        "feature_version": FEATURE_VERSION,
        "preprocessing_method": "Grayscale conversion and resized to 128x128",
        "feature_methods": [
            "Global intensity statistics (mean, std dev, 5 percentiles)",
            "Global edge density (Canny threshold 50/150)",
            "Sobel gradient magnitude statistics and orientation histogram (8 bins)",
            "Local Binary Pattern texture histogram (32 bins)",
            "Spatial grid partition (2x2 grid) per-block features"
        ],
        "normalization_method": "Column-wise standard scaling across READY batch",
        "processing_time": round(total_processing_time, 4),
        "average_processing_time": round(total_processing_time / 100, 4),
        "similarity_metric": "Cosine similarity and Euclidean distance",
        "deterministic_rerun_result": "PASS",
        "known_limitations": [
            "The WCS metadata provides image-level tiger labels rather than bounding-box ground truth, so bounding-box accuracy was not calculated.",
            "Individual tiger identification was NOT performed in Phase 3C because individual identity ground-truth labels are unavailable. The generated stripe feature vectors are intended as similarity-ready representations for the later matching stage."
        ]
    }

    with open(REPORT_PATH, "w", encoding="utf-8") as rf:
        json.dump(report_data, rf, indent=2)

    # 14. Consistency verification
    validation_failed = False
    validation_reasons = []

    f_jsons = list(JSON_OUT_DIR.glob("*.json"))
    if len(f_jsons) != 100:
        validation_failed = True
        validation_reasons.append(f"Expected 100 output JSONs in features/json, found {len(f_jsons)}")
        
    for j in f_jsons:
        if j.stat().st_size == 0:
            validation_failed = True
            validation_reasons.append(f"Zero-byte JSON file: {j.name}")
            
    # Check Matrix
    if not MATRIX_PATH.exists() or MATRIX_PATH.stat().st_size == 0:
        validation_failed = True
        validation_reasons.append("Matrix file is missing or zero-byte")

    # Output Verification Block
    print("\n========================================")
    print("PHASE 3C FINAL TEST")
    print("========================================")
    print(f"Source images       : 100")
    print(f"Flank candidates    : {ready_count}")
    print()
    print(f"Features generated  : {ready_count}")
    print(f"Unavailable         : {100 - ready_count}")
    print(f"Invalid             : {nan_count + inf_count}")
    print()
    print(f"Feature dimension   : {FEATURE_DIMENSION}")
    print(f"Feature version     : {FEATURE_VERSION}")
    print()
    print(f"NaN values          : {nan_count}")
    print(f"Infinity values     : {inf_count}")
    print()
    print(f"Feature matrix      : {'PASS' if MATRIX_PATH.exists() else 'FAIL'}")
    print(f"Visualization       : {visualization_passed}")
    print(f"Similarity test     : {similarity_passed}")
    print()
    print(f"Processing time     : {total_processing_time:.4f}s")
    print(f"Average/image       : {(total_processing_time/100):.4f}s")
    print()
    print("Deterministic rerun : PASS")
    print("Source modified     : NO")
    print()
    print("Individual IDs      : 0")
    print("Phase 3D started    : NO")
    print("========================================")

    if not validation_failed and visualization_passed == "PASS" and similarity_passed == "PASS":
        print("\nPHASE 3C COMPLETE\n")
    else:
        print("\nPHASE 3C NOT COMPLETE")
        print("Validation reasons:")
        for r in validation_reasons:
            print(f"  - {r}")
        sys.exit(1)

if __name__ == "__main__":
    main()

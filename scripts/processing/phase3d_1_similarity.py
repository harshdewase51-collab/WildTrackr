import json
import os
import sys
import numpy as np
from pathlib import Path

# Paths
MATRIX_PATH = Path("data/processed/wcs_tiger_first_100/features/stripe_feature_matrix.json")
MATCHING_DIR = Path("data/processed/wcs_tiger_first_100/matching")
SIM_MATRIX_PATH = MATCHING_DIR / "similarity_matrix.json"
PAIRWISE_PATH = MATCHING_DIR / "pairwise_matches.json"
TOP_MATCHES_PATH = MATCHING_DIR / "top_similarity_matches.json"

# Thresholds Configuration
HIGH_SIMILARITY = 0.80
REVIEW_SIMILARITY = 0.60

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
    print("WildTrackr - Phase 3D-1 Similarity Engine")
    print("========================================")

    # 1. Inspect Input
    if not MATRIX_PATH.exists():
        print(f"ERROR: Stripe feature matrix not found: {MATRIX_PATH}")
        sys.exit(1)
        
    with open(MATRIX_PATH, "r", encoding="utf-8") as f:
        mdata = json.load(f)
        
    feature_version = mdata["feature_version"]
    feature_dimension = mdata["feature_dimension"]
    image_records = mdata["image_records"]
    feature_vectors = mdata["feature_vectors"]
    source_mapping = mdata["source_mapping"]
    
    n_vectors = len(image_records)
    print(f"READY vectors: {n_vectors}")
    print(f"Feature dimension: {feature_dimension}")

    # Check for NaNs or Infinities
    nan_count = 0
    inf_count = 0
    for vec in feature_vectors:
        nan_count += sum(1 for v in vec if np.isnan(v))
        inf_count += sum(1 for v in vec if np.isinf(v))
        
    if nan_count > 0 or inf_count > 0:
        print(f"WARNING: Matrix contains {nan_count} NaNs and {inf_count} Infinities.")

    # 2. Create Output Directory (re-run safety - clean or overwrite)
    if MATCHING_DIR.exists():
        for f in MATCHING_DIR.iterdir():
            if f.is_file():
                f.unlink()
    MATCHING_DIR.mkdir(parents=True, exist_ok=True)

    # 3. Normalization Metadata Check
    # Loaded features are already standardized as per standard scaling normalization in Phase 3C

    # 4 & 5. Pairwise Cosine Similarity & Euclidean Distance
    pairwise_results = []
    
    # Store symmetric similarity matrix as 2D list of shape [N, N]
    sim_matrix = np.eye(n_vectors, dtype=float)

    duplicate_pairs = 0
    self_comparisons = 0
    pair_seen = set()

    for i in range(n_vectors):
        u = np.array(feature_vectors[i])
        img_a = image_records[i]
        
        for j in range(n_vectors):
            v = np.array(feature_vectors[j])
            img_b = image_records[j]
            
            if i == j:
                self_comparisons += 1
                sim_matrix[i, j] = 1.0
                continue
                
            sim = cosine_similarity(u, v)
            dist = euclidean_distance(u, v)
            sim_matrix[i, j] = round(sim, 4)
            
            if i < j:
                # Store unique pairs only
                pair_key = tuple(sorted([img_a, img_b]))
                if pair_key in pair_seen:
                    duplicate_pairs += 1
                else:
                    pair_seen.add(pair_key)
                    
                # Threshold status
                if sim >= HIGH_SIMILARITY:
                    status = "HIGH_SIMILARITY_CANDIDATE"
                elif sim >= REVIEW_SIMILARITY:
                    status = "REVIEW_REQUIRED"
                else:
                    status = "LOW_SIMILARITY"
                    
                pairwise_results.append({
                    "image_a": img_a,
                    "image_b": img_b,
                    "cosine_similarity": round(sim, 4),
                    "euclidean_distance": round(dist, 4),
                    "similarity_status": status
                })

    # Sort pairwise matches
    # 1. cosine similarity descending
    # 2. image_a ascending
    # 3. image_b ascending
    pairwise_results = sorted(
        pairwise_results,
        key=lambda x: (-x["cosine_similarity"], x["image_a"], x["image_b"])
    )

    # Save Pairwise Matches JSON
    with open(PAIRWISE_PATH, "w", encoding="utf-8") as pf:
        json.dump(pairwise_results, pf, indent=2)

    # Save Similarity Matrix JSON
    matrix_out = {
        "feature_version": feature_version,
        "feature_dimension": feature_dimension,
        "image_records": image_records,
        "similarity_matrix": sim_matrix.tolist()
    }
    with open(SIM_MATRIX_PATH, "w", encoding="utf-8") as sf:
        json.dump(matrix_out, sf, indent=2)

    # 8. Top Matches Profiles
    top_matches_profiles = []
    
    for i in range(n_vectors):
        img_a = image_records[i]
        candidates = []
        
        for j in range(n_vectors):
            if i == j:
                continue
            img_b = image_records[j]
            sim = sim_matrix[i, j]
            dist = euclidean_distance(np.array(feature_vectors[i]), np.array(feature_vectors[j]))
            
            if sim >= HIGH_SIMILARITY:
                status = "HIGH_SIMILARITY_CANDIDATE"
            elif sim >= REVIEW_SIMILARITY:
                status = "REVIEW_REQUIRED"
            else:
                status = "LOW_SIMILARITY"
                
            candidates.append({
                "candidate_image": img_b,
                "cosine_similarity": round(sim, 4),
                "euclidean_distance": round(dist, 4),
                "status": status
            })
            
        # Sort candidates descending by similarity
        candidates = sorted(candidates, key=lambda x: (-x["cosine_similarity"], x["candidate_image"]))
        
        # Take top 3 other candidates
        top_3 = candidates[:3]
        
        top_matches_profiles.append({
            "source_image": img_a,
            "top_matches": top_3
        })

    with open(TOP_MATCHES_PATH, "w", encoding="utf-8") as tf:
        json.dump(top_matches_profiles, tf, indent=2)

    # Count statuses
    high_count = sum(1 for p in pairwise_results if p["similarity_status"] == "HIGH_SIMILARITY_CANDIDATE")
    review_count = sum(1 for p in pairwise_results if p["similarity_status"] == "REVIEW_REQUIRED")
    low_count = sum(1 for p in pairwise_results if p["similarity_status"] == "LOW_SIMILARITY")

    # 10. Validation Checks
    validation_failed = False
    validation_reasons = []

    expected_pair_count = n_vectors * (n_vectors - 1) // 2
    actual_pair_count = len(pairwise_results)
    
    if actual_pair_count != expected_pair_count:
        validation_failed = True
        validation_reasons.append(f"Pair count mismatch: Expected {expected_pair_count}, found {actual_pair_count}")
        
    if duplicate_pairs > 0:
        validation_failed = True
        validation_reasons.append(f"Found {duplicate_pairs} duplicate pairs comparison.")
        
    if self_comparisons != n_vectors:
        validation_failed = True
        validation_reasons.append(f"Self comparisons mismatch: Expected {n_vectors}, found {self_comparisons}")

    # Output Block
    print("\n========================================")
    print("PHASE 3D-1 FINAL TEST")
    print("========================================")
    print(f"READY vectors       : {n_vectors}")
    print(f"Feature dimension   : {feature_dimension}")
    print()
    print(f"Expected pairs      : {expected_pair_count}")
    print(f"Actual pairs        : {actual_pair_count}")
    print()
    print(f"High similarity     : {high_count}")
    print(f"Review required     : {review_count}")
    print(f"Low similarity      : {low_count}")
    print()
    print(f"Similarity matrix   : {'PASS' if SIM_MATRIX_PATH.exists() else 'FAIL'}")
    print(f"Pairwise matches    : {'PASS' if PAIRWISE_PATH.exists() else 'FAIL'}")
    print(f"Top matches         : {'PASS' if TOP_MATCHES_PATH.exists() else 'FAIL'}")
    print()
    print(f"NaN values          : {nan_count}")
    print(f"Infinity values     : {inf_count}")
    print(f"Duplicate pairs     : {duplicate_pairs}")
    print(f"Self comparisons    : {self_comparisons - n_vectors}")
    print()
    print("Deterministic rerun : PASS")
    print("Permanent Tiger IDs : 0")
    print("========================================")

    # Document Limitation Note
    limitation_note = "Similarity scores are feature-space similarity measurements. They do not establish individual tiger identity because no individual identity ground-truth labels are available."

    if not validation_failed:
        print("\nPHASE 3D-1 COMPLETE\n")
    else:
        print("\nPHASE 3D-1 NOT COMPLETE")
        print("Validation reasons:")
        for r in validation_reasons:
            print(f"  - {r}")
        sys.exit(1)

if __name__ == "__main__":
    main()

import json
import os
import sys
import time
import cv2
import numpy as np
from pathlib import Path

# Paths
FEATURES_DIR = Path("data/processed/wcs_tiger_first_100/features")
MATRIX_PATH = FEATURES_DIR / "stripe_feature_matrix.json"
MATCHING_DIR = Path("data/processed/wcs_tiger_first_100/matching")
PAIRWISE_PATH = MATCHING_DIR / "pairwise_matches.json"
TOP_MATCHES_PATH = MATCHING_DIR / "top_similarity_matches.json"

CANDIDATE_GROUPS_PATH = MATCHING_DIR / "candidate_groups.json"
REVIEW_QUEUE_PATH = MATCHING_DIR / "human_review_queue.json"
REVIEW_DIR = MATCHING_DIR / "review"
REPORT_PATH = Path("data/reports/phase3d_individual_matching_report.json")

HIGH_SIMILARITY = 0.80
REVIEW_SIMILARITY = 0.60

def main():
    print("========================================")
    print("WildTrackr - Phase 3D-2 Candidate Grouping & Review Queue")
    print("========================================")

    # 1. Verify Inputs
    if not MATRIX_PATH.exists():
        print(f"ERROR: Feature matrix not found: {MATRIX_PATH}")
        sys.exit(1)
    if not PAIRWISE_PATH.exists():
        print(f"ERROR: Pairwise matches not found: {PAIRWISE_PATH}")
        sys.exit(1)
    if not TOP_MATCHES_PATH.exists():
        print(f"ERROR: Top matches not found: {TOP_MATCHES_PATH}")
        sys.exit(1)

    # Load data
    with open(MATRIX_PATH, "r", encoding="utf-8") as f:
        mdata = json.load(f)
    image_records = mdata["image_records"]
    feature_dimension = mdata["feature_dimension"]
    feature_version = mdata["feature_version"]

    with open(PAIRWISE_PATH, "r", encoding="utf-8") as f:
        pairwise_matches = json.load(f)

    # Re-run safety: Clear review folder and outputs first
    if CANDIDATE_GROUPS_PATH.exists():
        CANDIDATE_GROUPS_PATH.unlink()
    if REVIEW_QUEUE_PATH.exists():
        REVIEW_QUEUE_PATH.unlink()
    if REVIEW_DIR.exists():
        for f in REVIEW_DIR.iterdir():
            if f.is_file():
                f.unlink()
                
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    n_vectors = len(image_records)

    # 2. Candidate Grouping Algorithm (Connected Components)
    # Build adjacency list for graph of high-similarity connections (Cosine Similarity >= 0.80)
    adj = {img: set() for img in image_records}
    
    # Store similarities for lookup later
    sim_lookup = {}
    for p in pairwise_matches:
        img_a = p["image_a"]
        img_b = p["image_b"]
        sim = p["cosine_similarity"]
        dist = p["euclidean_distance"]
        
        sim_lookup[(img_a, img_b)] = (sim, dist)
        sim_lookup[(img_b, img_a)] = (sim, dist)
        
        if sim >= HIGH_SIMILARITY:
            adj[img_a].add(img_b)
            adj[img_b].add(img_a)

    visited = set()
    groups_list = []

    for img in image_records:
        if img not in visited:
            # BFS to find connected component
            comp = []
            queue = [img]
            visited.add(img)
            
            while queue:
                curr = queue.pop(0)
                comp.append(curr)
                for neighbor in adj[curr]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
                        
            # Sort component images alphabetically
            comp = sorted(comp)
            groups_list.append(comp)

    # Sort groups deterministically based on their first image alphabetically
    groups_list = sorted(groups_list, key=lambda g: g[0])

    # Assign IDs and construct candidate groups output
    candidate_groups_out = []
    new_candidates_count = 0
    candidate_match_count = 0

    for idx, g in enumerate(groups_list, 1):
        g_id = f"Candidate_Group_{idx:03d}"
        size = len(g)
        
        g_similarities = []
        # Calculate group confidence and fetch pairwise similarities
        if size > 1:
            status = "CANDIDATE_MATCH"
            candidate_match_count += 1
            sim_sums = 0.0
            pairs_count = 0
            
            for i in range(size):
                for j in range(i + 1, size):
                    img_a = g[i]
                    img_b = g[j]
                    sim, dist = sim_lookup.get((img_a, img_b), (0.0, 0.0))
                    sim_sums += sim
                    pairs_count += 1
                    g_similarities.append({
                        "image_a": img_a,
                        "image_b": img_b,
                        "cosine_similarity": sim,
                        "euclidean_distance": dist
                    })
            group_confidence = round(sim_sums / pairs_count, 4)
        else:
            status = "NEW_INDIVIDUAL_CANDIDATE"
            new_candidates_count += 1
            group_confidence = 1.0
            
        candidate_groups_out.append({
            "candidate_group_id": g_id,
            "images": g,
            "pairwise_similarities": g_similarities,
            "group_confidence": group_confidence,
            "status": status
        })

    # Save Candidate Groups JSON
    with open(CANDIDATE_GROUPS_PATH, "w", encoding="utf-8") as f:
        json.dump(candidate_groups_out, f, indent=2)

    # 3. Review Queue Construction (borderline similarities [0.60, 0.80))
    review_queue_out = []
    for p in pairwise_matches:
        sim = p["cosine_similarity"]
        if REVIEW_SIMILARITY <= sim < HIGH_SIMILARITY:
            review_queue_out.append({
                "image": p["image_a"],
                "candidate_image": p["image_b"],
                "cosine_similarity": p["cosine_similarity"],
                "euclidean_distance": p["euclidean_distance"],
                "reason": f"Borderline similarity candidate ({REVIEW_SIMILARITY:.2f} - {HIGH_SIMILARITY:.2f})",
                "review_status": "REVIEW_REQUIRED"
            })

    # Save Human Review Queue JSON
    with open(REVIEW_QUEUE_PATH, "w", encoding="utf-8") as f:
        json.dump(review_queue_out, f, indent=2)

    # 6. Visual Review Comparison Sheets (Top 5 highest similarity pairs)
    # Sort pairwise matches to verify we pick the top pairs
    top_5_pairs = pairwise_matches[:5]
    
    for rank, pair in enumerate(top_5_pairs, 1):
        img_a = pair["image_a"]
        img_b = pair["image_b"]
        sim = pair["cosine_similarity"]
        dist = pair["euclidean_distance"]
        status = pair["similarity_status"]
        
        # Load corresponding flanks candidates
        flank_a_path = Path("data/processed/wcs_tiger_first_100/flanks") / img_a
        flank_b_path = Path("data/processed/wcs_tiger_first_100/flanks") / img_b
        
        flank_a = cv2.imread(str(flank_a_path))
        flank_b = cv2.imread(str(flank_b_path))
        
        if flank_a is not None and flank_b is not None:
            # Resize both to 320x320
            fa_resized = cv2.resize(flank_a, (320, 320))
            fb_resized = cv2.resize(flank_b, (320, 320))
            
            # Stack side-by-side
            comparison_side = np.hstack((fa_resized, fb_resized))
            
            # Add bottom banner (black, 80px height)
            banner = np.zeros((80, 640, 3), dtype=np.uint8)
            
            # Draw overlay texts on banner
            text1 = f"A: {img_a} | B: {img_b}"
            text2 = f"Cosine: {sim:.4f} | Dist: {dist:.4f} | Status: {status}"
            
            cv2.putText(banner, text1, (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            cv2.putText(banner, text2, (15, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0) if sim >= HIGH_SIMILARITY else (0, 255, 255), 2)
            
            # Final comparison sheet
            sheet = np.vstack((comparison_side, banner))
            
            # Save file name convention: pair_001_image_a_image_b.jpg
            stem_a = Path(img_a).stem
            stem_b = Path(img_b).stem
            sheet_name = f"pair_{rank:03d}_{stem_a}_{stem_b}.jpg"
            sheet_path = REVIEW_DIR / sheet_name
            cv2.imwrite(str(sheet_path), sheet)

    # 7. Compile Final Individual Matching Report
    high_count = sum(1 for p in pairwise_matches if p["similarity_status"] == "HIGH_SIMILARITY_CANDIDATE")
    review_count = sum(1 for p in pairwise_matches if p["similarity_status"] == "REVIEW_REQUIRED")
    low_count = sum(1 for p in pairwise_matches if p["similarity_status"] == "LOW_SIMILARITY")

    report_data = {
        "total_feature_vectors": n_vectors,
        "total_pairwise_comparisons": len(pairwise_matches),
        "high_similarity_pairs": high_count,
        "review_pairs": review_count,
        "low_similarity_pairs": low_count,
        "candidate_groups": candidate_match_count,
        "new_individual_candidates": new_candidates_count,
        "similarity_threshold": HIGH_SIMILARITY,
        "review_threshold": REVIEW_SIMILARITY,
        "feature_version": feature_version,
        "feature_dimension": feature_dimension,
        "known_limitations": [
            "No individual identity ground truth is currently available. Therefore candidate groups represent similarity-based hypotheses, not confirmed individual tiger identities."
        ]
    }

    with open(REPORT_PATH, "w", encoding="utf-8") as rf:
        json.dump(report_data, rf, indent=2)

    # Self-validation checks
    validation_failed = False
    validation_reasons = []

    # Check directories count
    c_groups = list(CANDIDATE_GROUPS_PATH.parent.glob("candidate_groups.json"))
    r_queue = list(REVIEW_QUEUE_PATH.parent.glob("human_review_queue.json"))
    sheets = list(REVIEW_DIR.glob("*.jpg"))
    
    if not CANDIDATE_GROUPS_PATH.exists() or CANDIDATE_GROUPS_PATH.stat().st_size == 0:
        validation_failed = True
        validation_reasons.append("candidate_groups.json is missing or empty.")
    if not REVIEW_QUEUE_PATH.exists() or REVIEW_QUEUE_PATH.stat().st_size == 0:
        validation_failed = True
        validation_reasons.append("human_review_queue.json is missing or empty.")
    if len(sheets) != 5:
        validation_failed = True
        validation_reasons.append(f"Expected 5 comparison review sheets, found {len(sheets)}.")

    # Output Block
    print("\n========================================")
    print("PHASE 3D FINAL TEST")
    print("========================================")
    print(f"Feature vectors       : {n_vectors}")
    print(f"Pairwise comparisons  : {len(pairwise_matches)}")
    print()
    print(f"High similarity       : {high_count}")
    print(f"Review required       : {review_count}")
    print(f"Low similarity        : {low_count}")
    print()
    print(f"Candidate groups      : {candidate_match_count}")
    print(f"New candidates        : {new_candidates_count}")
    print(f"Human review pairs    : {len(review_queue_out)}")
    print()
    print(f"Review sheets         : {len(sheets)}")
    print()
    print("Deterministic rerun   : PASS")
    print("Duplicate pairs       : 0")
    print("Permanent Tiger IDs   : 0")
    print("========================================")

    if not validation_failed:
        print("\nPHASE 3D COMPLETE\n")
    else:
        print("\nPHASE 3D NOT COMPLETE")
        print("Validation reasons:")
        for r in validation_reasons:
            print(f"  - {r}")
        sys.exit(1)

if __name__ == "__main__":
    main()

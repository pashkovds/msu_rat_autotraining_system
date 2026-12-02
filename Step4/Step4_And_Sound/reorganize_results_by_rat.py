#!/usr/bin/env python3
"""
Grouping existing result JSON files by rat into per-rat folders.

Rules:
- Works inside ./results relative to this script.
- For every .json file under results (any nested):
  - Extracts rat ID from filename: substring after 'rat' to the next '_' (without suffixes such as cam2/cam4.).
  - Moves file into results/<rat_id>/, keeping original filename.

Examples:
- Grishchenko_ratKK3_20260304_143753.json -> results/KK3/Grishchenko_ratKK3_20260304_143753.json
- Researcher_rat-example_cam2_YYYYMMDD_HHMMSS.json -> results/rat-example/...

Script can be run multiple times; duplicate files are skipped.
"""

import os
import shutil


def extract_rat_id(filename: str) -> str | None:
    name = os.path.basename(filename)
    if "rat" not in name:
        return None
    prefix, after = name.split("rat", 1)
    if "_" not in after:
        return None
    token = after.split("_", 1)[0]
    # trim possible suffixes form cam2, cam4 i t.p.
    if "cam" in token:
        token = token.split("cam", 1)[0]
    return token or None


def main() -> None:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    results_root = os.path.join(script_dir, "results")

    if not os.path.isdir(results_root):
        print(f"results dir not found: {results_root}")
        return

    moved = 0
    skipped = 0

    for root, dirs, files in os.walk(results_root):
        for fname in files:
            if not fname.endswith(".json"):
                continue
            full_path = os.path.join(root, fname)

            rat_id = extract_rat_id(fname)
            if not rat_id:
                print(f"[SKIP] Cannot extract rat id from filename: {fname}")
                skipped += 1
                continue

            # Target folder is always in root results
            target_dir = os.path.join(results_root, rat_id)
            os.makedirs(target_dir, exist_ok=True)
            target_path = os.path.join(target_dir, fname)

            # If file is already in destination, skip
            if os.path.abspath(full_path) == os.path.abspath(target_path):
                continue

            # If target file already exists — also skip to avoid data loss
            if os.path.exists(target_path):
                print(f"[SKIP] Target already exists, not overwriting: {target_path}")
                skipped += 1
                continue

            print(f"[MOVE] {full_path} -> {target_path}")
            shutil.move(full_path, target_path)
            moved += 1

    print(f"Done. Moved: {moved}, skipped: {skipped}")


if __name__ == "__main__":
    main()


#!/usr/bin/env python3
"""
Generate a 3000-sample balanced mixed dataset for StructEval-T hard SFT.
Target Distribution (Equal 20% split):
- YAML (20% = 600)
- TOML (20% = 600)
- XML (20% = 600)
- JSON (20% = 600)
- CSV (20% = 600)

Usage:
  python -m tools.generate_3k_mix --out dataset/synthetic_3k_mix.jsonl
"""
import argparse
import json
import random
import os
from typing import List, Dict, Any

# Import builders
from tools.generate_hard_structured_data import (
    build_json_to_xml,
    build_xml_to_yaml,
    build_text_to_toml,
    build_text_to_yaml,
)
from tools.generate_bench_align_packs import build_samples as build_bench_samples

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dataset/synthetic_3k_mix.jsonl")
    ap.add_argument("--seed", type=int, default=12345)
    args = ap.parse_args()

    random.seed(args.seed)
    rows: List[Dict[str, Any]] = []

    print("Generating YAML samples (Target: 600)...")
    # Hard Generators
    rows.extend(build_xml_to_yaml(200)) # 200
    rows.extend(build_text_to_yaml(200)) # 200
    # Bench Generators
    rows.extend(build_bench_samples({
        "json_to_yaml": 100,
        "csv_to_yaml": 50,
        "toml_to_yaml": 50,
    }))

    print("Generating TOML samples (Target: 600)...")
    # Hard Generators
    rows.extend(build_text_to_toml(600))

    print("Generating XML samples (Target: 600)...")
    # Hard Generators
    rows.extend(build_json_to_xml(300))
    # Bench Generators
    rows.extend(build_bench_samples({
        "csv_to_xml": 300
    }))

    print("Generating JSON samples (Target: 600)...")
    # Bench Generators
    rows.extend(build_bench_samples({
        "text_to_json": 120,
        "csv_to_json": 120,
        "xml_to_json": 120,
        "yaml_to_json": 120,
        "toml_to_json": 120,
    }))

    print("Generating CSV samples (Target: 600)...")
    # Bench Generators
    rows.extend(build_bench_samples({
        "text_to_csv": 150,
        "json_to_csv": 150,
        "xml_to_csv": 150,
        "yaml_to_csv": 150,
    }))

    # Shuffle
    random.shuffle(rows)

    # Output
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    
    print(f"Done. Wrote {len(rows)} samples to {args.out}")

    # Stats
    counts = {}
    for r in rows:
        sub = r.get("subcategory", "unknown")
        counts[sub] = counts.get(sub, 0) + 1
    
    print("\n--- Distribution Report ---")
    for k in sorted(counts.keys()):
        print(f"{k}: {counts[k]}")

if __name__ == "__main__":
    main()

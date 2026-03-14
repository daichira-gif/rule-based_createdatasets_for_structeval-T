#!/usr/bin/env python3
"""
Generate a 5000-sample mixed dataset for StructEval-T hard SFT.
Target Distribution:
- YAML (30% = 1500)
- TOML (30% = 1500)
- XML (20% = 1000)
- JSON (10% = 500)
- CSV (10% = 500)

Usage:
  python -m tools.generate_5k_mix --out dataset/synthetic_5k_mix.jsonl
"""
import argparse
import json
import random
from typing import List, Dict, Any

# Import builders from existing tools
from tools.generate_hard_structured_data import (
    build_json_to_xml,
    build_xml_to_yaml,
    build_text_to_toml,
    build_text_to_yaml,
)
from tools.generate_bench_align_packs import build_samples as build_bench_samples

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dataset/synthetic_5k_mix.jsonl")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    random.seed(args.seed)

    rows: List[Dict[str, Any]] = []

    print("Generating YAML samples (Target: 1500)...")
    # 1. YAML Group (1500)
    # xml_to_yaml (400) - Using Hard Generator
    rows.extend(build_xml_to_yaml(400))
    # text_to_yaml (400) - Using Hard Generator
    rows.extend(build_text_to_yaml(400))
    # Others from Bench Generator
    rows.extend(build_bench_samples({
        "json_to_yaml": 300,
        "csv_to_yaml": 200,
        "toml_to_yaml": 200,
    }))

    print("Generating TOML samples (Target: 1500)...")
    # 2. TOML Group (1500)
    # text_to_toml (1500) - Using Hard Generator
    rows.extend(build_text_to_toml(1500))

    print("Generating XML samples (Target: 1000)...")
    # 3. XML Group (1000)
    # json_to_xml (500) - Using Hard Generator
    rows.extend(build_json_to_xml(500))
    # csv_to_xml (500) - Using Bench Generator
    rows.extend(build_bench_samples({
        "csv_to_xml": 500
    }))

    print("Generating JSON samples (Target: 500)...")
    # 4. JSON Group (500)
    rows.extend(build_bench_samples({
        "text_to_json": 100,
        "csv_to_json": 100,
        "xml_to_json": 100,
        "yaml_to_json": 100,
        "toml_to_json": 100,
    }))

    print("Generating CSV samples (Target: 500)...")
    # 5. CSV Group (500)
    rows.extend(build_bench_samples({
        "text_to_csv": 125,
        "json_to_csv": 125,
        "xml_to_csv": 125,
        "yaml_to_csv": 125,
    }))

    # Shuffle all rows
    random.shuffle(rows)

    # Write output
    import os
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    
    print(f"Done. Wrote {len(rows)} samples to {args.out}")

    # Quick verification stats
    counts = {}
    for r in rows:
        sub = r.get("subcategory", "unknown")
        counts[sub] = counts.get(sub, 0) + 1
    
    print("\n--- Distribution Report ---")
    for k in sorted(counts.keys()):
        print(f"{k}: {counts[k]}")

if __name__ == "__main__":
    main()

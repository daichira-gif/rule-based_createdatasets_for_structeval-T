#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Prepare and upload a fully synthetic StructEval‑T hard SFT dataset to Hugging Face.

What it does
- Optionally generates hard samples via generate_hard_structured_data.py
- Splits by subcategory into separate JSONL files
- Writes README (dataset card) and LICENSE (Apache‑2.0)
- Uploads as a HF dataset repository (repo_type="dataset")

Usage (example)
  python StructEvalT/tools/prepare_and_upload_hard_dataset.py \
    --repo_id your-username/structevalt-hard-sft-20260107 \
    --work_dir ./_hf_sft_hard_20260107 \
    --generate 1 \
    --n_json_to_xml 1000 --n_xml_to_yaml 1000 --n_text_to_toml 1000 --n_text_to_yaml 1000 \
    --require_validators 1

Notes
- Requires: huggingface_hub, PyYAML, tomli(tomllib on 3.11+)
- Set HF token via env: HUGGINGFACEHUB_API_TOKEN or login() prompt will show
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Dict, List


APACHE2_TEXT = """Apache License
Version 2.0, January 2004
http://www.apache.org/licenses/

TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION

1. Definitions.
"License" shall mean the terms and conditions for use, reproduction, and distribution as defined by Sections 1 through 9 of this document.
"Licensor" shall mean the copyright owner or entity authorized by the copyright owner that is granting the License.
"Legal Entity" shall mean the union of the acting entity and all other entities that control, are controlled by, or are under common control with that entity.
"""


README_BODY = """
# StructEval‑T Hard SFT Dataset (Fully Synthetic)

This dataset provides fully synthetic, structure‑focused SFT data targeting the weakest StructEval‑T tasks:

- JSON → XML (deep nesting, lists, mixed types)  
- XML → YAML (strict tag name preservation, order/nesting)  
- Text → TOML (extraction to dotted tables and arrays‑of‑tables)  
- Text → YAML (extraction with nested keys)

All samples are generated from random seeds only (no external datasets). Assistant outputs are deterministically serialized and strictly validated (PyYAML + tomli/tomllib).

## Why (Design Goal)

Recent evaluations showed drops mainly in:
- JSON → XML, XML → YAML, Text → TOML, Text → YAML

The dataset directly reinforces these tasks with:
- Deeply nested structures + arrays + mixed scalar types  
- Strict constraints in prompts (no XML attributes; preserve tag names/casing; requested attributes only for extraction)  
- Validators required by default to ensure syntax validity (YAML/TOML)

## Contents

Files are split by subcategory:
- `sft_hard_json_to_xml.jsonl`
- `sft_hard_xml_to_yaml.jsonl`
- `sft_hard_text_to_toml.jsonl`
- `sft_hard_text_to_yaml.jsonl`

Each line is a `messages` sample compatible with `tokenizer.apply_chat_template()`.

## Recommended Usage

- Mix this dataset at 10–15% with your HF v5.2+v5.3 corpus.  
- Upsample coefficients (example):
  - json_to_xml: 2.0, xml_to_yaml: 1.8, text_to_toml: 2.0, text_to_yaml: 1.8, text_to_xml: 1.6
- QLoRA continued fine‑tuning (Unsloth) with a low LR (e.g., 5e‑6, 1 epoch)

### Minimal Training Sketch (Unsloth + TRL)

1) Load base and LoRA (4‑bit): Qwen/Qwen3‑4B‑Instruct‑2507  
2) Load HF datasets (v5.2+v5.3), then merge 10–15% of this dataset  
3) Assistant‑only loss with prefix masking  
4) Train with LR 5e‑6, 1 epoch, cosine schedule

## Loading

Python (datasets):
```python
from datasets import load_dataset
ds_json2xml = load_dataset("{repo_id}", data_files=["sft_hard_json_to_xml.jsonl"], split="train")
```

## License

- License: Apache‑2.0  
- This dataset is fully synthetic; no third‑party datasets are embedded.

## Acknowledgements

- QLoRA/Unsloth & Transformers/PEFT ecosystem
- StructEval benchmark inspiration
"""


def run_generator(out_path: Path, n_json_to_xml: int, n_xml_to_yaml: int, n_text_to_toml: int, n_text_to_yaml: int, require_validators: int) -> None:
    import subprocess, sys
    cmd = [
        sys.executable,
        str(Path(__file__).with_name("generate_hard_structured_data.py")),
        "--out", str(out_path),
        "--n_json_to_xml", str(n_json_to_xml),
        "--n_xml_to_yaml", str(n_xml_to_yaml),
        "--n_text_to_toml", str(n_text_to_toml),
        "--n_text_to_yaml", str(n_text_to_yaml),
        "--require_validators", str(require_validators),
    ]
    subprocess.check_call(cmd)


def split_by_subcategory(src_jsonl: Path, dst_dir: Path) -> Dict[str, Path]:
    dst_dir.mkdir(parents=True, exist_ok=True)
    outs: Dict[str, List[str]] = {
        "json_to_xml": [],
        "xml_to_yaml": [],
        "text_to_toml": [],
        "text_to_yaml": [],
    }
    with src_jsonl.open("r", encoding="utf-8") as f:
        for ln in f:
            if not ln.strip():
                continue
            try:
                obj = json.loads(ln)
            except Exception:
                continue
            sub = obj.get("subcategory", "")
            if sub in outs:
                outs[sub].append(ln.rstrip("\n"))

    paths: Dict[str, Path] = {}
    for sub, lines in outs.items():
        if not lines:
            continue
        name = {
            "json_to_xml": "sft_hard_json_to_xml.jsonl",
            "xml_to_yaml": "sft_hard_xml_to_yaml.jsonl",
            "text_to_toml": "sft_hard_text_to_toml.jsonl",
            "text_to_yaml": "sft_hard_text_to_yaml.jsonl",
        }[sub]
        p = dst_dir / name
        with p.open("w", encoding="utf-8") as w:
            for ln in lines:
                w.write(ln + "\n")
        paths[sub] = p
    return paths


def write_readme(dst_dir: Path, repo_id: str) -> None:
    content = README_BODY.format(repo_id=repo_id)
    (dst_dir / "README.md").write_text(content, encoding="utf-8")


def write_license(dst_dir: Path) -> None:
    (dst_dir / "LICENSE").write_text(APACHE2_TEXT, encoding="utf-8")


def upload_to_hf(dst_dir: Path, repo_id: str, private: bool = False) -> None:
    from huggingface_hub import HfApi, create_repo
    api = HfApi()
    create_repo(repo_id=repo_id, repo_type="dataset", private=private, exist_ok=True)
    api.upload_folder(folder_path=str(dst_dir), repo_id=repo_id, repo_type="dataset", commit_message="Add StructEval‑T hard synthetic SFT dataset")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--repo_id", required=True, help="HF dataset repo id, e.g., username/structevalt-hard-sft-20260107")
    p.add_argument("--work_dir", default="./_hf_sft_hard_pack")
    p.add_argument("--generate", type=int, default=1)
    p.add_argument("--source_jsonl", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "outputs", "dummy_structured_sft_hard.jsonl"))
    p.add_argument("--n_json_to_xml", type=int, default=1000)
    p.add_argument("--n_xml_to_yaml", type=int, default=1000)
    p.add_argument("--n_text_to_toml", type=int, default=1000)
    p.add_argument("--n_text_to_yaml", type=int, default=1000)
    p.add_argument("--require_validators", type=int, default=1)
    p.add_argument("--private", type=int, default=0)
    return p.parse_args()


def main() -> None:
    args = parse_args()
    work = Path(args.work_dir)
    pack_dir = work / "data"
    work.mkdir(parents=True, exist_ok=True)

    src = Path(args.source_jsonl)
    if args.generate:
        run_generator(
            out_path=src,
            n_json_to_xml=args.n_json_to_xml,
            n_xml_to_yaml=args.n_xml_to_yaml,
            n_text_to_toml=args.n_text_to_toml,
            n_text_to_yaml=args.n_text_to_yaml,
            require_validators=args.require_validators,
        )

    # Split by subcategory
    paths = split_by_subcategory(src, pack_dir)
    if not paths:
        raise RuntimeError("No files were produced during split; check source JSONL.")

    # Write dataset card and license
    write_readme(work, args.repo_id)
    write_license(work)

    # Upload
    try:
        upload_to_hf(work, args.repo_id, private=bool(args.private))
        print(f"✅ Uploaded to https://huggingface.co/datasets/{args.repo_id}")
    except Exception as e:
        print("[WARN] Upload failed. You can manually upload this folder:", work)
        print("Reason:", repr(e))


if __name__ == "__main__":
    main()


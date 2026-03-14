#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Optional

from huggingface_hub import HfApi, create_repo


def upload(repo_id: str, private: bool = False) -> None:
    here = Path(__file__).resolve()
    base = here.parents[1]  # structured-5k-mix-sft/
    data_path = base / "outputs" / "5k_mix.jsonl"
    readme_path = base / "README.md"

    if not data_path.exists():
        raise FileNotFoundError(f"Data file not found: {data_path}")
    if not readme_path.exists():
        raise FileNotFoundError(f"README not found: {readme_path}")

    api = HfApi()
    create_repo(repo_id=repo_id, repo_type="dataset", private=private, exist_ok=True)

    # Upload data
    api.upload_file(
        path_or_fileobj=str(data_path),
        path_in_repo="data/train.jsonl",
        repo_id=repo_id,
        repo_type="dataset",
    )

    # Upload dataset card
    api.upload_file(
        path_or_fileobj=str(readme_path),
        path_in_repo="README.md",
        repo_id=repo_id,
        repo_type="dataset",
    )

    print(f"✅ Uploaded to https://huggingface.co/datasets/{repo_id}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--repo_id", required=True, help="HF dataset repo id, e.g., username/structured-5k-mix-sft")
    p.add_argument("--private", type=int, default=0)
    args = p.parse_args()
    upload(args.repo_id, private=bool(args.private))


if __name__ == "__main__":
    main()


from huggingface_hub import HfApi, create_repo
import os

def generate_readme(format_name, count):
    title = f"StructEval-T SFT v2 - Full {format_name.upper()}"
    readme = f"""---
license: mit
task_categories:
- text-generation
language:
- en
- ja
tags:
- sft
- structeval
- {format_name.lower()}
- structured-data
- formatted-output
size_categories:
- 1K<n<10K
---

# {title}

This dataset is the **full**, refined, format-specific subset for **StructEval-T**, focusing exclusively on strictly validated **{format_name.upper()}** transformations.

## Key Features
- **Total Samples**: {count:,}
- **Verified Quality**: 100% strictly validated using AST/parsers (e.g. `json.loads`, `xml.etree.ElementTree`, `yaml.safe_load`). Only samples that successfully parse as valid {format_name.upper()} without errors are included.
- **Source**: This is a split from the unified `structeval-t-sft-v2` dataset.

## Format
standard ChatML (role: user/assistant).
Assistant outputs contain the cleanly extracted {format_name.upper()} structure.
"""
    return readme

def upload_full_splits():
    api = HfApi()
    base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "split_sft_full")
    formats = ["json", "xml", "csv", "toml", "yaml"]
    
    # New repository naming convention
    base_repo_name = "daichira/structeval-t-sft-v2"
    
    counts = {
        "json": 3059,
        "xml": 4503,
        "csv": 2104,
        "toml": 3635,
        "yaml": 5628
    }

    if not os.path.exists(base_dir):
        print(f"Error: {base_dir} not found.")
        return

    for fmt in formats:
        local_file = os.path.join(base_dir, f"{fmt}_full.jsonl")
        repo_id = f"{base_repo_name}-{fmt}"
        
        if not os.path.exists(local_file):
            print(f"Skipping {fmt}: File not found at {local_file}")
            continue
            
        print(f"\n--- Uploading Full {fmt.upper()} to {repo_id} ---")
        
        print(f"Creating repo {repo_id}...")
        create_repo(repo_id, repo_type="dataset", exist_ok=True)
        
        # データアップロード
        print(f"Uploading data/train.jsonl...")
        api.upload_file(
            path_or_fileobj=local_file,
            path_in_repo="data/train.jsonl",
            repo_id=repo_id,
            repo_type="dataset",
        )
        
        # README作成とアップロード
        print(f"Uploading README.md...")
        readme_content = generate_readme(fmt, counts[fmt])
        temp_readme = f"TEMP_README_FULL_{fmt}.md"
        
        with open(temp_readme, "w", encoding="utf-8") as f:
            f.write(readme_content)
            
        api.upload_file(
            path_or_fileobj=temp_readme,
            path_in_repo="README.md",
            repo_id=repo_id,
            repo_type="dataset",
        )
        
        os.remove(temp_readme)
        print(f"Format {fmt.upper()} completed: https://huggingface.co/datasets/{repo_id}")

if __name__ == "__main__":
    upload_full_splits()

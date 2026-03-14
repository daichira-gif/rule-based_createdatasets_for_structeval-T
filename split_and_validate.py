import json
import os
import re
import ast
import csv
import io
import xml.etree.ElementTree as ET
import toml
import yaml

def extract_code_block(content):
    if "Output:" in content:
        content = content.split("Output:")[-1].strip()
        
    code_block_pattern = re.compile(r"```(?:\w+)?\s*(.*?)```", re.DOTALL)
    match = code_block_pattern.search(content)
    if match:
        content = match.group(1).strip()
    return content.strip()

def is_strict_json(content):
    try:
        # JSONとしてパースできるか
        json.loads(content)
        return True
    except:
        return False

def is_strict_xml(content):
    try:
        # XMLとしてパースできるか
        ET.fromstring(content)
        # 最低限タグが含まれているか
        return "<" in content and ">" in content
    except:
        return False

def is_strict_csv(content):
    try:
        lines = content.strip().split('\n')
        if len(lines) < 2: # ヘッダとデータ行が必要
            return False
            
        f = io.StringIO(content)
        reader = csv.reader(f)
        header = next(reader)
        if not header: return False
        
        # すべての行が同じ列数か確認
        num_cols = len(header)
        data_count = 0
        for row in reader:
            if not row: continue
            if len(row) != num_cols:
                return False
            data_count += 1
            
        return data_count > 0
    except:
        return False

def is_strict_toml(content):
    try:
        # TOMLとしてパースできるか
        parsed = toml.loads(content)
        # 中身が空でないか
        return len(parsed) > 0
    except:
        return False

def is_strict_yaml(content):
    try:
        # YAMLとしてパースできるか
        parsed = yaml.safe_load(content)
        # パース結果が辞書かリストになるはず（単なる文字列は弾く）
        return isinstance(parsed, (dict, list)) and len(parsed) > 0
    except:
        return False

VALIDATORS = {
    "C_JSON": is_strict_json,
    "C_XML": is_strict_xml,
    "C_CSV": is_strict_csv,
    "C_TOML": is_strict_toml,
    "C_YAML": is_strict_yaml
}

def split_and_validate_full(input_file, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    
    # カテゴリごとの出力ファイルハンドラ
    out_files = {
        name: open(os.path.join(output_dir, f"{name.lower()[2:]}_full.jsonl"), 'w', encoding='utf-8')
        for name in VALIDATORS.keys()
    }
    
    counts = {name: 0 for name in VALIDATORS.keys()}
    total_processed = 0
    
    print(f"Reading {input_file} (Full processing)...")
    with open(input_file, 'r', encoding='utf-8') as f:
        for line in f:
            item = json.loads(line)
            cat = item.get("category")
            
            if cat not in VALIDATORS:
                continue

            # Assistant contentの抽出
            assistant = ""
            for m in item['messages']:
                if m['role'] == 'assistant':
                    assistant = m['content']
                    break
            
            code = extract_code_block(assistant)
            
            # 厳密なバリデーション
            is_valid = VALIDATORS[cat](code)
            
            if is_valid:
                out_files[cat].write(json.dumps(item, ensure_ascii=False) + '\n')
                counts[cat] += 1
            
            total_processed += 1
            if total_processed % 5000 == 0:
                print(f"Processed {total_processed} items. Current valid counts: {counts}")

    print("\n--- Final Full Counts ---")
    for cat, count in counts.items():
        print(f"{cat}: {count} samples")
        
    for f in out_files.values():
        f.close()
        
    print(f"Full split datasets generated in {output_dir}")

if __name__ == "__main__":
    input_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sft_tagged_dataset_v2.jsonl")
    output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "split_sft_full")
    
    split_and_validate_full(input_file, output_dir)

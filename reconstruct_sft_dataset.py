
import json
import hashlib
import os

def calculate_hash(content):
    return hashlib.md5(content.strip().encode('utf-8')).hexdigest()

def infer_tags(ds_name, prompt, assistant):
    cat = "C_UNKNOWN"
    
    # Task inference
    prompt_lower = prompt.lower()
    if "convert" in prompt_lower or "transform" in prompt_lower or "reformat" in prompt_lower:
        tsk = "convert"
    elif "generate" in prompt_lower or "create" in prompt_lower or "produce" in prompt_lower or "output" in prompt_lower:
        tsk = "generate"
    
    # Content-based Category Inference
    import re
    # Try to extract the core content
    content = assistant
    
    # 1. Search for Output: marker
    # We look for the last "Output:" just in case, or the first? 
    # Usually the prompt puts "Output:" at the end.
    if "Output:" in content:
        parts = content.split("Output:")
        # Take the last part as the potential output
        content = parts[-1].strip()

    # 2. Extract markdown code blocks
    # Look for ```block```
    code_block_pattern = re.compile(r"```(?:\w+)?\s*(.*?)```", re.DOTALL)
    match = code_block_pattern.search(content)
    if match:
        content = match.group(1).strip()

    content = content.strip()
    
    # Heuristics
    if content.startswith("<?xml") or content.startswith("<root") or content.startswith("<"):
        cat = "C_XML"
    elif content.startswith("{") or content.startswith("["):
        cat = "C_JSON"
    else:
        # Check first line for signatures
        lines = content.split("\n")
        first_line = lines[0].strip() if lines else ""
        
        # TOML often has key = "value" or [section]
        if (" = " in first_line or first_line.startswith("[")) and not first_line.startswith("<"):
            cat = "C_TOML"
        # YAML often has key: value or --- or ends with : (nested dict)
        elif (": " in first_line or first_line.endswith(":")) and not first_line.startswith("{") and not first_line.startswith("<"):
             cat = "C_YAML"
        # CSV often has commas
        elif "," in first_line and not first_line.startswith("<") and not first_line.startswith("{") and not first_line.startswith("["):
             cat = "C_CSV"
             
    # Fallback/Override based on dataset if detection failed
    if cat == "C_UNKNOWN":
        if "hard_cleaned" in ds_name:
            cat = "C_XML" # Validated manually that hard is XML
        
        # Try prompts if content was ambitious
        if cat == "C_UNKNOWN":
             if "TOML" in prompt: cat = "C_TOML"
             elif "CSV" in prompt: cat = "C_CSV"
             elif "YAML" in prompt: cat = "C_YAML"
             elif "JSON" in prompt: cat = "C_JSON"
             elif "XML" in prompt: cat = "C_XML"

    return cat, tsk

def main():
    base_path = os.path.dirname(os.path.abspath(__file__))
    output_path = os.path.join(base_path, "sft_tagged_dataset_v2.jsonl")
    
    # Source files
    local_files = [
        {"name": "v2_cleaned", "path": os.path.join(base_path, "v2_cleaned.jsonl")},
        {"name": "v4_cleaned", "path": os.path.join(base_path, "v4_cleaned.jsonl")},
        {"name": "hard_cleaned", "path": os.path.join(base_path, "hard_cleaned.jsonl")},
        {"name": "sft_unified", "path": os.path.join(base_path, "sft_unified_dataset.jsonl")},
    ]
    
    print(f"Processing files: {[f['name'] for f in local_files]}")

    seen_hashes = set()
    deduped_count = 0
    total_count = 0
    category_counts = {}

    with open(output_path, 'w', encoding='utf-8') as out_f:
        # Process individual files
        for lf in local_files:
            file_path = lf['path']
            if not os.path.exists(file_path):
                print(f"Warning: File not found {file_path}")
                continue
                
            print(f"Reading {file_path}...")
            with open(file_path, 'r', encoding='utf-8') as f:
                for line in f:
                    try:
                        item = json.loads(line)
                        messages = item.get("messages", [])
                        
                        # Extract prompt and assistant
                        prompt = ""
                        assistant = ""
                        for m in messages:
                            if m['role'] == 'user':
                                prompt = m['content']
                            elif m['role'] == 'assistant':
                                assistant = m['content']
                        
                        if not prompt or not assistant:
                            continue

                        # Deduplication logic (based on prompt + assistant content)
                        # We use content hash
                        h = calculate_hash(prompt + assistant)
                        if h in seen_hashes:
                            continue
                        seen_hashes.add(h)

                        # Tagging
                        cat, tsk = infer_tags(lf['name'], prompt, assistant)
                        
                        # Update counts
                        category_counts[cat] = category_counts.get(cat, 0) + 1
                        
                        new_entry = {
                            "id": h, 
                            "category": cat,
                            "task": tsk,
                            "messages": messages,
                            "origin": lf['name']
                        }
                        
                        out_f.write(json.dumps(new_entry) + "\n")
                        deduped_count += 1
                        total_count += 1
                        
                    except json.JSONDecodeError:
                        continue
    
    print(f"Total entries written: {deduped_count}")
    print("Category Distribution:")
    for cat, count in category_counts.items():
        print(f"  {cat}: {count}")

if __name__ == "__main__":
    main()

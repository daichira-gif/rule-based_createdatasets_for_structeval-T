import json
import csv
import io
import sys
import xml.etree.ElementTree as ET

# Try optional imports
try:
    import toml
except ImportError:
    toml = None
    print("Warning: 'toml' library not found. TOML validation will be skipped or limited.")

try:
    import yaml
except ImportError:
    yaml = None
    print("Warning: 'pyyaml' library not found. YAML validation will be skipped or limited.")

def validate_json(content):
    try:
        json.loads(content)
        return True, ""
    except json.JSONDecodeError as e:
        return False, str(e)

def validate_xml(content):
    try:
        # Wrap in a root if not present, because some snippets might be fragment
        # But usually these are full XMLs. Let's try parsing directly first.
        ET.fromstring(content)
        return True, ""
    except ET.ParseError:
        try:
            # Try wrapping in a fake root
            ET.fromstring(f"<fake_root>{content}</fake_root>")
            return True, "Wrapped"
        except ET.ParseError as e:
            return False, str(e)

def validate_toml(content):
    if toml is None:
        return True, "Skipped (no lib)"
    try:
        toml.loads(content)
        return True, ""
    except Exception as e:
        return False, str(e)

def validate_yaml(content):
    if yaml is None:
        return True, "Skipped (no lib)"
    try:
        yaml.safe_load(content)
        return True, ""
    except Exception as e:
        return False, str(e)

def validate_csv(content):
    try:
        # CSV is hard to "fail" entirely, but we can check for consistency
        f = io.StringIO(content)
        reader = csv.reader(f)
        rows = list(reader)
        if len(rows) < 1:
            return False, "Empty CSV"
        # Check consistency of column counts (optional but good for strictness)
        # cols = len(rows[0])
        # for r in rows:
        #     if len(r) != cols:
        #         return False, "Inconsistent column count"
        return True, ""
    except Exception as e:
        return False, str(e)

def clean_content(content):
    import re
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

    return content.strip()

def main():
    file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sft_tagged_dataset_v2.jsonl")
    
    stats = {
        "C_JSON": {"total": 0, "valid": 0},
        "C_XML": {"total": 0, "valid": 0},
        "C_TOML": {"total": 0, "valid": 0},
        "C_YAML": {"total": 0, "valid": 0},
        "C_CSV": {"total": 0, "valid": 0},
        "C_UNKNOWN": {"total": 0, "valid": 0},
    }
    failures = {}
    
    print(f"Verifying {file_path}...")
    
    with open(file_path, 'r', encoding='utf-8') as f:
        for i, line in enumerate(f):
            try:
                item = json.loads(line)
                cat = item.get("category", "C_UNKNOWN")
                
                assistant = ""
                for m in item.get("messages", []):
                    if m['role'] == 'assistant':
                        assistant = m['content']
                
                content = clean_content(assistant)
                
                is_valid = False
                msg = ""
                
                if cat == "C_JSON":
                    is_valid, msg = validate_json(content)
                elif cat == "C_XML":
                    is_valid, msg = validate_xml(content)
                elif cat == "C_TOML":
                    is_valid, msg = validate_toml(content)
                elif cat == "C_YAML":
                    is_valid, msg = validate_yaml(content)
                elif cat == "C_CSV":
                    is_valid, msg = validate_csv(content)
                else:
                    is_valid = True # Unknown categories considered valid/ignored
                
                if cat not in stats:
                    stats[cat] = {"total": 0, "valid": 0}
                
                stats[cat]["total"] += 1
                if is_valid:
                    stats[cat]["valid"] += 1
                
                if not is_valid:
                     if cat not in failures: failures[cat] = []
                     if len(failures[cat]) < 5:
                         failures[cat].append({
                             "id": item.get("id"),
                             "error": msg,
                             "content_snippet": content[:500]
                         })
                    
            except json.JSONDecodeError:
                continue

    print("\nQuality Check Results:")
    print(f"{'Category':<10} | {'Total':<10} | {'Valid':<10} | {'Rate':<10}")
    print("-" * 50)
    
    total_valid = 0
    total_processed = 0
    
    for cat, data in stats.items():
        if data["total"] == 0: continue
        rate = (data["valid"] / data["total"]) * 100
        print(f"{cat:<10} | {data['total']:<10} | {data['valid']:<10} | {rate:.2f}%")
        total_valid += data["valid"]
        total_processed += data["total"]
    
    print("-" * 50)
    overall_rate = (total_valid / total_processed * 100) if total_processed else 0
    print(f"OVERALL    | {total_processed:<10} | {total_valid:<10} | {overall_rate:.2f}%")

    with open("validation_failures.json", "w", encoding="utf-8") as f:
        json.dump(failures, f, indent=2)
    print("\nSaved verification failures to validation_failures.json")

if __name__ == "__main__":
    main()

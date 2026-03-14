#!/usr/bin/env python3
"""
Fix common issues in daichira/dummy-structured-sft-20260107 and upload a corrected copy.

Fixes implemented:
- text_to_toml: Flatten erroneous [[items]]/[items.*] wrapper to top-level and keep ONLY requested ATTRIBUTES.
  - Extract ATTRIBUTES list from the user prompt.
  - Parse assistant TOML, prefer first element of items[] when present.
  - Rebuild TOML with only requested keys, preserving types; nested tables like dimensions/flags respected.
  - For list indices (e.g., tags[0], tags[1]): build contiguous array [0..max_idx] from source values only if all indices from 0..max_idx are requested; otherwise keep original to avoid adding extra keys.
- toml_to_yaml: Re-generate YAML from the TOML in the user prompt using a strict dumper (2-space indent).

Usage:
  HF_HOME=.hf_cache HF_DATASETS_CACHE=.hf_cache HF_HUB_CACHE=.hf_cache \
  python3 -m StructEvalT.tools.fix_and_upload_dummy_structured \
    --source daichira/dummy-structured-sft-20260107 \
    --target daichira/dummy-structured-sft-20260107-fixed \
    --split train

Requires network to read & upload.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple


def _get_toml_loader():
    try:
        import tomllib  # type: ignore
        return tomllib
    except Exception:
        try:
            import tomli  # type: ignore
            return tomli
        except Exception:
            return None


def _parse_yaml(s: str) -> Any:
    import yaml  # type: ignore
    return yaml.safe_load(s)


def _dump_yaml(obj: Any) -> str:
    import yaml  # type: ignore
    return yaml.safe_dump(obj, sort_keys=False, allow_unicode=True, default_flow_style=False)


def parse_attributes_from_user(user_text: str) -> List[str]:
    m = re.search(r"ATTRIBUTES:\n([\s\S]*?)\n\nTEXT:", user_text)
    if not m:
        return []
    txt = m.group(1).strip()
    # split by comma but keep bracketed indexing like tags[1]
    attrs = [a.strip() for a in txt.split(',') if a.strip()]
    return attrs


def split_path(path: str) -> List[Tuple[str, int | None]]:
    parts = []
    for seg in path.split('.'):
        m = re.fullmatch(r"([A-Za-z0-9_]+)\[(\d+)\]", seg)
        if m:
            parts.append((m.group(1), int(m.group(2))))
        else:
            parts.append((seg, None))
    return parts


def get_from(obj: Any, path_parts: List[Tuple[str, int | None]]) -> Any:
    cur = obj
    for key, idx in path_parts:
        if isinstance(cur, dict):
            if key not in cur:
                return None
            cur = cur[key]
        else:
            return None
        if idx is not None:
            if not isinstance(cur, list) or idx >= len(cur):
                return None
            cur = cur[idx]
    return cur


def set_into(dst: Dict[str, Any], path_parts: List[Tuple[str, int | None]], value: Any) -> None:
    cur: Any = dst
    for i, (key, idx) in enumerate(path_parts):
        last = (i == len(path_parts) - 1)
        if idx is None:
            if last:
                cur[key] = value
            else:
                if key not in cur or not isinstance(cur[key], dict):
                    cur[key] = {}
                cur = cur[key]
        else:
            # array index
            arr = cur.get(key)
            if not isinstance(arr, list):
                # We only build contiguous arrays from 0..k; we'll build lazily
                arr = []
                cur[key] = arr
            # extend with None to idx
            while len(arr) <= idx:
                arr.append(None)
            if last:
                arr[idx] = value
            else:
                if arr[idx] is None or not isinstance(arr[idx], dict):
                    arr[idx] = {}
                cur = arr[idx]


def toml_dump_from_dict(data: Dict[str, Any]) -> str:
    # Minimal TOML emitter that handles top-level scalars, nested tables, and arrays
    out = io.StringIO()

    scalars: Dict[str, Any] = {}
    tables: Dict[str, Dict[str, Any]] = {}

    for k, v in data.items():
        if isinstance(v, dict):
            tables[k] = v
        else:
            scalars[k] = v

    def fmt_value(v: Any) -> str:
        if isinstance(v, bool):
            return 'true' if v else 'false'
        if isinstance(v, (int, float)):
            return str(v)
        if isinstance(v, str):
            # escape quotes minimally
            s = v.replace('"', '\\"')
            return f'"{s}"'
        if isinstance(v, list):
            return '[' + ', '.join(fmt_value(x) for x in v) + ']'
        return '""'

    # top-level scalars
    for k, v in scalars.items():
        out.write(f"{k} = {fmt_value(v)}\n")

    # nested tables (1 level deep)
    for tname, tv in tables.items():
        out.write(f"\n[{tname}]\n")
        for kk, vv in tv.items():
            out.write(f"{kk} = {fmt_value(vv)}\n")

    return out.getvalue()


def fix_text_to_toml(user_text: str, assistant_toml: str) -> str | None:
    attrs = parse_attributes_from_user(user_text)
    if not attrs:
        return None  # skip if cannot parse
    loader = _get_toml_loader()
    if loader is None:
        return None
    try:
        data = loader.loads(assistant_toml)
    except Exception:
        return None

    # Choose source root for value lookup
    src: Dict[str, Any]
    if isinstance(data.get('items'), list) and data['items']:
        # Prefer first item
        src = data['items'][0]
    elif isinstance(data.get('items'), dict):
        src = data['items']
    else:
        src = data

    target: Dict[str, Any] = {}

    # handle array indices; require contiguous from 0..max_idx
    # group attrs by root key to build contiguous arrays when needed
    index_groups: Dict[str, List[int]] = {}
    for a in attrs:
        parts = split_path(a)
        # detect array spec at this level (only simple case: key[index])
        for key, idx in parts:
            if idx is not None:
                index_groups.setdefault(key, []).append(idx)

    contiguous_ok: Dict[str, int] = {}
    for key, idxs in index_groups.items():
        m = max(idxs)
        if sorted(set(idxs)) == list(range(m + 1)):
            contiguous_ok[key] = m

    # fill values into target
    for a in attrs:
        p = split_path(a)
        val = get_from(src, p)
        if val is None:
            # try alternate: look at top-level if src was items[0]
            if src is not data:
                val = get_from(data, p)
        if val is None:
            continue
        # if array index but not contiguous allowed, skip setting this array to avoid malformed array
        head_key, head_idx = p[0]
        if head_idx is not None and head_key not in contiguous_ok:
            # skip to avoid building sparse arrays
            continue
        set_into(target, p, val)

    # If we inserted arrays with None gaps (shouldn't if contiguous), clean them
    def clean(x: Any) -> Any:
        if isinstance(x, list):
            return [clean(v) for v in x]
        if isinstance(x, dict):
            return {k: clean(v) for k, v in x.items() if v is not None}
        return x

    target = clean(target)
    # emit TOML
    return toml_dump_from_dict(target)


def _parse_text_kv_pairs(user_text: str) -> Dict[str, Any]:
    m = re.search(r"TEXT:\n([\s\S]+)$", user_text)
    if not m:
        return {}
    seg = m.group(1).strip()
    parts = [p.strip() for p in seg.split('|')]
    kvs: Dict[str, Any] = {}
    for p in parts:
        if not p or ':' not in p:
            continue
        k, v = p.split(':', 1)
        key = k.strip()
        val_raw = v.strip()
        if val_raw.lower() == 'true':
            val: Any = True
        elif val_raw.lower() == 'false':
            val = False
        else:
            try:
                if '.' in val_raw:
                    val = float(val_raw)
                else:
                    val = int(val_raw)
            except Exception:
                val = '' if val_raw == '' else val_raw
        kvs[key] = val
    return kvs


def fix_text_to_yaml(user_text: str) -> str | None:
    attrs = parse_attributes_from_user(user_text)
    if not attrs:
        return None
    kvs = _parse_text_kv_pairs(user_text)
    if not kvs:
        return None
    target: Dict[str, Any] = {}
    index_groups: Dict[str, List[int]] = {}
    for a in attrs:
        for key, idx in split_path(a):
            if idx is not None:
                index_groups.setdefault(key, []).append(idx)
    contiguous_ok: Dict[str, int] = {}
    for key, idxs in index_groups.items():
        m = max(idxs)
        if sorted(set(idxs)) == list(range(m + 1)):
            contiguous_ok[key] = m
    for a in attrs:
        p = split_path(a)
        # Build a flat lookup key like 'foo.bar' or 'tags[0]'
        flat = '.'.join([f"{k}[{i}]" if i is not None else k for k, i in p])
        val = kvs.get(flat)
        if val is None:
            # Try last segment only
            k, i = p[-1]
            val = kvs.get(f"{k}[{i}]" if i is not None else k)
        if val is None:
            continue
        head_key, head_idx = p[0]
        if head_idx is not None and head_key not in contiguous_ok:
            continue
        set_into(target, p, val)
    # Clean None placeholders
    def clean(x: Any) -> Any:
        if isinstance(x, list):
            return [clean(v) for v in x if v is not None]
        if isinstance(x, dict):
            return {k: clean(v) for k, v in x.items() if v is not None}
        return x
    target = clean(target)
    return _dump_yaml(target)


def rebuild_yaml_from_toml_in_user(user_text: str) -> str | None:
    # Extract TOML block from user prompt
    m = re.search(r"TOML:\n([\s\S]+)$", user_text)
    if not m:
        return None
    toml_block = m.group(1).strip()
    loader = _get_toml_loader()
    if loader is None:
        return None
    try:
        obj = loader.loads(toml_block)
    except Exception:
        return None
    try:
        y = _dump_yaml(obj)
        return y
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--source', default='daichira/dummy-structured-sft-20260107')
    ap.add_argument('--target', required=True, help='HF dataset repo to upload fixed data')
    ap.add_argument('--split', default='train')
    ap.add_argument('--max_records', type=int, default=0, help='For testing; limit processed records')
    args = ap.parse_args()

    from datasets import load_dataset, Dataset, DatasetDict
    from huggingface_hub import HfApi, snapshot_download

    # Try normal HF datasets load first; on failure, fallback to snapshot_download + JSONL reader
    rows: List[Dict[str, Any]] = []
    total_processed = 0
    total_fixed = 0
    total_skipped = 0
    try:
        ds = load_dataset(args.source, split=args.split)
        n = len(ds)
        limit = args.max_records or n
        fixed = 0
        skipped = 0
        for i in range(min(n, limit)):
            ex = ds[int(i)]
            msgs = ex.get('messages') or []
            sub = str(ex.get('subcategory', ''))
            if not isinstance(msgs, list) or len(msgs) < 2:
                rows.append(ex)
                continue
            user = ''
            assistant = ''
            for m in msgs:
                if m.get('role') == 'user':
                    user = str(m.get('content',''))
            for m in reversed(msgs):
                if m.get('role') == 'assistant':
                    assistant = str(m.get('content',''))
                    break

            updated = None
            if sub == 'text_to_toml' or sub.endswith('_to_toml'):
                updated = fix_text_to_toml(user, assistant)
            elif sub == 'toml_to_yaml':
                updated = rebuild_yaml_from_toml_in_user(user)
            elif sub == 'text_to_yaml':
                updated = fix_text_to_yaml(user)

            if updated and isinstance(updated, str) and updated.strip():
                new_msgs = []
                replaced = False
                for m in msgs:
                    if m.get('role') == 'assistant' and not replaced:
                        new_msgs.append({'role':'assistant','content': updated})
                        replaced = True
                    else:
                        new_msgs.append(m)
                ex['messages'] = new_msgs
                fixed += 1
            else:
                skipped += 1
            rows.append(ex)
        total_processed = min(n, limit)
        total_fixed = fixed
        total_skipped = skipped
        print(f"Processed: {total_processed}; fixed={total_fixed}; skipped={total_skipped}")
    except Exception as e:
        print('[WARN] load_dataset failed, falling back to snapshot_download. Reason:', repr(e))
        repo_dir = snapshot_download(args.source, repo_type='dataset')
        # Collect JSONL files likely used for the split
        jsonl_files: List[str] = []
        for root, _, files in os.walk(repo_dir):
            for fn in files:
                if fn.lower().endswith('.jsonl'):
                    jsonl_files.append(os.path.join(root, fn))
        if not jsonl_files:
            raise RuntimeError('No JSONL files found in downloaded dataset repo; cannot proceed with fallback.')
        # Simple heuristic: process all JSONL up to max_records
        limit = args.max_records or 1_000_000_000
        fixed = 0
        skipped = 0
        count = 0
        for fp in sorted(jsonl_files):
            with open(fp, 'r', encoding='utf-8') as f:
                for line in f:
                    if count >= limit:
                        break
                    try:
                        ex = json.loads(line)
                    except Exception:
                        continue
                    count += 1
                    msgs = ex.get('messages') or []
                    sub = str(ex.get('subcategory', ''))
                    if not isinstance(msgs, list) or len(msgs) < 2:
                        rows.append(ex)
                        continue
                    user = ''
                    assistant = ''
                    for m in msgs:
                        if m.get('role') == 'user':
                            user = str(m.get('content',''))
                    for m in reversed(msgs):
                        if m.get('role') == 'assistant':
                            assistant = str(m.get('content',''))
                            break
                    updated = None
                    if sub == 'text_to_toml' or sub.endswith('_to_toml'):
                        updated = fix_text_to_toml(user, assistant)
                    elif sub == 'toml_to_yaml':
                        updated = rebuild_yaml_from_toml_in_user(user)
                    elif sub == 'text_to_yaml':
                        updated = fix_text_to_yaml(user)
                    if updated and isinstance(updated, str) and updated.strip():
                        new_msgs = []
                        replaced = False
                        for m in msgs:
                            if m.get('role') == 'assistant' and not replaced:
                                new_msgs.append({'role':'assistant','content': updated})
                                replaced = True
                            else:
                                new_msgs.append(m)
                        ex['messages'] = new_msgs
                        fixed += 1
                    else:
                        skipped += 1
                    rows.append(ex)
            if count >= limit:
                break
        total_processed = count
        total_fixed = fixed
        total_skipped = skipped
        print(f"[fallback] Processed: {total_processed}; fixed={total_fixed}; skipped={total_skipped}")

    # Best-effort validation summary
    yaml_bad = toml_bad = xml_bad = 0
    yaml_tot = toml_tot = xml_tot = 0
    try:
        import yaml  # type: ignore
    except Exception:
        yaml = None
    loader = _get_toml_loader()
    for ex in rows:
        sub = str(ex.get('subcategory', ''))
        msgs = ex.get('messages') or []
        ans = ''
        for m in reversed(msgs):
            if m.get('role') == 'assistant':
                ans = str(m.get('content',''))
                break
        if not ans:
            continue
        if sub.endswith('_to_yaml') or sub == 'text_to_yaml' or sub == 'xml_to_yaml' or sub == 'toml_to_yaml':
            yaml_tot += 1
            if yaml is not None:
                try:
                    yaml.safe_load(ans)
                except Exception:
                    yaml_bad += 1
        elif sub.endswith('_to_toml') or sub == 'text_to_toml':
            toml_tot += 1
            if loader is not None:
                try:
                    loader.loads(ans)
                except Exception:
                    toml_bad += 1
        elif sub.endswith('_to_xml') or sub == 'text_to_xml':
            xml_tot += 1
            try:
                from xml.etree import ElementTree as ET
                ET.fromstring(ans)
            except Exception:
                xml_bad += 1

    # Save to a new Dataset and push to Hub
    new_ds = Dataset.from_list(rows)
    dd = DatasetDict({args.split: new_ds})
    # Write a minimal dataset card
    readme = f"""# {args.target}

This is an auto-fixed (rechecked) copy of `{args.source}` with the following corrections:

- text_to_toml: Removed erroneous `[[items]]` / `[items.*]` wrappers and kept only requested ATTRIBUTES.
- toml_to_yaml: Re-generated YAML from TOML in the prompt to ensure valid indentation and correct keys.
- text_to_yaml: Rebuilt YAML from TEXT block and ATTRIBUTES; removed spurious list wrappers and fixed indentation/types.

Total processed: {total_processed}; fixed: {total_fixed}; skipped: {total_skipped}.

Validation summary (best-effort):
- YAML: invalid {yaml_bad} / {yaml_tot}
- TOML: invalid {toml_bad} / {toml_tot}
- XML: invalid {xml_bad} / {xml_tot}
"""
    # Push
    dd.push_to_hub(args.target, private=False)
    # Also push README
    api = HfApi()
    api.upload_file(path_or_fileobj=io.BytesIO(readme.encode('utf-8')),
                    path_in_repo='README.md', repo_id=args.target, repo_type='dataset')
    print('[DONE] Uploaded to HF:', args.target)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

#!/usr/bin/env python3
"""
Generate missing StructEval-T benchmark tasks to better align training
distribution with the benchmark (19 tasks). This script focuses on
previously undercovered/absent tasks and writes a single JSONL pack.

Tasks covered (flags control counts, default 500 each):
  - csv_to_json, csv_to_xml, csv_to_yaml
  - json_to_csv, json_to_yaml
  - text_to_csv, text_to_json
  - xml_to_csv, xml_to_json
  - yaml_to_csv, yaml_to_json
  - toml_to_json, toml_to_yaml

Validation:
  - JSON: json.loads
  - CSV: parse via csv.DictReader, require >=1 column
  - XML: xml.etree.ElementTree.fromstring
  - YAML: yaml.safe_load (if available)
  - TOML input is generated from a typed serializer from hard generator

Output: messages JSONL compatible with existing packs.
"""
from __future__ import annotations

import argparse
import csv as _csv
import io
import json
from typing import Any, Dict, List, Tuple

try:
    import yaml as _yaml
except Exception:
    _yaml = None

try:
    from xml.etree import ElementTree as _ET
except Exception:
    _ET = None

try:
    import tomllib as _tomllib  # type: ignore
except Exception:
    try:
        import tomli as _tomllib  # type: ignore
    except Exception:
        _tomllib = None

from .generate_hard_structured_data import (
    gen_hard_object,
    dict_to_yaml as hard_dict_to_yaml,
    dict_to_toml as hard_dict_to_toml,
    dict_to_xml_recursive as hard_dict_to_xml,
)


def _safe_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False)


def _csv_from_items(obj: Dict[str, Any]) -> str:
    items = obj.get("items") if isinstance(obj, dict) else None
    if not isinstance(items, list) or not items:
        items = [{}]
    cols: List[str] = []
    for it in items:
        if isinstance(it, dict):
            for k in it.keys():
                if k not in cols:
                    cols.append(k)
    cols = sorted(cols)
    buf = io.StringIO()
    writer = _csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    writer.writeheader()
    for it in items:
        if isinstance(it, dict):
            def norm(v: Any) -> str:
                if isinstance(v, bool):
                    return "true" if v else "false"
                if isinstance(v, (dict, list)):
                    return json.dumps(v, ensure_ascii=False)
                return "" if v is None else str(v)
            writer.writerow({k: norm(it.get(k, "")) for k in cols})
    return buf.getvalue()


def _validate_json(s: str) -> bool:
    try:
        json.loads(s)
        return True
    except Exception:
        return False


def _validate_yaml(s: str) -> bool:
    if _yaml is None:
        return True
    try:
        _yaml.safe_load(s)
        return True
    except Exception:
        return False


def _validate_xml(s: str) -> bool:
    if _ET is None:
        return False
    try:
        _ET.fromstring(s)
        return True
    except Exception:
        return False


def _validate_csv(s: str) -> bool:
    try:
        buf = io.StringIO(s)
        reader = _csv.DictReader(buf)
        # at least one column in header
        return bool(reader.fieldnames) and len(reader.fieldnames) > 0
    except Exception:
        return False


def _sample(cat: str, sub: str, task: str, prompt: str, answer: str) -> Dict[str, Any]:
    import hashlib
    sid = hashlib.sha1((prompt + "\n\n" + answer).encode("utf-8")).hexdigest()[:12]
    return {
        "id": sid,
        "category": cat,
        "subcategory": sub,
        "task": task,
        "seed": "bench_fill",
        "messages": [
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": answer},
        ],
    }


def _p_convert(src: str, dst: str, body: str) -> str:
    constraints = ""
    if dst.upper() == "YAML":
        constraints = (
            "Constraints:\n"
            "- Use 2-space indentation (no tabs). For sequences, start items with '- ' and indent child keys under the item by 2 more spaces.\n"
        )
    return (
        f"Convert the following {src} into {dst}.\n"
        + constraints
        + f"Return ONLY {dst}.\n\n{src.upper()}:\n" + body
    )


def _p_text_to(dst: str, attrs: List[str], text: str) -> str:
    return (
        f"Extract the following attributes from text and output {dst}.\n"
        f"Return ONLY {dst}.\n\nATTRIBUTES:\n"
        + ", ".join(attrs)
        + "\n\nTEXT:\n" + text
    )


def build_samples(counts: Dict[str, int]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for sub, n in counts.items():
        for _ in range(n):
            obj = gen_hard_object()
            if sub == "csv_to_json":
                csv_in = _csv_from_items(obj)
                ans = _safe_json(obj)
                p = _p_convert("csv", "JSON", csv_in)
                if _validate_json(ans):
                    out.append(_sample("C_JSON", sub, "transform", p, ans))
            elif sub == "csv_to_xml":
                csv_in = _csv_from_items(obj)
                # choose 'items' as root when object has only items
                root_name = "items" if (isinstance(obj, dict) and set(obj.keys()) == {"items"}) else "root"
                ans = hard_dict_to_xml(obj, root_name=root_name)
                p = _p_convert("csv", "XML", csv_in)
                if _validate_xml(ans):
                    out.append(_sample("C_XML", sub, "transform", p, ans))
            elif sub == "csv_to_yaml":
                csv_in = _csv_from_items(obj)
                ans = hard_dict_to_yaml(obj)
                p = _p_convert("csv", "YAML", csv_in)
                if _validate_yaml(ans):
                    out.append(_sample("C_YAML", sub, "transform", p, ans))
            elif sub == "json_to_csv":
                js = _safe_json(obj)
                ans = _csv_from_items(obj)
                p = _p_convert("json", "CSV", js)
                if _validate_csv(ans):
                    out.append(_sample("C_CSV", sub, "transform", p, ans))
            elif sub == "json_to_yaml":
                js = _safe_json(obj)
                ans = hard_dict_to_yaml(obj)
                p = _p_convert("json", "YAML", js)
                if _validate_yaml(ans):
                    out.append(_sample("C_YAML", sub, "transform", p, ans))
            elif sub == "text_to_csv":
                items = obj.get("items") if isinstance(obj, dict) else None
                first = items[0] if isinstance(items, list) and items else {}
                attrs = list(first.keys())[: min(6, len(first))] or ["name", "value"]
                pairs = [f"{k}: {first.get(k, '')}" for k in attrs]
                text = " | ".join(pairs)
                # answer CSV with single row
                csv_obj = {"items": [ {k: first.get(k, "") for k in attrs} ]}
                ans = _csv_from_items(csv_obj)
                p = _p_text_to("CSV", attrs, text)
                if _validate_csv(ans):
                    out.append(_sample("C_CSV", sub, "extract", p, ans))
            elif sub == "text_to_json":
                items = obj.get("items") if isinstance(obj, dict) else None
                first = items[0] if isinstance(items, list) and items else {}
                attrs = list(first.keys())[: min(6, len(first))] or ["name", "value"]
                pairs = [f"{k}: {first.get(k, '')}" for k in attrs]
                text = " | ".join(pairs)
                ans_obj = {"items": [ {k: first.get(k, "") for k in attrs} ]}
                ans = _safe_json(ans_obj)
                p = _p_text_to("JSON", attrs, text)
                if _validate_json(ans):
                    out.append(_sample("C_JSON", sub, "extract", p, ans))
            elif sub == "xml_to_csv":
                root_name = "items" if (isinstance(obj, dict) and set(obj.keys()) == {"items"}) else "root"
                xml_in = hard_dict_to_xml(obj, root_name=root_name)
                ans = _csv_from_items(obj)
                p = _p_convert("xml", "CSV", xml_in)
                if _validate_csv(ans):
                    out.append(_sample("C_CSV", sub, "transform", p, ans))
            elif sub == "xml_to_json":
                root_name = "items" if (isinstance(obj, dict) and set(obj.keys()) == {"items"}) else "root"
                xml_in = hard_dict_to_xml(obj, root_name=root_name)
                ans = _safe_json(obj)
                p = _p_convert("xml", "JSON", xml_in)
                if _validate_json(ans):
                    out.append(_sample("C_JSON", sub, "transform", p, ans))
            elif sub == "yaml_to_csv":
                yml = hard_dict_to_yaml(obj)
                ans = _csv_from_items(obj)
                p = _p_convert("yaml", "CSV", yml)
                if _validate_csv(ans):
                    out.append(_sample("C_CSV", sub, "transform", p, ans))
            elif sub == "yaml_to_json":
                yml = hard_dict_to_yaml(obj)
                ans = _safe_json(obj)
                p = _p_convert("yaml", "JSON", yml)
                if _validate_json(ans):
                    out.append(_sample("C_JSON", sub, "transform", p, ans))
            elif sub == "toml_to_json":
                toml_in = hard_dict_to_toml(obj)
                ans = _safe_json(obj)
                p = _p_convert("toml", "JSON", toml_in)
                if _validate_json(ans):
                    out.append(_sample("C_JSON", sub, "transform", p, ans))
            elif sub == "toml_to_yaml":
                toml_in = hard_dict_to_toml(obj)
                ans = hard_dict_to_yaml(obj)
                p = _p_convert("toml", "YAML", toml_in)
                if _validate_yaml(ans):
                    out.append(_sample("C_YAML", sub, "transform", p, ans))
    return out


def write_jsonl(path: str, rows: List[Dict[str, Any]]):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="outputs/dummy_structured_sft_bench_fill.jsonl")
    for key in [
        "csv_to_json","csv_to_xml","csv_to_yaml",
        "json_to_csv","json_to_yaml",
        "text_to_csv","text_to_json",
        "xml_to_csv","xml_to_json",
        "yaml_to_csv","yaml_to_json",
        "toml_to_json","toml_to_yaml",
    ]:
        ap.add_argument(f"--n_{key}", type=int, default=500)
    args = ap.parse_args()

    counts = {
        "csv_to_json": args.n_csv_to_json,
        "csv_to_xml": args.n_csv_to_xml,
        "csv_to_yaml": args.n_csv_to_yaml,
        "json_to_csv": args.n_json_to_csv,
        "json_to_yaml": args.n_json_to_yaml,
        "text_to_csv": args.n_text_to_csv,
        "text_to_json": args.n_text_to_json,
        "xml_to_csv": args.n_xml_to_csv,
        "xml_to_json": args.n_xml_to_json,
        "yaml_to_csv": args.n_yaml_to_csv,
        "yaml_to_json": args.n_yaml_to_json,
        "toml_to_json": args.n_toml_to_json,
        "toml_to_yaml": args.n_toml_to_yaml,
    }

    rows = build_samples(counts)
    write_jsonl(args.out, rows)
    # quick sanity: counts per sub
    by_sub: Dict[str, int] = {}
    for r in rows:
        sc = r.get("subcategory", "?")
        by_sub[sc] = by_sub.get(sc, 0) + 1
    print(f"Wrote {len(rows)} samples -> {args.out}")
    for k in sorted(by_sub.keys()):
        print(f"  {k}: {by_sub[k]}")


if __name__ == "__main__":
    main()

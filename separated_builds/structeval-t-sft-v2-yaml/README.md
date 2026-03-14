---
language:
- en
- ja
license: mit
tags:
- sft
- structeval
- yaml
- structured-data
size_categories:
- 1K<n<10K
---

# StructEval-T SFT v2 — YAML Split

- Source: unified StructEval-T SFT v2, strict YAML validation+split.
- File: `outputs/yaml_full.jsonl`（厳密パース済みYAMLのみ収録）
- Count: 5,628

## 収録形式
- OpenAI `messages` 形式（user/assistant）。assistantはYAMLのみ。

## 検証基準（split_and_validate.py に準拠）
- YAML: `yaml.safe_load` でパースでき、辞書またはリストかつ空でない

## メモ
- 分割元は `split_and_validate.py` の厳密検証ロジックに準拠。

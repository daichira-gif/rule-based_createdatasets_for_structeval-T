---
language:
- en
- ja
license: mit
tags:
- sft
- structeval
- toml
- structured-data
size_categories:
- 1K<n<10K
---

# StructEval-T SFT v2 — TOML Split

- Source: unified StructEval-T SFT v2, strict TOML validation+split.
- File: `outputs/toml_full.jsonl`（厳密パース済みTOMLのみ収録）
- Count: 3,635

## 収録形式
- OpenAI `messages` 形式（user/assistant）。assistantはTOMLのみ。

## 検証基準（split_and_validate.py に準拠）
- TOML: `toml.loads` でパースでき、空でない辞書

## メモ
- 分割元は `split_and_validate.py` の厳密検証ロジックに準拠。

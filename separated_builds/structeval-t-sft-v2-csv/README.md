---
language:
- en
- ja
license: mit
tags:
- sft
- structeval
- csv
- structured-data
size_categories:
- 1K<n<10K
---

# StructEval-T SFT v2 — CSV Split

- Source: unified StructEval-T SFT v2, strict CSV validation+split.
- File: `outputs/csv_full.jsonl`（厳密パース済みCSVのみ収録）
- Count: 2,104

## 収録形式
- OpenAI `messages` 形式（user/assistant）。assistantはCSVのみ。

## 検証基準（split_and_validate.py に準拠）
- CSV: ヘッダ行あり、全データ行で列数が一致、少なくとも1データ行

## メモ
- 分割元は `split_and_validate.py` の厳密検証ロジックに準拠。

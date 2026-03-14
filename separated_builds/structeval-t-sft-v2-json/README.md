---
language:
- en
- ja
license: mit
tags:
- sft
- structeval
- json
- structured-data
size_categories:
- 1K<n<10K
---

# StructEval-T SFT v2 — JSON Split

- Source: unified StructEval-T SFT v2, strict JSON validation+split.
- File: `outputs/json_full.jsonl`（厳密パース済みJSONのみ収録）
- Count: 3,059

## 収録形式
- OpenAI `messages` 形式（user/assistant）。assistantはJSONのみ。

## 検証基準（split_and_validate.py に準拠）
- JSON: `json.loads` でパース可能
- コードブロック/`Output:` 接頭辞は抽出処理で除去したうえで判定

## メモ
- 分割元は `split_and_validate.py` の厳密検証ロジックに準拠。

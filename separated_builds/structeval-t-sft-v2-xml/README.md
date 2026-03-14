---
language:
- en
- ja
license: mit
tags:
- sft
- structeval
- xml
- structured-data
size_categories:
- 1K<n<10K
---

# StructEval-T SFT v2 — XML Split

- Source: unified StructEval-T SFT v2, strict XML validation+split.
- File: `outputs/xml_full.jsonl`（厳密パース済みXMLのみ収録）
- Count: 4,503

## 収録形式
- OpenAI `messages` 形式（user/assistant）。assistantはXMLのみ。

## 検証基準（split_and_validate.py に準拠）
- XML: `xml.etree.ElementTree.fromstring` でパース可能かつタグが含まれる

## メモ
- 分割元は `split_and_validate.py` の厳密検証ロジックに準拠。

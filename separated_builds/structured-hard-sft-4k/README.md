---
language:
- en
- ja
license: apache-2.0
tags:
- sft
- structured-data
- synthetic
- hard
- xml
- toml
- yaml
size_categories:
- 1K<n<10K
---

# Structured Hard SFT 4k (Separated Build)

- Purpose: fully synthetic, structure-focused SFT data targeting weak StructEval-T areas.
- Subtasks: json_to_xml, xml_to_yaml, text_to_toml, text_to_yaml.
- Files:
  - outputs/hard_synthetic_4k.jsonl (4,000 samples, locally再生成)
  - outputs/hard_cleaned.jsonl (HF上の元データのクリーン版参考)

## How It’s Built
- Generator: `tools/generate_hard_structured_data.py`
- Method: rule-based object synthesis → deterministic serializers → strict validation (PyYAML/tomllib/tomli, xml.etree)
- No external seed datasets embedded.

## Reproduce
```bash
python3 tools/generate_hard_structured_data.py \
  --out separated_builds/structured-hard-sft-4k/outputs/hard_synthetic_4k.jsonl \
  --n_json_to_xml 1000 --n_xml_to_yaml 1000 --n_text_to_toml 1000 --n_text_to_yaml 1000 \
  --require_validators 1
```

## Format
- One JSON object per line with OpenAI `messages` ([user, assistant]).
- Assistant is ONLY the target format output (no説明文).

## Notes
- Use as a hard pack or mix with other SFT corpora.
- Ensure validators are available to guarantee syntax correctness.

## Counts (exact, this build)
- Total: 4,000
- Per subtask: 1,000 each (json_to_xml, xml_to_yaml, text_to_toml, text_to_yaml)

## Licensing
- Synthetic file `outputs/hard_synthetic_4k.jsonl`: Apache-2.0.
- Reference cleaned file `outputs/hard_cleaned.jsonl`: mirrors upstream cleaned export; follow upstream dataset card/license when publishing.

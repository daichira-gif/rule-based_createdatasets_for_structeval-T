---
language:
- en
- ja
license: apache-2.0
tags:
- sft
- structured-data
- synthetic
- mix
- xml
- toml
- yaml
- json
- csv
size_categories:
- 1K<n<10K
---

# Structured 3k Mix SFT (Separated Build)

- Purpose: fully synthetic 3,000-sample balanced mix (5 formats × 600 each target) for quick SFT baselines.
- Output: `outputs/3k_mix.jsonl` (generated locally).

## How It’s Built
- Orchestrator: `tools/generate_3k_mix.py`
- Components:
  - `tools/generate_hard_structured_data.py`
  - `tools/generate_bench_align_packs.py`

## Reproduce
```bash
python3 -m tools.generate_3k_mix \
  --out separated_builds/structured-3k-mix-sft/outputs/3k_mix.jsonl
```

## Format
- JSONL with OpenAI `messages`; assistant is ONLY the target format.

## Distribution (exact, this build)
- Total: 3,000
- Subtasks counts:
  - csv_to_json: 120
  - csv_to_xml: 300
  - csv_to_yaml: 50
  - json_to_csv: 150
  - json_to_xml: 300
  - json_to_yaml: 100
  - text_to_csv: 150
  - text_to_json: 120
  - text_to_toml: 600
  - text_to_yaml: 200
  - toml_to_json: 120
  - toml_to_yaml: 50
  - xml_to_csv: 150
  - xml_to_json: 120
  - xml_to_yaml: 200
  - yaml_to_csv: 150
  - yaml_to_json: 120

## Validation/Guarantees
- Deterministic serializers + strict validators (XML/YAML/TOML) ensure syntactic correctness.

## Notes
- Good for small-scale runs or validation; can be merged with the 5k mix.

## License
- Apache-2.0 (fully synthetic; no third-party datasets embedded).

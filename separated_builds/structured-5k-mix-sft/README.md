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

# Structured 5k Mix SFT (Separated Build)

- Purpose: fully synthetic 5,000-sample mix to balance formats/tasks for StructEval-T training.
- Built by composing hard generators and benchmark-alignment packs.
- Output: `outputs/5k_mix.jsonl` (generated locally).

## How It’s Built
- Orchestrator: `tools/generate_5k_mix.py`
- Components:
  - `tools/generate_hard_structured_data.py` (deep nesting, arrays, strict validators)
  - `tools/generate_bench_align_packs.py` (fill missing tasks to align with benchmark)

## Distribution (exact, this build)
- Total: 5,000
- Subtasks counts:
  - csv_to_json: 100
  - csv_to_xml: 500
  - csv_to_yaml: 200
  - json_to_csv: 125
  - json_to_xml: 500
  - json_to_yaml: 300
  - text_to_csv: 125
  - text_to_json: 100
  - text_to_toml: 1,500
  - text_to_yaml: 400
  - toml_to_json: 100
  - toml_to_yaml: 200
  - xml_to_csv: 125
  - xml_to_json: 100
  - xml_to_yaml: 400
  - yaml_to_csv: 125
  - yaml_to_json: 100

## Reproduce
```bash
python3 -m tools.generate_5k_mix \
  --out separated_builds/structured-5k-mix-sft/outputs/5k_mix.jsonl
```

## Format
- JSONL with OpenAI `messages`; assistant is ONLY the target format.

## Validation/Guarantees
- Assistant outputs are deterministically serialized and validated:
  - XML -> xml.etree.ElementTree.parse
  - YAML -> yaml.safe_load
  - TOML -> tomllib/tomli.loads
- JSON/CSV packs are constructed from the same canonical objects to ensure structural consistency.

## Notes
- Use as a general mix for SFT; up/downsample per format as needed.

## License
- Apache-2.0 (fully synthetic; no third-party datasets embedded).

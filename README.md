# StructEval‑T 用 SFT データセット（daichira 系）

本リポジトリは、構造化出力（XML/TOML/YAML/JSON/CSV）の学習用に設計した完全ルールベース合成データセットのスクリプト群とドキュメントをまとめたものです。データ本体（JSONL）は Hugging Face にて公開済みで、GitHub にはスクリプト・データカード・再現手順のみを収録しています。

詳説（設計思想・再現手順・厳格検証の方針・直列化の例・リンク集）は以下をご覧ください。

- README_PUBLICATION.md（Codex CLI により作成）

## 公開データセット（Hugging Face）

- daichira/structured-hard-sft-4k（難所 4 タスク × 1000）
  - https://huggingface.co/datasets/daichira/structured-hard-sft-4k
- daichira/structured-5k-mix-sft（広域ミックス 5,000）
  - https://huggingface.co/datasets/daichira/structured-5k-mix-sft
- daichira/structured-3k-mix-sft（広域ミックス 3,000）
  - https://huggingface.co/datasets/daichira/structured-3k-mix-sft
- 形式別分割（unified v2 の厳密分割）
  - JSON: https://huggingface.co/datasets/daichira/structeval-t-sft-v2-json
  - XML:  https://huggingface.co/datasets/daichira/structeval-t-sft-v2-xml
  - TOML: https://huggingface.co/datasets/daichira/structeval-t-sft-v2-toml
  - YAML: https://huggingface.co/datasets/daichira/structeval-t-sft-v2-yaml
  - CSV:  https://huggingface.co/datasets/daichira/structeval-t-sft-v2-csv

## リポジトリ構成（抜粋）

- `README_PUBLICATION.md` 主要ドキュメント（設計思想・再現・検証）
- `separated_builds/`
  - `structured-hard-sft-4k/`, `structured-5k-mix-sft/`, `structured-3k-mix-sft/`
    - `README.md`（各データカード）
    - `scripts/`（生成・アップロード用スクリプト）
    - `outputs/`（空。JSONL は HF 公開のため本リポには含めません）
  - `structeval-t-sft-v2-{json,xml,toml,yaml,csv}/`
    - `README.md`（各フォーマット分割のカード）
- `tools/` 生成ユーティリティ（ハード生成・ベンチ整合・ミックス生成）
- `split_and_validate.py` / `merge_sft_datasets.py` など検証・分割ユーティリティ（参照用）

## 対応タスク（要約）

- 変換（transform）: json↔yaml, json→csv, csv→xml, xml→json, yaml→json など
- 抽出（extract）: text→json/yaml/toml, xml→json, csv→json など
- 強化領域（Hard 4k）: json→xml / xml→yaml / text→toml / text→yaml（各 1000）

## 出力形式（JSONL, OpenAI messages）

- 各サンプルは `messages` に user/assistant の2ターン。assistant は “ONLY <FORMAT>”（説明なし）。
- 例（Text→TOML 抜粋）：

````
{ "messages": [
  {"role": "user", "content": "Extract the following attributes ... Return ONLY TOML.\nATTRIBUTES: dimensions.width_cm, tags[0] ...\nTEXT: dimensions.width_cm: 23.7 | tags[0]: omega ..."},
  {"role": "assistant", "content": "tags = [\"omega\", \"velox\"]\n[dimensions]\nwidth_cm = 23.7\nheight_cm = 181.9\n"}
]}
````

## クイックスタート（再現）

1) 依存の用意（Python 3.10+）
- `pip install pyyaml tomli huggingface_hub`

2) 生成（例）
- 5k ミックス: `python3 -m tools.generate_5k_mix --out separated_builds/structured-5k-mix-sft/outputs/5k_mix.jsonl`
- 3k ミックス: `python3 -m tools.generate_3k_mix --out separated_builds/structured-3k-mix-sft/outputs/3k_mix.jsonl`
- Hard 4k: `python3 tools/generate_hard_structured_data.py --out separated_builds/structured-hard-sft-4k/outputs/hard_synthetic_4k.jsonl --n_json_to_xml 1000 --n_xml_to_yaml 1000 --n_text_to_toml 1000 --n_text_to_yaml 1000 --require_validators 1`

3) アップロード（例）
- 5k ミックス: `python3 separated_builds/structured-5k-mix-sft/scripts/upload_to_hf.py --repo_id <your_name>/structured-5k-mix-sft`


## 生成スクリプトと主なパラメータ

- `tools/generate_hard_structured_data.py`
  - `--out <path>`: 出力 JSONL
  - `--n_json_to_xml <int>` / `--n_xml_to_yaml <int>` / `--n_text_to_toml <int>` / `--n_text_to_yaml <int>`: タスク別件数
  - `--require_validators {0,1}`: YAML/TOML バリデータ未導入時の失敗扱い（1で厳格）

- `tools/generate_5k_mix.py` / `tools/generate_3k_mix.py`
  - `--out <path>`: 出力 JSONL
  - `--seed <int>`: 乱数シード（既定 42）
  - 内部で hard ジェネレータ＋ベンチ整合パックを合成し、フォーマット/タスクをバランス配置

- `separated_builds/**/scripts/upload_to_hf.py`
  - `--repo_id <user/repo>`: アップロード先（dataset）
  - `--private {0,1}`: プライベート公開（任意）

## 検証ポリシー（スモークチェック）

- XML: `xml.etree.ElementTree.fromstring()` が通ること
- TOML: `tomllib/tomli.loads()` が通ること（[[items]] / [a.b] 等の規範）
- YAML: `yaml.safe_load()` で dict/list に復元可能
- CSV: ヘッダ必須・全行列数一致・データ1行以上（必要に応じセル内JSON文字列化）
- JSON: `json.loads()`


## サマリー一覧（表）

- データセット（HF 公開済）

| データセット | 概要 | 件数 |
| :-- | :-- | --: |
| daichira/structured-5k-mix-sft | 広域ミックス | 5,000 |
| daichira/structured-3k-mix-sft | 広域ミックス（小規模） | 3,000 |
| daichira/structured-hard-sft-4k | 難所4タスク強化（各1000） | 4,000 |
| daichira/structeval-t-sft-v2-json | 形式別分割（JSON） | 3,059 |
| daichira/structeval-t-sft-v2-xml  | 形式別分割（XML） | 4,503 |
| daichira/structeval-t-sft-v2-toml | 形式別分割（TOML） | 3,635 |
| daichira/structeval-t-sft-v2-yaml | 形式別分割（YAML） | 5,628 |
| daichira/structeval-t-sft-v2-csv  | 形式別分割（CSV） | 2,104 |

- 主なサブタスク内訳（実ビルド例: 5k mix）

| サブタスク | 件数 | サブタスク | 件数 |
| :-- | --: | :-- | --: |
| text_to_toml | 1,500 | json_to_xml | 500 |
| csv_to_xml | 500 | xml_to_yaml | 400 |
| text_to_yaml | 400 | json_to_yaml | 300 |
| json_to_csv | 125 | text_to_csv | 125 |
| xml_to_csv | 125 | yaml_to_csv | 125 |
| xml_to_json | 100 | yaml_to_json | 100 |
| text_to_json | 100 | toml_to_json | 100 |
| toml_to_yaml | 200 |  |  |

（注）上記は本リポの生成ログに基づく一例です。配分はスクリプトのパラメータ変更で調整可能です。

- 主スクリプトと役割

| スクリプト | 役割 | 主な引数 |
| :-- | :-- | :-- |
| tools/generate_hard_structured_data.py | 難所4タスクの決定論生成 | `--n_json_to_xml` / `--n_xml_to_yaml` / `--n_text_to_toml` / `--n_text_to_yaml`, `--require_validators` |
| tools/generate_5k_mix.py | 5kミックス生成オーケストレータ | `--out`, `--seed` |
| tools/generate_3k_mix.py | 3kミックス生成オーケストレータ | `--out`, `--seed` |
| tools/generate_bench_align_packs.py | ベンチ未カバータスクの補完 | 呼出側から件数指定 |
| separated_builds/**/scripts/upload_to_hf.py | HF へのアップロード | `--repo_id`, `--private` |


## ライセンス

- スクリプトおよび完全合成データの設計は Apache-2.0 を想定（本リポの LICENSE を参照）。

## 謝辞 / 備考

- README_PUBLICATION.md は Codex CLI（OpenAI のターミナル型コーディングアシスタント）が、本リポジトリを解析して作成しました。
- ベンチ: StructEval（https://tiger-ai-lab.github.io/StructEval/）
- モデル: Qwen 系（https://qwen.ai/）


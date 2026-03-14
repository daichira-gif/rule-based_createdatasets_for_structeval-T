---
language:
- ja
license: apache-2.0
tags:
- sft
- structured-output
- xml
- toml
- yaml
- json
- csv
- synthetic
- dataset
---

# StructEval‑T 用 SFT データセット（daichira 系）: 設計思想・スクリプト概要・再現手順

本ドキュメントは、Codex CLIが、当該リポジトリのスクリプト群・生成物を解析した内容をもとに作成しました。内容は本リポジトリに含まれるコード・出力の時点情報に基づきます。

本リポジトリで整備した SFT データセット（fully synthetic）の設計思想、スクリプト構成、再現手順、公開先リンクを1か所に集約しました。

## 収録データセット（Hugging Face）

- 構造化ハード強化パック（難所4タスク×1000）
  - daichira/structured-hard-sft-4k
    - https://huggingface.co/datasets/daichira/structured-hard-sft-4k
- ミックス（広域網羅）
  - daichira/structured-5k-mix-sft
    - https://huggingface.co/datasets/daichira/structured-5k-mix-sft
  - daichira/structured-3k-mix-sft
    - https://huggingface.co/datasets/daichira/structured-3k-mix-sft
- 形式別分割（unified v2 の厳密分割）
  - daichira/structeval-t-sft-v2-json   https://huggingface.co/datasets/daichira/structeval-t-sft-v2-json
  - daichira/structeval-t-sft-v2-xml    https://huggingface.co/datasets/daichira/structeval-t-sft-v2-xml
  - daichira/structeval-t-sft-v2-toml   https://huggingface.co/datasets/daichira/structeval-t-sft-v2-toml
  - daichira/structeval-t-sft-v2-yaml   https://huggingface.co/datasets/daichira/structeval-t-sft-v2-yaml
  - daichira/structeval-t-sft-v2-csv    https://huggingface.co/datasets/daichira/structeval-t-sft-v2-csv

## 設計思想（要点）

- 非LLM・完全合成: 値はプログラムで生成し、回答（assistant）は“ONLY <FORMAT>”の構造出力のみ（説明文なし）。
- 決定論直列化 + 厳格検証: XML/TOML/YAML/CSV/JSON それぞれに対して決定論シリアライザで文字列化し、直後にパーサで検証。不合格は破棄。
- 規範の明示: user側プロンプトに「Return ONLY <FORMAT>」「inline禁止」「配列表現」「Rootタグ」などを明記し、出力規範を強く刷り込む。
- 分布設計: 5k/3k は変換・抽出・生成の17タスクを配分、hard 4k は難所4タスク（JSON→XML / XML→YAML / Text→TOML / Text→YAML）を各1000件で強化。
- 実運用容易性: Colab T4を想定したサイズ制約・短めサンプルを採用し、SFTの反復をしやすく。

## フォルダ構成（再現用の分離パッケージ）

- `separated_builds/structured-hard-sft-4k/`
  - `scripts/`: 生成 (`generate_hard_structured_data.py`), アップロード (`upload_to_hf.py`)
  - `outputs/`: `hard_synthetic_4k.jsonl`（4,000件, 本リポで生成済）
  - `README.md`: データカード
- `separated_builds/structured-5k-mix-sft/`
  - `scripts/`: `generate_5k_mix.py`, `upload_to_hf.py`
  - `outputs/`: `5k_mix.jsonl`（5,000件, 本リポで生成済）
  - `README.md`: データカード
- `separated_builds/structured-3k-mix-sft/`
  - `scripts/`: `generate_3k_mix.py`, `upload_to_hf.py`
  - `outputs/`: `3k_mix.jsonl`（3,000件, 本リポで生成済）
  - `README.md`: データカード
- `separated_builds/structeval-t-sft-v2-{json,xml,toml,yaml,csv}/`
  - `outputs/{fmt}_full.jsonl`（`split_and_validate.py` に準拠した厳密分割）
  - `README.md`

## 再現手順（生成）

- 依存（最低限）: Python 3.10+, `pyyaml`, `tomli` or `tomllib`（3.11+）, `huggingface_hub`（アップロード時）
- 生成コマンド（本リポですでに実行済みの例）:
  - 5k Mix: `python3 -m tools.generate_5k_mix --out separated_builds/structured-5k-mix-sft/outputs/5k_mix.jsonl`
  - 3k Mix: `python3 -m tools.generate_3k_mix --out separated_builds/structured-3k-mix-sft/outputs/3k_mix.jsonl`
  - Hard 4k: `python3 tools/generate_hard_structured_data.py --out separated_builds/structured-hard-sft-4k/outputs/hard_synthetic_4k.jsonl --n_json_to_xml 1000 --n_xml_to_yaml 1000 --n_text_to_toml 1000 --n_text_to_yaml 1000 --require_validators 1`

## 再現手順（アップロード）

- 例: 5k Mix を自分の名前空間へ
  - `python3 separated_builds/structured-5k-mix-sft/scripts/upload_to_hf.py --repo_id <your_name>/structured-5k-mix-sft`
  - 事前に `huggingface_hub.login()` もしくは `HUGGINGFACEHUB_API_TOKEN` を設定
- 3k/Hard も同様に `upload_to_hf.py` を実行

## 厳格検証（必須ポリシー）

- XML: `xml.etree.ElementTree.fromstring()` が通ること（タグ崩れ不可、空値は `<tag />`）
- TOML: `tomllib/tomli.loads()` が通ること（[[items]] / [a.b] 等、仕様厳守）
- YAML: `yaml.safe_load()` で dict/list として復元できること
- CSV: ヘッダ必須、全行の列数一致、データ行 ≥ 1、必要に応じてセル内JSON文字列化
- JSON: `json.loads()` で復元できること

## 直列化（シリアライズ）の簡易例

- 内部標準形（例）: `{"items": [{"name":"A","price":1200,"tags":["alpha","beta"]}]}` を各形式へ
  - XML: `<root><items><name>A</name><price>1200</price><tags>alpha</tags><tags>beta</tags></items></root>`
  - TOML: `[[items]]\nname = "A"\nprice = 1200\ntags = ["alpha", "beta"]\n`
  - YAML: `items:\n  - name: "A"\n    price: 1200\n    tags: ["alpha", "beta"]\n`
  - CSV: `name,price,tags\nA,1200,"[""alpha"", ""beta""]"\n`

## 学習上の注意点（過学習対策）

- エポック数・LR を控えめに: 1 epoch + 低LR（例: 5e-6〜1e-5）を起点に、検証スコアで早期停止。LoRA rankや正則化（weight decay 0.01〜0.05）も併用。
- 厳密な検証分離: 促し文（prompt+answer）のハッシュで重複除去し、学習・検証のリークを防止。StructEval開発セットで定期測定。
- サブタスクの上限キャップ: 一部タスク（例: text→TOMLなど）を過度に上積みしない。フォーマット間のサンプリングを均衡化。
- 出力規範の“慣れ”に注意: Rootタグ・配列表現など規範に過適合しやすい。異なるテンプレ（例: items直下をrootにする亜種）を少量混ぜる。
- ALWAYS パーサ検証: データ混合前・学習前に必ず XML/TOML/YAML/CSV/JSON を再検証し、不正例を除外。

## ライセンス

- 完全合成データ（5k/3k/4k）: Apache‑2.0
- 形式別分割（unified v2 の分割）: プロジェクトの既定（MIT）に従いつつ、上流の条件に留意

## 参考リンク

- StructEval: https://tiger-ai-lab.github.io/StructEval/

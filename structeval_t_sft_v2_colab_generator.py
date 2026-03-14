
import os
import sys

# =================================================================
# 1. SETUP & INSTALLATION
# =================================================================

print("Installing dependencies...")
# Use pip to install required libraries in the Colab environment
os.system("pip install -q datasets pandas pyyaml tomlkit huggingface_hub dicttoxml lxml pydantic")

from huggingface_hub import login
import json
import logging
import random
import pandas as pd
import numpy as np
import xml.etree.ElementTree as ET
from io import StringIO
from typing import List, Dict, Any, Optional, Union, Literal
from pydantic import BaseModel, Field
import yaml
import tomlkit
import hashlib

# =================================================================
# 2. CONFIGURATION & AUTHENTICATION
# =================================================================

# HF_TOKEN = "REMOVED" # Do not hardcode tokens here
HF_TOKEN = os.environ.get("HUGGING_FACE_HUB_TOKEN")
try:
    if HF_TOKEN:
        login(token=HF_TOKEN)
    else:
        login() # This will prompt for a token if not logged in
    print("Successfully logged in to Hugging Face.")
except Exception as e:
    print(f"Hugging Face login failed: {e}")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("StructEval-T-v2")

# Seed Registry (v2 Updated with precise configurations for stability)
SEED_REGISTRY = {
    "ellenhp/libpostal": {
        "id": "ellenhp/libpostal",
        "config_name": "openstreetmap_addresses", # MUST specify config
        "kind": "tabular",
        "split": "train",
        "columns": ["address", "city", "state", "postcode", "country"]
    },
    "foursquare/fsq-os-places": {
        "id": "foursquare/fsq-os-places",
        "kind": "tabular",
        "split": "train",
        "columns": ["name", "latitude", "longitude", "address", "locality", "region", "postcode"]
    },
    "itinerai/us_places": {
        "id": "itinerai/us_places",
        "kind": "tabular",
        "split": "train",
        "columns": ["name", "address", "description"]
    },
    "openfoodfacts/product-database": {
        "id": "openfoodfacts/product-database",
        "kind": "tabular",
        "split": "food", # 'train' does not exist in this dataset
        "columns": ["product_name", "brands", "categories", "ingredients_text", "nutrition_grade_fr"]
    },
    "Shopify/product-catalogue": {
        "id": "Shopify/product-catalogue",
        "kind": "tabular",
        "split": "train",
        "columns": ["title", "product_type", "vendor", "body_html"]
    },
    "wikitext": { 
        "id": "wikitext",
        "config_name": "wikitext-2-raw-v1",
        "kind": "text_source",
        "split": "train",
        "columns": ["text"]
    }
}

# =================================================================
# 3. CORE MODELS (IR)
# =================================================================

class XmlConstraints(BaseModel):
    root_tag: str = "root"

class ShapeIR(BaseModel):
    format: Literal["csv", "json", "xml", "yaml", "toml"]
    xml_constraints: Optional[XmlConstraints] = None

class TaskSpec(BaseModel):
    task_class: str
    seed_id: str
    shape_ir: ShapeIR
    mode: str

class OutputArtifact(BaseModel):
    format: str
    raw_text: str
    is_valid: bool = True

# =================================================================
# 4. EXECUTORS (Writers)
# =================================================================

class MultiFormatExecutor:
    def execute(self, task: TaskSpec, data: List[Dict]) -> OutputArtifact:
        fmt = task.shape_ir.format
        # Deep clean records for TOML/YAML (remove None/NaN/Infinity)
        def clean_val(v):
            if pd.isna(v) or v is None:
                return None
            if isinstance(v, (float, int)) and not np.isfinite(v):
                return None
            return v

        def clean_none(obj):
            if isinstance(obj, list):
                res = [clean_none(i) for i in obj]
                return [i for i in res if i is not None]
            if isinstance(obj, dict):
                res = {k: clean_none(v) for k, v in obj.items()}
                return {k: v for k, v in res.items() if v is not None}
            return clean_val(obj)

        clean_data = clean_none(data)

        if fmt == "json":
            raw = json.dumps(clean_data, indent=2, ensure_ascii=False)
            return OutputArtifact(format=fmt, raw_text=raw)
        elif fmt == "csv":
            df = pd.DataFrame(clean_data)
            raw = df.to_csv(index=False)
            return OutputArtifact(format=fmt, raw_text=raw)
        elif fmt == "xml":
            raw = self._to_xml(clean_data, task)
            return OutputArtifact(format=fmt, raw_text=raw)
        elif fmt == "yaml":
            raw = yaml.dump(clean_data, allow_unicode=True, sort_keys=False)
            return OutputArtifact(format=fmt, raw_text=raw)
        elif fmt == "toml":
            try:
                # TOML absolutely requires non-null
                wrap = {"items": clean_data} if isinstance(clean_data, list) else clean_data
                raw = tomlkit.dumps(wrap)
                return OutputArtifact(format=fmt, raw_text=raw)
            except Exception as e:
                logger.warning(f"TOML conversion failed for a record, fallback to partial: {e}")
                return OutputArtifact(format="error", raw_text="", is_valid=False)
        return OutputArtifact(format="error", raw_text="", is_valid=False)

    def _to_xml(self, records: List[Dict], task: TaskSpec) -> str:
        root_tag = task.shape_ir.xml_constraints.root_tag if task.shape_ir.xml_constraints else "root"
        root = ET.Element(root_tag)
        for rec in records:
            item = ET.SubElement(root, "item")
            for k, v in rec.items():
                if v is None: continue
                # Sanitize key for XML
                clean_k = "".join(c for c in k if c.isalnum() or c == "_").lstrip("0123456789")
                if not clean_k: clean_k = "field"
                
                if "id" in k.lower() or "code" in k.lower():
                    item.set(clean_k, str(v))
                else:
                    child = ET.SubElement(item, clean_k)
                    child.text = str(v)
        return ET.tostring(root, encoding="unicode")

# =================================================================
# 5. SYNTHESIZER
# =================================================================

class SynthesizerV2:
    def __init__(self):
        self.executor = MultiFormatExecutor()
        self.seed_cache = {}
        self.failed_seeds = set()

    def load_streaming_seed(self, seed_name: str, limit: int = 500) -> pd.DataFrame:
        if seed_name in self.seed_cache:
            return self.seed_cache[seed_name]
        if seed_name in self.failed_seeds:
            return pd.DataFrame()
        
        spec = SEED_REGISTRY[seed_name]
        logger.info(f"Streaming {seed_name}...")
        try:
            import datasets
            # Try without trust_remote_code first
            ds = datasets.load_dataset(spec["id"], spec.get("config_name"), split=spec["split"], streaming=True)
            stream = ds.take(limit)
            data = []
            for item in stream:
                data.append(item)
            
            if not data:
                raise ValueError("No data returned from stream.")

            df = pd.DataFrame(data)
            if spec["columns"]:
                cols = [c for c in spec["columns"] if c in df.columns]
                df = df[cols]
            self.seed_cache[seed_name] = df
            return df
        except Exception as e:
            logger.warning(f"Failed to stream {seed_name}: {e}. Skipping this seed.")
            self.failed_seeds.add(seed_name)
            return pd.DataFrame()

    def generate_v2_dataset(self, target_count: int = 400):
        samples = []
        tasks = [
            ("Text to TOML", "toml", "G1"),
            ("CSV to XML", "xml", "C5"),
            ("JSON to XML", "xml", "C4"),
            ("YAML to XML", "xml", "C5"),
            ("Text to XML", "xml", "G4"),
            ("Text to YAML", "yaml", "G1"),
            ("CSV to JSON (Flat)", "json", "C1"),
        ]
        
        count_per_task = target_count // len(tasks)
        
        for task_name, out_fmt, t_class in tasks:
            print(f"\n>>> Generating: {task_name}")
            batch_count = 0
            retry_limit = 50
            retries = 0
            
            while batch_count < count_per_task and retries < retry_limit:
                available_seeds = [s for s in SEED_REGISTRY.keys() if s not in self.failed_seeds]
                if not available_seeds:
                    logger.error("No available seeds left!")
                    break
                    
                seed_name = random.choice(available_seeds)
                df = self.load_streaming_seed(seed_name)
                if df.empty:
                    retries += 1
                    continue
                
                chunk = df.sample(n=min(random.randint(2, 4), len(df)))
                records = chunk.to_dict(orient="records")
                
                task_spec = TaskSpec(
                    task_class=t_class,
                    seed_id=seed_name,
                    shape_ir=ShapeIR(format=out_fmt, xml_constraints=XmlConstraints(root_tag="dataset")),
                    mode=task_name
                )
                
                artifact = self.executor.execute(task_spec, records)
                if not artifact.is_valid:
                    retries += 1
                    continue
                
                # Input formatting
                if "CSV" in task_name:
                    input_data = chunk.to_csv(index=False)
                    in_fmt = "CSV"
                elif "JSON" in task_name:
                    input_data = chunk.to_json(orient="records", indent=2)
                    in_fmt = "JSON"
                elif "YAML" in task_name:
                    input_data = yaml.dump(records, sort_keys=False, allow_unicode=True)
                    in_fmt = "YAML"
                else:
                    in_fmt = "Text"
                    if "text" in chunk.columns:
                        input_data = "\n".join(chunk["text"].astype(str).head(3).tolist())
                    elif "description" in chunk.columns:
                        input_data = " ".join(chunk["description"].astype(str).tolist())
                    else:
                        input_data = f"Structured data:\n{json.dumps(records, indent=2)}"

                user_prompt = f"Convert the following {in_fmt} data into valid {out_fmt.upper()} format.\n\n### Input ({in_fmt}):\n{input_data}\n\n### Requirements:\n- Output ONLY the {out_fmt.upper()} code.\n- Ensure all values are mapped correctly.\n- No descriptions or headers."
                
                sample = {
                    "messages": [
                        {"role": "system", "content": "You are a specialized data structuralization agent."},
                        {"role": "user", "content": user_prompt},
                        {"role": "assistant", "content": artifact.raw_text}
                    ]
                }
                samples.append(sample)
                batch_count += 1
                retries = 0 # reset retries on success
            
            print(f"Done: {batch_count} samples generated.")

        return samples

# =================================================================
# 6. RUN GENERATION
# =================================================================

if __name__ == "__main__":
    synth = SynthesizerV2()
    # Generating 400 targeted samples to fix benchmark gaps
    total_samples = synth.generate_v2_dataset(target_count=400)
    
    output_file = "structeval_t_sft_final_v2.jsonl"
    with open(output_file, "w", encoding="utf-8") as f:
        for s in total_samples:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
            
    print(f"\n[DONE] Successfully created {len(total_samples)} samples.")
    print(f"Output saved to: {output_file}")
    print("Please download this file from the Colab 'Files' tab and use it for your SFT process.")

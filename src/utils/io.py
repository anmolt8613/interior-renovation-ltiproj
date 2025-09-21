import os
import json
import yaml
import pandas as pd

def load_params(path: str = "params.yaml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def read_jsonl(path: str):
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)

def write_jsonl(path: str, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)

def coerce_bool_series(s: pd.Series) -> pd.Series:
    mapping = {True: True, False: False, "TRUE": True, "FALSE": False, "true": True, "false": False, "1": True, "0": False, 1: True, 0: False}
    return s.map(mapping).fillna(False).astype(bool)

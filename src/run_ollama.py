# src/run_ollama.py

import json
import pandas as pd
from tqdm import tqdm
from openai import OpenAI

from prompt import SYSTEM_PROMPT, make_user_prompt

MODEL_NAME = "gemma3:12b"
OLLAMA_BASE_URL = "http://localhost:11434/v1"

# Vereenvoudigd schema voor Ollama (geen minItems/maxItems — betere compatibiliteit)
SCHEMA = {
    "type": "object",
    "properties": {
        "opo_id": {"type": "string"},
        "kleur": {"type": "string", "enum": ["ROOD", "ORANJE", "GROEN"]},
        "zekerheid": {"type": "integer"},
        "kernredenen": {"type": "array", "items": {"type": "string"}},
        "mitigaties": {"type": "array", "items": {"type": "string"}},
        "ontbrekende_info": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["opo_id", "kleur", "zekerheid", "kernredenen", "mitigaties", "ontbrekende_info"],
}


def grade_one_opo(client: OpenAI, row: dict) -> dict:
    resp = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": make_user_prompt(row)},
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "opo_ai_robustness_result",
                "schema": SCHEMA,
            },
        },
        temperature=0,
    )
    return json.loads(resp.choices[0].message.content)


def run(df: pd.DataFrame) -> pd.DataFrame:
    client = OpenAI(base_url=OLLAMA_BASE_URL, api_key="ollama")
    results = []
    for _, r in tqdm(df.iterrows(), total=len(df), desc="Ollama (gemma3:12b)"):
        try:
            results.append(grade_one_opo(client, r.to_dict()))
        except Exception as e:
            print(f"\nFout bij rij {r.get('OPO: ID', '?')}: {e}")
            results.append({
                "opo_id": r.get("OPO: ID", ""),
                "kleur": "FOUT",
                "zekerheid": 0,
                "kernredenen": [],
                "mitigaties": [],
                "ontbrekende_info": [],
            })

    out_df = pd.DataFrame(results)
    merged = df.merge(out_df, left_on="OPO: ID", right_on="opo_id", how="left")

    for col in ["kernredenen", "mitigaties", "ontbrekende_info"]:
        if col in merged.columns:
            merged[col] = merged[col].apply(
                lambda v: "; ".join(v) if isinstance(v, list) else v
            )

    return merged

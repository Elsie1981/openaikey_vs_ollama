# src/run_openai.py

import json
import pandas as pd
from tqdm import tqdm
from openai import OpenAI, RateLimitError

from prompt import SYSTEM_PROMPT, make_user_prompt

MODEL_NAME = "gpt-4o"

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "opo_id": {"type": "string"},
        "kleur": {"type": "string", "enum": ["ROOD", "ORANJE", "GROEN"]},
        "zekerheid": {"type": "integer", "minimum": 0, "maximum": 100},
        "kernredenen": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 6},
        "mitigaties": {"type": "array", "items": {"type": "string"}, "minItems": 0, "maxItems": 8},
        "ontbrekende_info": {"type": "array", "items": {"type": "string"}, "minItems": 0, "maxItems": 8},
    },
    "required": ["opo_id", "kleur", "zekerheid", "kernredenen", "mitigaties", "ontbrekende_info"],
}

TEXT_FORMAT = {
    "format": {
        "type": "json_schema",
        "name": "opo_ai_robustness_result",
        "strict": True,
        "schema": SCHEMA,
    }
}


def grade_one_opo(client: OpenAI, row: dict) -> dict:
    resp = client.responses.create(
        model=MODEL_NAME,
        instructions=SYSTEM_PROMPT,
        input=make_user_prompt(row),
        text=TEXT_FORMAT,
        temperature=0,
    )
    return json.loads(resp.output_text)


def run(df: pd.DataFrame) -> pd.DataFrame:
    client = OpenAI()
    results = []
    for _, r in tqdm(df.iterrows(), total=len(df), desc="OpenAI (gpt-4o)"):
        try:
            results.append(grade_one_opo(client, r.to_dict()))
        except RateLimitError:
            print("\nSTOP: quota/credits probleem (429). Check OpenAI Billing.")
            break

    out_df = pd.DataFrame(results)
    merged = df.merge(out_df, left_on="OPO: ID", right_on="opo_id", how="left")

    for col in ["kernredenen", "mitigaties", "ontbrekende_info"]:
        if col in merged.columns:
            merged[col] = merged[col].apply(
                lambda v: "; ".join(v) if isinstance(v, list) else v
            )

    return merged

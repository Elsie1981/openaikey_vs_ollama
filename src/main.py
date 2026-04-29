# src/main.py

import os
import sys
from pathlib import Path
import pandas as pd
from dotenv import load_dotenv
from openpyxl import load_workbook
from openpyxl.styles import PatternFill

import run_ollama
from prompt import make_user_prompt

# ----------------------------
# CONFIG
# ----------------------------
BASE_DIR = Path(__file__).parent.parent
INPUT_XLSX = BASE_DIR / "data" / "OPO_reduced.xlsx"
OPENAI_RESULTS_XLSX = BASE_DIR / "outputs" / "opo_ai_robustness.xlsx"
OUTPUT_XLSX = BASE_DIR / "outputs" / "opo_vergelijking.xlsx"
TEST_ROWS = None   # Zet op bv. 5 om snel te testen, None voor alles


FILLS = {
    "ROOD":    PatternFill("solid", fgColor="FFC7CE"),
    "ORANJE":  PatternFill("solid", fgColor="FFEB9C"),
    "GROEN":   PatternFill("solid", fgColor="C6EFCE"),
    "AKKOORD": PatternFill("solid", fgColor="C6EFCE"),
    "VERSCHIL": PatternFill("solid", fgColor="FFC7CE"),
    "FOUT":    PatternFill("solid", fgColor="D9D9D9"),
}


def colorize_sheet(ws, col_names: list[str]):
    headers = [cell.value for cell in ws[1]]
    col_indices = {name: headers.index(name) + 1 for name in col_names if name in headers}
    for row in range(2, ws.max_row + 1):
        for col_name, col_idx in col_indices.items():
            cell = ws.cell(row=row, column=col_idx)
            val = (cell.value or "").strip().upper()
            if val in FILLS:
                cell.fill = FILLS[val]


def build_comparison(openai_df: pd.DataFrame, ollama_df: pd.DataFrame) -> pd.DataFrame:
    cols_openai = openai_df[["OPO: ID", "kleur", "zekerheid"]].rename(columns={
        "kleur": "kleur_openai",
        "zekerheid": "zekerheid_openai",
    })
    cols_ollama = ollama_df[["OPO: ID", "kleur", "zekerheid"]].rename(columns={
        "kleur": "kleur_ollama",
        "zekerheid": "zekerheid_ollama",
    })
    comp = cols_openai.merge(cols_ollama, on="OPO: ID", how="outer")
    comp["akkoord"] = comp.apply(
        lambda r: "AKKOORD" if r["kleur_openai"] == r["kleur_ollama"] else "VERSCHIL",
        axis=1,
    )
    return comp


def print_summary(comp: pd.DataFrame):
    total = len(comp)
    akkoord = (comp["akkoord"] == "AKKOORD").sum()
    print(f"\n{'='*40}")
    print(f"Overeenstemming: {akkoord}/{total} OPO's ({akkoord/total*100:.0f}%)")
    print(f"Verschil:        {total - akkoord}/{total} OPO's")

    verdeling = comp.groupby(["kleur_openai", "kleur_ollama"]).size().reset_index(name="n")
    print("\nVerdeling OpenAI vs Ollama:")
    print(verdeling.to_string(index=False))
    print("="*40)


def main():
    load_dotenv(BASE_DIR / ".env")
    OUTPUT_XLSX.parent.mkdir(exist_ok=True)

    if not INPUT_XLSX.exists():
        print(f"Inputbestand niet gevonden: {INPUT_XLSX}")
        sys.exit(1)

    df = pd.read_excel(INPUT_XLSX, dtype=str).fillna("")
    print(f"Ingelezen: {len(df)} OPO's uit {INPUT_XLSX}")

    if TEST_ROWS:
        df = df.head(TEST_ROWS)
        print(f"TESTMODUS: {len(df)} rijen")

    # Preview eerste rij
    print("\nVoorbeeldprompt (eerste rij):")
    print(make_user_prompt(df.iloc[0].to_dict()))
    print("---- einde ----\n")

    print("=== Stap 1: OpenAI-resultaten laden (bestaand bestand) ===")
    openai_df = pd.read_excel(OPENAI_RESULTS_XLSX, sheet_name="Sheet1", dtype=str).fillna("")
    print(f"Geladen: {len(openai_df)} rijen uit {OPENAI_RESULTS_XLSX}")

    print("\n=== Stap 2: Ollama ===")
    ollama_df = run_ollama.run(df)

    print("\n=== Stap 3: Vergelijking bouwen ===")
    comp_df = build_comparison(openai_df, ollama_df)

    # Schrijf naar Excel met 3 tabbladen
    with pd.ExcelWriter(OUTPUT_XLSX, engine="openpyxl") as writer:
        openai_df.to_excel(writer, sheet_name="OpenAI", index=False)
        ollama_df.to_excel(writer, sheet_name="Ollama", index=False)
        comp_df.to_excel(writer, sheet_name="Vergelijking", index=False)

    # Kleurcellen toepassen
    wb = load_workbook(OUTPUT_XLSX)
    colorize_sheet(wb["OpenAI"], ["kleur"])
    colorize_sheet(wb["Ollama"], ["kleur"])
    colorize_sheet(wb["Vergelijking"], ["kleur_openai", "kleur_ollama", "akkoord"])
    wb.save(OUTPUT_XLSX)
    wb.close()

    print(f"\nResultaat opgeslagen: {OUTPUT_XLSX}")
    print_summary(comp_df)


if __name__ == "__main__":
    main()

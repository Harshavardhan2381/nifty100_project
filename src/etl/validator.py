from pathlib import Path
from dotenv import load_dotenv
import pandas as pd
import os

load_dotenv()

CORE_PATH = Path(os.getenv("RAW_CORE"))
SUPP_PATH = Path(os.getenv("RAW_SUPPLEMENTARY"))

failures = []


def add_failure(rule_id, severity, table_name, record_key, message):
    failures.append({
        "rule_id": rule_id,
        "severity": severity,
        "table_name": table_name,
        "record_key": record_key,
        "message": message
    })


def save_failures():
    df = pd.DataFrame(failures)

    output_dir = Path("data/output")
    output_dir.mkdir(parents=True, exist_ok=True)

    df.to_csv(
        output_dir / "validation_failures.csv",
        index=False
    )

    print("\nSaved validation_failures.csv")
companies = pd.read_excel(CORE_PATH / "companies.xlsx", header=1)

# Only DQ-01 for now: duplicates in companies by `id`.
if "id" in companies.columns:
    dup_key = "id"
elif "company_id" in companies.columns:
    dup_key = "company_id"
else:
    raise KeyError(
        "DQ-01: expected companies.xlsx to have a column `id` or `company_id`. "
        f"Found columns: {list(companies.columns)}"
    )

duplicates = companies[companies.duplicated(subset=[dup_key])]


for _, row in duplicates.iterrows():
    add_failure(
        "DQ-01",
        "CRITICAL",
        "companies",
        row[dup_key],
        "Duplicate id"
    )

df = pd.DataFrame(failures)

Path("data/output").mkdir(parents=True, exist_ok=True)

df.to_csv("data/output/validation_failures.csv", index=False)

print(df.head())




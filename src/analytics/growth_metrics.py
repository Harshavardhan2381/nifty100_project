from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd


DB_PATH = Path("nifty100.db")
AUDIT_PATH = Path("data/output/growth_audit.csv")


def _extract_year(series: pd.Series) -> pd.Series:
    """Convert values like 'Mar 2013' -> 2013, 'TTM' -> NaN."""
    s = series.astype("string")

    # Drop explicit TTM rows early
    is_ttm = s.str.contains("TTM", case=False, na=False)

    # Extract last 4-digit number; fallback to NaN
    year = s.str.extract(r"(\d{4})", expand=False)
    year = pd.to_numeric(year, errors="coerce")

    year = year.where(~is_ttm)
    return year


def _required_columns_present(df: pd.DataFrame, required: list[str]) -> bool:
    return all(c in df.columns for c in required)


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(
            "nifty100.db not found. Rebuild and load data first: "
            "rm -f nifty100.db && python src/etl/loader_db.py && python src/etl/load_data.py"
        )

    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON")

    query = """
    SELECT
        company_id,
        year,
        sales,
        net_profit,
        eps
    FROM profitandloss
    """

    df = pd.read_sql_query(query, conn)
    conn.close()

    required = ["company_id", "year", "sales", "net_profit", "eps"]
    if not _required_columns_present(df, required):
        missing = [c for c in required if c not in df.columns]
        raise ValueError(f"Missing columns from profitandloss: {missing}")

    # Clean / normalize year
    df = df.copy()
    df["year_num"] = _extract_year(df["year"])

    # coerce numeric financials
    df["sales"] = pd.to_numeric(df["sales"], errors="coerce")
    df["net_profit"] = pd.to_numeric(df["net_profit"], errors="coerce")
    df["eps"] = pd.to_numeric(df["eps"], errors="coerce")

    # Reject rows with non-numeric years (includes TTM)
    df["year"] = df["year_num"].astype("Int64").astype("string")
    df = df.loc[df["year_num"].notna()].copy()
    df["year_num"] = df["year_num"].astype(int)

    # Sort
    df = df.sort_values(["company_id", "year_num"])

    # YoY requires previous values
    df["prev_sales"] = df.groupby("company_id")["sales"].shift(1)
    df["prev_profit"] = df.groupby("company_id")["net_profit"].shift(1)
    df["prev_eps"] = df.groupby("company_id")["eps"].shift(1)

    # YoY computations
    df["sales_yoy"] = ((df["sales"] - df["prev_sales"]) / df["prev_sales"]) * 100
    df["profit_yoy"] = ((df["net_profit"] - df["prev_profit"]) / df["prev_profit"]) * 100
    df["eps_yoy"] = ((df["eps"] - df["prev_eps"]) / df["prev_eps"]) * 100

    # CAGR: one value per company from earliest/latest valid yearly records
    # Compute a per-company CAGR and join back to yearly rows.

    df = df.copy()
    df["year_num"] = df["year_num"].astype(int)

    def safe_cagr(begin_val: float, end_val: float, years: int) -> float | None:
        if years <= 0:
            return None
        if pd.isna(begin_val) or pd.isna(end_val):
            return None
        if begin_val <= 0 or end_val <= 0:
            return None
        return ((end_val / begin_val) ** (1 / years) - 1) * 100

    # per-company earliest and latest (by year_num)
    per_company = (
        df.sort_values(["company_id", "year_num"])
        .groupby("company_id", as_index=False)
        .agg(
            begin_year=("year_num", "first"),
            end_year=("year_num", "last"),
            begin_sales=("sales", "first"),
            end_sales=("sales", "last"),
            begin_profit=("net_profit", "first"),
            end_profit=("net_profit", "last"),
            begin_eps=("eps", "first"),
            end_eps=("eps", "last"),
        )
    )

    per_company["_years_span"] = per_company["end_year"] - per_company["begin_year"]

    per_company["sales_cagr"] = per_company.apply(
        lambda r: safe_cagr(r["begin_sales"], r["end_sales"], int(r["_years_span"])),
        axis=1,
    )
    per_company["profit_cagr"] = per_company.apply(
        lambda r: safe_cagr(r["begin_profit"], r["end_profit"], int(r["_years_span"])),
        axis=1,
    )
    per_company["eps_cagr"] = per_company.apply(
        lambda r: safe_cagr(r["begin_eps"], r["end_eps"], int(r["_years_span"])),
        axis=1,
    )

    # Join CAGR back to yearly rows
    df = df.merge(
        per_company[["company_id", "sales_cagr", "profit_cagr", "eps_cagr", "_years_span"]],
        on="company_id",
        how="left",
    )






    # Rejection rules (Step 7)
    # YoY rejects: previous value missing or <= 0
    # CAGR rejects: beginning and ending values missing or <= 0 OR fewer than 2 valid yearly records

    # Previous-year presence per YoY
    yoy_invalid = (
        df["prev_sales"].isna()
        | df["prev_profit"].isna()
        | df["prev_eps"].isna()
        | (df["prev_sales"] <= 0)
        | (df["prev_profit"] <= 0)
        | (df["prev_eps"] <= 0)
    )

    # CAGR invalid if any computed CAGR is missing (None) due to begin/end constraints or years span.
    cagr_invalid = df["sales_cagr"].isna() | df["profit_cagr"].isna() | df["eps_cagr"].isna()

    rejected_mask = yoy_invalid | cagr_invalid | (df["_years_span"] <= 0)


    rows_generated = int(len(df))
    rows_rejected = int(rejected_mask.sum())

    accepted_df = df.loc[~rejected_mask].copy()
    accepted_df = accepted_df.rename(columns={"year_num": "year"})
    accepted_df = accepted_df[
        [
            "company_id",
            "year",
            "sales_yoy",
            "profit_yoy",
            "eps_yoy",
            "sales_cagr",
            "profit_cagr",
            "eps_cagr",
        ]
    ].copy()



    # Insert into SQLite (clear first)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("DELETE FROM growth_metrics")
    conn.commit()

    accepted_df.to_sql(
        "growth_metrics",
        conn,
        if_exists="append",
        index=False,
    )
    conn.close()

    # Persist audit
    AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    audit_df = pd.DataFrame(
        [
            {
                "table_name": "growth_metrics",
                "rows_generated": rows_generated,
                "rows_rejected": rows_rejected,
            }
        ]
    )
    audit_df.to_csv(AUDIT_PATH, index=False)

    print(
        "Growth metrics engine complete. "
        f"generated={rows_generated}, rejected={rows_rejected}, inserted={len(accepted_df)}"
    )


if __name__ == "__main__":
    main()


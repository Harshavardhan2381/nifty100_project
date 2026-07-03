from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pandas as pd


DB_PATH = Path("nifty100.db")
AUDIT_PATH = Path("data/output/ranking_audit.csv")


def _year_to_norm_year(year_val: object) -> object:
    """Normalize year formats to match across tables.

    derived_ratios.year is like: 'Mar 2016' / 'Dec 2013'
    growth_metrics.year is like: '2014'
    sector_benchmark.year is like: 'Mar 2016'

    We convert:
    - strings containing a 4-digit year -> that year as int
    - ints/floats -> int(year)
    - otherwise -> None
    """

    if year_val is None or (isinstance(year_val, float) and pd.isna(year_val)):
        return None

    s = str(year_val).strip()
    m = re.search(r"(\d{4})", s)
    if m:
        return int(m.group(1))

    # fallback: try numeric
    try:
        return int(float(s))
    except Exception:
        return None


def _minmax_0_100(values: pd.Series, *, invert: bool = False) -> pd.Series:
    v = pd.to_numeric(values, errors="coerce")

    v_min = v.min(skipna=True)
    v_max = v.max(skipna=True)

    out = pd.Series(index=v.index, dtype="float64")

    if pd.isna(v_min) or pd.isna(v_max) or v_max == v_min:
        out[:] = 50.0
        out = out.where(v.notna())
        return out

    scaled = (v - v_min) / (v_max - v_min) * 100.0
    if invert:
        scaled = 100.0 - scaled
    out = scaled
    return out


def _required_columns_present(df: pd.DataFrame, required: list[str]) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")


def _reject_rows(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Spec rejection rules."""

    df = df.copy()
    df["company_id"] = df["company_id"].astype("string")
    df["year"] = df["year"].astype("string")

    duplicate_mask = df.duplicated(subset=["company_id", "year"], keep=False)
    company_null_mask = df["company_id"].isna() | (df["company_id"].str.len() == 0)
    year_null_mask = df["year"].isna() | (df["year"].str.len() == 0)
    overall_null_mask = df["overall_score"].isna()

    reject_mask = duplicate_mask | company_null_mask | year_null_mask | overall_null_mask

    accepted = df.loc[~reject_mask].copy()
    rejected = df.loc[reject_mask].copy()
    return accepted, rejected


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(
            "nifty100.db not found. Rebuild and load data first: "
            "rm -f nifty100.db && python src/etl/loader_db.py && python src/etl/load_data.py"
        )

    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON")

    derived = pd.read_sql_query(
        "SELECT company_id, year, roe, net_margin, debt_equity FROM derived_ratios",
        conn,
    )
    growth = pd.read_sql_query(
        "SELECT company_id, year, sales_yoy, profit_yoy, eps_yoy, sales_cagr, profit_cagr, eps_cagr FROM growth_metrics",
        conn,
    )
    benchmark = pd.read_sql_query(
        "SELECT company_id, year, sector, roe_rank, roce_rank, margin_rank FROM sector_benchmark",
        conn,
    )

    conn.close()

    _required_columns_present(derived, ["company_id", "year", "roe", "net_margin", "debt_equity"])
    _required_columns_present(
        growth,
        ["company_id", "year", "sales_yoy", "profit_yoy", "eps_yoy", "sales_cagr", "profit_cagr", "eps_cagr"],
    )
    _required_columns_present(benchmark, ["company_id", "year", "sector", "roe_rank"])

    # Normalize year for joining
    derived["year_norm"] = derived["year"].apply(_year_to_norm_year)
    growth["year_norm"] = growth["year"].apply(_year_to_norm_year)
    benchmark["year_norm"] = benchmark["year"].apply(_year_to_norm_year)

    # Use normalized year for joins; keep a display year from derived/benchmark
    df = derived.merge(
        growth,
        on=["company_id", "year_norm"],
        how="inner",
        suffixes=("_derived", "_growth"),
    )
    df = df.merge(
        benchmark,
        on=["company_id", "year_norm"],
        how="inner",
        suffixes=("", "_bench"),
    )

    # Choose a canonical display year as the derived 'year' string (e.g. 'Mar 2016')
    df["year"] = df["year_derived"].astype("string")

    # Component inputs
    df["profitability_raw"] = pd.to_numeric(df["net_margin"], errors="coerce")

    growth_components = [
        pd.to_numeric(df["sales_yoy"], errors="coerce"),
        pd.to_numeric(df["profit_yoy"], errors="coerce"),
        pd.to_numeric(df["eps_yoy"], errors="coerce"),
        pd.to_numeric(df["sales_cagr"], errors="coerce"),
        pd.to_numeric(df["profit_cagr"], errors="coerce"),
        pd.to_numeric(df["eps_cagr"], errors="coerce"),
    ]
    df["growth_raw"] = sum(growth_components) / 6.0

    df["leverage_raw"] = pd.to_numeric(df["debt_equity"], errors="coerce")

    # Scores
    df["roe_score"] = _minmax_0_100(df["roe"], invert=False)
    df["growth_score"] = _minmax_0_100(df["growth_raw"], invert=False)
    df["profitability_score"] = _minmax_0_100(df["profitability_raw"], invert=False)
    df["leverage_score"] = _minmax_0_100(df["leverage_raw"], invert=True)

    df["overall_score"] = (
        0.30 * df["roe_score"]
        + 0.30 * df["growth_score"]
        + 0.20 * df["profitability_score"]
        + 0.20 * df["leverage_score"]
    )

    accepted, rejected = _reject_rows(
        df[
            [
                "company_id",
                "year",
                "sector",
                "roe_score",
                "growth_score",
                "profitability_score",
                "leverage_score",
                "overall_score",
            ]
        ]
    )

    # Rankings
    accepted["overall_rank"] = accepted["overall_score"].rank(
        ascending=False, method="dense"
    ).astype("Int64")

    accepted["sector_rank"] = (
        accepted.groupby(["sector", "year"], dropna=False)["overall_score"]
        .rank(ascending=False, method="dense")
        .astype("Int64")
    )

    if accepted.duplicated(subset=["company_id", "year"], keep=False).any():
        raise ValueError("Accepted dataframe still has duplicate (company_id, year) rows")

    # Insert into SQLite
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("DELETE FROM company_rankings")
    conn.commit()

    insert_df = accepted[
        [
            "company_id",
            "year",
            "overall_score",
            "overall_rank",
            "sector_rank",
            "roe_score",
            "growth_score",
            "profitability_score",
            "leverage_score",
        ]
    ].copy()

    # SQLite schema for company_rankings does not include sector/company_roe etc.
    # so only the columns present in the table are inserted.
    insert_df.to_sql("company_rankings", conn, if_exists="append", index=False)

    conn.commit()
    conn.close()

    # Audit
    AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {
                "table_name": "company_rankings",
                "rows_generated": int(len(df)),
                "rows_rejected": int(len(rejected)),
            }
        ]
    ).to_csv(AUDIT_PATH, index=False)

    print(
        "Ranking engine complete. "
        f"generated={len(df)}, rejected={len(rejected)}, inserted={len(insert_df)}"
    )


if __name__ == "__main__":
    main()


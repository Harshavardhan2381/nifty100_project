from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd


DB_PATH = Path("nifty100.db")
AUDIT_PATH = Path("data/output/ratio_audit.csv")


def _safe_div(num: pd.Series, denom: pd.Series) -> pd.Series:
    """Divide while preventing divide-by-zero (returns NaN where denom==0)."""
    return (num / denom).where(denom != 0)



def _required_columns_present(df: pd.DataFrame, required: list[str]) -> bool:
    return all(c in df.columns for c in required)


def _compute_ratios(joined: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Return (ratios_df, rejected_mask)."""

    df = joined.copy()

    # Denominators
    equity_plus_reserves = df["equity_capital"].astype("float") + df["reserves"].astype(
        "float"
    )
    sales = df["sales"].astype("float")
    total_assets = df["total_assets"].astype("float")
    interest = df["interest"].astype("float")

    # EPS growth needs previous_eps per company
    df["eps"] = pd.to_numeric(df["eps"], errors="coerce")
    df["year"] = df["year"].astype("string")

    df = df.sort_values(["company_id", "year"])
    df["previous_eps"] = df.groupby("company_id")["eps"].shift(1)

    eps = pd.to_numeric(df["eps"], errors="coerce")
    previous_eps = pd.to_numeric(df["previous_eps"], errors="coerce")

    # Compute ratios
    df["debt_equity"] = _safe_div(
        pd.to_numeric(df["borrowings"], errors="coerce"), equity_plus_reserves
    )
    df["net_margin"] = _safe_div(pd.to_numeric(df["net_profit"], errors="coerce"), sales) * 100
    df["operating_margin"] = _safe_div(
        pd.to_numeric(df["operating_profit"], errors="coerce"), sales
    ) * 100
    df["roe"] = _safe_div(pd.to_numeric(df["net_profit"], errors="coerce"), equity_plus_reserves) * 100
    df["asset_turnover"] = _safe_div(sales, total_assets)
    df["interest_coverage"] = _safe_div(
        pd.to_numeric(df["profit_before_tax"], errors="coerce"), interest
    )
    df["eps_growth"] = _safe_div((eps - previous_eps), previous_eps) * 100

    # Rejection mask for any divide-by-zero/required-null denominator
    # - debt_equity and roe: equity_plus_reserves must be non-null and != 0
    # - net_margin and operating_margin: sales must be non-null and != 0
    # - asset_turnover: total_assets must be non-null and != 0
    # - interest_coverage: interest must be non-null and != 0
    # - eps_growth: previous_eps must be non-null and != 0

    rejected_mask = (
        equity_plus_reserves.isna()
        | (equity_plus_reserves == 0)
        | sales.isna()
        | (sales == 0)
        | total_assets.isna()
        | (total_assets == 0)
        | interest.isna()
        | (interest == 0)
        | previous_eps.isna()
        | (previous_eps == 0)
    )

    ratios_df = df[
        [
            "company_id",
            "year",
            "debt_equity",
            "net_margin",
            "operating_margin",
            "roe",
            "asset_turnover",
            "interest_coverage",
            "eps_growth",
        ]
    ].copy()

    return ratios_df, rejected_mask


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(
            "nifty100.db not found. Rebuild and load data first: "
            "rm -f nifty100.db && python src/etl/loader_db.py && python src/etl/load_data.py"
        )

    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON")

    # Join as specified
    query = """
    SELECT
        p.company_id,
        p.year,
        p.sales,
        p.operating_profit,
        p.net_profit,
        p.eps,

        b.equity_capital,
        b.reserves,
        b.borrowings,
        b.total_assets,

        p.interest,
        p.profit_before_tax
    FROM profitandloss p
    JOIN balancesheet b
    ON p.company_id = b.company_id
    AND p.year = b.year
    """

    joined = pd.read_sql_query(query, conn)
    conn.close()

    required = [
        "company_id",
        "year",
        "sales",
        "operating_profit",
        "net_profit",
        "eps",
        "equity_capital",
        "reserves",
        "borrowings",
        "total_assets",
        "interest",
        "profit_before_tax",
    ]
    if not _required_columns_present(joined, required):
        missing = [c for c in required if c not in joined.columns]
        raise ValueError(f"Missing columns from join result: {missing}")

    ratios_df, rejected_mask = _compute_ratios(joined)

    rows_generated = int(len(ratios_df))
    rows_rejected = int(rejected_mask.sum())

    accepted_df = ratios_df.loc[~rejected_mask].copy()

    # Insert results (idempotent rerun for Day 08)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("DELETE FROM derived_ratios")
    conn.commit()

    accepted_df.to_sql(
        "derived_ratios",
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
                "table_name": "derived_ratios",
                "rows_generated": rows_generated,
                "rows_rejected": rows_rejected,
            }
        ]
    )
    audit_df.to_csv(AUDIT_PATH, index=False)

    print(
        "Ratio engine complete. "
        f"generated={rows_generated}, rejected={rows_rejected}, inserted={len(accepted_df)}"
    )


if __name__ == "__main__":
    main()


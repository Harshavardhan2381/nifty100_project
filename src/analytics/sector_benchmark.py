from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd


DB_PATH = Path("nifty100.db")
AUDIT_PATH = Path("data/output/sector_benchmark_audit.csv")


def _validate_and_reject(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (accepted_df, rejected_df) based on spec rejection rules."""

    # Spec rules
    reject_reasons: dict[str, pd.Series] = {
        "sector_null": df["sector"].isna(),
        "ratios_any_null": df[["roe", "roce", "net_margin", "debt_equity"]].isna().any(
            axis=1
        ),
        # Duplicate company/year entries
        "duplicate_company_year": df.duplicated(subset=["company_id", "year"], keep=False),
    }

    # company not mapped to sector: after join, missing sector will be NaN
    # (so already covered by sector_null)

    reject_mask = pd.Series(False, index=df.index)
    for m in reject_reasons.values():
        reject_mask = reject_mask | m

    accepted = df.loc[~reject_mask].copy()
    rejected = df.loc[reject_mask].copy()

    # Attach rejection reason (best-effort)
    if not rejected.empty:
        reason_cols = list(reject_reasons.keys())
        reasons_df = pd.DataFrame(index=rejected.index)
        for rc in reason_cols:
            reasons_df[rc] = reject_reasons[rc].loc[rejected.index]
        rejected["rejection_reason"] = reasons_df.apply(
            lambda row: ";".join([c for c, v in row.items() if v]), axis=1
        )

    return accepted, rejected


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(
            "nifty100.db not found. Rebuild and load data first: "
            "rm -f nifty100.db && python src/etl/loader_db.py && python src/etl/load_data.py"
        )

    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON")

    # Master dataset
    # - companies: company_name, roce_percentage
    # - sectors: sector mapping
    # - derived_ratios: roe, net_margin, debt_equity
    query = """
    SELECT
        c.id AS company_id,
        c.company_name,
        s.sector,
        d.year,
        d.roe AS roe,
        c.roce_percentage AS roce,
        d.net_margin AS net_margin,
        d.debt_equity AS debt_equity
    FROM derived_ratios d
    JOIN companies c
      ON c.id = d.company_id
    JOIN sectors s
      ON s.company_id = c.id
    WHERE s.sector IS NOT NULL
    """


    master_df = pd.read_sql_query(query, conn)
    conn.close()

    # Compute sector averages by (sector, year)
    sector_avg = (
        master_df.groupby(["sector", "year"], as_index=False)
        .agg(
            sector_avg_roe=("roe", "mean"),
            sector_avg_roce=("roce", "mean"),
            sector_avg_net_margin=("net_margin", "mean"),
            sector_avg_debt_equity=("debt_equity", "mean"),
        )
    )

    # Merge averages back to company-level
    benchmark_df = master_df.merge(
        sector_avg,
        on=["sector", "year"],
        how="left",
    )

    # Rename to required schema column names
    benchmark_df = benchmark_df.rename(
        columns={
            "roe": "company_roe",
            "roce": "company_roce",
            "net_margin": "company_net_margin",
            "debt_equity": "company_debt_equity",
        }
    )

    # Ranking within each sector/year
    # Dense ranking: 1 = highest
    benchmark_df["roe_rank"] = benchmark_df.groupby(["sector", "year"])[
        "company_roe"
    ].rank(ascending=False, method="dense").astype("Int64")

    benchmark_df["roce_rank"] = benchmark_df.groupby(["sector", "year"])[
        "company_roce"
    ].rank(ascending=False, method="dense").astype("Int64")

    benchmark_df["margin_rank"] = benchmark_df.groupby(["sector", "year"])[
        "company_net_margin"
    ].rank(ascending=False, method="dense").astype("Int64")

    # Apply validation/rejection rules
    # For rule logic we need original columns
    validation_df = benchmark_df.rename(
        columns={
            "company_roe": "roe",
            "company_roce": "roce",
            "company_net_margin": "net_margin",
            "company_debt_equity": "debt_equity",
        }
    )

    accepted, rejected = _validate_and_reject(validation_df)

    # Ensure columns exist in expected schema
    final_cols = [
        "company_id",
        "sector",
        "year",
        "company_roe",
        "sector_avg_roe",
        "company_roce",
        "sector_avg_roce",
        "company_net_margin",
        "sector_avg_net_margin",
        "company_debt_equity",
        "sector_avg_debt_equity",
        "roe_rank",
        "roce_rank",
        "margin_rank",
    ]

    # Build final dataframe for insert.
    # accepted currently has columns: company_id, company_name, sector, year,
    # and (roe, roce, net_margin, debt_equity) since we used validation_df for rejection.
    insert_df = accepted.rename(
        columns={
            "roe": "company_roe",
            "roce": "company_roce",
            "net_margin": "company_net_margin",
            "debt_equity": "company_debt_equity",
        }
    )[final_cols]



    # Insert into SQLite (truncate first)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("DELETE FROM sector_benchmark")
    conn.commit()

    insert_df.to_sql(
        "sector_benchmark",
        conn,
        if_exists="append",
        index=False,
    )

    conn.commit()
    conn.close()

    # Audit
    AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    audit_df = pd.DataFrame(
        [
            {
                "table_name": "sector_benchmark",
                "rows_generated": int(len(benchmark_df)),
                "rows_rejected": int(len(rejected)),
            }
        ]
    )
    audit_df.to_csv(AUDIT_PATH, index=False)

    print(
        "Sector benchmark complete. "
        f"generated={len(benchmark_df)}, inserted={len(insert_df)}, rejected={len(rejected)}"
    )


if __name__ == "__main__":
    main()


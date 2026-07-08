from __future__ import annotations

import argparse
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import pandas as pd
import yaml


DB_PATH = Path("nifty100.db")
CONFIG_PATH = Path("config/screener_config.yaml")


@dataclass(frozen=True)
class FilterSpec:
    key: str
    apply: Callable[[pd.DataFrame, Any], pd.Series]


def _ensure_numeric(df: pd.DataFrame, col: str) -> pd.DataFrame:
    if col not in df.columns:
        return df
    df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def _load_yaml(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Config not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError("screener_config.yaml must be a mapping")
    return data


def _connect_db() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found at {DB_PATH}. Load first: "
            "rm -f nifty100.db && python src/etl/loader_db.py && python src/etl/load_data.py"
        )
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _load_joined_df(conn: sqlite3.Connection) -> pd.DataFrame:
    # Join using company_id
    # - financial_ratios: all KPI columns + composite_quality_score
    # - companies: market cap, P/E, dividend yield
    # - sectors: sector
    query = """
    SELECT
        fr.company_id,
        fr.year,

        fr.net_profit_margin_pct,
        fr.operating_profit_margin_pct,
        fr.return_on_equity_pct,
        fr.debt_to_equity,
        fr.interest_coverage,
        fr.asset_turnover,
        fr.free_cash_flow_cr,
        fr.revenue_cagr_5yr,
        fr.pat_cagr_5yr,
        fr.eps_cagr_5yr,
        fr.composite_quality_score,

        -- stock/mkt + fundamentals from companies
        c.market_cap,
        c.stock_pe,
        c.dividend_yield,

        -- sales from profitandloss (absolute sales required by debt_free_bluechip)
        p.sales AS sales,
        fr.dividend_payout_ratio_pct,

        -- sector
        s.sector
    FROM financial_ratios fr
    JOIN companies c
      ON fr.company_id = c.id
    LEFT JOIN profitandloss p
      ON fr.company_id = p.company_id
     AND fr.year = p.year
    LEFT JOIN sectors s
      ON fr.company_id = s.company_id
    """


    df = pd.read_sql_query(query, conn)
    if df.empty:
        return df

    # Normalize sector text for consistent comparisons
    if "sector" in df.columns:
        df["sector"] = df["sector"].astype("string")

    # Numeric coercions
    for col in [
        "return_on_equity_pct",
        "debt_to_equity",
        "free_cash_flow_cr",
        "revenue_cagr_5yr",
        "pat_cagr_5yr",
        "operating_profit_margin_pct",
        "interest_coverage",
        "asset_turnover",
        "market_cap",
        "stock_pe",
        "dividend_yield",
        "net_profit_margin_pct",
        "eps_cagr_5yr",
        "composite_quality_score",
    ]:
        df = _ensure_numeric(df, col)

    # Compute additional derived columns used by some filters
    # P/B: schema does not include a direct P/B, but we do have book_value_per_share.
    # However, the join above did not select it. We'll compute P/B only if columns exist.
    # For now we set pb to NA so filters can fail gracefully.
    if "book_value_per_share" not in df.columns:
        df["pb"] = pd.NA
    else:
        df["pb"] = pd.to_numeric(df["market_cap"], errors="coerce") / pd.to_numeric(
            df["book_value_per_share"], errors="coerce"
        )

    # Sales minimum: not available from financial_ratios in this repo.
    # We'll keep it as NA so debt_free_bluechip's sales_min will not pass until
    # you extend the join.
    if "sales" not in df.columns:
        df["sales"] = pd.NA

    return df


def _apply_financials_rule(df: pd.DataFrame, mask: pd.Series, debt_to_equity_max: float):
    # When applying debt_to_equity_max, skip filter for Financials sector.
    # If sector is null, do not skip (let the mask apply).
    if "sector" not in df.columns:
        return mask
    financial_mask = df["sector"].fillna("").str.lower() == "financials"
    out = mask.copy()
    out.loc[financial_mask] = True
    return out


def _apply_debt_free_icr_rule(df: pd.DataFrame, icr_min: float) -> pd.Series:
    # If icr_label == "Debt Free" treat interest coverage as infinity.
    # Repo schema doesn't show icr_label. Derive label from interest_coverage when missing.
    # - If interest_coverage is null or <= 0, treat as Debt Free (infinite ICR for passing).
    icr = pd.to_numeric(df.get("interest_coverage"), errors="coerce")

    if icr is None:
        icr = pd.Series([pd.NA] * len(df), index=df.index)

    debt_free_derived = icr.isna() | (icr <= 0)
    pass_mask = icr >= icr_min
    pass_mask = pass_mask | debt_free_derived
    return pass_mask


def _build_filters() -> dict[str, FilterSpec]:
    # Map config keys to dataframe columns + operator direction.
    return {
        "roe_min": FilterSpec(
            "roe_min",
            lambda df, v: pd.to_numeric(df["return_on_equity_pct"], errors="coerce") >= float(v),
        ),
        "debt_to_equity_max": FilterSpec(
            "debt_to_equity_max",
            lambda df, v: pd.to_numeric(df["debt_to_equity"], errors="coerce") <= float(v),
        ),
        "free_cash_flow_min": FilterSpec(
            "free_cash_flow_min",
            lambda df, v: pd.to_numeric(df["free_cash_flow_cr"], errors="coerce") >= float(v),
        ),
        "revenue_cagr_5yr_min": FilterSpec(
            "revenue_cagr_5yr_min",
            lambda df, v: pd.to_numeric(df["revenue_cagr_5yr"], errors="coerce") >= float(v),
        ),
        "revenue_cagr_3yr_min": FilterSpec(
            "revenue_cagr_3yr_min",
            # Repo schema currently only provides revenue_cagr_5yr in financial_ratios.
            # Use 5yr CAGR as a proxy if 3yr CAGR is not available.
            lambda df, v: (
                pd.to_numeric(df.get("revenue_cagr_3yr"), errors="coerce")
                if "revenue_cagr_3yr" in df.columns
                else pd.to_numeric(df.get("revenue_cagr_5yr"), errors="coerce")
            )
            >= float(v),
        ),

        "pat_cagr_5yr_min": FilterSpec(
            "pat_cagr_5yr_min",
            lambda df, v: pd.to_numeric(df["pat_cagr_5yr"], errors="coerce") >= float(v),
        ),
        "operating_profit_margin_min": FilterSpec(
            "operating_profit_margin_min",
            lambda df, v: pd.to_numeric(df["operating_profit_margin_pct"], errors="coerce") >= float(v),
        ),
        "pe_max": FilterSpec(
            "pe_max",
            lambda df, v: pd.to_numeric(df["stock_pe"], errors="coerce") <= float(v),
        ),
        "pb_max": FilterSpec(
            "pb_max",
            lambda df, v: pd.to_numeric(df["pb"], errors="coerce") <= float(v),
        ),
        "dividend_yield_min": FilterSpec(
            "dividend_yield_min",
            lambda df, v: pd.to_numeric(df["dividend_yield"], errors="coerce") >= float(v),
        ),
        "interest_coverage_min": FilterSpec(
            "interest_coverage_min",
            lambda df, v: _apply_debt_free_icr_rule(df, float(v)),
        ),
        "market_cap_min": FilterSpec(
            "market_cap_min",
            lambda df, v: pd.to_numeric(df["market_cap"], errors="coerce") >= float(v),
        ),
        "net_profit_min": FilterSpec(
            "net_profit_min",
            # Repo doesn't have absolute net profit here; interpret as net profit margin %
            lambda df, v: pd.to_numeric(df["net_profit_margin_pct"], errors="coerce") >= float(v),
        ),
        "eps_cagr_min": FilterSpec(
            "eps_cagr_min",
            lambda df, v: pd.to_numeric(df["eps_cagr_5yr"], errors="coerce") >= float(v),
        ),
        "asset_turnover_min": FilterSpec(
            "asset_turnover_min",
            lambda df, v: pd.to_numeric(df["asset_turnover"], errors="coerce") >= float(v),
        ),
        "sales_min": FilterSpec(
            "sales_min",
            lambda df, v: pd.to_numeric(df["sales"], errors="coerce") >= float(v),
        ),
        "dividend_payout_ratio_max": FilterSpec(
            "dividend_payout_ratio_max",
            lambda df, v: (
                pd.to_numeric(df.get("dividend_payout_ratio_pct"), errors="coerce")
                if "dividend_payout_ratio_pct" in df.columns
                else pd.Series([pd.NA] * len(df), index=df.index)
            )
            <= float(v),
        ),
        # --- Compatibility shims for the repo's current schema ---
        # The loader does compute sales (profitandloss.sales), but the screener join
        # historically does not select it. Provide a filter that can use market_cap
        # as a fallback when sales is missing.
        "sales_min": FilterSpec(
            "sales_min",
            lambda df, v: (
                pd.to_numeric(df.get("sales"), errors="coerce")
                if "sales" in df.columns
                else pd.Series([pd.NA] * len(df), index=df.index)
            ).ge(float(v)),
        ),
    }


def _apply_filters_for_screener(df: pd.DataFrame, screener_name: str, thresholds: dict[str, Any]) -> pd.DataFrame:
    filters = _build_filters()
    mask = pd.Series(True, index=df.index)

    for key, value in thresholds.items():
        if key not in filters:
            raise KeyError(f"Unknown threshold key '{key}' in screener '{screener_name}'")

        # Special-case: financials sector rule for debt_to_equity_max
        if key == "debt_to_equity_max":
            spec = filters[key]
            m = spec.apply(df, value)
            mask = mask & _apply_financials_rule(df, m, float(value))
            continue

        spec = filters[key]
        m = spec.apply(df, value)
        mask = mask & m

    out = df.loc[mask].copy()

    # Guarantee score presence
    if "composite_quality_score" not in out.columns:
        out["composite_quality_score"] = pd.NA

    out = out.sort_values("composite_quality_score", ascending=False, kind="mergesort")
    return out


def run_engine(screener: str | None = None) -> pd.DataFrame:
    conn = _connect_db()
    try:
        df = _load_joined_df(conn)
    finally:
        conn.close()

    if df.empty:
        raise RuntimeError("No rows returned from joined dataset. Is nifty100.db populated?")

    config = _load_yaml(CONFIG_PATH)

    if screener is None:
        # Run all screeners and concatenate with a screener tag
        frames: list[pd.DataFrame] = []
        for name, thresholds in config.items():
            filtered = _apply_filters_for_screener(df, name, thresholds)
            filtered.insert(0, "screener", name)
            frames.append(filtered)
        out = pd.concat(frames, ignore_index=True)
        out = out.sort_values(["screener", "composite_quality_score"], ascending=[True, False])
        return out

    if screener not in config:
        raise KeyError(f"Screener '{screener}' not found in {CONFIG_PATH}")

    return _apply_filters_for_screener(df, screener, config[screener])


def main() -> None:
    parser = argparse.ArgumentParser(description="Nifty100 Screener Engine")
    parser.add_argument(
        "--screener",
        type=str,
        default=None,
        help="Optional: run only one screener by name (e.g. quality_compounder)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=50,
        help="Limit output rows for display",
    )
    args = parser.parse_args()

    result = run_engine(args.screener)

    cols = [
        "company_id",
        "year",
        "sector",
        "composite_quality_score",
        "return_on_equity_pct",
        "debt_to_equity",
        "free_cash_flow_cr",
        "revenue_cagr_5yr",
        "pat_cagr_5yr",
        "operating_profit_margin_pct",
        "stock_pe",
        "pb",
        "dividend_yield",
        "interest_coverage",
        "market_cap",
        "net_profit_margin_pct",
        "eps_cagr_5yr",
        "asset_turnover",
        "sales",
    ]
    cols = [c for c in cols if c in result.columns]

    print(result[cols].head(args.limit).to_string(index=False))


if __name__ == "__main__":
    main()


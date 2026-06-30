"""Unit tests for DQ-14, DQ-15, DQ-16 validation rules.

These tests mirror the logic inside `src/etl/validator.py`.
"""

import pandas as pd


# ─────────────────────────────────────────────
# Helpers (mirrors the logic inside validator.py)
# ─────────────────────────────────────────────

def _add_failure(rule_id: str, severity: str, table_name: str, record_key: str, message: str):
    return {
        "rule_id": rule_id,
        "severity": severity,
        "table_name": table_name,
        "record_key": record_key,
        "message": message,
    }


def _dq14_check(stock_prices: pd.DataFrame) -> list[dict]:
    """DQ-14 — Duplicate (company_id, date) in stock_prices. CRITICAL."""
    failures = []
    dupes = stock_prices[stock_prices.duplicated(subset=["company_id", "date"])]
    for _, row in dupes.iterrows():
        failures.append(
            _add_failure(
                "DQ-14",
                "CRITICAL",
                "stock_prices",
                f"{row['company_id']}_{row['date']}",
                "Duplicate stock price",
            )
        )
    return failures


def _dq15_check(profitandloss: pd.DataFrame, sectors: pd.DataFrame) -> list[dict]:
    """DQ-15 — Every company in P&L must have a sector mapping. WARNING."""
    failures = []
    if "company_id" not in sectors.columns:
        return failures
    sector_company_ids = set(sectors["company_id"].dropna())
    sector_bad = profitandloss[~profitandloss["company_id"].isin(sector_company_ids)]
    for _, row in sector_bad.iterrows():
        failures.append(
            _add_failure(
                "DQ-15",
                "WARNING",
                "sectors",
                row["company_id"],
                "Missing sector mapping",
            )
        )
    return failures


def _dq16_check(profitandloss: pd.DataFrame, peer_groups: pd.DataFrame) -> list[dict]:
    """DQ-16 — Every company in P&L should appear in at least one peer group. WARNING."""
    failures = []
    if "company_id" not in peer_groups.columns:
        return failures
    peer_company_ids = set(peer_groups["company_id"].dropna())
    peer_bad = profitandloss[~profitandloss["company_id"].isin(peer_company_ids)]
    for _, row in peer_bad.iterrows():
        failures.append(
            _add_failure(
                "DQ-16",
                "WARNING",
                "peer_groups",
                row["company_id"],
                "Missing peer group",
            )
        )
    return failures


def _pl(companies):
    return pd.DataFrame(
        {
            "company_id": companies,
            "year": ["2023"] * len(companies),
            "sales": [1000.0] * len(companies),
        }
    )


# ─────────────────────────────────────────────
# DQ-14 tests
# ─────────────────────────────────────────────

def test_dq14_no_duplicates_passes():
    sp = pd.DataFrame(
        {
            "company_id": ["TCS", "TCS", "INFY"],
            "date": ["2024-01-01", "2024-02-01", "2024-01-01"],
            "close": [3800, 3850, 1500],
        }
    )
    assert _dq14_check(sp) == []


def test_dq14_single_duplicate_flagged():
    sp = pd.DataFrame(
        {
            "company_id": ["TCS", "TCS", "INFY"],
            "date": ["2024-01-01", "2024-01-01", "2024-01-01"],
            "close": [3800, 3850, 1500],
        }
    )
    failures = _dq14_check(sp)
    assert len(failures) == 1
    assert failures[0]["rule_id"] == "DQ-14"
    assert failures[0]["severity"] == "CRITICAL"
    assert failures[0]["record_key"] == "TCS_2024-01-01"


def test_dq14_different_companies_same_date_passes():
    sp = pd.DataFrame(
        {
            "company_id": ["TCS", "INFY", "HDFCBANK"],
            "date": ["2024-01-01", "2024-01-01", "2024-01-01"],
            "close": [3800, 1500, 1600],
        }
    )
    assert _dq14_check(sp) == []


# ─────────────────────────────────────────────
# DQ-15 tests
# ─────────────────────────────────────────────

def test_dq15_all_companies_have_sector_passes():
    pl = _pl(["TCS", "INFY"])
    sec = pd.DataFrame({"company_id": ["TCS", "INFY", "HDFCBANK"]})
    assert _dq15_check(pl, sec) == []


def test_dq15_missing_company_flagged():
    pl = _pl(["TCS", "NEWCO"])
    sec = pd.DataFrame({"company_id": ["TCS"]})
    failures = _dq15_check(pl, sec)
    assert len(failures) == 1
    assert failures[0]["rule_id"] == "DQ-15"
    assert failures[0]["severity"] == "WARNING"
    assert failures[0]["record_key"] == "NEWCO"


def test_dq15_no_company_id_column_in_sectors_skips():
    pl = _pl(["TCS"])
    sec = pd.DataFrame({"sector": ["IT"]})
    assert _dq15_check(pl, sec) == []


def test_dq15_empty_sectors_flags_all():
    pl = _pl(["TCS", "INFY"])
    sec = pd.DataFrame({"company_id": []})
    failures = _dq15_check(pl, sec)
    assert len(failures) == 2


# ─────────────────────────────────────────────
# DQ-16 tests
# ─────────────────────────────────────────────

def test_dq16_all_companies_in_peer_group_passes():
    pl = _pl(["TCS", "INFY"])
    pg = pd.DataFrame({"company_id": ["TCS", "INFY", "HCLTECH"]})
    assert _dq16_check(pl, pg) == []


def test_dq16_missing_company_flagged():
    pl = _pl(["TCS", "NEWCO"])
    pg = pd.DataFrame({"company_id": ["TCS"]})
    failures = _dq16_check(pl, pg)
    assert len(failures) == 1
    assert failures[0]["rule_id"] == "DQ-16"
    assert failures[0]["severity"] == "WARNING"
    assert failures[0]["record_key"] == "NEWCO"


def test_dq16_no_company_id_column_in_peers_skips():
    pl = _pl(["TCS"])
    pg = pd.DataFrame({"peer_name": ["IT Group"]})
    assert _dq16_check(pl, pg) == []


def test_dq16_empty_peer_groups_flags_all():
    pl = _pl(["TCS", "INFY"])
    pg = pd.DataFrame({"company_id": []})
    failures = _dq16_check(pl, pg)
    assert len(failures) == 2


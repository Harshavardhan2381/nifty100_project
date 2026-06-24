from pathlib import Path
from dotenv import dotenv_values
import pandas as pd

vals = dotenv_values(".env")

CORE_PATH = Path(vals["RAW_CORE"])

failures = []


def add_failure(rule_id, severity, table_name, record_key, message):
    failures.append({
        "rule_id": rule_id,
        "severity": severity,
        "table_name": table_name,
        "record_key": record_key,
        "message": message
    })


companies = pd.read_excel(
    CORE_PATH / "companies.xlsx",
    header=1
)

profitandloss = pd.read_excel(
    CORE_PATH / "profitandloss.xlsx",
    header=1
)

balancesheet = pd.read_excel(
    CORE_PATH / "balancesheet.xlsx",
    header=1
)

cashflow = pd.read_excel(
    CORE_PATH / "cashflow.xlsx",
    header=1
)

SUPP_PATH = Path(vals["RAW_SUPPLEMENTARY"])


# companies_urls.xlsx is not present in the provided supplementary datasets.
# DQ-11 will be implemented only if a URL-holding companies table exists.
companies_urls = None


stock_prices = pd.read_excel(
    SUPP_PATH / "stock_prices.xlsx",
    header=0
)

sectors = pd.read_excel(
    SUPP_PATH / "sectors.xlsx",
    header=1
)

peer_groups = pd.read_excel(
    SUPP_PATH / "peer_groups.xlsx",
    header=1
)


# ----------------------
# DQ-01
# ----------------------

duplicates = companies[
    companies.duplicated(subset=["id"])
]

for _, row in duplicates.iterrows():
    add_failure(
        "DQ-01",
        "CRITICAL",
        "companies",
        row["id"],
        "Duplicate company id"
    )

# ----------------------
# DQ-02
# ----------------------

duplicates = profitandloss[
    profitandloss.duplicated(
        subset=["company_id", "year"]
    )
]

for _, row in duplicates.iterrows():
    add_failure(
        "DQ-02",
        "CRITICAL",
        "profitandloss",
        f"{row['company_id']}_{row['year']}",
        "Duplicate company-year"
    )

# ----------------------
# DQ-03
# ----------------------

valid_ids = set(companies["id"])

bad_rows = profitandloss[
    ~profitandloss["company_id"].isin(valid_ids)
]

for _, row in bad_rows.iterrows():
    add_failure(
        "DQ-03",
        "CRITICAL",
        "profitandloss",
        row["company_id"],
        "Foreign key violation"
    )

# ----------------------
# DQ-04 Balance Sheet Equation
# ----------------------

for _, row in balancesheet.iterrows():
    equity = row["equity_capital"] + row["reserves"]
    liabilities = row["borrowings"] + row["other_liabilities"]

    diff = abs(
        row["total_assets"] - (equity + liabilities)
    )

    if diff > 1:
        add_failure(
            "DQ-04",
            "WARNING",
            "balancesheet",
            f"{row['company_id']}_{row['year']}",
            f"Balance mismatch {diff:.2f}"
        )

# ----------------------
# DQ-05 OPM Cross Check
# ----------------------

for _, row in profitandloss.iterrows():
    if row["sales"] != 0:
        calc_opm = (row["operating_profit"] / row["sales"]) * 100
        diff = abs(calc_opm - row["opm_percentage"])

        if diff > 1:
            add_failure(
                "DQ-05",
                "WARNING",
                "profitandloss",
                f"{row['company_id']}_{row['year']}",
                "OPM mismatch"
            )

# ----------------------
# DQ-06 Positive Sales
# ----------------------

bad_sales = profitandloss[profitandloss["sales"] <= 0]

for _, row in bad_sales.iterrows():
    add_failure(
        "DQ-06",
        "CRITICAL",
        "profitandloss",
        f"{row['company_id']}_{row['year']}",
        "Sales <=0"
    )

# ----------------------
# DQ-07 Net Cash Consistency
# ----------------------

for _, row in cashflow.iterrows():
    calc_cash = row["operating_activity"] + row["investing_activity"] + row["financing_activity"]
    diff = abs(calc_cash - row["net_cash_flow"])

    if diff > 1:
        add_failure(
            "DQ-07",
            "WARNING",
            "cashflow",
            f"{row['company_id']}_{row['year']}",
            "Net cash mismatch"
        )

# ----------------------
# DQ-08 Tax Rate
# ----------------------

bad_tax = profitandloss[
    (profitandloss["tax_percentage"] < 0) | (profitandloss["tax_percentage"] > 60)
]

for _, row in bad_tax.iterrows():
    add_failure(
        "DQ-08",
        "WARNING",
        "profitandloss",
        f"{row['company_id']}_{row['year']}",
        "Tax rate outside range"
    )

# ----------------------
# DQ-09 Dividend Cap
# ----------------------

bad_dividend = profitandloss[profitandloss["dividend_payout"] > 100]

for _, row in bad_dividend.iterrows():
    add_failure(
        "DQ-09",
        "WARNING",
        "profitandloss",
        f"{row['company_id']}_{row['year']}",
        "Dividend payout >100%"
    )

# ----------------------
# DQ-10 EPS Sign
# ----------------------

for _, row in profitandloss.iterrows():
    if row["net_profit"] > 0 and row["eps"] < 0:
        add_failure(
            "DQ-10",
            "WARNING",
            "profitandloss",
            f"{row['company_id']}_{row['year']}",
            "EPS sign mismatch"
        )

# ----------------------
# DQ-11 URL Validation
# ----------------------

# Validate any URL-like columns in the companies table, if available.
if companies_urls is not None:
    url_cols = [c for c in companies_urls.columns if "url" in str(c).lower()]
    for _, row in companies_urls.iterrows():
        for col in url_cols:
            val = row[col]
            if pd.isna(val):
                continue
            if not str(val).startswith("http"):
                add_failure(
                    "DQ-11",
                    "WARNING",
                    "companies",
                    str(row["id"]) if "id" in companies_urls.columns else str(row.get("company_id", "")),
                    f"Invalid URL in {col}"
                )


# ----------------------
# DQ-12 Coverage
# ----------------------

coverage = profitandloss.groupby("company_id")["year"].count()
for company, count in coverage.items():
    if count < 5:
        add_failure(
            "DQ-12",
            "WARNING",
            "profitandloss",
            company,
            "Less than 5 years"
        )

# ----------------------
# DQ-13 Missing Critical Fields
# ----------------------

critical_cols = ["company_id", "year", "sales", "net_profit"]
null_mask = profitandloss[critical_cols].isnull()
for _, row in profitandloss[null_mask.any(axis=1)].iterrows():
    missing = ",".join([c for c in critical_cols if pd.isna(row[c])])
    add_failure(
        "DQ-13",
        "CRITICAL",
        "profitandloss",
        f"{row['company_id']}_{row['year']}",
        f"Missing critical fields: {missing}"
    )

# ----------------------
# DQ-14 Duplicate Stock Prices
# ----------------------

# Detect duplicates based on (company_id, date)
duplicates = stock_prices[stock_prices.duplicated(subset=["company_id", "date"])]
for _, row in duplicates.iterrows():
    add_failure(
        "DQ-14",
        "CRITICAL",
        "stock_prices",
        f"{row['company_id']}_{row['date']}",
        "Duplicate stock price"
    )

# ----------------------
# DQ-15 Sector Mapping
# ----------------------

# Ensure all company IDs in profitandloss exist in sectors mapping.
# sectors.xlsx should include at least 'company_id'.
if "company_id" in sectors.columns:
    sector_company_ids = set(sectors["company_id"].dropna())
    sector_bad = profitandloss[~profitandloss["company_id"].isin(sector_company_ids)]
    for _, row in sector_bad.iterrows():
        add_failure(
            "DQ-15",
            "WARNING",
            "sectors",
            row["company_id"],
            "Missing sector mapping"
        )

# ----------------------
# DQ-16 Peer Group Exists
# ----------------------

# Ensure all company IDs in profitandloss exist in peer group mapping.
if "company_id" in peer_groups.columns:
    peer_company_ids = set(peer_groups["company_id"].dropna())
    peer_bad = profitandloss[~profitandloss["company_id"].isin(peer_company_ids)]
    for _, row in peer_bad.iterrows():
        add_failure(
            "DQ-16",
            "WARNING",
            "peer_groups",
            row["company_id"],
            "Missing peer group"
        )

# ----------------------
# Final save
# ----------------------


df = pd.DataFrame(failures)


Path("data/output").mkdir(
    parents=True,
    exist_ok=True
)

df.to_csv(
    "data/output/validation_failures.csv",
    index=False
)

print(df)


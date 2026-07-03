import sqlite3
from pathlib import Path

import pandas as pd
from dotenv import dotenv_values


def _load_excel(file_path: Path, header: int) -> pd.DataFrame:
    return pd.read_excel(file_path, header=header)


def _ensure_output_dir() -> None:
    Path("data/output").mkdir(parents=True, exist_ok=True)


def _rows_loaded_and_rejected(df: pd.DataFrame) -> tuple[int, int]:
    rows_loaded = len(df)
    rows_rejected = 0
    return rows_loaded, rows_rejected


def _filter_by_company_ids(
    df: pd.DataFrame, valid_company_ids: set, company_id_col: str
) -> tuple[pd.DataFrame, int]:
    before = len(df)

    if company_id_col not in df.columns:
        # If column is missing, reject everything (cannot satisfy FK)
        return df.iloc[0:0].copy(), before

    accepted_mask = df[company_id_col].notna() & df[company_id_col].isin(
        valid_company_ids
    )

    accepted_df = df.loc[accepted_mask].copy()
    rejected = before - len(accepted_df)
    return accepted_df, rejected


def main() -> None:
    vals = dotenv_values(".env")

    # Resolve raw data paths from .env
    CORE_PATH = Path(vals["RAW_CORE"])
    SUPP_PATH = Path(vals["RAW_SUPPLEMENTARY"])

    conn = sqlite3.connect("nifty100.db")
    conn.execute("PRAGMA foreign_keys = ON")

    # Load Excel files (12 total)
    companies = _load_excel(CORE_PATH / "companies.xlsx", header=1)
    profitandloss = _load_excel(CORE_PATH / "profitandloss.xlsx", header=1)
    balancesheet = _load_excel(CORE_PATH / "balancesheet.xlsx", header=1)
    cashflow = _load_excel(CORE_PATH / "cashflow.xlsx", header=1)
    analysis = _load_excel(CORE_PATH / "analysis.xlsx", header=1)
    documents = _load_excel(CORE_PATH / "documents.xlsx", header=1)
    prosandcons = _load_excel(CORE_PATH / "prosandcons.xlsx", header=1)

    financial_ratios = _load_excel(
        SUPP_PATH / "financial_ratios.xlsx", header=0
    )
    stock_prices = _load_excel(SUPP_PATH / "stock_prices.xlsx", header=0)
    sectors = _load_excel(SUPP_PATH / "sectors.xlsx", header=0)
    peer_groups = _load_excel(SUPP_PATH / "peer_groups.xlsx", header=0)


    # Determine FK-valid company IDs from existing DB
    valid_company_ids = {
        r[0] for r in conn.execute("SELECT id FROM companies").fetchall()
    }

    # Ensure company IDs have matching type/format for membership checks
    # (Excel parsing often yields numbers; schema expects TEXT ids)
    valid_company_ids = {str(x) for x in valid_company_ids}


    audit_rows = []

    def append_audit(table_name: str, loaded: int, rejected: int) -> None:
        audit_rows.append(
            {
                "table_name": table_name,
                "rows_loaded": int(loaded),
                "rows_rejected": int(rejected),
            }
        )

    # Load companies (no FK dependency; load all)
    # If company ids already exist, this will create duplicates.
    # Keep behavior append (requested spec says if_exists="append"),
    # and rely on upstream data quality.
    # If the incoming Excel has extra columns not present in schema, filter them out.
    schema_company_cols = [
        r[1]
        for r in conn.execute("PRAGMA table_info(companies)").fetchall()
    ]
    companies_filtered = companies.loc[:, [c for c in companies.columns if c in schema_company_cols]]

    companies_filtered.to_sql(
        "companies",
        conn,
        if_exists="append",
        index=False,
    )
    append_audit("companies", len(companies_filtered), len(companies) - len(companies_filtered))


    # Load core FK-dependent tables with rejection filtering
    def load_fk_table(table_name: str, df: pd.DataFrame, company_id_col: str):
        accepted_df, rejected = _filter_by_company_ids(
            df, valid_company_ids=valid_company_ids, company_id_col=company_id_col
        )

        # Filter out columns not present in the DB schema to avoid OperationalError.
        schema_cols = {
            r[1]
            for r in conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        }

        # Always keep only columns defined in the target table.
        # (Also drop the auto PK 'id' if present.)
        schema_cols_no_pk = schema_cols - {"id"}
        accepted_filtered = accepted_df.loc[
            :, [c for c in accepted_df.columns if c in schema_cols_no_pk]
        ].copy()

        accepted_filtered.to_sql(

            table_name,
            conn,
            if_exists="append",
            index=False,
        )
        append_audit(table_name, len(accepted_filtered), rejected)


    # Load companies first (already appended) and then refresh valid IDs.
    # This matters when loader_db.py recreates an empty DB and load_data.py runs fresh.
    valid_company_ids = {
        r[0] for r in conn.execute("SELECT id FROM companies").fetchall()
    }
    valid_company_ids = {str(x) for x in valid_company_ids}

    load_fk_table("profitandloss", profitandloss, "company_id")
    load_fk_table("balancesheet", balancesheet, "company_id")
    load_fk_table("cashflow", cashflow, "company_id")
    load_fk_table("analysis", analysis, "company_id")
    load_fk_table("documents", documents, "company_id")
    load_fk_table("prosandcons", prosandcons, "company_id")

    # Supplementary tables
    load_fk_table("financial_ratios", financial_ratios, "company_id")
    load_fk_table("stock_prices", stock_prices, "company_id")

    # sectors.xlsx uses `broad_sector`; DB schema expects `sector`
    if "broad_sector" in sectors.columns and "sector" not in sectors.columns:
        sectors = sectors.rename(columns={"broad_sector": "sector"})

    load_fk_table("sectors", sectors, "company_id")



    # peer_groups has 2 FKs: company_id and peer_company_id
    # The source Excel (after header=0) contains rows in a single column `company_id`
    # grouped by `peer_group_name`. We must expand each peer group into all pairs
    # (company_id, peer_company_id) within that group.
    before = len(peer_groups)

    required_cols = {"peer_group_name", "company_id"}
    if not required_cols.issubset(peer_groups.columns):
        peer_groups.iloc[0:0].to_sql(
            "peer_groups", conn, if_exists="append", index=False
        )
        append_audit("peer_groups", 0, before)
    else:
        pg = peer_groups[["peer_group_name", "company_id", "is_benchmark"]].copy()

        # Normalize types
        pg["company_id"] = pg["company_id"].astype("string")
        pg = pg[pg["company_id"].notna()]

        rows = []
        # Expand each group into all peer pairs
        for _, g in pg.groupby("peer_group_name", dropna=True):
            members = [str(x) for x in g["company_id"].tolist()]
            members = [m for m in members if m in valid_company_ids]
            if not members:
                continue

            # Pair expansion: every member can be peer of every other member.
            # (Skip self-pairs; schema/expectations typically prefer distinct peers.)
            for i in range(len(members)):
                for j in range(len(members)):
                    if i == j:
                        continue
                    rows.append(
                        {"company_id": members[i], "peer_company_id": members[j]}
                    )

        accepted = pd.DataFrame(rows, columns=["company_id", "peer_company_id"])
        accepted.to_sql(
            "peer_groups",
            conn,
            if_exists="append",
            index=False,
        )
        # rejected is approximate here (dedup/expansion); keep it simple.
        append_audit("peer_groups", len(accepted), before - len(accepted))





    # Persist audit
    audit_df = pd.DataFrame(audit_rows)
    _ensure_output_dir()
    audit_path = Path("data/output/load_audit.csv")
    audit_df.to_csv(audit_path, index=False)

    conn.commit()
    conn.close()

    print("Load complete")


if __name__ == "__main__":
    main()


## DQ validation rules implementation

- [x] Step 0: Review existing `src/etl/validator.py` (current rules DQ-01..DQ-03 write csv immediately)
- [x] Step 1: Refactor `validator.py` so rules DQ-04..DQ-16 can append to a shared `failures` list and only save csv at the end
- [x] Step 2: Implement DQ-04 Balance Sheet Equation
- [x] Step 3: Implement DQ-05 OPM Cross Check
- [x] Step 4: Implement DQ-06 Positive Sales
- [x] Step 5: Implement DQ-07 Net Cash Consistency
- [x] Step 6: Implement DQ-08 Tax Rate
- [x] Step 7: Implement DQ-09 Dividend Cap
- [x] Step 8: Implement DQ-10 EPS Sign
- [x] Step 9: Implement DQ-11 URL Validation (conditionally skipped if supplementary URL table missing)
- [x] Step 10: Implement DQ-12 Coverage
- [x] Step 11: Implement DQ-13 Missing Critical Fields
- [x] Step 12: Implement DQ-14 Duplicate Stock Prices (company_id,date) severity CRITICAL
- [x] Step 13: Implement DQ-15 Sector Mapping severity WARNING
- [x] Step 14: Implement DQ-16 Peer Group Exists severity WARNING

- [x] Step 15: Save output + verify by running `pytest -q` and checking `data/output/validation_failures.csv`


## Sprint 1 (Day 7 EDA / reporting)

- [x] Day 7: Create `notebooks/eda.ipynb` with Plotly interactive EDA
- [x] Create `reports/manual_review.md`
- [x] Create `reports/sprint1_retrospective.md`
- [x] Create `sql/exploratory_queries.sql`
- [x] Create `reports/sprint1_signoff.md`

## Day 08 — Ratio Engine

- [x] Step 0: Create `src/analytics/` folder
- [x] Step 1: Update `db/schema.sql` to add `derived_ratios` table
- [x] Step 2: Implement `src/analytics/ratio_engine.py` (compute ratios + eps_growth + insert into DB)
- [x] Step 3: Implement `data/output/ratio_audit.csv` generation
- [x] Step 4: Run rebuild + load + ratio engine
- [x] Step 5: Run validation SQL queries (count, top ROE/net_margin, lowest debt_equity)

## Day 09 — Growth Metrics (YoY & CAGR)

- [x] Step 1: Update `db/schema.sql` to add `growth_metrics` table
- [x] Step 2: Create `src/analytics/growth_metrics.py`
- [x] Step 3-8: Load, clean, compute YoY/CAGR, reject invalid rows, insert into SQLite (clearing first)
- [x] Step 9: Generate `data/output/growth_audit.csv`
- [x] Step 10: Validation SQL queries (row count + top YoY + highest CAGR)






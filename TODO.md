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
- [ ] Step 12: Implement DQ-14 Duplicate Stock Prices (company_id,date) severity CRITICAL
- [ ] Step 13: Implement DQ-15 Sector Mapping severity WARNING
- [ ] Step 14: Implement DQ-16 Peer Group Exists severity WARNING

- [ ] Step 15: Save output + verify by running `pytest -q` and checking `data/output/validation_failures.csv`

## Sprint 1 (Day 7 EDA / reporting)

- [x] Day 7: Create `notebooks/eda.ipynb` with Plotly interactive EDA
- [x] Create `reports/manual_review.md`
- [x] Create `reports/sprint1_retrospective.md`
- [x] Create `sql/exploratory_queries.sql`
- [x] Create `reports/sprint1_signoff.md`


# Day 15 - Screener checklist

## Implemented
- [x] Create `src/screener/` and `config/` directories
- [x] Create `config/screener_config.yaml`
- [x] Create `src/screener/engine.py` (filter engine)

## Remaining / Notes
- [ ] (Repo limitation) `Sales` and `icr_label` are not directly present in current `financial_ratios` schema; engine uses proxies/derivations:
  - `sales_min` filter applies to a `sales` column placeholder (NA) until sales join is added.
  - `Debt Free` ICR rule is derived from `interest_coverage` (<=0 or NA treated as Debt Free).
- [ ] Run end-to-end validation in your environment for each screener name (optional).


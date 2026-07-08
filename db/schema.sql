PRAGMA foreign_keys = ON;

-- Companies master data
CREATE TABLE companies(
    id TEXT PRIMARY KEY,
    company_name TEXT,
    current_price REAL,
    market_cap REAL,
    stock_pe REAL,
    dividend_yield REAL,
    roce_percentage REAL,
    roe_percentage REAL
);

-- Profit & Loss by year
CREATE TABLE profitandloss(
    id INTEGER PRIMARY KEY,
    company_id TEXT,
    year TEXT,
    sales REAL,
    expenses REAL,
    operating_profit REAL,
    opm_percentage REAL,
    other_income REAL,
    interest REAL,
    depreciation REAL,
    profit_before_tax REAL,
    tax_percentage REAL,
    net_profit REAL,
    eps REAL,
    dividend_payout REAL,

    FOREIGN KEY(company_id)
    REFERENCES companies(id)
);

-- Balance Sheet by year
CREATE TABLE balancesheet(
    id INTEGER PRIMARY KEY,
    company_id TEXT,
    year TEXT,
    equity_capital REAL,
    reserves REAL,
    borrowings REAL,
    other_liabilities REAL,
    total_liabilities REAL,
    fixed_assets REAL,
    cwip REAL,
    investments REAL,
    other_asset REAL,
    total_assets REAL,

    FOREIGN KEY(company_id)
    REFERENCES companies(id)
);

-- Cash Flow by year
CREATE TABLE cashflow(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT,
    year TEXT,
    operating_activity REAL,
    investing_activity REAL,
    financing_activity REAL,
    net_cash_flow REAL,

    FOREIGN KEY(company_id)
        REFERENCES companies(id)
        ON UPDATE CASCADE
        ON DELETE CASCADE
);

-- Analytics / derived datasets (no FK requirements specified)
CREATE TABLE analysis(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT,
    year TEXT,
    summary TEXT,

    FOREIGN KEY(company_id)
        REFERENCES companies(id)
        ON UPDATE CASCADE
        ON DELETE CASCADE
);

CREATE TABLE documents(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT,
    year TEXT,
    document_type TEXT,
    url TEXT,

    FOREIGN KEY(company_id)
        REFERENCES companies(id)
        ON UPDATE CASCADE
        ON DELETE CASCADE
);

CREATE TABLE prosandcons(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT,
    year TEXT,
    pros TEXT,
    cons TEXT,

    FOREIGN KEY(company_id)
        REFERENCES companies(id)
        ON UPDATE CASCADE
        ON DELETE CASCADE
);

-- Consolidated KPI table
CREATE TABLE financial_ratios(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT,
    year TEXT,

    net_profit_margin_pct REAL,
    operating_profit_margin_pct REAL,
    return_on_equity_pct REAL,
    return_on_capital_employed_pct REAL,
    return_on_assets_pct REAL,

    debt_to_equity REAL,
    interest_coverage REAL,
    asset_turnover REAL,

    free_cash_flow_cr REAL,
    capex_cr REAL,
    cash_from_operations_cr REAL,
    total_debt_cr REAL,

    earnings_per_share REAL,
    book_value_per_share REAL,
    dividend_payout_ratio_pct REAL,

    revenue_cagr_5yr REAL,
    pat_cagr_5yr REAL,
    eps_cagr_5yr REAL,

    composite_quality_score REAL,

    FOREIGN KEY(company_id)
        REFERENCES companies(id)
        ON UPDATE CASCADE
        ON DELETE CASCADE
);


CREATE TABLE derived_ratios(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT,
    year TEXT,

    debt_equity REAL,
    net_margin REAL,
    operating_margin REAL,
    roe REAL,
    asset_turnover REAL,
    interest_coverage REAL,
    eps_growth REAL,

    FOREIGN KEY(company_id)
        REFERENCES companies(id)
);

-- Growth metrics (YoY & CAGR)
CREATE TABLE growth_metrics(
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    company_id TEXT,
    year TEXT,

    sales_yoy REAL,
    profit_yoy REAL,
    eps_yoy REAL,

    sales_cagr REAL,
    profit_cagr REAL,
    eps_cagr REAL,

    FOREIGN KEY(company_id)
        REFERENCES companies(id)
);


-- Stock prices time series
CREATE TABLE stock_prices(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT,
    date TEXT,
    open REAL,
    high REAL,
    low REAL,
    close REAL,
    volume INTEGER,

    FOREIGN KEY(company_id)
        REFERENCES companies(id)
        ON UPDATE CASCADE
        ON DELETE CASCADE
);

-- Sector mapping
CREATE TABLE sectors(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT,
    sector TEXT,
    sub_sector TEXT,

    FOREIGN KEY(company_id)
        REFERENCES companies(id)
        ON UPDATE CASCADE
        ON DELETE CASCADE
);

-- Peer group mapping
CREATE TABLE peer_groups(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT,
    peer_company_id TEXT,

    FOREIGN KEY(company_id)
        REFERENCES companies(id)
        ON UPDATE CASCADE
        ON DELETE CASCADE,

    FOREIGN KEY(peer_company_id)
        REFERENCES companies(id)
        ON UPDATE CASCADE
        ON DELETE CASCADE
);


-- Sector Benchmark
CREATE TABLE sector_benchmark(
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    company_id TEXT,
    sector TEXT,
    year TEXT,

    company_roe REAL,
    sector_avg_roe REAL,

    company_roce REAL,
    sector_avg_roce REAL,


    company_net_margin REAL,
    sector_avg_net_margin REAL,

    company_debt_equity REAL,
    sector_avg_debt_equity REAL,

    roe_rank INTEGER,
    roce_rank INTEGER,
    margin_rank INTEGER,

    FOREIGN KEY(company_id)
    REFERENCES companies(id)
);

-- Company ranking output
CREATE TABLE company_rankings(
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    company_id TEXT,
    year TEXT,

    overall_score REAL,

    overall_rank INTEGER,
    sector_rank INTEGER,

    roe_score REAL,
    growth_score REAL,
    profitability_score REAL,
    leverage_score REAL,

    FOREIGN KEY(company_id)
    REFERENCES companies(id)
);


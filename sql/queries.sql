-- Query 1 — Top 10 Companies by Market Cap
SELECT
    company_name,
    market_cap
FROM companies
ORDER BY market_cap DESC
LIMIT 10;

-- Query 2 — Top 10 by ROE
SELECT
    company_name,
    roe_percentage
FROM companies
ORDER BY roe_percentage DESC
LIMIT 10;

-- Query 3 — Top 10 by ROCE
SELECT
    company_name,
    roce_percentage
FROM companies
ORDER BY roce_percentage DESC
LIMIT 10;

-- Query 4 — Highest Sales (Latest Year)
SELECT
    c.company_name,
    p.year,
    p.sales
FROM profitandloss p
JOIN companies c
ON p.company_id = c.id
ORDER BY p.sales DESC
LIMIT 10;

-- Query 5 — Highest Net Profit
SELECT
    c.company_name,
    p.year,
    p.net_profit
FROM profitandloss p
JOIN companies c
ON p.company_id = c.id
ORDER BY p.net_profit DESC
LIMIT 10;

-- Query 6 — Highest EPS
SELECT
    c.company_name,
    p.year,
    p.eps
FROM profitandloss p
JOIN companies c
ON p.company_id = c.id
ORDER BY p.eps DESC
LIMIT 10;

-- Query 7 — Highest Dividend Payout
SELECT
    c.company_name,
    p.year,
    p.dividend_payout
FROM profitandloss p
JOIN companies c
ON p.company_id = c.id
ORDER BY p.dividend_payout DESC
LIMIT 10;

-- Query 8 — Lowest Debt Companies
SELECT
    c.company_name,
    b.year,
    b.borrowings
FROM balancesheet b
JOIN companies c
ON b.company_id = c.id
ORDER BY b.borrowings ASC
LIMIT 10;

-- Query 9 — Highest Operating Cash Flow
SELECT
    c.company_name,
    cf.year,
    cf.operating_activity
FROM cashflow cf
JOIN companies c
ON cf.company_id = c.id
ORDER BY cf.operating_activity DESC
LIMIT 10;

-- Query 10 — Sector-wise Company Count
SELECT
    sector,
    COUNT(*) AS company_count
FROM sectors
GROUP BY sector
ORDER BY company_count DESC;

-- Query 11 — Sector-wise Average ROE
SELECT
    s.sector,
    ROUND(AVG(c.roe_percentage),2) AS avg_roe
FROM sectors s
JOIN companies c
ON s.company_id = c.id
GROUP BY s.sector
ORDER BY avg_roe DESC;

-- Query 12 — Most Traded Stocks
SELECT
    company_id,
    SUM(volume) AS total_volume
FROM stock_prices
GROUP BY company_id
ORDER BY total_volume DESC
LIMIT 10;

-- Query 13 — Average PE Ratio
SELECT
    company_id,
    ROUND(AVG(pe),2) AS avg_pe
FROM financial_ratios
GROUP BY company_id
ORDER BY avg_pe DESC
LIMIT 10;

-- Query 14 — Largest Peer Groups
SELECT
    peer_company_id,
    COUNT(*) AS total_companies
FROM peer_groups
GROUP BY peer_company_id
ORDER BY total_companies DESC;

-- Query 15 — Highest Stock Return
WITH first_price AS (
    SELECT
        company_id,
        MIN(date) AS first_date
    FROM stock_prices
    GROUP BY company_id
),
last_price AS (
    SELECT
        company_id,
        MAX(date) AS last_date
    FROM stock_prices
    GROUP BY company_id
)

SELECT
    sp1.company_id,
    ROUND(
        ((sp2.close - sp1.open) / sp1.open) * 100,
        2
    ) AS return_pct
FROM stock_prices sp1
JOIN first_price fp
ON sp1.company_id = fp.company_id
AND sp1.date = fp.first_date
JOIN stock_prices sp2
ON sp1.company_id = sp2.company_id
JOIN last_price lp
ON sp2.company_id = lp.company_id
AND sp2.date = lp.last_date
ORDER BY return_pct DESC
LIMIT 10;


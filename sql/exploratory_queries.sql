-- 1. Total Companies
SELECT COUNT(*) FROM companies;

-- 2. Top 10 Companies by Market Cap
SELECT company_name, market_cap
FROM companies
ORDER BY market_cap DESC
LIMIT 10;

-- 3. Top 10 ROE
SELECT company_name, roe_percentage
FROM companies
ORDER BY roe_percentage DESC
LIMIT 10;

-- 4. Top 10 ROCE
SELECT company_name, roce_percentage
FROM companies
ORDER BY roce_percentage DESC
LIMIT 10;

-- 5. Sector Distribution
SELECT sector, COUNT(*)
FROM sectors
GROUP BY sector
ORDER BY COUNT(*) DESC;

-- 6. Highest Net Profit
SELECT company_id, year, net_profit
FROM profitandloss
ORDER BY net_profit DESC
LIMIT 10;

-- 7. Highest Operating Cash Flow
SELECT company_id, year, operating_activity
FROM cashflow
ORDER BY operating_activity DESC
LIMIT 10;

-- 8. Lowest Debt Companies
SELECT company_id, year, borrowings
FROM balancesheet
ORDER BY borrowings ASC
LIMIT 10;

-- 9. Most Traded Stocks
SELECT company_id, SUM(volume) AS total_volume
FROM stock_prices
GROUP BY company_id
ORDER BY total_volume DESC
LIMIT 10;

-- 10. Average PE Ratio
SELECT company_id, ROUND(AVG(pe), 2) AS avg_pe
FROM financial_ratios
GROUP BY company_id
ORDER BY avg_pe DESC
LIMIT 10;


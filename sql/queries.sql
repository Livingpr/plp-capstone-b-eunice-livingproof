-- Q1: What share of mature users (signed up on or before 17 Nov) fund their first deal within 14 days, by acquisition channel? (JOIN + CTE)
WITH party AS (
    SELECT client_id AS user_id, funded_at FROM deals WHERE funded_at IS NOT NULL AND orphan_client = 0
    UNION ALL
    SELECT freelancer_id, funded_at FROM deals WHERE funded_at IS NOT NULL
), first_funded AS (
    SELECT user_id, MIN(funded_at) AS first_funded_at FROM party GROUP BY user_id
)
SELECT u.acquisition_channel AS channel,
       COUNT(*) AS users,
       SUM(CASE WHEN julianday(f.first_funded_at) - julianday(u.signup_date) <= 14 THEN 1 ELSE 0 END) AS activated_14d,
       ROUND(100.0 * SUM(CASE WHEN julianday(f.first_funded_at) - julianday(u.signup_date) <= 14 THEN 1 ELSE 0 END) / COUNT(*), 1) AS activation_pct
FROM users u
LEFT JOIN first_funded f ON f.user_id = u.user_id
WHERE u.signup_date <= '2026-11-17'
GROUP BY u.acquisition_channel
ORDER BY activation_pct DESC;

-- Q2: What percentage of deals created on or before 2 Oct reach each funnel stage?
WITH f AS (
    SELECT COUNT(*) AS created, COUNT(funded_at) AS funded, COUNT(accepted_at) AS accepted,
           COUNT(delivered_at) AS delivered, COUNT(approved_at) AS approved
    FROM deals WHERE created_at <= '2026-10-02'
)
SELECT 'Created' AS stage, created AS deals, 100.0 AS pct_of_created FROM f
UNION ALL SELECT 'Funded', funded, ROUND(100.0 * funded / created, 1) FROM f
UNION ALL SELECT 'Accepted', accepted, ROUND(100.0 * accepted / created, 1) FROM f
UNION ALL SELECT 'Delivered', delivered, ROUND(100.0 * delivered / created, 1) FROM f
UNION ALL SELECT 'Approved', approved, ROUND(100.0 * approved / created, 1) FROM f;

-- Q3: Does the delivery reminder raise the share of delivered deals paid within 48 hours? (GROUP BY + HAVING)
SELECT reminder_group,
       COUNT(*) AS delivered_deals,
       SUM(paid_within_48h) AS paid_within_48h,
       ROUND(100.0 * SUM(paid_within_48h) / COUNT(*), 1) AS pct_paid_48h
FROM deals
WHERE delivered_at IS NOT NULL AND delivered_at <= '2026-11-29' AND time_order_issue = 0
GROUP BY reminder_group
HAVING COUNT(*) >= 30;

-- Q4: What percentage of activated users fund a second deal within 30 days of their first? (window function ROW_NUMBER)
WITH party AS (
    SELECT client_id AS user_id, funded_at FROM deals WHERE funded_at IS NOT NULL AND orphan_client = 0
    UNION ALL
    SELECT freelancer_id, funded_at FROM deals WHERE funded_at IS NOT NULL
), ranked AS (
    SELECT user_id, funded_at, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY funded_at) AS n FROM party
), firsts AS (SELECT user_id, funded_at AS t1 FROM ranked WHERE n = 1),
seconds AS (SELECT user_id, funded_at AS t2 FROM ranked WHERE n = 2)
SELECT u.role,
       COUNT(*) AS activated_users,
       SUM(CASE WHEN s.t2 IS NOT NULL AND julianday(s.t2) - julianday(f.t1) <= 30 THEN 1 ELSE 0 END) AS second_deal_30d,
       ROUND(100.0 * SUM(CASE WHEN s.t2 IS NOT NULL AND julianday(s.t2) - julianday(f.t1) <= 30 THEN 1 ELSE 0 END) / COUNT(*), 1) AS second_deal_pct
FROM firsts f
JOIN users u ON u.user_id = f.user_id
LEFT JOIN seconds s ON s.user_id = f.user_id
WHERE f.t1 <= '2026-11-01'
GROUP BY u.role;

-- Q5: How concentrated is released value across users? (window function NTILE)
WITH party AS (
    SELECT client_id AS user_id, amount_clean AS amt FROM deals WHERE status = 'Released' AND amount_clean IS NOT NULL AND orphan_client = 0
    UNION ALL
    SELECT freelancer_id, amount_clean FROM deals WHERE status = 'Released' AND amount_clean IS NOT NULL
), per_user AS (
    SELECT user_id, SUM(amt) AS value FROM party GROUP BY user_id
), ranked AS (
    SELECT user_id, value, NTILE(10) OVER (ORDER BY value DESC) AS decile FROM per_user
)
SELECT decile, COUNT(*) AS users, ROUND(SUM(value), 0) AS value_kes,
       ROUND(100.0 * SUM(value) / (SELECT SUM(value) FROM per_user), 1) AS pct_of_value
FROM ranked
GROUP BY decile
ORDER BY decile;

-- Q6: How heavily do fees weigh on small deals compared with large ones? (GROUP BY)
SELECT amount_band, COUNT(*) AS released_deals,
       ROUND(AVG(fee_pct), 2) AS avg_fee_pct,
       ROUND(100.0 * SUM(fee_total_kes) / SUM(amount_clean), 2) AS weighted_fee_pct
FROM deals
WHERE status = 'Released' AND amount_clean IS NOT NULL
GROUP BY amount_band
ORDER BY MIN(amount_clean);

-- Q7: How are deals created and released value changing month over month? (window function LAG)
WITH m AS (
    SELECT strftime('%Y-%m', created_at) AS month, COUNT(*) AS deals_created,
           SUM(CASE WHEN status = 'Released' THEN amount_clean ELSE 0 END) AS released_kes
    FROM deals GROUP BY month
)
SELECT month, deals_created, ROUND(released_kes, 0) AS released_kes,
       LAG(deals_created) OVER (ORDER BY month) AS prev_deals,
       ROUND(100.0 * (deals_created - LAG(deals_created) OVER (ORDER BY month)) / LAG(deals_created) OVER (ORDER BY month), 1) AS mom_pct
FROM m
ORDER BY month;

-- Q8: Which acquisition channels earn the most released value per signup? (JOIN + GROUP BY + HAVING)
WITH party AS (
    SELECT client_id AS user_id, amount_clean FROM deals WHERE status = 'Released' AND amount_clean IS NOT NULL AND orphan_client = 0
    UNION ALL
    SELECT freelancer_id, amount_clean FROM deals WHERE status = 'Released' AND amount_clean IS NOT NULL
)
SELECT u.acquisition_channel AS channel,
       COUNT(DISTINCT u.user_id) AS signups,
       ROUND(COALESCE(SUM(p.amount_clean), 0), 0) AS released_value_kes,
       ROUND(COALESCE(SUM(p.amount_clean), 0) * 1.0 / COUNT(DISTINCT u.user_id), 0) AS value_per_signup
FROM users u
LEFT JOIN party p ON p.user_id = u.user_id
GROUP BY u.acquisition_channel
HAVING COUNT(DISTINCT u.user_id) >= 50
ORDER BY value_per_signup DESC;
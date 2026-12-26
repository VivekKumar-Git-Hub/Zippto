-- ============================================================================
-- Zippto Night Owl - All 12 Mandatory Business Questions (M3)
-- Compatible with PostgreSQL and SQLite analytical schemas.
-- Definitions:
--   Night = 00:00 to 03:59:59 IST | Day = 04:00 to 23:59:59 IST
--   Since launch = created_at_ist >= '2026-09-28 00:00:00' (Weeks 9-16)
--   Cost formula (cost_sheet.json):
--     Net revenue = 0.22 * (GMV - discount) + delivery_fee
--     CM = Net revenue - rider_cost - packaging (7 INR) - night_store_cost (2300 INR/store-night)
-- ============================================================================

-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(*) AS delivered_orders
FROM clean_orders_delivered;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked.
SELECT
    RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank,
    city_clean AS city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS total_refunds,
    ROUND(SUM(gmv - refund_amount), 2) AS net_gmv
FROM clean_orders_delivered
WHERE since_launch = 1
GROUP BY city_clean
ORDER BY net_gmv DESC;

-- Q3: Share of orders since launch that are night orders (%).
SELECT
    SUM(is_night) AS night_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_share_pct
FROM clean_orders_delivered
WHERE since_launch = 1;

-- Q4: Average order value (GMV) of night and day orders since launch.
SELECT
    CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv
FROM clean_orders_delivered
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- Q5: On-time % (delivered <= promised minutes) for night and day orders since launch.
SELECT
    CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
    COUNT(*) AS orders,
    ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min
FROM clean_orders_delivered
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- Q6: Contribution margin per order for night and day orders since launch
--     (including ALL night-enabled store-nights, even zero-order store-nights).
WITH post_orders AS (
    SELECT * FROM clean_orders_delivered WHERE since_launch = 1
),
night_store_totals AS (
    SELECT COALESCE(SUM(fixed_store_cost), 0.0) AS total_store_cost,
           COUNT(*) AS total_store_nights
    FROM clean_store_nights
)
SELECT
    CASE WHEN o.is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
    COUNT(*) AS orders,
    ROUND(AVG(0.22 * (o.gmv - o.discount) + o.delivery_fee), 2) AS avg_net_revenue,
    ROUND(AVG(o.rider_cost_per_order), 2) AS avg_rider_cost,
    ROUND(AVG(o.packaging_cost), 2) AS avg_packaging_cost,
    ROUND(CASE WHEN o.is_night = 1 THEN ns.total_store_cost / COUNT(*) ELSE 0.0 END, 2) AS avg_night_store_cost,
    ROUND((SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee - o.rider_cost_per_order - o.packaging_cost)
           - CASE WHEN o.is_night = 1 THEN ns.total_store_cost ELSE 0.0 END) / COUNT(*), 2) AS cm_per_order
FROM post_orders o
CROSS JOIN night_store_totals ns
GROUP BY o.is_night, ns.total_store_cost
ORDER BY o.is_night DESC;

-- Q7: Which city has the most negative contribution margin per night order?
WITH city_store_cost AS (
    SELECT city, SUM(fixed_store_cost) AS total_store_cost
    FROM clean_store_nights
    GROUP BY city
)
SELECT
    o.city_clean AS city,
    COUNT(*) AS night_orders,
    ROUND(c.total_store_cost / COUNT(*), 2) AS store_cost_per_order,
    ROUND((SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee - o.rider_cost_per_order - o.packaging_cost)
           - c.total_store_cost) / COUNT(*), 2) AS cm_per_night_order
FROM clean_orders_delivered o
JOIN city_store_cost c ON o.city_clean = c.city
WHERE o.since_launch = 1 AND o.is_night = 1
GROUP BY o.city_clean, c.total_store_cost
ORDER BY cm_per_night_order ASC;

-- Q8: Night repeat rate (% of customers with >= 1 night order who placed >= 2).
WITH night_buyers AS (
    SELECT customer_id, COUNT(*) AS night_order_cnt
    FROM clean_orders_delivered
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS unique_night_buyers,
    SUM(CASE WHEN night_order_cnt >= 2 THEN 1 ELSE 0 END) AS repeat_night_buyers,
    ROUND(100.0 * SUM(CASE WHEN night_order_cnt >= 2 THEN 1 ELSE 0.0 END) / COUNT(*), 2) AS repeat_rate_pct
FROM night_buyers;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
SELECT
    CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM clean_orders_delivered
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- Q10: How many duplicate order rows were removed during cleaning?
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed
FROM raw_orders;

-- Q11: How many raw rows have timestamps stamped in UTC?
SELECT COUNT(*) AS raw_utc_rows
FROM raw_orders
WHERE created_at LIKE '%Z';

-- Q12: Experiment — night orders per assigned user (free delivery vs control) and % lift.
WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM dim_experiment_assignment
    GROUP BY experiment_group
),
night_orders AS (
    SELECT experiment_group, COUNT(*) AS n_orders
    FROM clean_orders_delivered
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY experiment_group
),
rates AS (
    SELECT
        a.experiment_group,
        a.assigned_users,
        n.n_orders,
        1.0 * n.n_orders / a.assigned_users AS orders_per_user
    FROM assigned a
    JOIN night_orders n ON a.experiment_group = n.experiment_group
)
SELECT
    f.assigned_users AS fd_users,
    f.n_orders AS fd_night_orders,
    ROUND(f.orders_per_user, 4) AS fd_orders_per_user,
    c.assigned_users AS ctrl_users,
    c.n_orders AS ctrl_night_orders,
    ROUND(c.orders_per_user, 4) AS ctrl_orders_per_user,
    ROUND(100.0 * (f.orders_per_user - c.orders_per_user) / c.orders_per_user, 2) AS pct_lift
FROM rates f
CROSS JOIN rates c
WHERE f.experiment_group = 'free_delivery' AND c.experiment_group = 'control';

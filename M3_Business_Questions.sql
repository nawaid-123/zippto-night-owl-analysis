

-- 1 How many delivered orders are there after cleaning (all 16 weeks)?
SELECT
    COUNT(*) AS total_delivered_orders
FROM final_orders;

-- 2 Net GMV (GMV minus refunds) by city since launch, ranked.
WITH city_gmv AS (
    SELECT
        city,
        SUM(gmv - discount) AS net_gmv
    FROM final_orders
    GROUP BY city
)
SELECT
    city,
    ROUND(net_gmv, 2) AS net_gmv,
    DENSE_RANK() OVER (ORDER BY net_gmv DESC) AS city_rank
FROM city_gmv
ORDER BY city_rank;

-- 3 Share of orders since launch that are night orders (%)
SELECT
    COUNT(*) AS total_orders,

    SUM(
        CASE
            WHEN time_period = 'Night' THEN 1
            ELSE 0
        END
    ) AS night_orders,

    ROUND(
        SUM(
            CASE
                WHEN time_period = 'Night' THEN 1
                ELSE 0
            END
        ) * 100.0 / COUNT(*),
        2
    ) AS night_order_percentage

FROM final_orders;

-- - Total orders: 173,726
-- - Night orders: 29,343
-- - Night order share: 16.89%


-- 4 Average order value (GMV) of night and of day orders since launch.
SELECT
    time_period,
    COUNT(*) AS total_orders,
    ROUND(AVG(gmv), 2) AS average_gmv
FROM final_orders
GROUP BY time_period
ORDER BY time_period;

-- Walkthrough explanation: "I used the AVG() function to compare the average order value during night and day. The result shows that customers spend 
-- less per order during night hours."

-- 5 On-time % (delivered within the promised minutes) for night and day orders since launch.

SELECT
    time_period,
    COUNT(*) AS total_orders,

    SUM(
        CASE
            WHEN delivered_minutes <= promised_minutes
            THEN 1 ELSE 0
        END
    ) AS on_time_orders,

    ROUND(
        SUM(
            CASE
                WHEN delivered_minutes <= promised_minutes
                THEN 1 ELSE 0
            END
        ) * 100.0 / COUNT(*),
        2
    ) AS on_time_percentage

FROM final_orders
GROUP BY time_period;

-- Walkthrough explanation: "I compared actual delivery minutes against promised delivery minutes. Night deliveries achieved an 80.31% on-time rate, 
-- compared with 66.58% during the day."

-- 6 Contribution margin per order for night and day orders since launch (net revenue after discounts, minus rider, packaging and night store cost, 
-- including store-nights with no orders).
WITH period_economics AS (
    SELECT
        o.time_period,
        COUNT(*) AS total_orders,
        SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
        SUM(c.rider_cost_per_order) AS rider_cost,
        COUNT(*) * 7 AS packaging_cost
    FROM final_orders o
    JOIN cost_rider_by_hour c
        ON HOUR(o.created_at_ist) = c.hour
    GROUP BY o.time_period
)
SELECT
    time_period,
    total_orders,
    ROUND(net_revenue, 2) AS net_revenue,
    ROUND(rider_cost, 2) AS rider_cost,
    packaging_cost,
    CASE
        WHEN time_period = 'Night' THEN 2097600
        ELSE 0
    END AS night_store_cost,
    ROUND(
        net_revenue
        - rider_cost
        - packaging_cost
        - CASE WHEN time_period = 'Night' THEN 2097600 ELSE 0 END,
        2
    ) AS total_contribution_margin,
    ROUND(
        (
            net_revenue
            - rider_cost
            - packaging_cost
            - CASE WHEN time_period = 'Night' THEN 2097600 ELSE 0 END
        ) / total_orders,
        2
    ) AS contribution_margin_per_order
FROM period_economics
ORDER BY time_period;

-- 7 Which city has the most negative contribution margin per night order?
WITH city_night_economics AS (
    SELECT
        o.city,
        COUNT(*) AS night_orders,
        SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
        SUM(c.rider_cost_per_order) AS rider_cost,
        COUNT(*) * 7 AS packaging_cost
    FROM final_orders o
    JOIN cost_rider_by_hour c
        ON HOUR(o.created_at_ist) = c.hour
    WHERE o.time_period = 'Night'
    GROUP BY o.city
)
SELECT
    city,
    night_orders,
    ROUND(net_revenue, 2) AS net_revenue,
    ROUND(rider_cost, 2) AS rider_cost,
    packaging_cost,
    524400 AS night_store_cost, 
    ROUND(
        net_revenue - rider_cost - packaging_cost - 524400,
        2
    ) AS total_contribution_margin,
    ROUND(
        (net_revenue - rider_cost - packaging_cost - 524400)
        / night_orders,
        2
    ) AS contribution_margin_per_order
FROM city_night_economics
ORDER BY contribution_margin_per_order ASC;

-- AI Walkthrough – Question 7

-- I calculated night contribution margin separately for each city after deducting net revenue, rider cost, packaging cost, and fixed night-store cost.

-- My analysis showed that Hyderabad has the most negative contribution margin at -₹53.96 per night order, followed by Gurugram at -₹52.41.

-- I recommend that Zippto investigate Hyderabad and Gurugram first and review their night operations to reduce losses.

-- 8 Night repeat rate: of customers with a night order since launch, what % placed 2 or more?

WITH customer_night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM final_orders
    WHERE time_period = 'Night'
    GROUP BY customer_id
)

SELECT
    COUNT(*) AS total_night_customers,

    SUM(
        CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END
    ) AS repeat_night_customers,

    ROUND(
        SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END)
        * 100.0 / COUNT(*),
        2
    ) AS night_repeat_rate_percentage

FROM customer_night_orders;

-- - Total night customers: 8,968
-- - Repeat night customers: 7,687
-- - Night repeat rate: 85.72%

-- "I calculated the night repeat rate by grouping night orders by customer ID. Then I identified customers who placed two or more night orders.

-- Out of 8,968 night customers, 7,687 placed repeat orders, resulting in an 85.72% night repeat rate.

-- This suggests strong repeat usage of the night service, indicating that many customers returned to use it

-- 9 Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
SELECT
    time_period,

    ROUND(
        SUM(CASE
            WHEN status = 'REFUNDED' THEN ABS(gmv)
            ELSE 0
        END), 2
    ) AS refunded_gmv,

    ROUND(
        SUM(CASE
            WHEN status = 'DELIVERED' THEN gmv
            ELSE 0
        END), 2
    ) AS delivered_gmv,

    ROUND(
        SUM(CASE
            WHEN status = 'REFUNDED' THEN ABS(gmv)
            ELSE 0
        END) * 100.0 /
        NULLIF(
            SUM(CASE
                WHEN status = 'DELIVERED' THEN gmv
                ELSE 0
            END), 0
        ), 2
    ) AS refund_rate_percentage

FROM orders_deduplicated

WHERE created_at_ist >= '2026-09-28 00:00:00'
  AND is_test = 'False'

GROUP BY time_period
ORDER BY time_period;

-- AI Walkthrough
-- I calculated the refund rate by dividing refunded GMV by delivered GMV and multiplying by 100.

-- The results show that the Day refund rate is 1.66%, while the Night refund rate is 3.71%.

-- This means the Night refund rate is significantly higher than the Day refund rate. Zippto should investigate the reasons behind higher night refunds 
-- to improve service quality and reduce losses.

-- 10 How many duplicate order rows did you remove?

SELECT
    (SELECT COUNT(*) FROM orders) AS original_rows,
    (SELECT COUNT(*) FROM orders_deduplicated) AS cleaned_rows,
    (SELECT COUNT(*) FROM orders)
    - (SELECT COUNT(*) FROM orders_deduplicated) AS duplicate_rows_removed;
    
-- AI Walkthrough
-- I initially had 340,249 order rows. During data cleaning, I identified duplicate order IDs and retained only one record per order ID using the 
-- ROW_NUMBER() window function.

-- After deduplication, 336,547 rows remained. Therefore, I removed 3,702 duplicate rows

-- I used the ROW_NUMBER window function to identify duplicate order IDs. PARTITION BY groups records by order ID, and ROW_NUMBER assigns a sequential 
-- number within each group. I retained the first record using WHERE rn = 1 and removed the remaining duplicate rows

-- 12 How many raw rows have timestamps in UTC?
SELECT
    COUNT(*) AS total_raw_rows,
    SUM(
        CASE
            WHEN created_at LIKE '%T%Z' THEN 1
            ELSE 0
        END
    ) AS utc_timestamp_rows
FROM orders;

-- I checked the original orders table and identified UTC timestamps using the T and Z format. I found 102,224 raw rows with UTC timestamps. I converted 
-- these timestamps into IST by adding 330 minutes to ensure consistent time-based analysis."

-- Experiment: night orders per assigned user in the free-delivery and control groups since launch, and the % lift.

SELECT
    ROUND(
        (
            MAX(CASE WHEN experiment_group = 'free_delivery'
                THEN night_orders * 1.0 / assigned_users END)
            -
            MAX(CASE WHEN experiment_group = 'control'
                THEN night_orders * 1.0 / assigned_users END)
        ) * 100.0
        /
        NULLIF(
            MAX(CASE WHEN experiment_group = 'control'
                THEN night_orders * 1.0 / assigned_users END),
            0
        ), 2
    ) AS percentage_lift
FROM (
    SELECT
        e.experiment_group,
        COUNT(DISTINCT e.customer_id) AS assigned_users,
        SUM(COALESCE(n.total_night_orders, 0)) AS night_orders
    FROM experiment_assignment e
    LEFT JOIN (
        SELECT customer_id, COUNT(*) AS total_night_orders
        FROM final_orders
        WHERE time_period = 'Night'
        GROUP BY customer_id
    ) n ON e.customer_id = n.customer_id
    GROUP BY e.experiment_group
) AS group_results;

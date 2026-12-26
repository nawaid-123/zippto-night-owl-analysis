-- 1 Check randomization

SELECT
    LOWER(TRIM(experiment_group)) AS experiment_group,
    COUNT(*) AS assigned_users,
    COUNT(DISTINCT customer_id) AS unique_customers,
    ROUND(
        COUNT(*) * 100.0 /
        SUM(COUNT(*)) OVER (),
        2
    ) AS assignment_percentage
FROM experiment_assignment
GROUP BY LOWER(TRIM(experiment_group));

-- 2: Randomization balance by city
SELECT
    ea.experiment_group,
    c.city,
    COUNT(DISTINCT ea.customer_id) AS assigned_users,
    ROUND(
        COUNT(DISTINCT ea.customer_id) * 100.0 /
        SUM(COUNT(DISTINCT ea.customer_id)) OVER (
            PARTITION BY ea.experiment_group
        ),
        2
    ) AS city_percentage
FROM experiment_assignment ea
JOIN customers c
    ON ea.customer_id = c.customer_id
GROUP BY
    ea.experiment_group,
    c.city
ORDER BY
    c.city,
    ea.experiment_group;
    
-- Result: City distribution is similar across both groups.
-- Largest difference: 0.50 percentage points.

-- 3: Check signup-date balance
SELECT
    ea.experiment_group,
    MIN(STR_TO_DATE(c.signup_date, '%Y-%m-%d')) AS earliest_signup,
    MAX(STR_TO_DATE(c.signup_date, '%Y-%m-%d')) AS latest_signup,
    COUNT(*) AS assigned_users
FROM experiment_assignment ea
JOIN customers c
    ON ea.customer_id = c.customer_id
GROUP BY ea.experiment_group;

-- Both groups have the same earliest and latest signup dates.
-- Full signup-date distribution has not yet been compared.

-- 4: Measure conversion
SELECT
    ea.experiment_group,
    COUNT(DISTINCT ea.customer_id) AS assigned_users,
    COUNT(DISTINCT fo.customer_id) AS converted_users,
    ROUND(
        COUNT(DISTINCT fo.customer_id) * 100.0 /
        COUNT(DISTINCT ea.customer_id),
        2
    ) AS conversion_rate
FROM experiment_assignment ea
LEFT JOIN final_orders fo
    ON ea.customer_id = fo.customer_id
    AND fo.time_period = 'Night'
GROUP BY ea.experiment_group;

-- 5: Measure order frequency

SELECT
    ea.experiment_group,
    COUNT(DISTINCT ea.customer_id) AS assigned_users,
    COUNT(fo.order_id) AS total_night_orders,
    ROUND(
        COUNT(fo.order_id) * 1.0 /
        COUNT(DISTINCT ea.customer_id),
        4
    ) AS night_orders_per_user
FROM experiment_assignment ea
LEFT JOIN final_orders fo
    ON ea.customer_id = fo.customer_id
    AND fo.time_period = 'Night'
GROUP BY ea.experiment_group;

-- 6: Average Order Value (AOV)
SELECT
    ea.experiment_group,
    COUNT(fo.order_id) AS total_night_orders,
    ROUND(AVG(fo.gmv), 2) AS average_order_value
FROM experiment_assignment ea
JOIN final_orders fo
    ON ea.customer_id = fo.customer_id
WHERE fo.time_period = 'Night'
GROUP BY ea.experiment_group;

-- 7: Verify delivery-fee waiver
SELECT
    ea.experiment_group,
    COUNT(fo.order_id) AS night_orders,
    ROUND(AVG(fo.delivery_fee), 2) AS average_delivery_fee,
    SUM(CASE WHEN fo.delivery_fee = 0 THEN 1 ELSE 0 END)
        AS zero_delivery_fee_orders
FROM experiment_assignment ea
JOIN final_orders fo
    ON ea.customer_id = fo.customer_id
WHERE fo.time_period = 'Night'
GROUP BY ea.experiment_group;

-- Control delivery fee: Rs. 25 per order
-- Free delivery delivery fee: Rs. 0 per order
-- All treatment night orders have zero delivery fee.

-- 8 Contribution margin per assigned user
SELECT
    ea.experiment_group,
    COUNT(DISTINCT ea.customer_id) AS assigned_users,
    COUNT(fo.order_id) AS night_orders,

    ROUND(
        SUM(
            0.22 * (fo.gmv - fo.discount)
            + fo.delivery_fee
            - cr.rider_cost_per_order
            - 7
        ), 2
    ) AS total_contribution_margin,

    ROUND(
        SUM(
            0.22 * (fo.gmv - fo.discount)
            + fo.delivery_fee
            - cr.rider_cost_per_order
            - 7
        ) / COUNT(DISTINCT ea.customer_id), 2
    ) AS margin_per_assigned_user

FROM experiment_assignment ea

LEFT JOIN final_orders fo
    ON ea.customer_id = fo.customer_id
    AND fo.time_period = 'Night'

LEFT JOIN cost_rider_by_hour cr
    ON HOUR(fo.created_at_ist) = cr.hour

GROUP BY ea.experiment_group;

-- Control margin per assigned user: Rs. 40.30
-- Free delivery margin per assigned user: Rs. 27.82
-- Absolute difference: -Rs. 12.48
-- Relative change: approximately -30.97%
-- Shared night-store fixed cost excluded.


-- 9 Statistical significance and confidence intervals

SELECT
    ea.experiment_group,
    COUNT(DISTINCT ea.customer_id) AS assigned_users,
    COUNT(DISTINCT o.customer_id) AS pre_launch_customers,
    COUNT(o.order_id) AS pre_launch_orders,
    ROUND(
        COUNT(o.order_id) * 1.0 /
        COUNT(DISTINCT ea.customer_id),
        4
    ) AS historical_orders_per_assigned_user
FROM experiment_assignment ea
LEFT JOIN orders_deduplicated o
    ON ea.customer_id = o.customer_id
    AND o.created_at_ist < '2026-09-28 00:00:00'
    AND o.status = 'DELIVERED'
    AND o.is_test = 'False'
GROUP BY ea.experiment_group;

-- Control: 3.4141 historical orders per assigned user
-- Free delivery: 3.4076 historical orders per assigned user
-- Difference: approximately 0.0065 orders per user
-- Historical activity is closely balanced.

-- 10: Statistical significance for conversion
WITH conversion_data AS (
    SELECT
        ea.experiment_group,
        COUNT(DISTINCT ea.customer_id) AS assigned_users,
        COUNT(DISTINCT fo.customer_id) AS converted_users
    FROM experiment_assignment ea
    LEFT JOIN final_orders fo
        ON ea.customer_id = fo.customer_id
        AND fo.time_period = 'Night'
    GROUP BY ea.experiment_group
),
rates AS (
    SELECT
        MAX(CASE WHEN experiment_group = 'free_delivery'
                 THEN assigned_users END) AS n_treatment,
        MAX(CASE WHEN experiment_group = 'control'
                 THEN assigned_users END) AS n_control,
        MAX(CASE WHEN experiment_group = 'free_delivery'
                 THEN converted_users END) AS x_treatment,
        MAX(CASE WHEN experiment_group = 'control'
                 THEN converted_users END) AS x_control
    FROM conversion_data
)
SELECT
    n_control,
    x_control,
    ROUND(x_control / n_control, 6) AS control_rate,
    n_treatment,
    x_treatment,
    ROUND(x_treatment / n_treatment, 6) AS treatment_rate,
    ROUND(
        (x_treatment / n_treatment) -
        (x_control / n_control), 6
    ) AS absolute_difference
FROM rates;

-- 11: Frequency statistical significance
WITH customer_frequency AS (
    SELECT
        ea.customer_id,
        ea.experiment_group,
        COUNT(fo.order_id) AS night_orders
    FROM experiment_assignment ea
    LEFT JOIN final_orders fo
        ON ea.customer_id = fo.customer_id
        AND fo.time_period = 'Night'
    GROUP BY
        ea.customer_id,
        ea.experiment_group
)
SELECT
    experiment_group,
    COUNT(*) AS assigned_users,
    ROUND(AVG(night_orders), 4) AS avg_orders_per_user,
    ROUND(STDDEV_SAMP(night_orders), 4) AS stddev_orders
FROM customer_frequency
GROUP BY experiment_group;

-- 12 AOV statistical significance

SELECT
    ea.experiment_group,
    COUNT(fo.order_id) AS night_orders,
    ROUND(AVG(fo.gmv), 2) AS average_gmv,
    ROUND(STDDEV_SAMP(fo.gmv), 2) AS stddev_gmv
FROM experiment_assignment ea
JOIN final_orders fo
    ON ea.customer_id = fo.customer_id
WHERE fo.time_period = 'Night'
GROUP BY ea.experiment_group;

-- 13 Contribution margin statistical significance
WITH customer_margin AS (
    SELECT
        ea.customer_id,
        ea.experiment_group,
        COALESCE(
            SUM(
                0.22 * (fo.gmv - fo.discount)
                + fo.delivery_fee
                - cr.rider_cost_per_order
                - 7
            ), 0
        ) AS customer_margin
    FROM experiment_assignment ea
    LEFT JOIN final_orders fo
        ON ea.customer_id = fo.customer_id
        AND fo.time_period = 'Night'
    LEFT JOIN cost_rider_by_hour cr
        ON HOUR(fo.created_at_ist) = cr.hour
    GROUP BY
        ea.customer_id,
        ea.experiment_group
)
SELECT
    experiment_group,
    COUNT(*) AS assigned_users,
    ROUND(AVG(customer_margin), 2) AS avg_margin_per_user,
    ROUND(STDDEV_SAMP(customer_margin), 2) AS stddev_margin
FROM customer_margin
GROUP BY experiment_group;

-- 13 Novelty effect by week
WITH weekly_orders AS (
    SELECT
        customer_id,
        YEARWEEK(created_at_ist, 3) AS experiment_week,
        COUNT(*) AS night_orders
    FROM final_orders
    WHERE time_period = 'Night'
    GROUP BY
        customer_id,
        YEARWEEK(created_at_ist, 3)
),
experiment_weeks AS (
    SELECT DISTINCT experiment_week
    FROM weekly_orders
)
SELECT
    w.experiment_week,
    ea.experiment_group,
    COUNT(DISTINCT ea.customer_id) AS assigned_users,
    SUM(COALESCE(wo.night_orders, 0)) AS total_night_orders,
    ROUND(
        SUM(COALESCE(wo.night_orders, 0)) * 1.0 /
        COUNT(DISTINCT ea.customer_id),
        4
    ) AS night_orders_per_assigned_user
FROM experiment_weeks w
CROSS JOIN experiment_assignment ea
LEFT JOIN weekly_orders wo
    ON ea.customer_id = wo.customer_id
    AND w.experiment_week = wo.experiment_week
GROUP BY
    w.experiment_week,
    ea.experiment_group
ORDER BY
    w.experiment_week,
    ea.experiment_group;
    
--  14 Verify complete weekly coverage
SELECT
    YEARWEEK(created_at_ist, 3) AS experiment_week,
    MIN(DATE(created_at_ist)) AS week_start_order_date,
    MAX(DATE(created_at_ist)) AS week_end_order_date,
    COUNT(*) AS total_delivered_orders,
    SUM(
        CASE WHEN time_period = 'Night'
             THEN 1 ELSE 0 END
    ) AS night_orders
FROM final_orders
GROUP BY YEARWEEK(created_at_ist, 3)
ORDER BY experiment_week;

SELECT
    experiment_group,
    COUNT(fo.order_id) AS night_orders,
    ROUND(
        COUNT(fo.order_id) * 1.0 /
        COUNT(DISTINCT ea.customer_id),
        4
    ) AS night_orders_per_assigned_user
FROM experiment_assignment ea
LEFT JOIN final_orders fo
    ON ea.customer_id = fo.customer_id
    AND DATE(fo.created_at_ist) = '2026-11-23'
    AND fo.time_period = 'Night'
GROUP BY experiment_group;

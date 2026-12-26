-- M2 – Unit Economics
-- Let's start with net revenue.

-- According to the Zippto business rules:
-- {Net Revenue}=0.22\times(\text{GMV}-\text{Discount})+\text{Delivery Fee}

SELECT
    COUNT(*) AS total_orders,

    ROUND(
        SUM(0.22 * (gmv - discount) + delivery_fee),
        2
    ) AS total_net_revenue

FROM final_orders;
-- Calculate total rider cost
-- We'll join orders with hourly rider costs using the order's IST hour
SELECT
    ROUND(
        SUM(c.rider_cost_per_order),
        2
    ) AS total_rider_cost
FROM final_orders o
JOIN cost_rider_by_hour c
    ON HOUR(o.created_at_ist) = c.hour;
    
    
-- Calculate total packaging cost
-- According to the Zippto cost sheet, packaging costs ₹7 per order.
-- Formula:
-- 173,726 \times ₹7 = ₹12,16,082

SELECT
    COUNT(*) AS total_orders,
    COUNT(*) * 7 AS total_packaging_cost
FROM final_orders;

-- Calculate night store cost

-- We have:
-- - Total nights: 57
-- - Night-enabled stores: 16
-- - Cost per store per night: ₹2,300
-- - Total night store cost: ₹20,97,600

SELECT
    COUNT(*) AS total_nights,
    16 AS night_enabled_stores,
    2300 AS cost_per_store_per_night,
    COUNT(*) * 16 * 2300 AS total_night_store_cost
FROM (
    SELECT DISTINCT DATE(created_at_ist) AS night_date
    FROM orders_deduplicated
    WHERE created_at_ist >= '2026-09-28 00:00:00'
) AS dates;

-- : Calculate total contribution margin

SELECT
    ROUND(SUM(0.22 * (gmv - discount) + delivery_fee), 2)
        AS net_revenue,

    ROUND(SUM(c.rider_cost_per_order), 2)
        AS rider_cost,

    COUNT(*) * 7
        AS packaging_cost,

    2097600
        AS night_store_cost,

    ROUND(
        SUM(0.22 * (gmv - discount) + delivery_fee)
        - SUM(c.rider_cost_per_order)
        - COUNT(*) * 7
        - 2097600,
        2
    ) AS total_contribution_margin,

    ROUND(
        (
            SUM(0.22 * (gmv - discount) + delivery_fee)
            - SUM(c.rider_cost_per_order)
            - COUNT(*) * 7
            - 2097600
        ) / COUNT(*),
        2
    ) AS contribution_margin_per_order

FROM final_orders o
JOIN cost_rider_by_hour c
    ON HOUR(o.created_at_ist) = c.hour;
    
-- : Compare Night vs Day contribution margin
    
SELECT
    o.time_period,
    COUNT(*) AS total_orders,

    ROUND(
        SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee),
        2
    ) AS net_revenue,

    ROUND(SUM(c.rider_cost_per_order), 2) AS rider_cost,

    COUNT(*) * 7 AS packaging_cost,

    ROUND(
        SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee)
        - SUM(c.rider_cost_per_order)
        - COUNT(*) * 7,
        2
    ) AS contribution_before_store_cost,

    ROUND(
        (
            SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee)
            - SUM(c.rider_cost_per_order)
            - COUNT(*) * 7
        ) / COUNT(*),
        2
    ) AS margin_per_order

FROM final_orders o
JOIN cost_rider_by_hour c
    ON HOUR(o.created_at_ist) = c.hour
GROUP BY o.time_period;

-- Calculate Night Store Cost per Order
SELECT
    2097600 AS total_night_store_cost,
    COUNT(*) AS total_night_orders,
    ROUND(2097600 / COUNT(*), 2) AS store_cost_per_night_order
FROM final_orders
WHERE time_period = 'Night';

-- Compare Night vs Day order share

SELECT
    time_period,
    COUNT(*) AS total_orders,
    ROUND(
        COUNT(*) * 100.0 / (SELECT COUNT(*) FROM final_orders),
        2
    ) AS order_percentage
FROM final_orders
GROUP BY time_period;

-- Compare average GMV: Night vs Day

SELECT
    time_period,
    COUNT(*) AS total_orders,
    ROUND(AVG(gmv), 2) AS average_gmv,
    ROUND(AVG(discount), 2) AS average_discount,
    ROUND(AVG(gmv - discount), 2) AS average_net_gmv
FROM final_orders
GROUP BY time_period;

-- Compare on-time delivery percentage

SELECT
    time_period,
    COUNT(*) AS total_orders,
    SUM(
        CASE
            WHEN delivered_minutes <= promised_minutes THEN 1
            ELSE 0
        END
    ) AS on_time_orders,
    ROUND(
        SUM(
            CASE
                WHEN delivered_minutes <= promised_minutes THEN 1
                ELSE 0
            END
        ) * 100.0 / COUNT(*),
        2
    ) AS on_time_percentage
FROM final_orders
GROUP BY time_period;

-- Calculate contribution margin by city

SELECT
    city,
    COUNT(*) AS total_orders,
    ROUND(
        SUM(0.22 * (gmv - discount) + delivery_fee), 2
    ) AS net_revenue,
    ROUND(SUM(c.rider_cost_per_order), 2) AS rider_cost,
    COUNT(*) * 7 AS packaging_cost,
    SUM(CASE WHEN time_period = 'Night' THEN 1 ELSE 0 END)
        AS night_orders
FROM final_orders o
JOIN cost_rider_by_hour c
    ON HOUR(o.created_at_ist) = c.hour
GROUP BY city
ORDER BY city;

-- Find night-enabled stores in each city
SELECT
    city,
    COUNT(*) AS total_stores,
    SUM(
        CASE
            WHEN night_enabled = 'True' THEN 1
            ELSE 0
        END
    ) AS night_enabled_stores
FROM stores
GROUP BY city
ORDER BY city;

-- Calculate final contribution margin by city
SELECT
    o.city,
    COUNT(*) AS total_orders,

    ROUND(
        SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee), 2
    ) AS net_revenue,

    ROUND(SUM(c.rider_cost_per_order), 2) AS rider_cost,

    COUNT(*) * 7 AS packaging_cost,

    ROUND(
        SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee)
        - SUM(c.rider_cost_per_order)
        - COUNT(*) * 7,
        2
    ) AS contribution_before_store_cost,

    524400 AS night_store_cost,

    ROUND(
        SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee)
        - SUM(c.rider_cost_per_order)
        - COUNT(*) * 7
        - 524400,
        2
    ) AS final_contribution_margin,

    ROUND(
        (
            SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee)
            - SUM(c.rider_cost_per_order)
            - COUNT(*) * 7
            - 524400
        ) / COUNT(*),
        2
    ) AS margin_per_order

FROM final_orders o
JOIN cost_rider_by_hour c
    ON HOUR(o.created_at_ist) = c.hour
GROUP BY o.city
ORDER BY final_contribution_margin DESC;

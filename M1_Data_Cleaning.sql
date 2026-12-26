
-- ==========================================
-- ZIPPTO PROJECT: DATABASE SETUP
-- ==========================================

-- 1. Create database
CREATE DATABASE zippto_analysis;

-- 2. Select database
USE zippto_analysis;


-- Why?

-- To identify whether the dataset contained duplicate order IDs.


-- ==========================================
-- 4. CHECK TOTAL AND UNIQUE ORDERS
-- ==========================================

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT order_id) AS unique_orders
FROM orders;

-- Why?

-- To identify order IDs appearing more than once
-- I used GROUP BY and HAVING to identify duplicate order IDs. I found 3,702 extra duplicate rows that needed investigation.

-- ==========================================
-- 5. CHECK DUPLICATE ORDER IDS
-- ==========================================

SELECT
    order_id,
    COUNT(*) AS row_count
FROM orders
GROUP BY order_id
HAVING COUNT(*) > 1;

-- Why?

-- To identify order IDs appearing more than once.

-- I used GROUP BY and HAVING to identify duplicate order IDs. I found 3,702 extra duplicate rows that needed investigation
-- ==========================================
-- 6. CHECK DUPLICATES ACROSS SOURCE SYSTEMS
-- ==========================================
SELECT
    order_id,
    COUNT(*) AS row_count,
    COUNT(DISTINCT source_system) AS source_count
FROM orders
GROUP BY order_id
HAVING COUNT(*) > 1;

-- Why?

-- To understand whether duplicates came from different source systems or the same source system.

-- We identified:
-- - 1,547 duplicate IDs across two source systems.
-- - 2,155 duplicate IDs within one source system.


-- ==========================================
-- 7. CHECK DUPLICATE RECORDS FROM SAME SOURCE
-- ==========================================



SELECT
    order_id,
    source_system,
    COUNT(*) AS row_count
FROM orders
GROUP BY order_id, source_system
HAVING COUNT(*) > 1
ORDER BY row_count DESC;


-- ==========================================
-- 8. INSPECT ONE DUPLICATE ORDER
-- ==========================================

SELECT *
FROM orders
WHERE order_id = 'O0000987';

-- Why?

-- To inspect individual duplicate records and check whether their values were identical.

-- We found an exact duplicate in the app source system.

-- We also identified cross-source records where UTC and IST timestamps represented the same moment.

-- ==========================================
-- 9. BACKUP ORIGINAL ORDERS TABLE
-- ==========================================

CREATE TABLE orders_backup AS
SELECT *
FROM orders;


-- ==========================================
-- 10. CREATE WORKING TABLE
-- ==========================================

CREATE TABLE orders_clean AS
SELECT *
FROM orders;


-- ==========================================
-- 11. ADD UNIQUE ROW ID
-- ==========================================

ALTER TABLE orders_clean
ADD COLUMN row_id INT AUTO_INCREMENT PRIMARY KEY FIRST;


-- ==========================================
-- 12. CHECK ROW ID
-- ==========================================

SELECT
    row_id,
    order_id
FROM orders_clean
LIMIT 5;


-- ==========================================
-- 13. CREATE DEDUPLICATED TABLE
-- ==========================================

CREATE TABLE orders_deduplicated AS
SELECT *
FROM (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY row_id
           ) AS rn
    FROM orders_clean
) AS temp
WHERE rn = 1;


-- ==========================================
-- 14. CHECK FINAL ROW COUNT
-- ==========================================

SELECT COUNT(*) AS cleaned_rows
FROM orders_deduplicated;


-- ==========================================
-- 15. VERIFY DUPLICATE REMOVAL
-- ==========================================

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT order_id) AS unique_orders
FROM orders_deduplicated;


-- ==========================================
-- 16. CHECK CITY NAMES
-- ==========================================

SELECT DISTINCT city
FROM orders_deduplicated
ORDER BY city;

-- What we are checking: Whether the same city appears with different spellings or capitalization, such as mumbai and Mumbai.

SET SQL_SAFE_UPDATES = 0;
-- Standardize city names
UPDATE orders_deduplicated
SET city = CASE
    WHEN LOWER(TRIM(city)) IN ('bangalore', 'bengaluru', 'blr')
        THEN 'Bengaluru'
    WHEN LOWER(TRIM(city)) IN ('bombay', 'mumbai')
        THEN 'Mumbai'
    WHEN LOWER(TRIM(city)) IN ('gurgaon', 'gurugram')
        THEN 'Gurugram'
    WHEN LOWER(TRIM(city)) IN ('hyd', 'hyderabad')
        THEN 'Hyderabad'
    ELSE TRIM(city)
END;

-- Check timestamp formats

-- Why are -- we checking this? Some timestamps may be in UTC while others are already in IST. We must convert 
-- UTC timestamps to IST before classifying night orders (12 AM–4 AM).

SELECT
    COUNT(*) AS total_orders,
    SUM(created_at LIKE '%T%Z') AS utc_format_rows,
    SUM(created_at LIKE '% %') AS standard_format_rows
FROM orders_deduplicated;

-- So, 101,153 timestamps need UTC-to-IST conversion. The remaining 235,394 appear to use the standard format.

-- Create a standardized IST timestamp
-- Let's keep the original created_at unchanged and create a separate column.

ALTER TABLE orders_deduplicated
ADD COLUMN created_at_ist DATETIME;

UPDATE orders_deduplicated
SET created_at_ist =
    CASE
        WHEN created_at LIKE '%T%Z'
            THEN DATE_ADD(
                STR_TO_DATE(created_at, '%Y-%m-%dT%H:%i:%sZ'),
                INTERVAL 330 MINUTE
            )
        ELSE STR_TO_DATE(created_at, '%Y-%m-%d %H:%i:%s')
    END
WHERE row_id BETWEEN 1 AND 100000;

UPDATE orders_deduplicated
SET created_at_ist = DATE_ADD(
    STR_TO_DATE(created_at, '%Y-%m-%dT%H:%i:%sZ'),
    INTERVAL 330 MINUTE
)
WHERE row_id > 0
  AND created_at LIKE '%T%Z'
  AND created_at_ist IS NULL;
  
  
SELECT COUNT(*) AS remaining_null_utc
FROM orders_deduplicated
WHERE created_at LIKE '%T%Z'
  AND created_at_ist IS NULL;
  
SELECT
    COUNT(*) AS total_rows,
    COUNT(created_at_ist) AS populated_ist_rows,
    COUNT(*) - COUNT(created_at_ist) AS missing_ist_rows
FROM orders_deduplicated;

UPDATE orders_deduplicated
SET created_at_ist = STR_TO_DATE(
    created_at,
    '%Y-%m-%d %H:%i:%s'
)
WHERE row_id > 0
  AND created_at_ist IS NULL;
  
-- Classify Night vs Day orders

ALTER TABLE orders_deduplicated
ADD COLUMN time_period VARCHAR(10);

UPDATE orders_deduplicated
SET time_period =
    CASE
        WHEN TIME(created_at_ist) >= '00:00:00'
         AND TIME(created_at_ist) < '04:00:00'
        THEN 'Night'
        ELSE 'Day'
    END
WHERE row_id > 0;

SELECT
    time_period,
    COUNT(*) AS total_orders
FROM orders_deduplicated
GROUP BY time_period;


-- Apply the launch date
SELECT
    COUNT(*) AS total_orders_since_launch
FROM orders_deduplicated
WHERE created_at_ist >= '2026-09-28 00:00:00';

SELECT
    status,
    is_test,
    COUNT(*) AS total_orders
FROM orders_deduplicated
WHERE created_at_ist >= '2026-09-28 00:00:00'
GROUP BY status, is_test
ORDER BY status, is_test;

SELECT COUNT(*) AS eligible_delivered_orders
FROM orders_deduplicated
WHERE created_at_ist >= '2026-09-28 00:00:00'
  AND status = 'DELIVERED'
  AND is_test = 'False';
  
  
-- customers table cleaning 

SELECT COUNT(*) AS total_customers
FROM customers;

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT customer_id) AS unique_customers,
    SUM(customer_id IS NULL OR TRIM(customer_id) = '') AS missing_customer_ids
FROM customers;

-- Check the stores table

SELECT COUNT(*) AS total_stores
FROM stores;

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT store_id) AS unique_stores,
    SUM(store_id IS NULL OR TRIM(store_id) = '') AS missing_store_ids
FROM stores;


-- Check riders

SELECT COUNT(*) AS total_riders
FROM riders;

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT rider_id) AS unique_riders,
    SUM(rider_id IS NULL OR TRIM(rider_id) = '') AS missing_rider_ids
FROM riders;

-- Check experiment assignment
  SELECT COUNT(*) AS total_assignments
FROM experiment_assignment;

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT customer_id) AS unique_customers,
    SUM(customer_id IS NULL OR TRIM(customer_id) = '') AS missing_customer_ids
FROM experiment_assignment;

-- Check rider cost by hour
  SELECT COUNT(*) AS total_hour_records
FROM cost_rider_by_hour;

-- night-enabled stores
SELECT
    night_enabled,
    COUNT(*) AS total_stores
FROM stores
GROUP BY night_enabled;


-- cretaing final orders tables 

CREATE TABLE final_orders AS
SELECT *
FROM orders_deduplicated
WHERE created_at_ist >= '2026-09-28 00:00:00'
  AND status = 'DELIVERED'
  AND is_test = 'False';
  

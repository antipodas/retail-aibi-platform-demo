-- =====================================================================
-- Solaris Retail, AI/BI Platform Demo
-- 01 · Synthetic realistic retail/FMCG data (Portugal)
-- Landed in Unity Catalog. Schema names simulate multi-source federation.
-- =====================================================================

-- ---------------------------------------------------------------------
-- dim_store  (Oracle legacy ERP, simulated federation)
-- Real Portuguese regions + Solaris Market-style banners
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE solaris_retail_demo.store_oracle_erp.dim_store AS
WITH raw AS (
  SELECT * FROM VALUES
    (1 ,'Solaris Market Colombo'        ,'Lisboa'   ,'Lisboa'  ,'Hypermarket', 8200, 2016),
    (2 ,'Solaris Market Vasco da Gama'  ,'Lisboa'   ,'Lisboa'  ,'Hypermarket', 7400, 2014),
    (3 ,'Solaris Market Cascais'        ,'Cascais'  ,'Lisboa'  ,'Hypermarket', 6900, 2012),
    (4 ,'Solaris Market Amadora'        ,'Amadora'  ,'Lisboa'  ,'Supermarket', 3100, 2018),
    (5 ,'Solaris Market Porto Gaia'     ,'Gaia'     ,'Porto'   ,'Hypermarket', 7800, 2011),
    (6 ,'Solaris Market Matosinhos'     ,'Matosinhos','Porto'  ,'Hypermarket', 7100, 2013),
    (7 ,'Solaris Market Porto Bom Sucesso','Porto'  ,'Porto'   ,'Supermarket', 3400, 2019),
    (8 ,'Solaris Market Braga Nova'     ,'Braga'    ,'Norte'   ,'Hypermarket', 6600, 2010),
    (9 ,'Solaris Market Guimaraes'      ,'Guimaraes','Norte'   ,'Supermarket', 2900, 2017),
    (10,'Solaris Market Aveiro'         ,'Aveiro'   ,'Centro'  ,'Hypermarket', 6100, 2009),
    (11,'Solaris Market Coimbra'        ,'Coimbra'  ,'Centro'  ,'Hypermarket', 6300, 2008),
    (12,'Solaris Market Leiria'         ,'Leiria'   ,'Centro'  ,'Supermarket', 2700, 2020),
    (13,'Solaris Market Faro'           ,'Faro'     ,'Algarve' ,'Hypermarket', 5800, 2012),
    (14,'Solaris Market Portimao'       ,'Portimao' ,'Algarve' ,'Supermarket', 3000, 2016),
    (15,'Solaris Market Funchal'        ,'Funchal'  ,'Madeira' ,'Hypermarket', 5200, 2015),
    (16,'Solaris Market Ponta Delgada'  ,'Ponta Delgada','Acores','Supermarket', 2600, 2018),
    (17,'Solaris Market Setubal'        ,'Setubal'  ,'Lisboa'  ,'Hypermarket', 5900, 2011),
    (18,'Solaris Market Viseu'          ,'Viseu'    ,'Centro'  ,'Supermarket', 2500, 2019),
    (19,'Solaris Market Evora'          ,'Evora'    ,'Alentejo','Supermarket', 2400, 2017),
    (20,'Solaris Market Vila Real'      ,'Vila Real','Norte'   ,'Supermarket', 2300, 2021)
  AS t(store_id, store_name, city, region, format, sqm, opened_year)
)
SELECT
  store_id,
  store_name,
  city,
  region,
  format,
  sqm,
  opened_year,
  -- store manager email = PII to be auto-classified
  lower(replace(replace(store_name,'Solaris Market ',''),' ','.')) || '.mgr@example.com' AS manager_email,
  '+3512' || lpad(cast(store_id AS string),1,'0') || cast(300000 + store_id*137 AS string) AS manager_phone
FROM raw;

-- ---------------------------------------------------------------------
-- dim_product  (SQL Server MDM, simulated federation)
-- FMCG categories, organic flag, brands
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE solaris_retail_demo.product_sqlserver_mdm.dim_product AS
WITH cats AS (
  SELECT * FROM VALUES
    ('Fresh Produce'  , 0.28, 0),
    ('Dairy & Eggs'   , 0.24, 0),
    ('Meat & Fish'    , 0.22, 0),
    ('Bakery'         , 0.35, 0),
    ('Beverages'      , 0.30, 0),
    ('Frozen'         , 0.26, 0),
    ('Grocery'        , 0.29, 0),
    ('Organic & Bio'  , 0.38, 1),
    ('Household'      , 0.33, 0),
    ('Health & Beauty', 0.41, 0)
  AS c(category, base_margin, is_organic_cat)
),
seq AS ( SELECT explode(sequence(1, 600)) AS n )
SELECT
  n AS product_id,
  c.category AS category,
  CASE WHEN c.is_organic_cat = 1 OR (n % 9 = 0) THEN 'Solaris Bio'
       WHEN n % 5 = 0 THEN 'Solaris'
       WHEN n % 3 = 0 THEN 'Solaris Selection'
       ELSE element_at(array('Alvora','Bellsur','Caravel','Dorima','Eskar','Fiorella','Galvin','Helvo','Iberion','Jovara'), cast(n % 10 + 1 AS int))
  END AS brand,
  c.category || ' SKU ' || cast(n AS string) AS product_name,
  CASE WHEN c.is_organic_cat = 1 OR (n % 11 = 0) THEN true ELSE false END AS is_organic,
  round(0.79 + (n % 40) * 0.35 + rand(42) * 2.5, 2) AS unit_price,
  round(c.base_margin + (rand(7) - 0.5) * 0.06, 4) AS margin_pct
FROM seq
JOIN cats c ON (seq.n % 10) + 1 = (
  CASE c.category
    WHEN 'Fresh Produce' THEN 1 WHEN 'Dairy & Eggs' THEN 2 WHEN 'Meat & Fish' THEN 3
    WHEN 'Bakery' THEN 4 WHEN 'Beverages' THEN 5 WHEN 'Frozen' THEN 6
    WHEN 'Grocery' THEN 7 WHEN 'Organic & Bio' THEN 8 WHEN 'Household' THEN 9
    WHEN 'Health & Beauty' THEN 10 END);

-- ---------------------------------------------------------------------
-- dim_calendar  (GCS Parquet external, simulated)  2 years
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE solaris_retail_demo.calendar_gcs.dim_calendar AS
SELECT
  d AS date_key,
  year(d) AS year,
  quarter(d) AS quarter,
  month(d) AS month,
  date_format(d, 'MMMM') AS month_name,
  weekofyear(d) AS week_of_year,
  dayofweek(d) AS day_of_week,
  CASE WHEN dayofweek(d) IN (1,7) THEN true ELSE false END AS is_weekend,
  -- holiday-ish flags for seasonality realism
  CASE WHEN month(d)=12 AND day(d) BETWEEN 15 AND 31 THEN true
       WHEN month(d)=8 THEN true
       ELSE false END AS is_peak_season
FROM (SELECT explode(sequence(DATE'2024-01-01', DATE'2025-12-31', INTERVAL 1 DAY)) AS d);

-- ---------------------------------------------------------------------
-- dim_customer  (loyalty card, PII rich for classification demo)
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE solaris_retail_demo.product_sqlserver_mdm.dim_customer AS
SELECT
  n AS customer_id,
  'Cliente ' || cast(n AS string) AS full_name,
  'cliente' || cast(n AS string) || '@' || element_at(array('gmail.com','example.pt','hotmail.com','example.com'), cast(n%4+1 AS int)) AS email,
  '+3519' || cast(10000000 + n*7 AS string) AS phone,
  -- Portuguese fiscal ID (NIF), 9 digits
  lpad(cast(100000000 + (n * 137 % 899999999) AS string), 9, '0') AS fiscal_id,
  element_at(array('Lisboa','Porto','Norte','Centro','Algarve','Madeira','Acores','Alentejo'), cast(n%8+1 AS int)) AS region,
  'Solaris Card' AS loyalty_tier
FROM (SELECT explode(sequence(1, 5000)) AS n);

-- ---------------------------------------------------------------------
-- fact_sales  (BigQuery star schema, simulated)  ~ realistic volume
-- Seasonality: peak in Aug + Dec, weekend uplift, YoY growth ~6%
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE solaris_retail_demo.retail_bigquery_erp.fact_sales
USING DELTA
PARTITIONED BY (date_key)
AS
WITH base AS (
  SELECT
    cal.date_key,
    s.store_id,
    p.product_id,
    p.unit_price,
    p.margin_pct,
    cal.is_weekend,
    cal.is_peak_season,
    cal.year,
    s.sqm,
    (pmod(hash(cal.date_key, s.store_id, p.product_id), 100000) / 100000.0) AS r
  FROM solaris_retail_demo.calendar_gcs.dim_calendar cal
  CROSS JOIN solaris_retail_demo.store_oracle_erp.dim_store s
  JOIN solaris_retail_demo.product_sqlserver_mdm.dim_product p
    ON pmod(p.product_id, 3) = pmod(s.store_id, 3)   -- sample product mix per store to keep volume sane
  WHERE cal.date_key >= DATE'2024-01-01'
)
SELECT
  date_key,
  store_id,
  product_id,
  -- units: base by store size + weekend/peak uplift + YoY growth 2025
  cast(greatest(1, round(
        (sqm/1000.0) * (1 + 0.25*CAST(is_weekend AS int) + 0.35*CAST(is_peak_season AS int))
        * (CASE WHEN year = 2025 THEN 1.06 ELSE 1.0 END)
        * (0.5 + r)
  )) AS int) AS units_sold,
  round(unit_price, 2) AS unit_price,
  round(margin_pct, 4) AS margin_pct,
  cast((customer_id_pick) AS int) AS customer_id
FROM (
  SELECT *,
    cast(1 + floor(r * 5000) AS int) AS customer_id_pick
  FROM base
)
WHERE r > 0.35;   -- not every product sells every day

-- Derived monetary columns as a governed base view (kept simple; metric view does the rest)
CREATE OR REPLACE VIEW solaris_retail_demo.retail_bigquery_erp.v_sales_enriched AS
SELECT
  f.date_key, f.store_id, f.product_id, f.customer_id,
  f.units_sold,
  f.unit_price,
  f.margin_pct,
  round(f.units_sold * f.unit_price, 2)               AS net_revenue,
  round(f.units_sold * f.unit_price * f.margin_pct, 2) AS margin_value
FROM solaris_retail_demo.retail_bigquery_erp.fact_sales f;

-- ---------------------------------------------------------------------
-- fact_inventory  (SharePoint uploads, simulated)  daily snapshot
-- Includes an inventory anomaly for the Act 5 ZeroOps story
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE solaris_retail_demo.retail_bigquery_erp.fact_inventory AS
SELECT
  cal.date_key,
  s.store_id,
  p.product_id,
  cast(greatest(0, round((s.sqm/500.0) * (5 + rand(3)*20)
       -- inject an anomaly: store 5 stockout spike on a date in May 2025
       - CASE WHEN s.store_id = 5 AND cal.date_key = DATE'2025-05-14' THEN 500 ELSE 0 END
  )) AS int) AS units_on_hand
FROM solaris_retail_demo.calendar_gcs.dim_calendar cal
CROSS JOIN solaris_retail_demo.store_oracle_erp.dim_store s
JOIN solaris_retail_demo.product_sqlserver_mdm.dim_product p
  ON p.product_id = pmod(cal.day_of_week * s.store_id, 600) + 1
WHERE cal.date_key >= DATE'2025-01-01';

-- ---------------------------------------------------------------------
-- fact_promotions  (Google Sheets, marketing, simulated)
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE solaris_retail_demo.retail_bigquery_erp.fact_promotions AS
SELECT
  n AS promo_id,
  element_at(array('Fresh Produce','Beverages','Organic & Bio','Household','Health & Beauty','Bakery'), cast(n%6+1 AS int)) AS category,
  DATE'2025-01-01' + (n*13) AS start_date,
  DATE'2025-01-01' + (n*13) + 14 AS end_date,
  round(0.05 + (n%5)*0.05, 2) AS discount_pct,
  element_at(array('Solaris Card','Folheto','Digital App','TV Campaign'), cast(n%4+1 AS int)) AS channel
FROM (SELECT explode(sequence(1, 25)) AS n);

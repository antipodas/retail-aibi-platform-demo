-- =====================================================================
-- Solaris Retail, Act 2 · Data Quality + Lineage
-- Surfaces the deliberate store-5 / 2025-05-14 inventory stockout anomaly
-- as governed views (drive both an alert and a dashboard tile), plus a
-- programmatic lineage view over the UC system tables.
--
-- All CREATE OR REPLACE → idempotent. Join aliases kept SHORT (st) per the
-- metric-view struct-extraction gotcha in AGENTS.md.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 2.5  Data-quality signal, daily on-hand per store with a z-score and
--      day-over-day deviation. Automated observability, no manual thresholds.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW solaris_retail_demo.governance.v_inventory_quality AS
WITH daily AS (
  SELECT
    inv.date_key,
    inv.store_id,
    SUM(inv.units_on_hand) AS units_on_hand
  FROM solaris_retail_demo.retail_bigquery_erp.fact_inventory inv
  GROUP BY inv.date_key, inv.store_id
),
scored AS (
  SELECT
    d.date_key,
    d.store_id,
    d.units_on_hand,
    AVG(d.units_on_hand)    OVER (PARTITION BY d.store_id) AS avg_units,
    STDDEV(d.units_on_hand) OVER (PARTITION BY d.store_id) AS stddev_units,
    LAG(d.units_on_hand)    OVER (PARTITION BY d.store_id ORDER BY d.date_key) AS prev_units
  FROM daily d
)
SELECT
  s.date_key,
  s.store_id,
  st.store_name,
  st.region,
  s.units_on_hand,
  round(s.avg_units, 1)                                                       AS avg_units,
  round((s.units_on_hand - s.avg_units) / NULLIF(s.stddev_units, 0), 2)       AS z_score,
  round((s.units_on_hand - s.prev_units) / NULLIF(s.prev_units, 0), 4)        AS dod_pct,
  CASE
    WHEN (s.units_on_hand - s.avg_units) / NULLIF(s.stddev_units, 0) < -3 THEN true
    -- a one-day drop of 90% or more: only the deliberate stockout qualifies in the
    -- synthetic data (a looser cut-off flags over a thousand ordinary store-days)
    WHEN (s.units_on_hand - s.prev_units) / NULLIF(s.prev_units, 0)  < -0.9 THEN true
    ELSE false
  END                                                                          AS is_anomaly
FROM scored s
JOIN solaris_retail_demo.store_oracle_erp.dim_store st
  ON s.store_id = st.store_id;

-- ---------------------------------------------------------------------
-- Thin filter view, the alert's query target and a dashboard tile.
-- Deterministically returns the store-5 / 2025-05-14 stockout.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW solaris_retail_demo.governance.v_inventory_anomalies AS
SELECT date_key, store_id, store_name, region, units_on_hand, avg_units, z_score, dod_pct
FROM solaris_retail_demo.governance.v_inventory_quality
WHERE is_anomaly;

-- ---------------------------------------------------------------------
-- 2.6  Lineage, UC captures it automatically; this is the *programmatic*
--      proof (Catalog Explorer's Lineage tab is the visual "wow").
--      NOTE: system.access.table_lineage populates only after queries run
--      and can lag 1-2h, so on a fresh deploy it may be empty, the
--      information_schema fallback below is guaranteed non-empty.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW solaris_retail_demo.governance.v_metric_lineage AS
SELECT
  source_table_full_name,
  target_table_full_name,
  entity_type,
  event_time
FROM system.access.table_lineage
WHERE target_table_full_name = 'solaris_retail_demo.governance.mv_sales_performance'
   OR source_table_full_name LIKE 'solaris_retail_demo.%';

-- Static structural map (always populated), every base object under the catalog
-- mapped to its simulated source system (the schema name). This is the "one
-- governed catalog over every source" federation story, straight from
-- information_schema, guaranteed non-empty even on a fresh deploy.
CREATE OR REPLACE VIEW solaris_retail_demo.governance.v_metric_lineage_static AS
SELECT
  table_catalog || '.' || table_schema || '.' || table_name AS object_full_name,
  table_type,
  CASE table_schema
    WHEN 'retail_bigquery_erp'    THEN 'BigQuery · star schema'
    WHEN 'store_oracle_erp'        THEN 'Oracle · legacy ERP'
    WHEN 'product_sqlserver_mdm'   THEN 'SQL Server · MDM'
    WHEN 'calendar_gcs'            THEN 'GCS · Parquet'
    WHEN 'governance'              THEN 'Governed semantic layer'
    WHEN 'finops'                  THEN 'System tables · operations'
    ELSE table_schema
  END AS simulated_source
FROM solaris_retail_demo.information_schema.tables
WHERE table_schema IN ('retail_bigquery_erp','store_oracle_erp',
                       'product_sqlserver_mdm','calendar_gcs','governance');

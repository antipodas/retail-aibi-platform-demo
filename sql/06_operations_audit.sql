-- =====================================================================
-- Solaris Retail, Act 5 · Operate & Evolve
-- Governed operations views over the real Databricks system tables:
--   · PII-access audit        (system.access.audit)
--   · query performance       (system.query.history)
--   · warehouse activity       (system.billing.usage, SQL slice)
-- Populates the (previously empty) `finops` schema. All CREATE OR REPLACE.
--
-- Caveats (documented in AGENTS.md): audit `request_params` values may be
-- masked for non-admins, the views still run, they just show fewer details.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 5.3  PII-access audit, who touched governed PII, from system.access.audit.
--      GDPR/SOX-ready: answer "who accessed PII in the last 30 days" with a query.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW solaris_retail_demo.finops.v_pii_access_audit AS
SELECT
  a.event_time,
  a.user_identity.email                       AS user_email,
  a.action_name,
  a.request_params['full_name_arg']           AS object_arg,
  a.request_params['commandText']             AS command_text
FROM system.access.audit a
WHERE a.service_name = 'unityCatalog'
  AND a.action_name IN ('getTable', 'generateTemporaryTableCredential', 'commandSubmit')
  AND a.event_date >= current_date() - INTERVAL 30 DAY
  AND (
        lower(coalesce(a.request_params['full_name_arg'], '')) LIKE '%solaris_retail_demo%dim_customer%'
     OR lower(coalesce(a.request_params['full_name_arg'], '')) LIKE '%solaris_retail_demo%dim_store%'
     OR lower(coalesce(a.request_params['commandText'], ''))   LIKE '%solaris_retail_demo%dim_customer%'
  );

-- ---------------------------------------------------------------------
-- 5.1  Query performance, duration & bytes read, from system.query.history.
--      Operational visibility, no black boxes.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW solaris_retail_demo.finops.v_query_performance AS
SELECT
  q.start_time,
  q.executed_by                               AS user_email,
  q.statement_type,
  round(q.total_duration_ms / 1000.0, 2)      AS duration_s,
  round(q.read_bytes / 1e9, 3)                AS read_gb,
  substr(q.statement_text, 1, 120)            AS statement_preview
FROM system.query.history q
WHERE q.start_time >= current_date() - INTERVAL 7 DAY
  AND q.total_duration_ms IS NOT NULL
ORDER BY q.total_duration_ms DESC
LIMIT 200;

-- ---------------------------------------------------------------------
-- 5.6  Warehouse / SQL activity, DBU cost of the warehousing workload
--      over time, from live system.billing.usage. Full cost attribution.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW solaris_retail_demo.finops.v_warehouse_activity AS
SELECT
  u.usage_date,
  u.sku_name,
  SUM(u.usage_quantity)                        AS dbus
FROM system.billing.usage u
WHERE u.usage_date >= current_date() - INTERVAL 30 DAY
  AND (u.sku_name LIKE '%SQL%' OR u.sku_name LIKE '%WAREHOUSE%')
GROUP BY u.usage_date, u.sku_name;

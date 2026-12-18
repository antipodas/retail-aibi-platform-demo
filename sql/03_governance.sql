-- =====================================================================
-- Solaris Retail, Act 2 · Governance & Trust
-- PII classification tags, ABAC column masking, row-level security
-- Uses the workspace's governed tag policy: pii ∈ {CONTACT, FINANCIAL,
-- GOVERNMENT_ID, HEALTH, BIOMETRIC, NONE}
-- =====================================================================

-- ---------------------------------------------------------------------
-- 2.2  Data Classification, governed PII tags (policy-controlled values)
-- ---------------------------------------------------------------------
ALTER TABLE solaris_retail_demo.product_sqlserver_mdm.dim_customer
  ALTER COLUMN email SET TAGS ('pii' = 'CONTACT');
ALTER TABLE solaris_retail_demo.product_sqlserver_mdm.dim_customer
  ALTER COLUMN phone SET TAGS ('pii' = 'CONTACT');
ALTER TABLE solaris_retail_demo.product_sqlserver_mdm.dim_customer
  ALTER COLUMN fiscal_id SET TAGS ('pii' = 'GOVERNMENT_ID');
ALTER TABLE solaris_retail_demo.product_sqlserver_mdm.dim_customer
  ALTER COLUMN full_name SET TAGS ('pii' = 'CONTACT');
ALTER TABLE solaris_retail_demo.store_oracle_erp.dim_store
  ALTER COLUMN manager_email SET TAGS ('pii' = 'CONTACT');
ALTER TABLE solaris_retail_demo.store_oracle_erp.dim_store
  ALTER COLUMN manager_phone SET TAGS ('pii' = 'CONTACT');

-- =====================================================================
-- Solaris Retail, Act 2 · ABAC-style masking + Row-Level Security
-- =====================================================================

-- Entitlements table, maps a store manager to the region(s) they may see.
-- (In production this is SCIM-synced; here we seed it for the demo.)
CREATE OR REPLACE TABLE solaris_retail_demo.governance.user_region_map (
  user_email STRING,
  region     STRING
);
INSERT INTO solaris_retail_demo.governance.user_region_map VALUES
  ('porto.manager@example.com', 'Porto'),
  ('lisboa.manager@example.com', 'Lisboa');

-- ---------------------------------------------------------------------
-- 2.3  Column masks, PII protected unless caller is in `pii_readers`.
--      One policy per PII shape; propagates wherever the mask is attached.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION solaris_retail_demo.governance.mask_email(v STRING)
RETURN CASE
  WHEN is_account_group_member('pii_readers') THEN v
  ELSE regexp_replace(v, '^[^@]+', '****')
END;

CREATE OR REPLACE FUNCTION solaris_retail_demo.governance.mask_phone(v STRING)
RETURN CASE
  WHEN is_account_group_member('pii_readers') THEN v
  ELSE '+351 ******' || RIGHT(v, 3)
END;

CREATE OR REPLACE FUNCTION solaris_retail_demo.governance.mask_fiscal_id(v STRING)
RETURN CASE
  WHEN is_account_group_member('pii_readers') THEN v
  ELSE '*****' || RIGHT(v, 4)
END;

CREATE OR REPLACE FUNCTION solaris_retail_demo.governance.mask_name(v STRING)
RETURN CASE
  WHEN is_account_group_member('pii_readers') THEN v
  ELSE 'REDACTED'
END;

-- Attach masks to the PII-tagged columns
ALTER TABLE solaris_retail_demo.product_sqlserver_mdm.dim_customer
  ALTER COLUMN email SET MASK solaris_retail_demo.governance.mask_email;
ALTER TABLE solaris_retail_demo.product_sqlserver_mdm.dim_customer
  ALTER COLUMN phone SET MASK solaris_retail_demo.governance.mask_phone;
ALTER TABLE solaris_retail_demo.product_sqlserver_mdm.dim_customer
  ALTER COLUMN fiscal_id SET MASK solaris_retail_demo.governance.mask_fiscal_id;
ALTER TABLE solaris_retail_demo.product_sqlserver_mdm.dim_customer
  ALTER COLUMN full_name SET MASK solaris_retail_demo.governance.mask_name;

-- ---------------------------------------------------------------------
-- 2.4  Row filter, store managers see only their region's rows.
--      Admins (region_admins) see everything. Everyone else: their region(s).
--      Applied to the STORE dimension so it flows into every query & dashboard.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION solaris_retail_demo.governance.region_row_filter(region STRING)
RETURN
  is_account_group_member('region_admins')
  OR NOT EXISTS (SELECT 1 FROM solaris_retail_demo.governance.user_region_map m WHERE m.user_email = current_user())
  OR EXISTS (
       SELECT 1 FROM solaris_retail_demo.governance.user_region_map m
       WHERE m.user_email = current_user() AND m.region = region
     );

ALTER TABLE solaris_retail_demo.store_oracle_erp.dim_store
  SET ROW FILTER solaris_retail_demo.governance.region_row_filter ON (region);

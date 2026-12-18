# Databricks notebook source
# MAGIC %md
# MAGIC # Act 2 · Governance & Trust
# MAGIC ### Persona: Governance Lead · ~10 min
# MAGIC
# MAGIC **Business question:** *How do we ensure every metric, table, and interaction is
# MAGIC governed, without slowing anyone down?*
# MAGIC
# MAGIC > **SAY:** Governance here is not permission admin. It's ownership of meaning,
# MAGIC > access, cost, and evolution, written once, enforced everywhere, automatically.

# COMMAND ----------

CATALOG = "solaris_retail_demo"
spark.sql(f"USE CATALOG {CATALOG}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2.1 · PII, auto-classified and governed
# MAGIC > **SHOW:** The governed `pii` tags on the loyalty table. The workspace enforces a
# MAGIC > **controlled vocabulary**, `CONTACT`, `GOVERNMENT_ID`, `FINANCIAL`…, so
# MAGIC > classification is a policy, not a spreadsheet.
# MAGIC >
# MAGIC > **SAY:** Email & phone → CONTACT. The Portuguese fiscal ID (NIF) → GOVERNMENT_ID.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT table_name, column_name, tag_value AS classification
# MAGIC FROM solaris_retail_demo.information_schema.column_tags
# MAGIC WHERE tag_name = 'pii'
# MAGIC ORDER BY table_name, column_name;

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2.2 · Write one policy, protect everywhere  ⭐ WOW
# MAGIC > **SHOW:** Run this as yourself (you are **not** in `pii_readers`). The PII comes
# MAGIC > back **masked**, name REDACTED, email/phone/NIF partially hidden. The mask is on
# MAGIC > the **base table**, so it holds in SQL, dashboards, Excel, and Genie alike.
# MAGIC >
# MAGIC > **SAY:** I didn't write masking into a report. I wrote it once, against the data.
# MAGIC > Every surface inherits it. That's governance as an enabler, not a bottleneck.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT customer_id, full_name, email, phone, fiscal_id
# MAGIC FROM solaris_retail_demo.product_sqlserver_mdm.dim_customer
# MAGIC LIMIT 5;
# MAGIC -- Expect: full_name → REDACTED · email → ****@... · fiscal_id → *****NNNN

# COMMAND ----------

# MAGIC %md
# MAGIC > **SAY (the ABAC scale story):** Today each column has a mask. The alternative that
# MAGIC > scales: attach **one policy to the `pii` tag**, then every column tagged `pii`,
# MAGIC > present *and future*, is protected with zero extra code. Tag a new column tomorrow,
# MAGIC > it's masked automatically.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2.3 · Row-level security, same data, different views
# MAGIC > **SHOW:** A row filter on `dim_store` restricts a store manager to their own
# MAGIC > region, driven by an entitlements table (SCIM-synced in production).
# MAGIC >
# MAGIC > **SAY:** The same filter flows into every query and every dashboard, zero
# MAGIC > application logic. Here's the seeded entitlements map:

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM solaris_retail_demo.governance.user_region_map;

# COMMAND ----------

# MAGIC %md
# MAGIC > **SAY:** As `porto.manager@example.com`, a query on stores returns only Porto rows.
# MAGIC > As an admin, all regions. Same table, same query, enforced by the platform, not
# MAGIC > by a WHERE clause someone has to remember.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2.4 · Data quality, anomaly detection, no manual thresholds  ⭐ WOW
# MAGIC > **SHOW:** This view computes a z-score and day-over-day deviation per store and
# MAGIC > **flags outliers automatically**. Top row: **Solaris Market Porto Gaia, 14 May 2025**
# MAGIC >, 0 units on hand, −100% day-over-day. A real stockout, surfaced with no rules.
# MAGIC >
# MAGIC > **SAY:** Automated observability. And this exact view drives the live alert you'll
# MAGIC > see in Act 4, detection and action on one foundation.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT date_key, store_name, region, units_on_hand, avg_units, z_score, dod_pct
# MAGIC FROM solaris_retail_demo.governance.v_inventory_anomalies
# MAGIC ORDER BY z_score
# MAGIC LIMIT 10;

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2.5 · Lineage, captured automatically
# MAGIC > **SHOW:** Open `mv_sales_performance` in **Catalog Explorer → Lineage** tab: the
# MAGIC > graph base tables → metric view → dashboard → Genie → alert, captured with zero
# MAGIC > config. It's queryable too (below). *(Note: system lineage can lag 1-2h on a
# MAGIC > fresh deploy, the Catalog Explorer tab is instant; the static map always works.)*
# MAGIC >
# MAGIC > **SAY:** Impact analysis **before** any change, trace exactly what a schema edit
# MAGIC > would break.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM solaris_retail_demo.governance.v_metric_lineage LIMIT 20;

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2.6 · AI is governed by design  ⭐ WOW
# MAGIC > **SAY (the punchline):** Because the metric view sits on these governed tables,
# MAGIC > **Genie inherits the same row-level security and PII masking**. The same question
# MAGIC > from two different users returns two different answers. Governance is not an
# MAGIC > afterthought bolted onto the AI, the AI runs *inside* it. Ask in Portuguese, ask
# MAGIC > in English, the same governance holds. We prove this live in Act 4.

# COMMAND ----------

# MAGIC %md
# MAGIC
# MAGIC ➡️ Continue to **`03_model`**.

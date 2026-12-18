# Databricks notebook source
# MAGIC %md
# MAGIC # Act 1 · Foundation & Connect
# MAGIC ### Persona: Platform Engineer · ~8 min
# MAGIC
# MAGIC **Business question:** *How do we deploy a governed, secure, cost-controlled
# MAGIC analytics foundation without fragmenting the stack?*
# MAGIC
# MAGIC > **SAY:** This is not "setting up a BI tool." This is deploying the analytical
# MAGIC > operating system, one deployment on your own cloud, nothing to install, and
# MAGIC > every data source governed in one place.

# COMMAND ----------

CATALOG = "solaris_retail_demo"
spark.sql(f"USE CATALOG {CATALOG}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1.1 · One catalog over every source
# MAGIC > **SHOW:** The six schemas below are named after the real Solaris source systems.
# MAGIC > In production these are **foreign catalogs** (BigQuery, Oracle, SQL Server) and
# MAGIC > external locations (GCS), federated live, **no data movement**. Here they're
# MAGIC > landed for demo reliability; the point is *one governed catalog over every source*.
# MAGIC >
# MAGIC > **SAY:** All your data, the ERP, the legacy Oracle, the MDM, the files, under
# MAGIC > one governance layer, one search, one permission model. No middleware.

# COMMAND ----------

# MAGIC %sql
# MAGIC SHOW SCHEMAS IN solaris_retail_demo;

# COMMAND ----------

# MAGIC %md
# MAGIC Every object mapped to the source system it simulates, the federation story at a glance:

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT object_full_name, table_type, simulated_source
# MAGIC FROM solaris_retail_demo.governance.v_metric_lineage_static
# MAGIC ORDER BY simulated_source, object_full_name;

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1.2 · Real, realistic scale, one query, all sources joined
# MAGIC > **SHOW:** ~1.9M sales rows spanning 2024-2025, already joinable across the
# MAGIC > "BigQuery" fact and the "Oracle"/"SQL Server" dimensions, one governed catalog,
# MAGIC > so a cross-source join is just SQL.
# MAGIC >
# MAGIC > **SAY:** No ETL to pre-stitch these. The governance layer makes them one dataset.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   (SELECT COUNT(*) FROM solaris_retail_demo.retail_bigquery_erp.fact_sales)   AS sales_rows,
# MAGIC   (SELECT COUNT(*) FROM solaris_retail_demo.store_oracle_erp.dim_store)        AS stores,
# MAGIC   (SELECT COUNT(*) FROM solaris_retail_demo.product_sqlserver_mdm.dim_product) AS products,
# MAGIC   (SELECT MIN(date_key) FROM solaris_retail_demo.retail_bigquery_erp.fact_sales) AS first_day,
# MAGIC   (SELECT MAX(date_key) FROM solaris_retail_demo.retail_bigquery_erp.fact_sales) AS last_day;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- A cross-"source" join: BigQuery fact × Oracle store × SQL Server product
# MAGIC SELECT st.region, pr.category,
# MAGIC        ROUND(SUM(f.units_sold * f.unit_price), 0) AS net_revenue
# MAGIC FROM solaris_retail_demo.retail_bigquery_erp.fact_sales f
# MAGIC JOIN solaris_retail_demo.store_oracle_erp.dim_store st       ON f.store_id = st.store_id
# MAGIC JOIN solaris_retail_demo.product_sqlserver_mdm.dim_product pr ON f.product_id = pr.product_id
# MAGIC WHERE YEAR(f.date_key) = 2025
# MAGIC GROUP BY ALL
# MAGIC ORDER BY net_revenue DESC
# MAGIC LIMIT 10;

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1.3 · Serverless, pay only when queries run
# MAGIC > **SHOW:** This query is answering on a **serverless SQL warehouse** that scaled
# MAGIC > to zero while idle and resumed on the first query of this demo.
# MAGIC >
# MAGIC > **SAY (land the point):** Compute that scales to zero. You pay for questions
# MAGIC > asked, not for infrastructure waiting. And the whole thing you're seeing was
# MAGIC > deployed from Git by one command, reproducible, auditable, everything as code.

# COMMAND ----------

# MAGIC %md
# MAGIC
# MAGIC ➡️ Continue to **`02_govern`**.

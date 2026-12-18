# Databricks notebook source
# MAGIC %md
# MAGIC # Act 5 · Operate & Evolve
# MAGIC ### Persona: Platform Engineer + FinOps + Audit · ~10 min
# MAGIC
# MAGIC **Business question:** *How do we control cost, ensure compliance, and measure
# MAGIC adoption, without operational chaos?*
# MAGIC
# MAGIC > **SAY:** Cost is not something you "hope to control." It is a native governance
# MAGIC > capability. Every DBU is attributed. Every interaction is audited. The platform
# MAGIC > operates itself, you govern it.

# COMMAND ----------

CATALOG = "solaris_retail_demo"
spark.sql(f"USE CATALOG {CATALOG}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5.1 · Every DBU attributed, from real system tables  ⭐ WOW
# MAGIC > **SHOW:** This reads **live `system.billing.usage`**, cost by workload category,
# MAGIC > over the last 30 days. Not a sample, not an estimate: your real consumption.
# MAGIC >
# MAGIC > **SAY:** Full cost attribution, you know exactly what costs money and why. Open
# MAGIC > the **FinOps dashboard** (URL in `docs/links.md`) for the same, visualized.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   CASE
# MAGIC     WHEN sku_name LIKE '%SQL%' THEN 'SQL / Warehousing'
# MAGIC     WHEN sku_name LIKE '%MODEL_SERVING%' OR sku_name LIKE '%ANTHROPIC%' THEN 'AI / Model Serving'
# MAGIC     WHEN sku_name LIKE '%JOBS%' OR sku_name LIKE '%DLT%' THEN 'Jobs / Pipelines'
# MAGIC     WHEN sku_name LIKE '%ALL_PURPOSE%' THEN 'Interactive'
# MAGIC     ELSE 'Platform / Other'
# MAGIC   END AS workload,
# MAGIC   ROUND(SUM(usage_quantity), 1) AS dbus
# MAGIC FROM system.billing.usage
# MAGIC WHERE usage_date >= current_date() - 30
# MAGIC GROUP BY ALL
# MAGIC ORDER BY dbus DESC;

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5.2 · Compliance-ready audit, who touched PII  ⭐ WOW
# MAGIC > **SHOW:** Real rows from **`system.access.audit`** (via the governed view): who
# MAGIC > read the customer/store tables, which action, when.
# MAGIC >
# MAGIC > **SAY:** "Who accessed PII in the last 30 days?", answered with a query, not a
# MAGIC > project. GDPR, SOX, internal policy: compliance-ready by construction.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT event_time, user_email, action_name, object_arg
# MAGIC FROM solaris_retail_demo.finops.v_pii_access_audit
# MAGIC ORDER BY event_time DESC
# MAGIC LIMIT 25;

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5.3 · Query performance, no black boxes
# MAGIC > **SHOW:** The slowest queries from **`system.query.history`**, duration and bytes
# MAGIC > read. Operational visibility with zero setup.
# MAGIC >
# MAGIC > **SAY:** You can see exactly what ran, how long it took, and how much it scanned.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT statement_type, duration_s, read_gb, user_email, statement_preview
# MAGIC FROM solaris_retail_demo.finops.v_query_performance
# MAGIC ORDER BY duration_s DESC
# MAGIC LIMIT 15;

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5.4 · Budgets & guardrails, cost control is native
# MAGIC > **SAY:** Set a **budget policy** per group (e.g. a Genie DBU cap per user/month)
# MAGIC > and enforcement kicks in when it's exceeded. Consumption control isn't a bolt-on
# MAGIC > dashboard, it sits right beside access control as a native governance capability.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5.5 · Everything is automatable, one API  ⭐ WOW
# MAGIC > **SHOW:** The whole platform is reachable programmatically. Below, the Python SDK
# MAGIC > lists warehouses + their scale-to-zero config and summarizes 30-day DBUs, the
# MAGIC > same thing `scripts/automate_ops.py` does from a terminal.
# MAGIC >
# MAGIC > **SAY (land the point):** Every DBU attributed. Every access audited. Budgets
# MAGIC > native. Every operation one API call. Scale operations without manual work.

# COMMAND ----------

from databricks.sdk import WorkspaceClient
w = WorkspaceClient()  # in-notebook auth

print("── SQL warehouses (serverless & scale-to-zero) ──")
for wh in w.warehouses.list():
    print(f"  · {wh.name:34s} state={wh.state} "
          f"serverless={getattr(wh,'enable_serverless_compute',None)} "
          f"auto_stop={wh.auto_stop_mins}min")

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 30-day platform DBU summary, the number the FinOps conversation starts from
# MAGIC SELECT ROUND(SUM(usage_quantity), 0) AS dbus_30d,
# MAGIC        COUNT(DISTINCT usage_date)    AS days
# MAGIC FROM system.billing.usage
# MAGIC WHERE usage_date >= current_date() - 30;

# COMMAND ----------

# MAGIC %md
# MAGIC ## Closing, from BI to Business OS
# MAGIC > **SAY:** Everything you've seen is available now. But it's the beginning of a
# MAGIC > trajectory: dashboards → agents that act; a semantic layer → a business ontology;
# MAGIC > anomaly + alert → autonomous remediation; BI + separate OLTP → one loop that
# MAGIC > analyzes, decides, acts, and records.
# MAGIC >
# MAGIC > **The question is not which tool best covers reporting. It's which architecture
# MAGIC > turns data into operable evidence, governed, flexible, cost-efficient, evolvable
# MAGIC >, without fragmenting the stack again. That architecture is the one you've seen.**
# MAGIC
# MAGIC
# MAGIC 🎬 End of demo. Data is synthetic; Solaris Retail / Solaris Market names used for narrative realism only.

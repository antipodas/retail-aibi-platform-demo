# Databricks notebook source
# MAGIC %md
# MAGIC # Solaris Retail · AI/BI Platform Demo: Live Runbook
# MAGIC ## The lifecycle of one business metric
# MAGIC
# MAGIC > **The business does not need a new reporting tool. It needs a platform that
# MAGIC > turns data into _actionable evidence_, governed, interoperable, cost-efficient ,
# MAGIC > where analysis, decision, and action converge on one foundation.**
# MAGIC
# MAGIC This is the **live demo**, run cell by cell in front of an audience. The whole
# MAGIC story follows a single metric, *Net Revenue per Store*, through five acts.
# MAGIC
# MAGIC | Act | Notebook | Persona | Time | The wow |
# MAGIC |----|----------|---------|-----:|---------|
# MAGIC | 1 | `01_connect`  | Platform Engineer | 8 min  | One catalog over every source; serverless scale-to-zero |
# MAGIC | 2 | `02_govern`   | Governance Lead   | 10 min | Mask-once-protect-everywhere · RLS · anomaly · AI governed by design |
# MAGIC | 3 | `03_model`    | Analytics Dev     | 15 min | One metric view = one truth on every surface |
# MAGIC | 4 | `04_explore`  | Power + Basic User| 15 min | Genie PT/EN · forecast · alert · research analyst |
# MAGIC | 5 | `05_operate`  | FinOps + Platform | 10 min | Every DBU attributed · every access audited · one API |
# MAGIC
# MAGIC ---
# MAGIC ### How to use these notebooks
# MAGIC - Each act notebook is **self-contained**, open it, run top to bottom.
# MAGIC - **Markdown cells are your script**: each has a **SAY** (what to say) and **SHOW**
# MAGIC   (what to point at) so you can present without notes.
# MAGIC - **Code cells are the live proof**, run them as you talk. SQL for the demo
# MAGIC   queries, Python where we need forecast / what-if logic.
# MAGIC - Attach to the **serverless SQL warehouse / serverless notebook**, no cluster to wait for.
# MAGIC
# MAGIC ### Prerequisites (already true if you ran `deploy.py`)
# MAGIC - Catalog `solaris_retail_demo` deployed (data, metric view, governance, views).
# MAGIC - Dashboards + Genie + alert live, see `docs/links.md` for URLs.
# MAGIC
# MAGIC ### The 5 wow-effects, if you only show these
# MAGIC 1. **Portuguese in → governed SQL out** (Genie).
# MAGIC 2. **Mask once, protect everywhere** (base-table PII masking).
# MAGIC 3. **`AI_FORECAST`** on the same governed metric.
# MAGIC 4. **Inventory anomaly alert** on the Porto Gaia stockout (created paused: resume it in SQL Alerts first).
# MAGIC 5. **Real `system.billing.usage` cost**, cost as a governance capability.

# COMMAND ----------

# MAGIC %md
# MAGIC ### One place to set the catalog for every act notebook
# MAGIC All act notebooks read this. If you deployed to a different catalog, change it here
# MAGIC and in each notebook's first code cell.

# COMMAND ----------

CATALOG = "solaris_retail_demo"
spark.sql(f"USE CATALOG {CATALOG}")
print(f"Using catalog: {CATALOG}")
display(spark.sql(f"SHOW SCHEMAS IN {CATALOG}"))

# COMMAND ----------

# MAGIC %md
# MAGIC Open **`01_connect`** to begin. Good luck, and let the platform do the talking.

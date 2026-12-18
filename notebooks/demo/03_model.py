# Databricks notebook source
# MAGIC %md
# MAGIC # Act 3 · Build & Publish
# MAGIC ### Persona: Analytics Developer · ~15 min
# MAGIC
# MAGIC **Business question:** *How do developers build governed, reusable,
# MAGIC high-performance semantic models, fast?*
# MAGIC
# MAGIC > **SAY:** Build once, consume everywhere. The developer defines the metric; the
# MAGIC > platform guarantees it's the same number in the dashboard, in Excel, in Genie,
# MAGIC > in the mobile app, in the alert.

# COMMAND ----------

CATALOG = "solaris_retail_demo"
spark.sql(f"USE CATALOG {CATALOG}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3.1 · The Metric View, one definition, every surface
# MAGIC > **SHOW:** The YAML definition of `mv_sales_performance`: joins across the three
# MAGIC > "source systems," dimensions, and measures, with **PT + EN synonyms** so
# MAGIC > `receita`, `vendas`, `faturação` all resolve to Net Revenue.
# MAGIC >
# MAGIC > **SAY:** This is the richness of DAX/MDX, but declarative and governed. No BI-tool
# MAGIC > lock-in, the semantic layer lives in the platform.

# COMMAND ----------

# MAGIC %sql
# MAGIC DESCRIBE EXTENDED solaris_retail_demo.governance.mv_sales_performance;

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3.2 · Query it, the number is defined once  ⭐ WOW
# MAGIC > **SHOW:** `MEASURE()` re-aggregates safely at query time, no GROUP BY baked in,
# MAGIC > no double-counting on the margin ratio. Lisboa leads, then Porto, then Centro.
# MAGIC >
# MAGIC > **SAY:** I never re-implement "net revenue" or "margin." I reference the governed
# MAGIC > measure. Every team gets the same number, by construction.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT `Region`,
# MAGIC        MEASURE(`Net Revenue`) AS net_revenue,
# MAGIC        MEASURE(`Margin Pct`)  AS margin_pct
# MAGIC FROM solaris_retail_demo.governance.mv_sales_performance
# MAGIC WHERE `Year` = 2025
# MAGIC GROUP BY ALL
# MAGIC ORDER BY net_revenue DESC;

# COMMAND ----------

# MAGIC %md
# MAGIC > **SHOW:** The same view answers a completely different question, organic vs
# MAGIC > conventional, by year, with no new modelling. One source, many questions.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT `Year`, `Is Organic`,
# MAGIC        MEASURE(`Net Revenue`) AS net_revenue,
# MAGIC        MEASURE(`Units Sold`)  AS units
# MAGIC FROM solaris_retail_demo.governance.mv_sales_performance
# MAGIC GROUP BY ALL
# MAGIC ORDER BY `Year`, `Is Organic`;

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3.3 · Bilingual by design, the same measure, Portuguese synonyms
# MAGIC > **SAY:** The synonyms aren't cosmetic, they're what lets Genie map a Portuguese
# MAGIC > question to the right governed measure in Act 4. Model once, serve every language.

# COMMAND ----------

# The measure + its synonyms come straight from the metric view YAML, no re-typing.
import pandas as pd
synonyms = pd.DataFrame([
    ("Net Revenue",   "receita, vendas, faturacao, sales, revenue"),
    ("Units Sold",    "unidades, units, quantidade, volume"),
    ("Margin Value",  "margem, margin, gross margin"),
    ("Margin Pct",    "margem percentual, margin percent"),
    ("Avg Unit Price","preco medio, average price"),
], columns=["measure", "PT + EN synonyms"])
display(synonyms)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3.4 · Publish to a dashboard, and everywhere else
# MAGIC > **SHOW:** Open the **Sales dashboard** (URL in `docs/links.md`). It reads the
# MAGIC > **same metric view**. So would an Excel pivot, a Google Sheet, a mobile app, or
# MAGIC > an alert.
# MAGIC >
# MAGIC > **SAY:** Build once, consume everywhere, zero duplication, one truth. And this
# MAGIC > dashboard deployed from Git via `deploy.py`, same CI/CD workflow as app code.
# MAGIC >
# MAGIC > **Also mention (directional):** the Excel add-in and Google Sheets connector read
# MAGIC > this same metric; materialization pre-aggregates it for in-memory speed with no
# MAGIC > cube to manage; and legacy `.pbix`/`.twbx` files import into UC metric views ,
# MAGIC > migration is progressive, not a big bang.

# COMMAND ----------

# MAGIC %md
# MAGIC
# MAGIC ➡️ Continue to **`04_explore`**.

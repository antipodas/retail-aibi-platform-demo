# Databricks notebook source
# MAGIC %md
# MAGIC # Act 4 · Explore & Consume
# MAGIC ### Persona: Power User + Basic User · ~15 min
# MAGIC
# MAGIC **Business question:** *How do 5,000 users, from executives to store managers ,
# MAGIC get answers autonomously, without depending on IT?*
# MAGIC
# MAGIC > **SAY:** The platform extends the senses of the business, from the executive
# MAGIC > suite to the store floor, in the language they already speak, on the device they
# MAGIC > already use.

# COMMAND ----------

CATALOG = "solaris_retail_demo"
spark.sql(f"USE CATALOG {CATALOG}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4.1 · Ask in natural language, in Portuguese  ⭐ WOW
# MAGIC > **SHOW:** Open the **Genie** space (URL in `docs/links.md`). Type, live, in
# MAGIC > Portuguese:
# MAGIC >
# MAGIC > > *Como se comportaram os produtos biológicos face ao ano anterior?*
# MAGIC >
# MAGIC > **SAY:** Genie writes governed `MEASURE()` SQL against the metric view and answers
# MAGIC > **in Portuguese**, organic revenue rose year over year, margin steady. The same
# MAGIC > question in English → English answer. One metric, one governance, every language.
# MAGIC > And because it's the governed view, it obeys the RLS and masking from Act 2.
# MAGIC
# MAGIC The SQL Genie generates looks like this, run it yourself to show it's real:

# COMMAND ----------

# MAGIC %sql
# MAGIC -- The governed SQL Genie writes for "organic vs last year"
# MAGIC SELECT `Year`, `Is Organic`,
# MAGIC        MEASURE(`Net Revenue`) AS net_revenue,
# MAGIC        MEASURE(`Margin Pct`)  AS margin_pct
# MAGIC FROM solaris_retail_demo.governance.mv_sales_performance
# MAGIC WHERE `Region` = 'Porto'
# MAGIC GROUP BY ALL
# MAGIC ORDER BY `Year`, `Is Organic`;

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4.2 · Explain the change, automatic root cause
# MAGIC > **SHOW:** On the monthly trend, point at the **August & December peaks**. Ask
# MAGIC > Genie *why*, it decomposes by region, category, and store. Here's the trend that
# MAGIC > prompts the question:

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT `Month`, MEASURE(`Net Revenue`) AS net_revenue
# MAGIC FROM solaris_retail_demo.governance.mv_sales_performance
# MAGIC GROUP BY ALL
# MAGIC ORDER BY `Month`;

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4.3 · Forecast, prediction on the same governed metric  ⭐ WOW
# MAGIC > **SHOW:** `AI_FORECAST` projects daily/monthly net revenue forward with confidence
# MAGIC > bands, embedded in the **same governed number**, not a separate tool or a copy of
# MAGIC > the data. (This is the query behind the forecast widget on the Sales dashboard.)
# MAGIC >
# MAGIC > **SAY:** Predictive capability where the metric already lives. No export, no
# MAGIC > second pipeline.

# COMMAND ----------

# MAGIC %sql
# MAGIC WITH monthly AS (
# MAGIC   SELECT DATE_TRUNC('MONTH', date_key) AS month,
# MAGIC          SUM(units_sold * unit_price)   AS revenue
# MAGIC   FROM solaris_retail_demo.retail_bigquery_erp.fact_sales
# MAGIC   WHERE DATE_TRUNC('MONTH', date_key) < DATE_TRUNC('MONTH', current_date())
# MAGIC   GROUP BY 1
# MAGIC )
# MAGIC SELECT month, revenue_forecast, revenue_upper, revenue_lower
# MAGIC FROM AI_FORECAST(
# MAGIC   TABLE(monthly),
# MAGIC   horizon    => add_months((SELECT MAX(month) FROM monthly), 6),
# MAGIC   time_col   => 'month',
# MAGIC   value_col  => 'revenue',
# MAGIC   parameters => '{"global_floor": 0}'
# MAGIC )
# MAGIC ORDER BY month;

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4.4 · What-if, scenario on the same governed data
# MAGIC > **SHOW:** Change the uplift widget and re-run. We project each region's Q3 under a
# MAGIC > promo-spend uplift, pure Python on the governed aggregates, no new data copy.
# MAGIC >
# MAGIC > **SAY:** From a governed number to a decision, in one step.

# COMMAND ----------

dbutils.widgets.text("uplift_pct", "20", "Promo uplift % (Q3 scenario)")
uplift = float(dbutils.widgets.get("uplift_pct")) / 100.0

q2 = spark.sql("""
  SELECT `Region`, MEASURE(`Net Revenue`) AS q2_rev
  FROM solaris_retail_demo.governance.mv_sales_performance
  WHERE `Year` = 2025 AND `Quarter` = 2
  GROUP BY ALL
""").toPandas()
q2["q3_projected"] = q2["q2_rev"] * (1 + uplift)
q2["uplift_value"] = q2["q3_projected"] - q2["q2_rev"]
print(f"Q3 projection at +{uplift*100:.0f}%, total upside: €{q2['uplift_value'].sum():,.0f}")
display(q2.sort_values("q3_projected", ascending=False))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4.5 · The research analyst, a full report in seconds
# MAGIC > **SHOW:** Open the **`q2_vs_q1_analysis`** notebook (one level up, in `solaris_demo/`):
# MAGIC > headline delta, top 3 growth drivers, top 3 risks, and this what-if, all over the
# MAGIC > governed metric view, inheriting the same RLS + masking.
# MAGIC >
# MAGIC > **SAY:** The AI analyst works *inside* governance, hours of analysis in seconds.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4.6 · A live alert + consumption for the other 3,500  ⭐ WOW
# MAGIC > **SHOW:** Open the deployed **SQL Alert** (URL in `docs/links.md`). It runs the
# MAGIC > Act 2 anomaly view on a schedule and **fires on the Porto Gaia stockout**, routed
# MAGIC > to email, Slack, and mobile push.
# MAGIC >
# MAGIC > **SAY:** Detection in Act 2, action here, same view, one foundation. For the
# MAGIC > store manager and executive: a scheduled **subscription** (PDF + Excel to the
# MAGIC > inbox), a **mobile** Genie question from the shop floor, the dashboard **embedded**
# MAGIC > in a portal. Zero SQL, zero training, Portuguese or English throughout.
# MAGIC
# MAGIC Here's exactly what the alert evaluates:

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT COUNT(*) AS anomaly_count
# MAGIC FROM solaris_retail_demo.governance.v_inventory_anomalies
# MAGIC WHERE date_key >= current_date() - INTERVAL 800 DAY;
# MAGIC -- > 0 → the alert fires

# COMMAND ----------

# MAGIC %md
# MAGIC
# MAGIC ➡️ Continue to **`05_operate`**.

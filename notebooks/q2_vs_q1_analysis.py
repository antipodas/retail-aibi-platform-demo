# Databricks notebook source
# MAGIC %md
# MAGIC # Q2 vs Q1 2025, Growth Drivers & Risks
# MAGIC ### Solaris Retail · the "research analyst" in a notebook
# MAGIC
# MAGIC A multi-step performance review over the **governed metric view**
# MAGIC `solaris_retail_demo.governance.mv_sales_performance`. Because the analysis reads the
# MAGIC governed layer, it **inherits the same row-level security and PII masking** as
# MAGIC every dashboard and Genie answer, the AI analyst runs *inside* the governance
# MAGIC perimeter, not around it.
# MAGIC
# MAGIC Runs on **serverless** (only `spark.sql` + pandas, no cluster libraries).
# MAGIC
# MAGIC **The story:** Q1 → Q2 headline, the top 3 growth drivers, the top 3 risks, and
# MAGIC a what-if projection for Q3, the kind of report a business analyst would spend
# MAGIC hours on, produced in seconds against one governed truth.

# COMMAND ----------

CATALOG = "solaris_retail_demo"
MV = f"{CATALOG}.governance.mv_sales_performance"

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1 · Headline, Q1 vs Q2 2025
# MAGIC Net revenue and margin from the governed measures. `MEASURE()` re-aggregates
# MAGIC safely at query time, no double-counting on the margin ratio.

# COMMAND ----------

headline = spark.sql(f"""
  SELECT `Quarter`,
         MEASURE(`Net Revenue`) AS net_revenue,
         MEASURE(`Margin Pct`)  AS margin_pct,
         MEASURE(`Units Sold`)  AS units_sold
  FROM {MV}
  WHERE `Year` = 2025 AND `Quarter` IN (1, 2)
  GROUP BY ALL
  ORDER BY `Quarter`
""").toPandas()

display(headline)

if len(headline) == 2:
    q1, q2 = headline.iloc[0], headline.iloc[1]
    delta = (q2.net_revenue - q1.net_revenue) / q1.net_revenue * 100
    print(f"Q1 → Q2 net revenue: €{q1.net_revenue:,.0f} → €{q2.net_revenue:,.0f}  "
          f"({delta:+.1f}%)")
    print(f"Margin: {q1.margin_pct*100:.1f}% → {q2.margin_pct*100:.1f}%")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2 · Top growth drivers, what pushed revenue up (Q2 − Q1)
# MAGIC Decompose the delta by category and by region.

# COMMAND ----------

by_category = spark.sql(f"""
  WITH q AS (
    SELECT `Category`, `Quarter`, MEASURE(`Net Revenue`) AS rev
    FROM {MV}
    WHERE `Year` = 2025 AND `Quarter` IN (1, 2)
    GROUP BY ALL
  )
  SELECT c.`Category`,
         MAX(CASE WHEN `Quarter` = 1 THEN rev END) AS q1_rev,
         MAX(CASE WHEN `Quarter` = 2 THEN rev END) AS q2_rev
  FROM q c
  GROUP BY c.`Category`
""").toPandas()

by_category["delta"] = by_category["q2_rev"] - by_category["q1_rev"]
by_category["pct"] = by_category["delta"] / by_category["q1_rev"] * 100

print("Top 3 growth drivers by category:")
display(by_category.sort_values("delta", ascending=False).head(3))

# COMMAND ----------

by_region = spark.sql(f"""
  WITH q AS (
    SELECT `Region`, `Quarter`, MEASURE(`Net Revenue`) AS rev
    FROM {MV}
    WHERE `Year` = 2025 AND `Quarter` IN (1, 2)
    GROUP BY ALL
  )
  SELECT r.`Region`,
         MAX(CASE WHEN `Quarter` = 1 THEN rev END) AS q1_rev,
         MAX(CASE WHEN `Quarter` = 2 THEN rev END) AS q2_rev
  FROM q r
  GROUP BY r.`Region`
""").toPandas()

by_region["delta"] = by_region["q2_rev"] - by_region["q1_rev"]
by_region["pct"] = by_region["delta"] / by_region["q1_rev"] * 100
display(by_region.sort_values("delta", ascending=False))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3 · Top risks, where revenue or margin eroded
# MAGIC The same decomposition, ranked the other way.

# COMMAND ----------

print("Top 3 risks by category (biggest decliners):")
display(by_category.sort_values("delta", ascending=True).head(3))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4 · What-if, project Q3 under a promo-spend uplift
# MAGIC A simple, deterministic scenario: apply an uplift % to each region's Q2 run-rate.
# MAGIC Change the widget and re-run, no new data copy, one governed source.

# COMMAND ----------

dbutils.widgets.text("uplift_pct", "20", "Promo uplift % (Q3 scenario)")
uplift = float(dbutils.widgets.get("uplift_pct")) / 100.0

scenario = by_region[["Region", "q2_rev"]].copy()
scenario["q3_projected"] = scenario["q2_rev"] * (1 + uplift)
scenario["uplift_value"] = scenario["q3_projected"] - scenario["q2_rev"]
print(f"Q3 projection at +{uplift*100:.0f}% uplift, total upside: "
      f"€{scenario['uplift_value'].sum():,.0f}")
display(scenario.sort_values("q3_projected", ascending=False))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Conclusion
# MAGIC - **Drivers:** the categories and regions above led the Q1 → Q2 lift.
# MAGIC - **Risks:** the decliners flag where to intervene next quarter.
# MAGIC - **What-if:** a promo-spend scenario projects Q3 upside per region.
# MAGIC
# MAGIC Every number here comes from the **same governed metric view** behind the
# MAGIC dashboards and Genie, one truth, many surfaces, governed by design.

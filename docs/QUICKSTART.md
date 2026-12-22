# Quick Start: Solaris Retail AI/BI Demo (step by step)

This is the "never seen this repo before" guide. Follow it top to bottom and you'll
have the whole demo live in one workspace, and know exactly what to click to make
each **wow moment** land. New to Databricks? Read the
[plain-English walkthrough](WALKTHROUGH_FOR_BEGINNERS.md) first.

> The demo tells one story: **the business doesn't need a new reporting tool, it
> needs a platform that turns data into governed, actionable evidence.** It follows
> one metric, *Net Revenue per Store*, through five acts.

```
Connect  →  Govern  →  Model  →  Explore  →  Operate
(Act 1)     (Act 2)    (Act 3)   (Act 4)     (Act 5)
```

---

## 1. What you're about to build

One command deploys, into any Databricks workspace:

- A catalog `solaris_retail_demo` with **1.9M rows** of realistic Portuguese retail data
  (schema names simulate BigQuery / Oracle / SQL Server / GCS sources).
- A governed **metric view**, one definition consumed by every surface.
- **PII auto-classification**, column masks, and row-level security.
- Two **AI/BI dashboards** (Sales + FinOps) and a bilingual **Genie** space.
- `AI_FORECAST` revenue forecast, an **anomaly-detection** view, an inventory **SQL alert** (created paused),
  a **research notebook**, and real **system-table** cost + audit views.

All of it is code in this repo, reproducible and multi-environment.

---

## 2. Prerequisites (5 minutes)

1. **Databricks CLI 0.240 or newer** (verified with 1.20.0), check with `databricks --version`.
   Install: <https://docs.databricks.com/dev-tools/cli/install.html>
2. **Authenticate** a profile to your workspace:
   ```bash
   databricks auth login --host https://<your-workspace>.databricks.com --profile my-workspace
   ```
   Verify: `databricks current-user me --profile my-workspace`
3. **Python 3** with the SDK (only for the Act 5 automation script):
   `pip install databricks-sdk`
4. A **serverless SQL warehouse** in the workspace (the deployer auto-discovers one;
   pin it with `--warehouse <id>` if you prefer).
5. **Permissions and cost:** the catalog, governance, workspace and warehouse rights the deploy
   needs, and what bills while idle, are listed in the README section
   *Before you deploy: permissions and cost*.

---

## 3. One command

```bash
python3 deploy.py --profile my-workspace
```

That's it. It builds **everything**, in order (catalog → data → metric view →
governance → quality/lineage → operations → dashboards → Genie → notebook → alert),
and writes the live URLs to **`docs/links.md`**.

- First run: a few minutes (data generation is the slow step).
- Re-run anytime, it's **idempotent** (repairs drift).
- Already have the data loaded? Skip it:
  ```bash
  python3 deploy.py --profile my-workspace --skip-data
  ```

When it finishes, open **`docs/links.md`**, your live links are there. The full
presenter script is the runbook notebook **`00_index`** (see section 4).

---

## 4. Run each act live (do this → see this wow)

**Two ways to present:**
- **The live-demo notebooks**, `deploy.py` imports them to
  `…/solaris_demo/demo/` (`00_index`, then `01_connect` … `05_operate`). Open
  `00_index` in Databricks and run each act's notebook **cell by cell** in front of
  an audience. Every markdown cell has a **SAY** (what to say) and **SHOW** (what to
  point at); every code cell is the live proof. This is the easiest way to present ,
  you never leave the workspace.

Or just follow the table below. Open `docs/links.md` for the exact URLs. Act by act:

| Act | Do this | The wow |
|-----|---------|---------|
| **1 · Connect** | Open Catalog Explorer → `solaris_retail_demo`. Point at the schema names. | One catalog over *every* source. Serverless warehouse that scaled to zero while idle. |
| **2 · Govern** | Run `SELECT customer_id, full_name, email, phone, fiscal_id FROM solaris_retail_demo.product_sqlserver_mdm.dim_customer LIMIT 3;` as yourself. Then run `SELECT * FROM solaris_retail_demo.governance.v_inventory_anomalies ORDER BY z_score;` | PII comes back **masked**, enforced on the base table, so it holds everywhere. And a stockout anomaly (Porto Gaia, 14 May 2025) is flagged automatically. Open the **Lineage** tab on the metric view. |
| **3 · Model** | Open `governance.mv_sales_performance`. Run `SELECT \`Region\`, MEASURE(\`Net Revenue\`) FROM solaris_retail_demo.governance.mv_sales_performance WHERE \`Year\`=2025 GROUP BY ALL ORDER BY 2 DESC;` | One measure, PT+EN synonyms, safe re-aggregation. The **Sales dashboard** reads the *same* metric. |
| **4 · Explore** | Open **Genie** and ask, in Portuguese: *"Como se comportaram os produtos biológicos face ao ano anterior?"* Then open the **research notebook** and the **inventory alert**. | Genie writes governed `MEASURE()` SQL and answers in Portuguese. The notebook produces a full Q1→Q2 analysis. The alert fires on the stockout. See the `AI_FORECAST` line on the dashboard. |
| **5 · Operate** | Open the **FinOps dashboard**. Then run `python3 scripts/automate_ops.py --profile my-workspace`. | Real `system.billing.usage` cost by workload, the **PII-access audit** and **slowest-queries** tiles, and the whole platform driven by one SDK script. |

---

## 5. Wow-effects cheat sheet (if you only show 5 things)

1. **Portuguese in, governed SQL out**, Genie turns a PT question into `MEASURE()` SQL
   against the metric view, and answers in Portuguese.
2. **Mask once, protect everywhere**, the same masked PII appears in SQL, dashboards,
   Excel, and Genie, because it's enforced on the base table.
3. **`AI_FORECAST`**, a 6-month revenue forecast with confidence bands, on the same
   governed metric, not a separate tool, not a copy of the data.
4. **Inventory anomaly alert**, the Porto Gaia stockout is detected by a view and
   can drive a scheduled SQL alert. The alert is created paused; resume it in the
   SQL Alerts UI (it runs daily at 08:00 Lisbon time). Detection and action on one foundation.
5. **Real cost + audit**, `system.billing.usage` attributes every DBU;
   `system.access.audit` shows who touched PII. Cost is a governance capability.

---

## 6. Troubleshooting

| Symptom | What it means / fix |
|---------|---------------------|
| `! skipped` lines for `pii` tags | The workspace's governed tag policy rejects some values in `sql/03_governance.sql`. In the verified workspace it accepted only `SSN, EMAIL, PHONE, ADDRESS`; in the authoring workspace it accepted `{CONTACT, FINANCIAL, GOVERNMENT_ID, HEALTH, BIOMETRIC, NONE}`. The deployer skips those statements and lists them at the end. Column masks and row filters still apply. The `PII classified columns` tile in the FinOps dashboard stays empty until the tags are set, so use values your policy allows. |
| `[6c/8] Genie space` prints an "API not available" note | Import `assets/genie_agent.json` through the Genie UI or the genie-agents skill. The deployer reuses an existing space with the same title, so re-runs do not create duplicates. |
| `v_metric_lineage` returns no rows on a fresh deploy | `system.access.table_lineage` populates only after queries run and can lag 1-2h. Use the **Catalog Explorer → Lineage** tab (instant, visual) and `v_metric_lineage_static` (always populated). |
| PII-access audit shows few/no rows | `system.access.audit` fills as people query; `request_params` values may be masked for non-admins. The view still runs. |
| Alert step prints "API not available" | Create it from `solaris_retail_demo.governance.v_inventory_anomalies` in the SQL Alerts UI. |
| `! skipped ... system table is still synchronizing` | `system.access.table_lineage` was not usable right after the workspace was created. Re-run `python3 deploy.py --profile my-workspace --skip-data` later to create `v_metric_lineage`. |

---

## 7. Clean up

Check what is still deployed first. This read-only run lists each demo object and whether it
bills while idle, and it needs no warehouse:

```bash
python3 teardown.py --profile my-workspace --dry-run
```

To remove the demo, run the same command without `--dry-run`. It shows the list and asks you to
type `DELETE` (add `--yes` to skip the prompt). It removes the alert, Genie space, dashboards,
notebooks, views, tables, functions, schemas and catalog, then checks again. Use the same
`--parent-path` and `SOLARIS_CATALOG` you deployed with, if you set them. The README section
*Clean up* explains what is kept on purpose and what goes to the trash.

---

**Deploy internals:** `deploy.py` is the single source of truth. Each SQL file is split on
top-level semicolons, and each dashboard, Genie space, notebook and alert is created or
updated by name.

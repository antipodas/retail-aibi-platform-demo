# Walkthrough for beginners: the Solaris Retail demo

This guide is for someone who has never used Databricks. It explains what the demo shows, why a
business would care, what each word means, what you will see after the demo is deployed, and how
to remove it again. You do not need to write any code to follow it.

> Solaris Retail is a fictional grocery chain with stores in Portugal. Every name and every number
> in the demo is made up.

---

## 1. What the demo shows, and why it matters

A retail business has the same problems as most businesses with data:

- Two reports show two different totals for "revenue", because each team calculated it a little
  differently.
- Customer details such as email addresses and tax numbers should be visible to a few people only,
  but they often end up in spreadsheets everyone can open.
- A store runs out of a product, and nobody notices until the weekly report.
- Nobody knows how much the data platform costs, or who is using it.

Databricks is a platform where data, rules about who may see it, dashboards, and an AI assistant
live in one place. This demo follows one number, **Net Revenue per store**, through five steps
("acts"):

| Act | Question the business asks | What the demo shows |
|-----|----------------------------|---------------------|
| 1. Connect | "Can we bring all our data into one place?" | One catalog that holds data from six older source systems, with the source system names kept as schema names. |
| 2. Govern | "Can we protect customer data, and spot problems automatically?" | Personal data is hidden from people who should not see it. A stock-out is flagged by a rule, not by a person reading a report. |
| 3. Model | "Can every report agree on the same number?" | One definition of Net Revenue, used by the dashboards, the assistant, and the alert. |
| 4. Explore | "Can a manager ask a question in plain language?" | An assistant answers in Portuguese or English, using the same rules and the same definition. |
| 5. Operate | "What does this cost, and who touched the sensitive data?" | Cost per workload, an audit of who opened personal data, and slow-query tracking. |

The message for a business: **one governed definition of a metric, with access rules and an audit
trail that come with the platform**, instead of rules rebuilt in every report.

---

## 2. Words you will meet (glossary)

Only the terms this demo uses.

- **Workspace:** your Databricks site. You log in and find everything there.
- **Unity Catalog:** the part of Databricks that controls data: what exists, who may see it, and
  where it came from.
- **Catalog:** the top-level container for data. This demo's catalog is `solaris_retail_demo`.
- **Schema:** a folder inside a catalog that holds tables and views.
- **Table:** rows and columns of data, like a spreadsheet tab.
- **View:** a saved query that looks like a table.
- **Metric view:** a view that stores a business definition, such as Net Revenue, once, so every tool
  calculates it the same way.
- **Column mask:** a rule that hides or changes a column's value for people not allowed to see it.
- **Row filter (row-level security):** a rule that shows some rows and hides others, depending on
  who is asking.
- **Tag:** a label on data, for example "this column holds personal data".
- **Group:** a named set of users. Rules check whether you belong to a group.
- **SQL warehouse:** the compute that runs queries. A **serverless** warehouse starts when needed and
  is managed by Databricks.
- **Auto stop:** switching a warehouse off after a period without use, so it does not bill while idle.
- **Notebook:** a document made of text cells and code cells. You run a code cell and read its output.
- **Dashboard (AI/BI dashboard):** charts and tables that read live from the data.
- **Genie:** the assistant. You ask a question in plain language, and it writes the SQL and answers.
- **SQL alert:** a saved query that runs on a schedule and tells people when a condition is true.
- **Lineage:** a map of where a piece of data came from and where it is used.
- **System tables:** tables Databricks fills with usage, audit and billing records.
- **DBU (Databricks Unit):** the unit Databricks bills compute in. Larger jobs use more DBUs.
- **AI_FORECAST:** a built-in SQL function that predicts future values with a range of likely outcomes.
- **Catalog Explorer:** the page where you browse catalogs, schemas, tables, and their lineage.
- **Trash:** where deleted dashboards and alerts wait before Databricks removes them for good.

---

## 3. What you will see after the demo is deployed

The deployer prints the links and writes them to `docs/links.md`. Work through the steps in order.
Each step says what to click, what the screen means, and what the numbers mean.

### Step 1. Find the demo folder

Open the workspace browser, then the folder `solaris_demo` in your user folder. You will find:

- `demo/`, six notebooks named `00_index` and `01_connect` to `05_operate`. These are the guided
  runbook, one per act.
- `q2_vs_q1_analysis`, a research notebook for Act 4.
- The two dashboards are published from the same deployment and linked in `docs/links.md`.

### Step 2. Read the runbook

Open `demo/00_index`. It lists the five acts and how long each one takes. Each notebook has text
cells labelled **SAY** (what to tell the audience) and **SHOW** (what to point at), followed by code
cells that prove the point. To run a code cell, select it and press the run button or **Shift+Enter**.

You can read the runbook without running anything. The output of each cell is the evidence.

### Step 3. Browse the catalog (Act 1)

Open **Catalog Explorer** and select `solaris_retail_demo`. You will see six schemas, named after
the systems the data pretends to come from:

| Schema | Pretends to be | What it holds |
|--------|----------------|---------------|
| `retail_bigquery_erp` | a BigQuery sales system | Sales facts (about 1.9M rows), promotions, inventory |
| `store_oracle_erp` | an Oracle store system | The 20 stores, with region, city, format and size |
| `product_sqlserver_mdm` | a SQL Server product master | 600 products and 5,000 loyalty customers |
| `calendar_gcs` | files in cloud storage | A calendar for 2024 and 2025 |
| `governance` | the governed layer | The metric view, rules, and quality views |
| `finops` | system tables | Cost, query performance and access audit views |

The point: data from several source systems is read through one catalog. Nothing had to be copied
into a new system to make that happen.

### Step 4. See personal data protected (Act 2)

Run this query in a SQL editor or a notebook cell:

```sql
SELECT customer_id, full_name, email, phone, fiscal_id
FROM solaris_retail_demo.product_sqlserver_mdm.dim_customer
LIMIT 3;
```

If you are not in the `pii_readers` group, you will see masked values. Here is what customer 43
looks like under the masks (the same formulas are in `sql/04_policies.sql`):

| Column | Stored value | What a user outside `pii_readers` sees |
|--------|--------------|----------------------------------------|
| `full_name` | Cliente 43 | `REDACTED` |
| `email` | cliente43@example.com | `****@example.com` |
| `phone` | +351910000301 | `+351 ******301` |
| `fiscal_id` | 100005891 | `*****5891` |

Members of `pii_readers` see the stored values. The mask is on the table itself, so the same
protection applies in SQL, in dashboards, and in the assistant.

**Why this matters:** a rule written once protects the data everywhere. Nobody has to remember to
hide a column in each report.

If you see masked values even as the workspace admin, that is expected. Admins are not in
`pii_readers` unless someone adds them. The deployer does not create that group (see
[the README](../README.md#before-you-deploy-permissions-and-cost)).

**The store filter.** The `dim_store` table has a row filter. It checks the signed-in user's email
against `governance.user_region_map`. In this demo, only two accounts are listed there, one for the
Porto stores and one for the Lisboa stores. Those accounts see only their region. Everyone else,
and every member of `region_admins`, sees all stores.

### Step 5. Find the stock-out that nobody reported (Act 2)

Run:

```sql
SELECT * FROM solaris_retail_demo.governance.v_inventory_anomalies ORDER BY z_score;
```

The result should be one row for **Solaris Market Porto Gaia** on **14 May 2025**. The demo planted a
sudden drop in stock there. Each column means:

- `units_on_hand`: how many units were in stock that day.
- `avg_units`: the usual stock level for that store.
- `z_score`: how far that day is from normal, in standard deviations. Below minus 3 is unusual.
- `dod_pct`: the change from the day before. Minus 0.9 means stock fell by 90 percent in one day.

The view `v_inventory_quality` checks every store every day with these two rules. The SQL alert in
Step 10 uses the same view, so the detection and the action come from one place.

### Step 6. See one definition of revenue (Act 3)

Open `governance.mv_sales_performance` in Catalog Explorer. It is the metric view. Then run:

```sql
SELECT `Region`, MEASURE(`Net Revenue`)
FROM solaris_retail_demo.governance.mv_sales_performance
WHERE `Year` = 2025
GROUP BY ALL
ORDER BY 2 DESC;
```

- `MEASURE(...)` asks the metric view for the business measure, calculated the same way every time.
  You do not write the calculation yourself.
- **Net Revenue** is units sold multiplied by the unit price, added up.
- The result has one row per region, highest revenue first. Lisboa should come first and Porto
  second, because the synthetic stores are largest there. Run it to see the actual order.
- The metric view also defines **Units Sold**, **Margin Value**, **Margin Pct**, **Avg Unit Price**
  and **Basket Lines** (the number of sales lines). Each one also has Portuguese synonyms, so a
  question in Portuguese maps to the same calculation.

**Why this matters:** the dashboard, the assistant, and the alert read this one definition. When
two reports disagree, you can check the definition in one place.

### Step 7. Read the dashboards (Acts 3 and 5)

**Net Revenue Performance** (the sales dashboard), page *Performance*:

- Four counters at the top: **Net Revenue**, **Units Sold**, **Margin %** and **Avg Unit Price**.
  The filters at the top narrow them by Year and Region.
- A monthly trend. The tile title points out the August and December peaks, which are the busy
  months in the synthetic data.
- Net revenue by region, by category, and by store (top stores).
- **Organic vs conventional**, comparing organic products with the rest.
- **Revenue forecast**: six months ahead, from `AI_FORECAST`, with a band of likely values. The
  band is the uncertainty: the real figure is expected somewhere inside it, not exactly on the line.

**Platform Economics & Audit** (the FinOps dashboard), page *Platform Economics*:

- **Total DBUs (30d)**: the compute billed over the last 30 days, in DBUs.
- **DBUs by workload**: which kind of work used those DBUs (SQL, AI, jobs, and so on). This is the
  cost attribution.
- **DBU usage by day and SKU**: the same cost, over time.
- **Governed PII inventory**: the columns tagged as personal data, for GDPR-style reviews.
  The tiles that depend on tags stay empty if your workspace tag policy rejected the tag values.
- **PII access audit (30 days)**: who opened the personal-data tables, and when.
- **Query performance (7 days)**: the slowest queries, with duration and data read.

### Step 8. Ask the assistant (Act 4)

Open **Genie** and find the space named **Solaris Retail · Ask the Data**. The space has sample
questions, for example:

- "What was net revenue by region in 2025?"
- "How did organic products perform vs. last year in Porto stores?"
- "Quais foram as 10 lojas com maior faturacao em 2025?" (Portuguese: the top 10 stores by revenue in 2025)
- "Show the monthly net revenue trend and highlight the peak month"
- "Compare Lisboa vs Porto net revenue and units sold in 2025"

Ask one of them, or type your own question in Portuguese or English. Genie answers with a table or a
chart, and it shows the SQL it wrote. **Always look at the SQL.** It is the proof, and it can be
wrong for questions the space was not set up to answer. Genie uses the same row filters and masks as
everything else, so it cannot show a store or a personal detail you are not allowed to see.

### Step 9. Run the research notebook (Act 4)

Open `q2_vs_q1_analysis`. It compares Q1 and Q2 of 2025: the headline revenue, the top three growth
drivers, and the top three risks, all calculated from the same metric view. It runs on serverless compute, so there is no cluster to start.

### Step 10. Look at the alert (Act 4)

Open the SQL alert **Solaris Retail · Inventory Anomaly (store stockout)** from the SQL Alerts page.
It shows:

- **Query:** a count of the anomaly rows from Step 5.
- **Condition:** the alert triggers when the count is greater than 0.
- **Schedule:** daily at 08:00, Lisbon time.
- **State:** **paused**. The deployer creates it paused, so nothing runs on a schedule until you
  resume it.

Resume it only when you want the daily check to run. A resumed alert runs on the SQL warehouse every
day, so it bills a little each time.

### Step 11. See where the data came from (Act 2)

Open a table or the metric view in Catalog Explorer and select the **Lineage** tab. It draws the map
from source to view to dashboard. Lineage from system tables can take an hour or two to fill in
after a fresh deployment. The view `v_metric_lineage_static` lists every object and its simulated
source system straight away.

---

## 4. How to run the demo

**Option A, guided (recommended).** Open `demo/00_index` and go through the five notebooks in order,
running each cell. The runbook's time estimates add up to about an hour, without questions.

**Option B, from your computer.** Read the operations report. It only reads, unless you pass `--apply`:

```bash
python3 scripts/automate_ops.py --profile my-workspace
```

It lists the SQL warehouses and their auto stop settings, the catalog's schemas, the last 30 days of
DBUs, and the two governance groups.

---

## 5. How to clean up

Check whether anything from the demo is still there. This is read-only and changes nothing:

```bash
python3 teardown.py --profile my-workspace --dry-run
```

The output lists each demo object that still exists and whether it bills while idle. The only
billing item is the SQL alert, and only if you resumed it.

To remove the demo, run the same command without `--dry-run`. It shows the same list and asks you to
type `DELETE`. The README section *Clean up* explains what is kept on purpose and what goes to the
trash.

If you keep the demo deployed, set a budget alert in the account console, so a forgotten workspace
cannot bill quietly for a month.

---

## 6. When something looks wrong

| You see | What it means |
|---------|---------------|
| `! skipped` lines during deploy | The workspace tag policy rejected some `pii` tag values. The masks still work. |
| `Genie API not available` or `Alert API not available` | Your workspace does not offer that API yet. Create the object by hand from the printed instructions. |
| The lineage tab or `v_metric_lineage` is empty | System lineage fills in after queries run. Use `v_metric_lineage_static` in the meantime. |
| Masked values even as admin | You are not in `pii_readers`. This is the intended default. |

More detail is in the [README troubleshooting table](../README.md#troubleshooting) and in the
[QUICKSTART](QUICKSTART.md).

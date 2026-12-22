# Solaris Retail: AI/BI Platform Demo

A Databricks demo for a grocery retailer. It follows one business metric, Net Revenue
per Store, from raw data to a governed semantic layer, dashboards, a natural-language
assistant, and an operations audit. The whole thing is deployed by one script into any
workspace you are authenticated to.

> Company names are fictional and every dataset is synthetic.

New to Databricks? Read the [plain-English walkthrough](docs/WALKTHROUGH_FOR_BEGINNERS.md) first.

## The idea

A business does not need another reporting tool. It needs one governed definition of a
metric that analysts, dashboards, the assistant, and alerts all read from, with access
rules, cost visibility, and an audit trail that come with the platform rather than being
bolted on. This repo shows what that looks like on Databricks, end to end.

## What gets deployed

| Asset | Where | What it is |
|-------|-------|------------|
| Synthetic sales data | `solaris_retail_demo.*` | About 1.9M sales rows for 2024 and 2025, 20 stores, 600 products, 5,000 loyalty customers, and a calendar |
| Metric view `mv_sales_performance` | `governance` schema | Semantic layer that joins store, product, and calendar, with Portuguese and English synonyms |
| PII classification and masks | `dim_customer`, `dim_store` | Governed tags, column masks, and row-level security by store |
| Data quality views | `governance` schema | Stock-out anomaly detection and lineage views |
| AI/BI dashboards | `assets/` | Net Revenue Performance, and Platform Economics and Audit (FinOps) |
| Genie space | `assets/genie_agent.json` | Natural-language Q&A in Portuguese and English over the metric view |
| SQL alert | created by `deploy.py` | Inventory anomaly (store stock-out) |
| Live runbook | `notebooks/demo/` | One notebook per act, for a guided walkthrough |
| Operations script | `scripts/automate_ops.py` | Warehouse and governance automation with the Python SDK |

The data is organized into six schemas named after the source systems the data pretends
to come from (BigQuery ERP, Oracle ERP, SQL Server MDM, GCS calendar, and so on). The
point is that multi-source federation reads at a glance. In a real deployment these would
be foreign catalogs, external tables, or managed ingestion, with no data movement.

## Architecture: which features and why

| Concern | Databricks feature | Why |
|---------|--------------------|-----|
| One definition of a metric | Unity Catalog metric view | Dashboards, Genie, Excel, and alerts all read the same measure |
| Access control | Column masks, row-level security, governed tags | Protection is written once and enforced everywhere, including through the assistant |
| Discovery and classification | PII tags on sensitive columns | Tags drive the masks, and make audits easier |
| Dashboards | Lakeview (AI/BI) dashboards | Defined as JSON, so they can be versioned and redeployed |
| Natural language | Genie space over the governed metric view | Answers run through the same permissions as the dashboards |
| Monitoring | SQL alerts and anomaly views | Detection in the data layer, with action from the same view |
| Cost and audit | System tables (`system.billing.usage`, audit logs) | Cost by workload and an audit of who read PII |
| Compute | Serverless SQL warehouse | No cluster to size, and it scales to zero when idle |

## Repository layout

```
deploy.py                   one-shot, idempotent deployer (catalog, data, governance, dashboards, Genie, alert)
teardown.py                 removes everything deploy.py created; --dry-run first
sql/
  01_generate_data.sql      synthetic retail data
  02_metric_view.sql        mv_sales_performance semantic layer
  03_governance.sql         PII classification tags
  04_policies.sql           column masks and row-level security
  05_quality_lineage.sql    anomaly detection and lineage views
  06_operations_audit.sql   system-table audit and query performance views
notebooks/
  q2_vs_q1_analysis.py      multi-step analysis notebook over the governed metric view
  demo/00_index.py ...      live runbook, one notebook per act
scripts/
  automate_ops.py           Python SDK operations demo
assets/
  genie_agent.json          Genie space definition (Portuguese and English)
  dashboard_sales.json      Net Revenue Performance dashboard
  dashboard_finops.json     Platform Economics and Audit dashboard
docs/
  QUICKSTART.md             step-by-step guide, start here
  WALKTHROUGH_FOR_BEGINNERS.md  plain-English tour: what it shows, glossary, what you will see
```

## Before you deploy: permissions and cost

**Permissions.** The deployer runs as your user, so that user needs:

- **Unity Catalog:** `CREATE CATALOG` on the metastore, or `USE CATALOG` and `CREATE SCHEMA` on
  an existing catalog you name with `SOLARIS_CATALOG`. Creating the tables, views and functions
  also needs `CREATE TABLE`, `CREATE VIEW` and `CREATE FUNCTION` in those schemas.
- **Column masks and row filters:** the right to alter the tables (table owner, or `MANAGE` on them).
  The masks check membership of the account groups `pii_readers` and `region_admins`. The deployer
  does not create those groups. Until they exist, nobody is in them, so PII stays masked for every
  user, admins included.
- **Governed tags:** `APPLY TAG` on the `pii` tag. The workspace tag policy must allow the values in
  `sql/03_governance.sql`. Values it rejects are skipped (see Troubleshooting).
- **System tables** read by the FinOps and lineage views (`system.access`, `system.query`,
  `system.billing`). A metastore admin grants read access. Without it the deploy can stop at the
  lineage or operations step.
- **Workspace:** `CAN MANAGE` on your home folder, where the deployer writes the dashboards, notebooks
  and alert. Dashboards also need the **Databricks SQL access** entitlement.
- **Compute:** `CAN USE` on a serverless SQL warehouse. Genie needs the same warehouse access, and
  Databricks Assistant must be enabled for the workspace.
- **Teardown** needs the same rights, plus ownership of the catalog (a metastore admin or the catalog
  owner), because it drops the objects the deployer created.

**Cost.** Nothing this demo creates keeps compute running while idle:

- The deployer creates no SQL warehouse, job or cluster. It uses an existing warehouse (a serverless
  one is preferred), and compute runs only while queries run. Pin the warehouse with `--warehouse`.
  If that warehouse is not serverless, set its auto stop to 10 minutes or less before you deploy.
  The deployer does not change warehouse settings.
- The tables, views and functions cost storage only, which is small (about 1.9M sales rows).
- Dashboards and the Genie space use compute only while someone opens them or asks a question.
- The SQL alert is created **paused**. It bills only if you resume it, and then it runs daily on the
  warehouse.

## Deploy

Requirements: the Databricks CLI (0.240 or newer) on your PATH, a CLI profile
authenticated to your workspace, Unity Catalog with permission to create a catalog (or an
existing one you can create schemas in, set with `SOLARIS_CATALOG`), and a serverless SQL
warehouse. The deployer uses only the Python standard library.

```bash
databricks auth login --host https://<your-workspace-host> --profile my-workspace
databricks current-user me --profile my-workspace

python3 deploy.py --profile my-workspace                      # full build
python3 deploy.py --profile my-workspace --skip-data          # refresh models and dashboards only
```

Optional flags: `--warehouse <id>` to pin a warehouse (otherwise a serverless one is
discovered), and `--parent-path` to choose the workspace folder for dashboards and
notebooks. The catalog name defaults to `solaris_retail_demo` and can be changed with the
`SOLARIS_CATALOG` environment variable.

**Verified run** (Azure workspace, CLI 1.20.0, serverless starter warehouse): a clean
`deploy.py` finished in about 70 seconds with exit code 0, producing 1,899,319 sales rows
plus dimensions. A re-run with `--skip-data` takes about a minute. The Act 4 notebook ran
once on serverless compute in about one minute.

**What you should see:** six `! skipped` lines when the workspace tag policy rejects the
`pii` values (see Troubleshooting). The deployer then lists the skipped statements and
writes the live links to `docs/links.md`.

**Cost:** serverless SQL only, for the build (a few minutes of warehouse time) and any
dashboard or Genie use. Storage is small. The SQL alert is created paused, so nothing runs
on a schedule until you resume it.

The deployer is idempotent: each object is created or replaced by name, so a second run
repairs drift. It writes the URLs of the objects it created to `docs/links.md`, which is
git-ignored because it points at your workspace.

Statements that fail for a known, non-fatal reason are skipped and listed at the end, so
the rest of the build still completes. Re-run the deployer to retry them.

## Run the demo

1. Open the runbook at `…/solaris_demo/demo/00_index` in your workspace (the path is
   printed by the deployer). Each notebook has short "say" and "show" notes for each step.
2. Or run the operations script from your machine:

   ```bash
   python3 scripts/automate_ops.py --profile my-workspace          # read-only report
   python3 scripts/automate_ops.py --profile my-workspace --apply  # also create missing governance groups
   ```

3. Optional: resume the inventory alert. It is created paused, so nothing runs on a
   schedule after a deploy. To demo the daily check, resume it in the SQL Alerts UI.

## Clean up

Check first. This lists each demo object that still exists and whether it bills while idle. It
changes nothing and needs no warehouse:

```bash
python3 teardown.py --profile my-workspace --dry-run
```

Remove the demo. The script shows the same list and asks you to type `DELETE` (add `--yes` to skip
the prompt):

```bash
python3 teardown.py --profile my-workspace          # asks for DELETE
python3 teardown.py --profile my-workspace --yes    # no prompt
```

Use the same `--parent-path` and `SOLARIS_CATALOG` you deployed with, if you set them. Teardown
removes, in dependency order, the SQL alert, the Genie space, both dashboards, the notebooks, the
views, tables and functions, the six demo schemas, and the catalog. Then it checks again, and it
exits with an error if anything from the demo is left.

- Dashboards, the Genie space and the alert go to the workspace trash. Databricks deletes a trashed
  alert for good after 30 days.
- A folder is removed only if it is empty. Anything you added yourself stays.
- The catalog is dropped only if `deploy.py` created it (the catalog carries a marker comment).
  A catalog you made yourself is never touched. A catalog created by an older version of
  `deploy.py` has no marker, so it is kept. Empty, it costs nothing; drop it with
  `databricks catalogs delete solaris_retail_demo` if you want it gone. Anything you added to a demo schema is listed as
  kept, and its schema and the catalog stay with it.
- The SQL warehouse is never touched, because the deployer does not create one.
- The groups `pii_readers` and `region_admins` are not created by the deployer, so teardown leaves
  them alone. If you created them with `scripts/automate_ops.py --apply`, delete them yourself.

**What bills while idle:** nothing the demo creates, except the alert if you resumed it. The demo
data is small storage, and teardown removes it. If you leave the demo deployed on purpose, create a
budget alert in the account console, so a forgotten workspace cannot bill quietly for a month.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `! skipped (the workspace governed tag policy ...)` | The workspace's `pii` tag policy allows only some values. Set the values in `sql/03_governance.sql` to ones your policy allows. Masks and row filters still apply. |
| `! skipped (a system table is still synchronizing ...)` | Re-run `python3 deploy.py --profile my-workspace --skip-data` after a few minutes. |
| `Genie API not available` or `Alert API not available` | Create the object by hand from the printed instructions. The rest of the build is unaffected. |
| `v_metric_lineage` is empty | `system.access.table_lineage` fills in after queries run, and can lag by an hour or two. `v_metric_lineage_static` is always populated. |
| `The table or view ... cannot be found` | The catalog was not created. Check that your user can create catalogs, or set `SOLARIS_CATALOG` to a catalog you own. |

## Notes from building it

- Metric view join names should be short aliases (`st`, `pr`, `cal`). Long names such as
  `store` can collide with struct extraction.
- Deploy metric views through the REST statements API. Submitting the YAML through a file
  flattens its indentation.
- Some workspaces enforce a governed tag policy that restricts the values allowed for a
  tag such as `pii`. The deployer reports which values were rejected and continues.
- The Genie and alert APIs differ between workspace versions. When an API is not
  available, the deployer prints the manual step instead of failing.

Built by Pedro Algaba.

## License

Apache License 2.0. See [LICENSE](LICENSE). Copyright 2026 Pedro Algaba.

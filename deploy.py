#!/usr/bin/env python3
"""
Solaris Retail, AI/BI Platform Demo · one-shot deployer
==================================================

Deploys the *entire* demo into a Databricks workspace from the versioned
SQL + JSON in this repo, idempotently. Safe to re-run: every object is
CREATE OR REPLACE / upsert-by-name, so a second run repairs drift.

    python3 deploy.py --profile my-workspace

What it builds (in order):
  1. Catalog  solaris_retail_demo  + 6 schemas (source-system-named)
  2. Synthetic PT retail/FMCG data          (sql/01_generate_data.sql)
  3. Governed metric view mv_sales_performance (sql/02_metric_view.sql, via REST)
  4. PII tags + column masks + row-level security (sql/03, sql/04)
  5. AI/BI dashboards (sales + FinOps)      (assets/dashboard_*.json)
  6. Genie space "Ask the Data"             (assets/genie_agent.json)

It then writes the live URLs of everything it created to docs/links.md.

Requirements: Databricks CLI >= 0.240 on PATH, an authenticated profile,
and a serverless SQL warehouse (auto-discovered, or pass --warehouse).

Nothing here is workspace-specific: point --profile at any workspace and
it reproduces the demo. This is the literal "everything as code" story of
Act 1 of the demo itself.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent
CATALOG = os.environ.get("SOLARIS_CATALOG", "solaris_retail_demo")
SCHEMAS = [
    "retail_bigquery_erp",
    "store_oracle_erp",
    "product_sqlserver_mdm",
    "calendar_gcs",
    "governance",
    "finops",
]
GENIE_NAME = "Solaris Retail · Ask the Data"
DASH_SALES_NAME = "Solaris Retail · Net Revenue Performance"
DASH_FINOPS_NAME = "Solaris Retail · Platform Economics & Audit"
ALERT_NAME = "Solaris Retail · Inventory Anomaly (store stockout)"
NOTEBOOK_NAME = "q2_vs_q1_analysis"
# Catalog comment that marks a catalog as created by this demo. teardown.py only drops a
# catalog that carries it, so a catalog you made yourself is never removed.
DEMO_MARKER = "Solaris Retail AI/BI demo, created by deploy.py (teardown.py removes it)"


# --------------------------------------------------------------------------
# CLI plumbing
# --------------------------------------------------------------------------
def run(args: list[str], *, check: bool = True, quiet: bool = False) -> str:
    """Run a databricks CLI command, return stdout."""
    if not quiet:
        print(f"  $ {' '.join(args)}")
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0 and check:
        # tolerate "already exists" so re-runs stay idempotent
        blob = (r.stderr + r.stdout).lower()
        if "already exists" in blob or "resource_already_exists" in blob:
            return r.stdout
        print(r.stdout)
        print(r.stderr, file=sys.stderr)
        raise SystemExit(f"command failed ({r.returncode}): {' '.join(args)}")
    return r.stdout


# Error codes that do not stop the deploy. The statement is skipped and listed at the end.
NON_FATAL_ERRORS = {
    "UC_TAG_POLICY_VALUE_NOT_ALLOWED":
        "the workspace governed tag policy does not allow this tag value; masks still apply",
    "DELTA_SHARING_PROVISIONING_STATE_NOT_ACTIVE":
        "a system table is still synchronizing; re-run deploy.py later to create this view",
}
SKIPPED: list[tuple[str, str]] = []


def dbx(profile: str, *args: str, **kw) -> str:
    return run(["databricks", *args, "--profile", profile], **kw)


def sql_exec(profile: str, warehouse: str, statement: str) -> dict:
    """Run one SQL statement through the REST statements API (preserves YAML)."""
    payload = {
        "warehouse_id": warehouse,
        "statement": statement,
        "wait_timeout": "50s",
        "on_wait_timeout": "CONTINUE",
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(payload, f)
        path = f.name
    out = dbx(profile, "api", "post", "/api/2.0/sql/statements/",
              "--json", f"@{path}", quiet=True)
    os.unlink(path)
    resp = json.loads(out)
    # poll if still running
    sid = resp.get("statement_id")
    state = resp.get("status", {}).get("state")
    while state in ("PENDING", "RUNNING") and sid:
        time.sleep(2)
        out = dbx(profile, "api", "get", f"/api/2.0/sql/statements/{sid}", quiet=True)
        resp = json.loads(out)
        state = resp.get("status", {}).get("state")
    if state == "FAILED":
        err = resp.get("status", {}).get("error", {}).get("message", "unknown")
        # Known non-fatal conditions: report, record, and continue. The deployer is
        # idempotent, so a re-run completes the skipped statements later.
        for code, why in NON_FATAL_ERRORS.items():
            if code in err:
                print(f"  ! skipped ({why}): {err.splitlines()[0][:160]}")
                SKIPPED.append((statement.splitlines()[0][:90], why))
                return resp
        raise SystemExit(f"SQL failed: {err}\n---\n{statement[:400]}")
    return resp


def split_statements(sql_text: str) -> list[str]:
    """Split a .sql file into individual statements on top-level semicolons.

    Handles $$...$$ YAML bodies (metric views) which contain semicolons.
    """
    out, buf, in_dollar = [], [], False
    # crude but sufficient for this repo's SQL
    for line in sql_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        if "$$" in line:
            in_dollar = not in_dollar if line.count("$$") % 2 else in_dollar
        buf.append(line)
        # ignore trailing "-- comment" when looking for the statement terminator
        code_end = re.sub(r"\s--.*$", "", line).rstrip()
        if code_end.endswith(";") and not in_dollar:
            stmt = "\n".join(buf).strip().rstrip(";").strip()
            if stmt:
                out.append(stmt)
            buf = []
    tail = "\n".join(buf).strip().rstrip(";").strip()
    if tail:
        out.append(tail)
    return out


# --------------------------------------------------------------------------
# Deploy steps
# --------------------------------------------------------------------------
def ensure_warehouse(profile: str, override: str | None) -> str:
    if override:
        return override
    out = dbx(profile, "warehouses", "list", "-o", "json", quiet=True)
    whs = json.loads(out)
    # prefer a running serverless warehouse, else any
    whs_sorted = sorted(
        whs,
        key=lambda w: (
            0 if w.get("enable_serverless_compute") else 1,
            0 if w.get("state") == "RUNNING" else 1,
        ),
    )
    if not whs_sorted:
        raise SystemExit("No SQL warehouse found. Create one or pass --warehouse.")
    wh = whs_sorted[0]
    print(f"  → using warehouse {wh['name']} ({wh['id']})")
    return wh["id"]


def step_catalog(profile: str) -> None:
    print("\n[1/6] Catalog + schemas")
    dbx(profile, "catalogs", "create", CATALOG, "--comment", DEMO_MARKER, check=False)
    for s in SCHEMAS:
        dbx(profile, "schemas", "create", s, CATALOG, check=False)


def step_sql_file(profile: str, warehouse: str, rel: str, label: str) -> None:
    print(f"\n{label}  ({rel})")
    stmts = split_statements((REPO / rel).read_text())
    for i, stmt in enumerate(stmts, 1):
        head = stmt.splitlines()[0][:70]
        print(f"  [{i}/{len(stmts)}] {head}…")
        sql_exec(profile, warehouse, stmt)


def get_current_user(profile: str) -> str:
    out = dbx(profile, "current-user", "me", "-o", "json", quiet=True)
    return json.loads(out)["userName"]


def upsert_dashboard(profile: str, warehouse: str, json_path: Path,
                     display_name: str, parent_path: str) -> str:
    """Create-or-update a Lakeview dashboard, return its id + published URL."""
    serialized = json_path.read_text()
    # find existing by display name
    existing = None
    out = dbx(profile, "lakeview", "list", "-o", "json", quiet=True, check=False)
    try:
        for d in json.loads(out or "[]"):
            if d.get("display_name") == display_name:
                existing = d["dashboard_id"]
                break
    except Exception:
        pass

    body = {
        "display_name": display_name,
        "warehouse_id": warehouse,
        "serialized_dashboard": serialized,
        "parent_path": parent_path,
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name

    if existing:
        out = dbx(profile, "api", "patch",
                  f"/api/2.0/lakeview/dashboards/{existing}",
                  "--json", f"@{path}", quiet=True)
    else:
        out = dbx(profile, "api", "post", "/api/2.0/lakeview/dashboards",
                  "--json", f"@{path}", quiet=True)
    os.unlink(path)
    dash = json.loads(out)
    did = dash["dashboard_id"]
    # publish
    pub = {"warehouse_id": warehouse, "embed_credentials": True}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(pub, f)
        ppath = f.name
    dbx(profile, "api", "post",
        f"/api/2.0/lakeview/dashboards/{did}/published",
        "--json", f"@{ppath}", quiet=True, check=False)
    os.unlink(ppath)
    return did


def step_dashboards(profile: str, warehouse: str, parent_path: str) -> dict[str, str]:
    print("\n[6b/8] AI/BI dashboards")
    ids = {}
    ids["sales"] = upsert_dashboard(
        profile, warehouse, REPO / "assets/dashboard_sales.json",
        DASH_SALES_NAME, parent_path)
    print(f"  → sales dashboard {ids['sales']}")
    ids["finops"] = upsert_dashboard(
        profile, warehouse, REPO / "assets/dashboard_finops.json",
        DASH_FINOPS_NAME, parent_path)
    print(f"  → finops dashboard {ids['finops']}")
    return ids


def step_genie(profile: str, warehouse: str) -> str | None:
    """Create-or-update the Genie space from assets/genie_agent.json.

    The Genie authoring API surface varies by workspace; failures here are
    non-fatal (the space can be imported via the genie-agents skill).
    """
    print("\n[6c/8] Genie space")
    space = json.loads((REPO / "assets/genie_agent.json").read_text())

    # Idempotency: reuse the existing space with our title rather than minting a
    # new one on every deploy (the POST does not upsert). The API's title field
    # is `title` (not display_name), sending display_name leaves "New Agent".
    existing = None
    out = dbx(profile, "api", "get", "/api/2.0/genie/spaces?page_size=100",
              quiet=True, check=False)
    try:
        for s in json.loads(out or "{}").get("spaces", []):
            if s.get("title") == GENIE_NAME:
                existing = s.get("space_id")
                break
    except Exception:
        pass
    if existing:
        print(f"  → reusing Genie space {existing}")
        return existing

    body = {
        "title": GENIE_NAME,
        "display_name": GENIE_NAME,
        "warehouse_id": warehouse,
        "serialized_space": json.dumps(space),
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    out = dbx(profile, "api", "post", "/api/2.0/genie/spaces",
              "--json", f"@{path}", quiet=True, check=False)
    os.unlink(path)
    try:
        return json.loads(out).get("space_id")
    except Exception:
        print("  ! Genie API not available on this workspace, import "
              "assets/genie_agent.json via the genie-agents skill.")
        return None


def step_notebooks(profile: str, parent_path: str) -> str | None:
    """Import the research notebook + the per-act live-demo notebooks.

    Idempotent via --overwrite. The `demo/` notebooks (00_index … 05_operate) are
    the runbook the presenter executes cell-by-cell in front of an audience.
    """
    print("\n[7/8] Notebooks")
    # Act 4 research/analysis notebook
    target = f"{parent_path}/{NOTEBOOK_NAME}"
    dbx(profile, "workspace", "import", target,
        "--file", str(REPO / "notebooks/q2_vs_q1_analysis.py"),
        "--language", "PYTHON", "--format", "SOURCE", "--overwrite",
        quiet=True, check=False)
    print(f"  → imported {target}")
    # Per-act live-demo notebooks
    demo_dir = REPO / "notebooks/demo"
    demo_parent = f"{parent_path}/demo"
    dbx(profile, "workspace", "mkdirs", demo_parent, quiet=True, check=False)
    for nb in sorted(demo_dir.glob("*.py")):
        name = nb.stem
        dbx(profile, "workspace", "import", f"{demo_parent}/{name}",
            "--file", str(nb),
            "--language", "PYTHON", "--format", "SOURCE", "--overwrite",
            quiet=True, check=False)
        print(f"  → imported {demo_parent}/{name}")
    return target


def step_alert(profile: str, warehouse: str, parent_path: str,
               user_email: str) -> str | None:
    """Create-or-update the Act 4 inventory-anomaly SQL Alert (alerts-v2).

    Idempotent: find by display_name → update, else create. Non-fatal, the
    alerts API surface varies by workspace.
    """
    print("\n[8/8] SQL Alert")
    # The anomaly is a fixed synthetic date (2025-05-14); use a wide window so
    # the alert evaluates against it regardless of "today" (demo concession).
    query_text = (
        "SELECT COUNT(*) AS anomaly_count "
        "FROM solaris_retail_demo.governance.v_inventory_anomalies "
        "WHERE date_key >= current_date() - INTERVAL 800 DAY"
    )
    body = {
        "display_name": ALERT_NAME,
        "warehouse_id": warehouse,
        "query_text": query_text,
        "evaluation": {
            "source": {"name": "anomaly_count", "aggregation": "SUM"},
            "comparison_operator": "GREATER_THAN",
            "threshold": {"value": {"double_value": 0}},
            "empty_result_state": "OK",
            "notification": {
                "notify_on_ok": False,
                "retrigger_seconds": 0,
                "subscriptions": [{"user_email": user_email}],
            },
        },
        # Created paused so a deploy never leaves a recurring job running. Resume it in
        # the SQL Alerts UI (or set pause_status to UNPAUSED) for the live demo.
        "schedule": {"quartz_cron_schedule": "0 0 8 * * ?",
                     "timezone_id": "Europe/Lisbon", "pause_status": "PAUSED"},
        "parent_path": parent_path,
    }
    # find existing by display name
    existing = None
    out = dbx(profile, "alerts-v2", "list-alerts", "-o", "json",
              quiet=True, check=False)
    try:
        for a in json.loads(out or "[]"):
            if a.get("display_name") == ALERT_NAME:
                existing = a.get("id")
                break
    except Exception:
        pass

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    if existing:
        body_u = dict(body, id=existing)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(body_u, f)
            upath = f.name
        out = dbx(profile, "alerts-v2", "update-alert", existing,
                  "query_text,evaluation,schedule,warehouse_id,display_name",
                  "--json", f"@{upath}", quiet=True, check=False)
        os.unlink(upath)
    else:
        out = dbx(profile, "alerts-v2", "create-alert",
                  "--json", f"@{path}", quiet=True, check=False)
    os.unlink(path)
    try:
        aid = json.loads(out).get("id")
        print(f"  → alert {aid}")
        return aid
    except Exception:
        print("  ! Alert API not available on this workspace, create it from "
              "sql/05 view v_inventory_anomalies in the SQL Alerts UI.")
        return None


def write_links(profile: str, dash_ids: dict, genie_id: str | None,
                alert_id: str | None = None, notebook_path: str | None = None,
                parent_path: str | None = None) -> None:
    host_url = _host_from_profile(profile)
    lines = [
        "# Solaris Retail demo, live links",
        "",
        f"Workspace: `{host_url}`  ·  catalog: `{CATALOG}`",
        "",
        "**To present:** open the live-demo notebook **`00_index`** below and run each",
        "act (`01_connect` … `05_operate`) cell-by-cell. Every markdown cell is your",
        "SAY/SHOW script; every code cell is the live proof.",
        "",
        "| Surface | URL |",
        "|---------|-----|",
    ]
    if parent_path:
        lines.append(f"| ▶ Live-demo notebooks (start at 00_index) | {host_url}/#workspace{parent_path}/demo/00_index |")
    if dash_ids.get("sales"):
        lines.append(f"| Sales dashboard | {host_url}/dashboardsv3/{dash_ids['sales']}/published |")
    if dash_ids.get("finops"):
        lines.append(f"| FinOps dashboard | {host_url}/dashboardsv3/{dash_ids['finops']}/published |")
    if genie_id:
        lines.append(f"| Genie space | {host_url}/genie/rooms/{genie_id} |")
    if alert_id:
        lines.append(f"| Inventory anomaly alert | {host_url}/sql/alerts/{alert_id} |")
    if notebook_path:
        lines.append(f"| Research notebook | {host_url}/#workspace{notebook_path} |")
    (REPO / "docs").mkdir(exist_ok=True)
    (REPO / "docs/links.md").write_text("\n".join(lines) + "\n")
    print(f"\n✓ Wrote docs/links.md")
    print("\n".join(lines))


def _host_from_profile(profile: str) -> str:
    cfg = Path.home() / ".databrickscfg"
    if not cfg.exists():
        return "https://<workspace>"
    cur, host = None, {}
    for line in cfg.read_text().splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            cur = line[1:-1]
        elif line.lower().startswith("host") and cur:
            host[cur] = line.split("=", 1)[1].strip().rstrip("/")
    return host.get(profile, "https://<workspace>")


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description="Deploy the Solaris Retail AI/BI demo.")
    ap.add_argument("--profile", required=True, help="Databricks CLI profile")
    ap.add_argument("--warehouse", help="SQL warehouse id (auto-discovered if omitted)")
    ap.add_argument("--parent-path", help="Workspace folder for dashboards "
                    "(default: /Workspace/Users/<me>/solaris_demo)")
    ap.add_argument("--skip-data", action="store_true",
                    help="Skip data generation (data already loaded)")
    args = ap.parse_args()

    print(f"Deploying Solaris Retail demo → profile '{args.profile}', catalog '{CATALOG}'")
    wh = ensure_warehouse(args.profile, args.warehouse)
    me = get_current_user(args.profile)
    parent = args.parent_path or f"/Workspace/Users/{me}/solaris_demo"
    dbx(args.profile, "workspace", "mkdirs", parent, check=False)

    step_catalog(args.profile)
    if not args.skip_data:
        step_sql_file(args.profile, wh, "sql/01_generate_data.sql", "[2/8] Synthetic data")
    else:
        print("\n[2/8] Synthetic data, SKIPPED")
    step_sql_file(args.profile, wh, "sql/02_metric_view.sql", "[3/8] Metric view")
    step_sql_file(args.profile, wh, "sql/03_governance.sql", "[4a/8] PII tags")
    step_sql_file(args.profile, wh, "sql/04_policies.sql", "[4b/8] Masks + RLS")
    step_sql_file(args.profile, wh, "sql/05_quality_lineage.sql",
                  "[5/8] Data quality + lineage")
    step_sql_file(args.profile, wh, "sql/06_operations_audit.sql",
                  "[6/8] Operations audit")
    dash_ids = step_dashboards(args.profile, wh, parent)
    genie_id = step_genie(args.profile, wh)
    notebook_path = step_notebooks(args.profile, parent)
    alert_id = step_alert(args.profile, wh, parent, me)
    write_links(args.profile, dash_ids, genie_id, alert_id, notebook_path, parent)
    if SKIPPED:
        print("\n! Skipped statements (re-run deploy.py to retry them):")
        for head, why in SKIPPED:
            print(f"  - {head}  [{why}]")
    print("\n✅ Done. Open docs/links.md for the live links.")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Solaris Retail, Act 5 · "Everything is automatable"
===============================================

A live demonstration that the whole platform is one API. The presenter runs this
in Act 5 to show that operations, cost attribution, governance groups, warehouse
config, are all reachable programmatically via the Databricks Python SDK.

    python3 scripts/automate_ops.py --profile my-workspace

By default it is **read-only** (safe to run live). Pass --apply to also ensure the
governance groups (`pii_readers`, `region_admins`) exist, created only if missing,
so it stays idempotent.

Requires: pip install databricks-sdk
"""
from __future__ import annotations

import argparse
import sys

CATALOG = "solaris_retail_demo"
GOV_GROUPS = ["pii_readers", "region_admins"]


def main() -> None:
    ap = argparse.ArgumentParser(description="Solaris Retail operations automation demo.")
    ap.add_argument("--profile", required=True, help="Databricks CLI profile")
    ap.add_argument("--apply", action="store_true",
                    help="Also create missing governance groups (default: read-only)")
    args = ap.parse_args()

    try:
        from databricks.sdk import WorkspaceClient
    except ImportError:
        sys.exit("databricks-sdk not installed. Run: pip install databricks-sdk")

    w = WorkspaceClient(profile=args.profile)
    print(f"Connected via profile '{args.profile}'\n")

    # --- 1. Warehouses + serverless / auto-stop config ------------------------
    print("── SQL warehouses (serverless & scale-to-zero) ──────────────")
    wh_id = None
    for wh in w.warehouses.list():
        serverless = getattr(wh, "enable_serverless_compute", None)
        print(f"  · {wh.name:32s}  state={wh.state}  "
              f"serverless={serverless}  auto_stop={wh.auto_stop_mins}min")
        if wh_id is None:
            wh_id = wh.id
    print()

    # --- 2. Catalog structure -------------------------------------------------
    print(f"── Schemas under {CATALOG} ──────────────────────────────────")
    try:
        for sc in w.schemas.list(catalog_name=CATALOG):
            print(f"  · {sc.name}")
    except Exception as e:
        print(f"  ! could not list schemas: {e}")
    print()

    # --- 3. 30-day DBU cost summary from system.billing.usage -----------------
    if wh_id:
        print("── DBU consumption, last 30 days (system.billing.usage) ─────")
        sql = (
            "SELECT round(SUM(usage_quantity), 1) AS dbus, "
            "count(DISTINCT usage_date) AS days "
            "FROM system.billing.usage WHERE usage_date >= current_date() - 30"
        )
        try:
            r = w.statement_execution.execute_statement(
                statement=sql, warehouse_id=wh_id, wait_timeout="30s")
            rows = r.result.data_array if r.result else None
            if rows:
                print(f"  · {rows[0][0]} DBUs over {rows[0][1]} days")
        except Exception as e:
            print(f"  ! usage query skipped: {e}")
        print()

    # --- 4. Governance groups (read, then optionally ensure) ------------------
    print("── Governance groups ────────────────────────────────────────")
    existing = {g.display_name for g in w.groups.list()}
    for name in GOV_GROUPS:
        present = name in existing
        print(f"  · {name:16s}  {'present' if present else 'MISSING'}")
        if not present and args.apply:
            w.groups.create(display_name=name)
            print(f"      → created {name}")
    if not args.apply:
        print("  (read-only; pass --apply to create missing groups)")
    print()

    print("✓ Every operation above is one SDK/REST call, scale ops without manual work.")


if __name__ == "__main__":
    main()

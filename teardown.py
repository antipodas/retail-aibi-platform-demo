#!/usr/bin/env python3
"""
Solaris Retail, AI/BI Platform Demo · teardown
==============================================

Removes what deploy.py created, and nothing else. Objects are matched by the names
deploy.py uses (same constants, same SQL files). Anything else in the demo schemas is
listed as KEPT and left alone.

    python3 teardown.py --profile my-workspace --dry-run   # read-only: what exists, what bills
    python3 teardown.py --profile my-workspace             # list, type DELETE, remove, verify
    python3 teardown.py --profile my-workspace --yes       # same, without the prompt

Use the same --parent-path and SOLARIS_CATALOG as the deploy, if you set them.

Removal order is the reverse of creation: SQL alert, Genie space, dashboards, notebooks,
views, tables, functions, schemas, catalog. Dashboards, the Genie space and the alert go
to the workspace trash (a trashed alert is deleted for good after 30 days). Nothing is deleted
recursively: a folder is removed only if it is empty afterwards.

The catalog is dropped only if deploy.py created it (it carries DEMO_MARKER as its
comment). A catalog you created yourself is left in place.

The dry-run only lists objects through the Databricks CLI. It needs no SQL warehouse and
changes nothing.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
import deploy as demo  # noqa: E402  (names, catalog and SQL files come from deploy.py)

CATALOG = demo.CATALOG
SCHEMAS = demo.SCHEMAS

# Message fragments the CLI prints when an object is already gone (treated as success).
MISSING = ("does not exist", "doesn't exist", "resource_does_not_exist", "not found", "not_found")
# Message fragments for a folder or schema or catalog that still has contents (kept, not an error).
NOT_EMPTY = ("not empty", "non-empty", "directory_not_empty", "is not empty")

# What each kind of object costs while nobody uses it.
IDLE_NO_STORAGE = "no (storage only)"
IDLE_NO = "no"

OBJECT_SQL = re.compile(
    r"CREATE\s+OR\s+REPLACE\s+(TABLE|VIEW|FUNCTION)\s+"
    r"solaris_retail_demo\.(\w+)\.(\w+)(\s*WITH\s+METRICS)?",
    re.IGNORECASE,
)


class CheckError(Exception):
    """A read-only check could not run. The plan is then unknown, so the run stops."""


@dataclass
class Res:
    ok: bool
    out: str
    err: str


@dataclass
class Item:
    kind: str                   # catalog, schema, table, view, metric view, function,
                                # dashboard, genie, alert, notebook, folder
    name: str
    status: str                 # demo: exists, will be removed · kept: exists, not touched
                                # folder: removed only if empty · gone: not in workspace
    billing: str = ""           # what it costs while idle
    cmd: list[str] | None = None
    note: str = ""


# --------------------------------------------------------------------------
# CLI plumbing (read helpers never change anything; the delete path is separate)
# --------------------------------------------------------------------------
def cli(profile: str, *args: str) -> Res:
    r = subprocess.run(["databricks", *args, "--profile", profile],
                       capture_output=True, text=True)
    return Res(r.returncode == 0, r.stdout, r.stderr)


def is_missing(res: Res) -> bool:
    blob = (res.err + res.out).lower()
    return any(m in blob for m in MISSING)


def first_line(text: str) -> str:
    return (text.strip().splitlines() or ["(no message)"])[0][:200]


def listing(profile: str, *args: str) -> list:
    """Read-only list call. A missing parent counts as empty; any other error stops the run."""
    res = cli(profile, *args, "-o", "json")
    if not res.ok:
        if is_missing(res):
            return []
        raise CheckError(f"databricks {' '.join(args)}: {first_line(res.err or res.out)}")
    text = res.out.strip()
    if not text:
        return []
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise CheckError(f"databricks {' '.join(args)}: unreadable output ({e})")
    if isinstance(data, list):
        return data
    # Paged or wrapped responses, e.g. {"spaces": [...]} or {}.
    for key in ("spaces", "dashboards", "alerts", "results", "items"):
        if isinstance(data, dict) and isinstance(data.get(key), list):
            return data[key]
    return []


def exists_path(profile: str, path: str) -> bool:
    res = cli(profile, "workspace", "get-status", path, "-o", "json")
    if res.ok:
        return True
    if is_missing(res):
        return False
    raise CheckError(f"workspace get-status {path}: {first_line(res.err or res.out)}")


def genie_spaces(profile: str) -> list:
    """List every Genie space, following page tokens."""
    spaces, token = [], None
    while True:
        args = ["genie", "list-spaces", "--page-size", "100"]
        if token:
            args += ["--page-token", token]
        res = cli(profile, *args, "-o", "json")
        if not res.ok:
            if is_missing(res):
                return spaces
            raise CheckError(f"databricks genie list-spaces: {first_line(res.err or res.out)}")
        data = json.loads(res.out) if res.out.strip() else {}
        if isinstance(data, list):          # CLI already followed the pages
            return spaces + data
        spaces += data.get("spaces", [])
        token = data.get("next_page_token")
        if not token:
            return spaces


def current_user(profile: str) -> str:
    res = cli(profile, "current-user", "me", "-o", "json")
    if not res.ok:
        raise SystemExit(f"Cannot reach profile '{profile}': {first_line(res.err or res.out)}")
    return json.loads(res.out)["userName"]


# --------------------------------------------------------------------------
# What deploy.py creates, read from the same SQL files it runs
# --------------------------------------------------------------------------
def expected_objects() -> list[tuple[str, str, str]]:
    """(schema, name, kind) in creation order, parsed from sql/*.sql."""
    found = []
    for sql in sorted((REPO / "sql").glob("*.sql")):
        for m in OBJECT_SQL.finditer(sql.read_text()):
            sql_kind, schema, name, metric = m.group(1).upper(), m.group(2), m.group(3), m.group(4)
            if schema not in SCHEMAS:
                raise SystemExit(f"{sql.name}: {schema}.{name} is outside the demo schemas")
            if sql_kind == "FUNCTION":
                kind = "function"
            elif sql_kind == "VIEW" and metric:
                kind = "metric view"
            elif sql_kind == "VIEW":
                kind = "view"
            else:
                kind = "table"
            found.append((schema, name, kind))
    if not found:
        raise SystemExit("No CREATE statements found in sql/*.sql, refusing to plan a teardown")
    return found


def billing_for(kind: str) -> str:
    return IDLE_NO_STORAGE if kind in ("catalog", "schema", "table", "view",
                                       "metric view", "function") else IDLE_NO


# --------------------------------------------------------------------------
# Inventory (read-only). Run once for the plan and again to verify.
# --------------------------------------------------------------------------
def inventory(profile: str, parent: str) -> list[Item]:
    """Every demo resource, in the order the delete path must run.

    alert, Genie space, dashboards, notebooks, views, tables, functions, schemas,
    catalog, folders. Each step only depends on steps before it.
    """
    expected = expected_objects()
    expected_names = {(s, n) for s, n, _ in expected}

    alerts_g: list[Item] = []
    genie_g: list[Item] = []
    dash_g: list[Item] = []
    nb_g: list[Item] = []
    objects_g: list[Item] = []
    schema_g: list[Item] = []
    catalog_g: list[Item] = []
    folder_g: list[Item] = []

    # SQL alert. deploy.py creates it paused; it bills only once someone resumes it.
    for a in listing(profile, "alerts-v2", "list-alerts"):
        if a.get("display_name") == demo.ALERT_NAME:
            paused = (a.get("schedule") or {}).get("pause_status", "PAUSED") == "PAUSED"
            billing = ("no (paused)" if paused else
                       "YES: unpaused, runs on the SQL warehouse on its schedule")
            alerts_g.append(Item("alert", a["display_name"], "demo", billing,
                                 ["alerts-v2", "trash-alert", a["id"]]))

    # Genie space
    for s in genie_spaces(profile):
        if s.get("title") == demo.GENIE_NAME:
            genie_g.append(Item("genie", s["title"], "demo", IDLE_NO,
                                ["genie", "trash-space", s["space_id"]]))

    # Lakeview dashboards (trashed ones are not listed, so they count as gone)
    for d_ in listing(profile, "lakeview", "list"):
        if d_.get("display_name") in (demo.DASH_SALES_NAME, demo.DASH_FINOPS_NAME):
            dash_g.append(Item("dashboard", d_["display_name"], "demo", IDLE_NO,
                               ["lakeview", "trash", d_["dashboard_id"]]))

    # Notebooks in the workspace folder deploy.py imported them into
    demo_folder = f"{parent}/demo"
    parent_exists = exists_path(profile, parent)
    parent_children: dict[str, str | None] = {}
    if parent_exists:
        parent_children = {Path(o["path"]).name: o.get("object_type")
                           for o in listing(profile, "workspace", "list", parent)}
    demo_children: dict[str, str | None] = {}
    if "demo" in parent_children:
        demo_children = {Path(o["path"]).name: o.get("object_type")
                         for o in listing(profile, "workspace", "list", demo_folder)}
    nb_names = [p.stem for p in sorted((REPO / "notebooks/demo").glob("*.py"))]
    for name in nb_names:
        if name in demo_children:
            nb_g.append(Item("notebook", f"{demo_folder}/{name}", "demo", IDLE_NO,
                             ["workspace", "delete", f"{demo_folder}/{name}"]))
    if demo.NOTEBOOK_NAME in parent_children:
        nb_g.append(Item("notebook", f"{parent}/{demo.NOTEBOOK_NAME}", "demo", IDLE_NO,
                         ["workspace", "delete", f"{parent}/{demo.NOTEBOOK_NAME}"]))

    # Catalog and schemas
    catalogs = {c.get("name"): c for c in listing(profile, "catalogs", "list")}
    cat = catalogs.get(CATALOG)
    schema_names: set[str] = set()
    if cat is not None:
        schema_names = {s.get("name") for s in listing(profile, "schemas", "list", CATALOG)}
    marked = cat is not None and cat.get("comment") == demo.DEMO_MARKER

    # Tables, views and functions in the demo schemas. Anything not named in sql/*.sql
    # is KEPT, so a schema holding it is kept too.
    unexpected: dict[str, list[tuple[str, str]]] = {}
    present: set[tuple[str, str]] = set()
    for schema in SCHEMAS:
        if schema not in schema_names:
            continue
        rows = [(t.get("name"), "view" if str(t.get("table_type", "")).upper().endswith("VIEW")
                 else "table") for t in listing(profile, "tables", "list", CATALOG, schema)]
        rows += [(f.get("name"), "function")
                 for f in listing(profile, "functions", "list", CATALOG, schema)]
        for name, listing_kind in rows:
            if (schema, name) in expected_names:
                present.add((schema, name))
            else:
                unexpected.setdefault(schema, []).append((name, listing_kind))

    # Views first (reverse creation), then tables, then functions: a dependency is always
    # dropped before the object it depends on.
    order = {"view": 0, "metric view": 0, "table": 1, "function": 2}
    for schema, name, kind in sorted(reversed(expected), key=lambda e: order[e[2]]):
        if (schema, name) in present:
            delete = ["functions", "delete"] if kind == "function" else ["tables", "delete"]
            objects_g.append(Item(kind, f"{CATALOG}.{schema}.{name}", "demo", billing_for(kind),
                                  [*delete, f"{CATALOG}.{schema}.{name}"]))
    for schema, rows in unexpected.items():
        for name, listing_kind in rows:
            objects_g.append(Item(listing_kind, f"{CATALOG}.{schema}.{name}", "kept",
                                  billing_for(listing_kind),
                                  note="not created by deploy.py, left alone"))

    # Schemas: removable only if nothing unexpected is left in them
    schema_ok: dict[str, bool] = {}
    for schema in SCHEMAS:
        if schema not in schema_names:
            continue
        schema_ok[schema] = schema not in unexpected
        if schema_ok[schema]:
            schema_g.append(Item("schema", f"{CATALOG}.{schema}", "demo", IDLE_NO,
                                 ["schemas", "delete", f"{CATALOG}.{schema}"]))
        else:
            schema_g.append(Item("schema", f"{CATALOG}.{schema}", "kept", IDLE_NO,
                                 note="still holds objects this demo did not create"))

    # Catalog: only if deploy.py created it, and only if nothing else lives in it
    if cat is not None:
        extras = sorted(s for s in schema_names
                        if s not in SCHEMAS and s not in ("information_schema", "default"))
        default_name = "default" in schema_names
        default_empty = False
        if default_name and marked and not extras:
            # Unity Catalog adds an empty "default" schema to every new catalog
            default_empty = (not listing(profile, "tables", "list", CATALOG, "default")
                             and not listing(profile, "functions", "list", CATALOG, "default"))
            if default_empty:
                schema_g.append(Item("schema", f"{CATALOG}.default", "demo", IDLE_NO,
                                     ["schemas", "delete", f"{CATALOG}.default"],
                                     note="empty default schema, created with the catalog"))
        if not marked:
            catalog_g.append(Item("catalog", CATALOG, "kept", IDLE_NO_STORAGE,
                                  note="not created by deploy.py (no demo marker), left alone"))
        elif extras or not all(schema_ok.values()) or (default_name and not default_empty):
            catalog_g.append(Item("catalog", CATALOG, "kept", IDLE_NO_STORAGE,
                                  note="still holds schemas this demo did not create"))
        else:
            catalog_g.append(Item("catalog", CATALOG, "demo", IDLE_NO_STORAGE,
                                  ["catalogs", "delete", CATALOG]))

    # Folders: removed only if empty. The API refuses otherwise, so they are never recursive.
    if "demo" in parent_children:
        extra = sorted(set(demo_children) - set(nb_names))
        folder_g.append(Item("folder", demo_folder, "folder", IDLE_NO,
                             ["workspace", "delete", demo_folder],
                             note=(f"removed only if empty ({len(extra)} other item(s) inside)"
                                   if extra else "removed only if empty")))
    if parent_exists:
        others = sorted(set(parent_children) - {"demo", demo.NOTEBOOK_NAME})
        folder_g.append(Item("folder", parent, "folder", IDLE_NO,
                             ["workspace", "delete", parent],
                             note=(f"removed only if empty ({len(others)} other item(s) inside)"
                                   if others else "removed only if empty")))

    return alerts_g + genie_g + dash_g + nb_g + objects_g + schema_g + catalog_g + folder_g


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------
def print_plan(items: list[Item], parent: str) -> None:
    print(f"\nTeardown plan · catalog '{CATALOG}' · parent folder {parent}")
    print(f"  {'STATUS':<7} {'KIND':<12} {'NAME':<70} BILLS WHILE IDLE")
    for it in items:
        if it.status == "gone":
            continue
        name = it.name if len(it.name) <= 70 else "..." + it.name[-67:]
        bill = it.billing if it.status != "folder" else "no"
        print(f"  {it.status:<7} {it.kind:<12} {name:<70} {bill}")
        if it.note:
            print(f"  {'':<7} {'':<12} - {it.note}")
    counts = {}
    for it in items:
        if it.status == "demo":
            counts[it.kind] = counts.get(it.kind, 0) + 1
    demo_total = sum(counts.values())
    kept = sum(1 for it in items if it.status == "kept")
    print(f"\n  To remove: {demo_total} demo resource(s)"
          + (f" ({', '.join(f'{v} {k}' for k, v in counts.items())})" if counts else ""))
    print(f"  Kept, not touched: {kept}")


def billing_summary(items: list[Item]) -> str:
    hot = [it for it in items if it.status in ("demo",) and it.billing.startswith("YES")]
    if hot:
        return ("Bills while idle: YES. " + "; ".join(f"{it.kind} {it.name}" for it in hot))
    return "Bills while idle: none. Nothing from this demo keeps compute running."


# --------------------------------------------------------------------------
# Delete path
# --------------------------------------------------------------------------
def execute(profile: str, items: list[Item]) -> dict:
    result = {"deleted": 0, "already_gone": 0, "kept": 0, "failed": []}
    for it in items:
        if it.status not in ("demo", "folder") or not it.cmd:
            continue
        res = cli(profile, *it.cmd)
        label = f"{it.kind} {it.name}"
        if res.ok:
            result["deleted"] += 1
            print(f"  deleted      {label}")
        elif is_missing(res):
            result["already_gone"] += 1
            print(f"  already gone {label}")
        elif it.kind in ("schema", "catalog", "folder") and \
                any(m in (res.err + res.out).lower() for m in NOT_EMPTY):
            result["kept"] += 1
            print(f"  kept         {label} (still has contents)")
        else:
            msg = first_line(res.err or res.out)
            result["failed"].append(f"{label}: {msg}")
            print(f"  FAILED       {label}: {msg}")
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description="Remove the Solaris Retail AI/BI demo.")
    ap.add_argument("--profile", required=True, help="Databricks CLI profile")
    ap.add_argument("--parent-path", help="Workspace folder the deploy used "
                    "(default: /Workspace/Users/<me>/solaris_demo)")
    ap.add_argument("--dry-run", action="store_true",
                    help="Read-only: list what exists and what bills while idle. Changes nothing.")
    ap.add_argument("--yes", action="store_true", help="Do not ask for the DELETE confirmation")
    args = ap.parse_args()

    print(f"Solaris Retail demo teardown · profile '{args.profile}' · catalog '{CATALOG}'")
    try:
        me = current_user(args.profile)
        parent = args.parent_path or f"/Workspace/Users/{me}/solaris_demo"
        plan = inventory(args.profile, parent)
    except CheckError as e:
        print(f"\n! Could not check the workspace, so nothing is known to be gone: {e}")
        raise SystemExit(1)

    print_plan(plan, parent)
    print(f"\n  {billing_summary(plan)}")
    to_remove = [it for it in plan if it.status == "demo"]

    if args.dry_run:
        print("\nDry run: nothing was changed.")
        if to_remove:
            print("Re-run without --dry-run to remove the items marked demo.")
        else:
            print("Result: nothing from this demo is in this workspace.")
        return

    if not to_remove:
        print("\nNothing from this demo to remove.")
    else:
        if not args.yes:
            answer = input("\nType DELETE to remove the items marked 'demo' "
                           "(kept items are not touched): ").strip()
            if answer != "DELETE":
                print("Aborted. Nothing was changed.")
                raise SystemExit(2)
        print("\nRemoving (SQL alert, Genie space, dashboards, notebooks, views, tables, "
              "functions, schemas, catalog):")
        result = execute(args.profile, plan)
        print(f"\nSummary: deleted {result['deleted']}, already gone {result['already_gone']}, "
              f"kept {result['kept']}, failed {len(result['failed'])}")
        for f in result["failed"]:
            print(f"  ! {f}")

    print("\nVerifying with a fresh read-only check...")
    try:
        after = inventory(args.profile, parent)
    except CheckError as e:
        print(f"! Verification could not run: {e}")
        raise SystemExit(1)
    left = [it for it in after if it.status == "demo"]
    print_plan(after, parent)
    print(f"\n  {billing_summary(after)}")
    if left:
        print(f"\n! {len(left)} demo resource(s) still exist. Re-run teardown.py to retry.")
        raise SystemExit(1)

    links = REPO / "docs" / "links.md"
    if links.exists():
        links.unlink()
        print("\nRemoved docs/links.md (it pointed at the deleted workspace objects).")
    print("\n✓ Nothing from this demo is left in the workspace.")
    kept = [it for it in after if it.status in ("kept", "folder")]
    if kept:
        print("Left in place on purpose (not created by deploy.py, or still holds your content):")
        for it in kept:
            print(f"  - {it.kind} {it.name}: {it.note}")


if __name__ == "__main__":
    main()

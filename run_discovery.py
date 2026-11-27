#!/usr/bin/env python3
"""Check configured vendor materials for every catalog, or a chosen portion.

The work list comes from ``data/collected/discovery_sources.yaml``. Each
application is one vendor site. Each module is the set of allowlisted URLs
for a process catalog (or, when it has no catalog, a site index). A scheduled
run can check every site, one vendor, or a few catalogs, and write a JSON
report. Existing source files stay in place. With ``--download``, a new or
updated copy is stored beside the baseline.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "local" / "generator"))

import layout  # noqa: E402
import run_source_discovery  # noqa: E402
from source_discovery import (  # noqa: E402
    DiscoveryAccessError,
    DiscoveryConfigError,
    apply_downloads,
    check_module,
    load_config,
)


def _normal(value: str) -> str:
    return str(value).strip().lower()


def _names(item_id: str, item: dict) -> set[str]:
    return {_normal(item_id), *(_normal(alias) for alias in item.get("aliases", []))}


def _catalog_keys(value: str) -> set[str]:
    """Keys that identify one catalog request or one module's catalog path."""
    text = value.replace("\\", "/").strip().lower()
    name = text.rsplit("/", 1)[-1]
    if name.endswith(".yaml"):
        stem = name[: -len(".yaml")]
    elif name.endswith(".yml"):
        stem = name[: -len(".yml")]
    else:
        stem = name
    return {text, name, stem, f"catalog/{stem}.yaml"}


def _choose_applications(config: dict, requested: list[str]) -> list[tuple[str, dict]]:
    applications = config["applications"]
    if not requested:
        return list(applications.items())
    wanted = {_normal(item) for item in requested}
    chosen = []
    found: set[str] = set()
    for app_id, app in applications.items():
        hit = _names(app_id, app) & wanted
        if hit:
            chosen.append((app_id, app))
            found |= hit
    missing = [item for item in requested if _normal(item) not in found]
    if missing:
        raise DiscoveryConfigError(f"unknown application {missing[0]!r}")
    return chosen


def select_targets(
    config: dict,
    *,
    applications: list[str] | None = None,
    modules: list[str] | None = None,
    catalogs: list[str] | None = None,
) -> list[tuple[str, str, str | None]]:
    """Return ``(application id, module id, catalog path)`` in config order.

    With no filters, every configured module is selected, including a module
    that has no process catalog. Filters intersect. An unknown name is an
    error so a scheduled run does not skip a typo.
    """
    chosen_apps = _choose_applications(config, applications or [])
    pool: list[tuple[str, str, dict]] = [
        (app_id, module_id, module)
        for app_id, app in chosen_apps
        for module_id, module in app["modules"].items()
    ]

    if modules:
        found: set[str] = set()
        kept = []
        for app_id, module_id, module in pool:
            hit = _names(module_id, module) & {_normal(item) for item in modules}
            if hit:
                kept.append((app_id, module_id, module))
                found |= hit
        missing = [item for item in modules if _normal(item) not in found]
        if missing:
            raise DiscoveryConfigError(
                f"unknown module {missing[0]!r} for the selected applications"
            )
        pool = kept

    if catalogs:
        known = [
            module["catalog"]
            for _app_id, app in chosen_apps
            for module in app["modules"].values()
            if isinstance(module.get("catalog"), str)
        ]
        unknown = [
            item
            for item in catalogs
            if not any(_catalog_keys(item) & _catalog_keys(catalog) for catalog in known)
        ]
        if unknown:
            raise DiscoveryConfigError(f"unknown catalog {unknown[0]!r}")
        pool = [
            (app_id, module_id, module)
            for app_id, module_id, module in pool
            if isinstance(module.get("catalog"), str)
            and any(
                _catalog_keys(item) & _catalog_keys(module["catalog"])
                for item in catalogs
            )
        ]
        if not pool:
            raise DiscoveryConfigError(
                "no modules match the requested modules and catalogs"
            )

    return [
        (
            app_id,
            module_id,
            module["catalog"] if isinstance(module.get("catalog"), str) else None,
        )
        for app_id, module_id, module in pool
    ]


def _changes(report: dict) -> list[dict]:
    return [item for item in report["materials"] if item["status"] != "unchanged"]


def run_selected(
    config: dict,
    targets: list[tuple[str, str, str | None]],
    *,
    root: Path,
    download: bool,
    state_path: Path,
    check=None,
    store=None,
) -> dict:
    """Check each selected module. One failure does not stop the rest."""
    check = check_module if check is None else check
    store = apply_downloads if store is None else store
    checked_at = date.today().isoformat()
    modules_out = []
    for app_id, module_id, catalog in targets:
        application = config["applications"][app_id]
        module = application["modules"][module_id]
        entry = {
            "application": app_id,
            "module": module_id,
            "catalog": catalog,
        }
        try:
            report = check(root, application, module)
            checked_at = report.get("checked_at", checked_at)
            entry["summary"] = report["summary"]
            entry["changes"] = _changes(report)
            if download:
                written = store(
                    root,
                    app_id,
                    module_id,
                    module,
                    report,
                    state_path,
                    allowed_prefixes=application["allowed_url_prefixes"],
                )
                entry["downloaded"] = [
                    path.relative_to(root).as_posix() for path in written
                ]
        except (DiscoveryAccessError, OSError, ValueError) as exc:
            entry["error"] = str(exc)
        modules_out.append(entry)
        _print_progress(entry)

    summary = {
        "modules": len(modules_out),
        "failed": sum(1 for item in modules_out if item.get("error")),
        "unchanged": 0,
        "updated": 0,
        "new": 0,
        "unavailable": 0,
    }
    for item in modules_out:
        for status in ("unchanged", "updated", "new", "unavailable"):
            summary[status] += (item.get("summary") or {}).get(status, 0)
    return {"checked_at": checked_at, "modules": modules_out, "summary": summary}


def _print_progress(entry: dict) -> None:
    catalog = entry["catalog"] or "(no catalog)"
    if entry.get("error"):
        print(
            f"{entry['application']} {entry['module']} {catalog} failed: {entry['error']}",
            file=sys.stderr,
        )
        return
    counts = entry.get("summary") or {}
    print(
        f"{entry['application']} {entry['module']} {catalog} "
        f"unchanged={counts.get('unchanged', 0)} "
        f"updated={counts.get('updated', 0)} "
        f"new={counts.get('new', 0)} "
        f"unavailable={counts.get('unavailable', 0)}",
        file=sys.stderr,
    )


def exit_code(report: dict) -> int:
    """0 when every material was reachable; 1 when any module or material failed."""
    summary = report["summary"]
    if summary["failed"] or summary["unavailable"]:
        return 1
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Check allowlisted vendor materials for every configured catalog, "
            "or for the applications, modules, and catalogs you name. "
            "With no filters, every module in discovery_sources.yaml is checked."
        )
    )
    parser.add_argument(
        "--application",
        action="append",
        default=[],
        help="Vendor site to check (id or alias). Repeat to select more than one.",
    )
    parser.add_argument(
        "--module",
        action="append",
        default=[],
        help="Module to check (id or alias). Repeat to select more than one.",
    )
    parser.add_argument(
        "--catalog",
        action="append",
        default=[],
        help=(
            "Process catalog to check, as an id (c2c) or a path "
            "(catalog/c2c.yaml). Repeat to select more than one."
        ),
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=layout.DISCOVERY_SOURCES,
        help="Source configuration (default: discovery_sources.yaml)",
    )
    parser.add_argument(
        "--state",
        type=Path,
        help="Pipeline-managed source state (default: <config root>/source/.discovery_state.json)",
    )
    parser.add_argument(
        "--download",
        action="store_true",
        help="Store new and updated materials beside the existing baselines",
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="Also write the JSON report to this path. The same JSON is printed to stdout.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print the selected application, module, and catalog, then exit without contacting any site",
    )
    return parser


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    try:
        config_path = args.config.resolve()
        config = load_config(config_path)
        targets = select_targets(
            config,
            applications=args.application,
            modules=args.module,
            catalogs=args.catalog,
        )
    except (DiscoveryConfigError, OSError, ValueError) as exc:
        print(f"source discovery failed: {exc}", file=sys.stderr)
        return 2

    if args.list:
        for app_id, module_id, catalog in targets:
            print(f"{app_id}\t{module_id}\t{catalog or ''}")
        print(
            f"{len(targets)} module(s) selected",
            file=sys.stderr,
        )
        return 0

    report = run_selected(
        config,
        targets,
        root=config_path.parent,
        download=args.download,
        state_path=run_source_discovery.state_path_for(config_path, args.state),
    )
    report["config"] = config_path.name
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    sys.stdout.write(rendered)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered, encoding="utf-8")
    summary = report["summary"]
    print(
        f"Completed {summary['modules'] - summary['failed']}/{summary['modules']} modules; "
        f"unchanged={summary['unchanged']} updated={summary['updated']} "
        f"new={summary['new']} unavailable={summary['unavailable']}",
        file=sys.stderr,
    )
    return exit_code(report)


if __name__ == "__main__":
    sys.exit(main())

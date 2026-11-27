#!/usr/bin/env python3
"""Run allowlisted, update-first discovery for one configured application/module."""
from __future__ import annotations

import argparse
import json
import sys
import layout
from pathlib import Path

from source_discovery import (
    DiscoveryAccessError,
    DiscoveryConfigError,
    apply_downloads,
    check_module,
    load_config,
    resolve_request,
)

ROOT = layout.COLLECTED


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Check existing materials before discovery, using only URLs allowed "
            "for the requested application and module."
        )
    )
    parser.add_argument("--application", required=True, help="Configured application ID or alias")
    parser.add_argument("--module", required=True, help="Configured module ID or alias")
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
        help="After the check, store new/updated materials without replacing baselines",
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="Optional JSON report path; stdout is always written",
    )
    return parser


def state_path_for(config_path: Path, requested: Path | None) -> Path:
    if requested is not None:
        return requested.resolve()
    return config_path.resolve().parent / "source" / ".discovery_state.json"


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    try:
        config_path = args.config.resolve()
        root = config_path.parent
        config = load_config(config_path)
        app_id, module_id, application, module = resolve_request(
            config, args.application, args.module
        )
        report = check_module(root, application, module)
        report["application"] = app_id
        report["module"] = module_id
        report["config"] = config_path.relative_to(root).as_posix()
        if args.download:
            written = apply_downloads(
                root,
                app_id,
                module_id,
                module,
                report,
                state_path_for(config_path, args.state),
                allowed_prefixes=application["allowed_url_prefixes"],
            )
            report["downloaded"] = [
                path.relative_to(root).as_posix() for path in written
            ]
        rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
        sys.stdout.write(rendered)
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(rendered, encoding="utf-8")
        return 1 if report["summary"]["unavailable"] else 0
    except (DiscoveryConfigError, DiscoveryAccessError, OSError, ValueError) as exc:
        print(f"source discovery failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

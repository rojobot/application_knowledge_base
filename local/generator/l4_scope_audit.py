"""Audit downloaded catalog modules for L4 coverage and align process scope.

A downloaded module is a configured catalog whose guide ``source_file`` exists
under ``source/oracle_pdf``. Process-type L3 entries with non-empty ``steps``
have L4 coverage. With ``--apply``, process entries without L4 are marked out of
scope in the viewer flags; existing admin-only settings and step exclusions are
preserved.
"""
from __future__ import annotations

import argparse
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class ModuleCoverage:
    module_id: str
    catalog: Path
    source_file: str
    process_ids: tuple[str, ...]
    with_l4: tuple[str, ...]
    without_l4: tuple[str, ...]


def configured_catalogs(root: Path) -> list[Path]:
    config = yaml.safe_load((root / "discovery.yaml").read_text(encoding="utf-8")) or {}
    return [root / item["catalog"] for item in config.get("catalogs", [])]


def inspect_downloaded_modules(root: Path) -> list[ModuleCoverage]:
    source_dir = root / "source" / "oracle_pdf"
    coverage: list[ModuleCoverage] = []
    for catalog_path in configured_catalogs(root):
        catalog = yaml.safe_load(catalog_path.read_text(encoding="utf-8")) or {}
        guide = catalog.get("guide") or {}
        source_file = str(guide.get("source_file") or "")
        if not source_file or not (source_dir / source_file).is_file():
            continue

        process_ids: list[str] = []
        with_l4: list[str] = []
        without_l4: list[str] = []
        for area in catalog.get("areas", []):
            for process in area.get("processes", []):
                if process.get("node_type") != "process":
                    continue
                process_id = str(process["id"])
                process_ids.append(process_id)
                if process.get("steps"):
                    with_l4.append(process_id)
                else:
                    without_l4.append(process_id)

        coverage.append(
            ModuleCoverage(
                module_id=str(guide.get("id") or catalog_path.stem.upper()),
                catalog=catalog_path,
                source_file=source_file,
                process_ids=tuple(process_ids),
                with_l4=tuple(with_l4),
                without_l4=tuple(without_l4),
            )
        )
    return sorted(coverage, key=lambda item: item.module_id)


def load_scope(path: Path) -> tuple[dict[str, dict[str, bool]], list[str]]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    processes = {
        str(process_id): {
            "in_scope": bool(values.get("in_scope")),
            "admin_only": bool(values.get("admin_only")),
        }
        for process_id, values in (raw.get("processes") or {}).items()
    }
    return processes, [str(item) for item in (raw.get("steps_out") or [])]


def align_scope(
    flags: dict[str, dict[str, bool]], coverage: list[ModuleCoverage]
) -> tuple[dict[str, dict[str, bool]], int]:
    updated = {process_id: dict(values) for process_id, values in flags.items()}
    changed = 0
    for module in coverage:
        for process_id in module.without_l4:
            existing = updated.get(process_id, {"in_scope": False, "admin_only": False})
            if existing["in_scope"]:
                changed += 1
            updated[process_id] = {**existing, "in_scope": False}
    return updated, changed


def write_scope(
    path: Path, flags: dict[str, dict[str, bool]], steps_out: list[str]
) -> None:
    retained = {
        process_id: values
        for process_id, values in sorted(flags.items())
        if values["in_scope"] or values["admin_only"]
    }
    preamble = (
        "# Scope and visibility flags, written by the viewer. processes: level 3 flags "
        "(admin_only hides a process\n"
        "# from non-administrators). steps_out: level 4 steps that are out of scope; "
        "any other step follows its process.\n"
    )
    text = preamble + yaml.safe_dump(
        {"processes": retained, "steps_out": sorted(steps_out)},
        sort_keys=True,
        default_flow_style=False,
    )
    atomic_write_text(path, text)


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def repo_of(root: Path) -> Path:
    """The workspace root above a data/collected root."""
    return root.parents[1]


def has_bpmn(root: Path, module_id: str, process_id: str) -> bool:
    by_application = repo_of(root) / "dist" / "web" / "output" / "by_application"
    return any(by_application.glob(f"*/*/{module_id}/bpmn/{process_id}.bpmn"))


def missing_bpmn(root: Path, coverage: list[ModuleCoverage]) -> list[str]:
    return [
        process_id
        for module in coverage
        for process_id in module.with_l4
        if not has_bpmn(root, module.module_id, process_id)
    ]


def render_report(root: Path, coverage: list[ModuleCoverage]) -> str:
    total_processes = sum(len(module.process_ids) for module in coverage)
    total_with_l4 = sum(len(module.with_l4) for module in coverage)
    total_without_l4 = sum(len(module.without_l4) for module in coverage)
    total_bpmn = sum(
        has_bpmn(root, module.module_id, process_id)
        for module in coverage
        for process_id in module.with_l4
    )
    lines = [
        "# Downloaded module L4 coverage and temporary scope",
        "",
        "A downloaded module is a configured catalog whose primary `guide.source_file` "
        "exists in `source/oracle_pdf/`. Only `node_type: process` L3 entries require "
        "an L4 flow. An L3 has L4 coverage when its catalog entry has a non-empty "
        "`steps` list.",
        "",
        f"- Downloaded catalog modules reviewed: **{len(coverage)}**",
        f"- Process-type L3 entries: **{total_processes}**",
        f"- With L4 steps (kept eligible for scope): **{total_with_l4}**",
        f"- Generated BPMN files for those L4 entries: **{total_bpmn} of {total_with_l4}**",
        f"- Without L4 steps (out of scope for now): **{total_without_l4}**",
        "",
        "The out-of-scope decision is stored in `data/collected/scope/process_flags.yaml`. Existing "
        "catalog entries and identifiers are retained so each process can be brought "
        "back into scope after an L4 draft is added.",
        "",
        "## Coverage by module",
        "",
        "| Module | Process L3 | With L4 | BPMN generated | Out of scope for now | Source |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for module in coverage:
        generated = sum(
            has_bpmn(root, module.module_id, process_id)
            for process_id in module.with_l4
        )
        lines.append(
            f"| {module.module_id} | {len(module.process_ids)} | "
            f"{len(module.with_l4)} | {generated} | {len(module.without_l4)} | "
            f"`{module.source_file}` |"
        )

    lines.extend(["", "## L3 processes out of scope for now", ""])
    for module in coverage:
        if not module.without_l4:
            continue
        lines.extend(
            [
                f"### {module.module_id} ({len(module.without_l4)})",
                "",
                *[f"- `{process_id}`" for process_id in module.without_l4],
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[2] / "data" / "collected"
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="Report path; defaults to reviews/L4_downloaded_module_scope_review.md",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Mark process L3 entries without L4 out of scope in viewer flags.",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()
    report_path = args.report or root / "reviews" / "L4_downloaded_module_scope_review.md"
    if not report_path.is_absolute():
        report_path = root / report_path

    coverage = inspect_downloaded_modules(root)
    flags_path = repo_of(root) / "data" / "collected" / "scope" / "process_flags.yaml"
    flags, steps_out = load_scope(flags_path)
    aligned, changed = align_scope(flags, coverage)
    if args.apply:
        write_scope(flags_path, aligned, steps_out)

    atomic_write_text(report_path, render_report(root, coverage))
    missing = sum(len(module.without_l4) for module in coverage)
    missing_artifacts = missing_bpmn(root, coverage)
    action = "updated" if args.apply else "would update"
    print(
        f"Reviewed {len(coverage)} downloaded modules: "
        f"{missing} process L3 entries lack L4; {action} {changed} scope flags."
    )
    print(f"Report: {report_path}")
    if missing_artifacts:
        print(
            f"ERROR: {len(missing_artifacts)} L4 processes lack generated BPMN files: "
            + ", ".join(missing_artifacts)
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

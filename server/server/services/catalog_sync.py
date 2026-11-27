"""Load data/collected/catalog/*.yaml and questionnaires/*_questions.yaml into the database.

Reuses generator/rexflow.py and generator/render_questionnaire.py (not a package, so
generator/ is put on sys.path). Question IDs are frozen: rows are upserted by ID and
questions missing from the YAML are marked retired, never deleted or renumbered.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from sqlalchemy import update
from sqlalchemy.orm import Session

from ..db.models import CatalogGuide, Process, Question, QuestionnaireModule

from .fact_logic import placeholder_keys


@dataclass
class SyncReport:
    guides: int = 0
    processes: int = 0
    modules: int = 0
    questions: int = 0
    skipped: list[str] = field(default_factory=list)


def _generator_modules(root: Path):
    gen = str(root / "local" / "generator")
    if gen not in sys.path:
        sys.path.insert(0, gen)
    import rexflow
    import render_questionnaire
    return rexflow, render_questionnaire


def _sync_catalogs(db: Session, root: Path, only: list[str] | None, report: SyncReport, rexflow):
    roles_path = root / "data" / "collected" / "roles" / "oracle_roles.yaml"
    for path in sorted((root / "data" / "collected" / "catalog").glob("*.yaml")):
        if only is not None and path.stem not in only:
            continue
        try:
            cat = rexflow.load(path, roles_path)
            guide = cat["guide"]
        except Exception as e:  # catalogs that fail validation must not stop the sync
            report.skipped.append(f"{path.name}: {type(e).__name__}: {e}")
            continue
        db.merge(CatalogGuide(id=guide["id"], name=guide.get("name", ""),
                              product=guide.get("product", "")))
        db.flush()
        report.guides += 1
        for area in cat["areas"]:
            for proc in area["processes"]:
                db.merge(Process(
                    id=proc["id"], guide_id=guide["id"], area_id=area["id"],
                    area_name=area.get("name", ""), name=proc.get("name", ""),
                    node_type=proc.get("node_type", ""), status=proc.get("status", ""),
                    relevance=proc.get("relevance", ""),
                ))
                report.processes += 1


def _sync_questionnaires(db: Session, root: Path, only: list[str] | None,
                         report: SyncReport, render_questionnaire):
    for path in sorted((root / "data" / "collected" / "questionnaires").glob("*_questions.yaml")):
        try:
            q = yaml.safe_load(path.read_text(encoding="utf-8"))
            prefix = q["prefix"]
            if only is not None and prefix.lower() not in only:
                continue
            items, _worksheet_id, _total = render_questionnaire.question_items(q)
        except Exception as e:
            report.skipped.append(f"{path.name}: {type(e).__name__}: {e}")
            continue
        sec_process = {s["name"]: s.get("process", "") for s in q["sections"]}
        db.merge(QuestionnaireModule(prefix=prefix, title=q.get("title", ""),
                                     version=str(q.get("version", ""))))
        db.flush()
        report.modules += 1
        seen: list[str] = []
        for section, qd, qid in items:
            db.merge(Question(
                id=qid, module_prefix=prefix, section=section or "",
                process_code=sec_process.get(section, "") or "",
                text=qd.get("text") or qd.get("title") or "", note=qd.get("note") or "",
                catalog_refs=list(qd.get("catalog") or []), retired=False,
                reads_facts=placeholder_keys(qd.get("text") or ""),
                confirms_facts=list(qd.get("confirms_facts") or []),
            ))
            seen.append(qid)
            report.questions += 1
        db.execute(update(Question)
                   .where(Question.module_prefix == prefix, Question.id.not_in(seen))
                   .values(retired=True))


def sync_catalog(db: Session, root: Path, only: list[str] | None = None,
                 questionnaires: list[str] | None = None) -> SyncReport:
    """`only` limits catalog file stems; `questionnaires` limits questionnaire prefixes
    (lowercase). None means everything."""
    rexflow, render_questionnaire = _generator_modules(root)
    report = SyncReport()
    _sync_catalogs(db, root, only, report, rexflow)
    _sync_questionnaires(db, root, questionnaires, report, render_questionnaire)
    db.commit()
    return report

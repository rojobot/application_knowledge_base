from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import record
from ..auth.deps import current_user, get_db, require_role
from ..db.models import CatalogGuide, Process, Question, Role, User
from ..services.catalog_sync import sync_catalog

router = APIRouter()


@router.get("/api/guides")
def guides(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return [{"id": g.id, "name": g.name, "product": g.product}
            for g in db.scalars(select(CatalogGuide).order_by(CatalogGuide.id))]


@router.get("/api/processes")
def processes(guide: str, _: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Process).where(Process.guide_id == guide).order_by(Process.id))
    return [{"id": p.id, "area_id": p.area_id, "area_name": p.area_name, "name": p.name,
             "node_type": p.node_type, "status": p.status, "relevance": p.relevance}
            for p in rows]


@router.get("/api/questions")
def questions(module: str, include_retired: bool = False,
              _: User = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(Question).where(Question.module_prefix == module).order_by(Question.id)
    if not include_retired:
        stmt = stmt.where(Question.retired.is_(False))
    return [{"id": q.id, "section": q.section, "process_code": q.process_code,
             "text": q.text, "note": q.note, "catalog_refs": q.catalog_refs,
             "retired": q.retired} for q in db.scalars(stmt)]


@router.post("/api/admin/catalog/sync")
def run_sync(request: Request,
             only: list[str] | None = Query(default=None),
             questionnaires: list[str] | None = Query(default=None),
             admin: User = Depends(require_role(Role.admin)),
             db: Session = Depends(get_db)):
    report = sync_catalog(db, request.app.state.settings.repo_root, only, questionnaires)
    record(db, admin.username, "catalog_sync",
           f"guides={report.guides} questions={report.questions} skipped={len(report.skipped)}")
    return {"guides": report.guides, "processes": report.processes,
            "modules": report.modules, "questions": report.questions,
            "skipped": report.skipped}

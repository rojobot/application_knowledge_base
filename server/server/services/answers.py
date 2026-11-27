from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import record
from ..db.models import Answer, AnswerHistory, Question
from ..db.timeutil import utcnow
from . import fact_logic as fl
from .answer_rules import ATTR_TO_FIELD, FIELDS, validate_updates
from .fact_store import load_fact_views

HISTORY_LIMIT = 50


class AnswerNotFound(LookupError):
    pass


class AnswerRetired(ValueError):
    pass


class VersionConflict(Exception):
    def __init__(self, current: int):
        super().__init__(f"answer is at version {current}")
        self.current = current


def _out(value) -> str:
    if value is None:
        return ""
    return value.isoformat() if isinstance(value, date) else str(value)


def _blank(question_id: str, actor: str) -> Answer:
    return Answer(question_id=question_id, answer="", evidence="", respondent="", interview_date=None,
                  answer_source="", agrees_with_facts="", disagreement_detail="",
                  carry_into_oracle="", fact_versions_used="", facts_shown_stamp="",
                  superseded_answer="", version=0, updated_by=actor)


def _status(question: Question, row: Answer | None, facts) -> tuple[str, str]:
    if row is None or not (row.answer or "").strip():
        return "Unanswered", ""
    reasons = fl.stale_reasons(facts, row.fact_versions_used) if question.reads_facts else []
    return ("Stale", "; ".join(reasons)) if reasons else ("Captured", "")


def answer_view(question: Question, row: Answer | None, facts) -> dict:
    status, reason = _status(question, row, facts)
    fields = {name: _out(getattr(row, attr) if row else None)
              for name, (attr, _limit) in FIELDS.items() if attr}
    return {
        "question_id": question.id, "module": question.module_prefix, "section": question.section,
        "text": question.text, "reads_facts": list(question.reads_facts or []),
        "version": row.version if row else 0, "status": status, "stale_reason": reason,
        "fields": fields, "fact_versions_used": row.fact_versions_used if row else "",
        "superseded_answer": row.superseded_answer if row else "",
        "updated_by": row.updated_by if row else "",
        "updated_at": row.updated_at.isoformat() if row and row.updated_at else "",
    }


def save_answer(db: Session, actor: str, question_id: str, updates: dict, expected_version: int) -> dict:
    question = db.get(Question, question_id)
    if question is None:
        raise AnswerNotFound(f"no such question: {question_id}")
    if question.retired:
        raise AnswerRetired("That question is retired and can no longer be answered.")
    values, restamp = validate_updates(updates)
    existing = db.get(Answer, question_id)
    current = existing.version if existing else 0
    if expected_version != current:
        raise VersionConflict(current)

    facts = load_fact_views(db)
    row = existing or _blank(question_id, actor)
    changes: dict[str, list[str]] = {}
    for attr, new in values.items():
        old = getattr(row, attr)
        if old != new:
            changes[ATTR_TO_FIELD[attr]] = [_out(old), _out(new)]
            setattr(row, attr, new)

    if question.reads_facts:
        now_stamp = fl.stamp(facts, question.reads_facts)
        if restamp and row.fact_versions_used != now_stamp:
            changes["Fact Versions Used"] = [row.fact_versions_used, now_stamp]
            row.fact_versions_used = now_stamp
        elif (row.answer or "").strip() and not row.fact_versions_used and now_stamp:
            changes["Fact Versions Used"] = ["", now_stamp]
            row.fact_versions_used = now_stamp
            row.facts_shown_stamp = now_stamp

    if not changes:
        return answer_view(question, existing, facts)

    row.version = current + 1
    row.updated_by = actor
    row.updated_at = utcnow()
    if existing is None:
        db.add(row)
    db.add(AnswerHistory(question_id=question_id, version=row.version, changed_by=actor,
                         changes=changes))
    record(db, actor, "answer_saved", f"{question_id} v{row.version}", commit=False)
    db.commit()
    return answer_view(question, row, facts)


def list_answers(db: Session, module: str) -> list[dict]:
    questions = list(db.scalars(select(Question)
                                .where(Question.module_prefix == module, Question.retired.is_(False))
                                .order_by(Question.id)))
    if not questions:
        return []
    rows = {a.question_id: a for a in db.scalars(
        select(Answer).where(Answer.question_id.in_([q.id for q in questions])))}
    facts = load_fact_views(db)
    return [answer_view(q, rows.get(q.id), facts) for q in questions]


def get_answer(db: Session, question_id: str) -> dict:
    question = db.get(Question, question_id)
    if question is None:
        raise AnswerNotFound(f"no such question: {question_id}")
    view = answer_view(question, db.get(Answer, question_id), load_fact_views(db))
    history = db.scalars(select(AnswerHistory).where(AnswerHistory.question_id == question_id)
                         .order_by(AnswerHistory.version.desc()).limit(HISTORY_LIMIT))
    view["history"] = [{"version": h.version, "changed_by": h.changed_by,
                        "changed_at": h.changed_at.isoformat(), "changes": h.changes}
                       for h in history]
    return view

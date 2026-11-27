import enum
from datetime import date, datetime, timezone

from sqlalchemy import (JSON, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, String,
                        Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Role(str, enum.Enum):
    viewer = "viewer"
    editor = "editor"
    admin = "admin"


ROLE_RANK = {Role.viewer: 1, Role.editor: 2, Role.admin: 3}


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        CheckConstraint("role IN ('viewer', 'editor', 'admin')", name="ck_users_role"),
    )


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    actor: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(100))
    detail: Mapped[str] = mapped_column(Text, default="")


class CatalogGuide(Base):
    __tablename__ = "catalog_guides"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    product: Mapped[str] = mapped_column(String(200), default="")


class Process(Base):
    __tablename__ = "processes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    guide_id: Mapped[str] = mapped_column(ForeignKey("catalog_guides.id"), index=True)
    area_id: Mapped[str] = mapped_column(String(40))
    area_name: Mapped[str] = mapped_column(String(200), default="")
    name: Mapped[str] = mapped_column(String(300))
    node_type: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(40), default="")
    relevance: Mapped[str] = mapped_column(String(40), default="")


class QuestionnaireModule(Base):
    __tablename__ = "questionnaire_modules"
    prefix: Mapped[str] = mapped_column(String(20), primary_key=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    version: Mapped[str] = mapped_column(String(40), default="")


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[str] = mapped_column(String(60), primary_key=True)  # frozen question ID
    module_prefix: Mapped[str] = mapped_column(
        ForeignKey("questionnaire_modules.prefix"), index=True)
    section: Mapped[str] = mapped_column(String(300), default="")
    process_code: Mapped[str] = mapped_column(String(40), default="")
    text: Mapped[str] = mapped_column(Text, default="")
    note: Mapped[str] = mapped_column(Text, default="")
    catalog_refs: Mapped[list] = mapped_column(JSON, default=list)
    reads_facts: Mapped[list] = mapped_column(JSON, default=list)
    confirms_facts: Mapped[list] = mapped_column(JSON, default=list)
    retired: Mapped[bool] = mapped_column(Boolean, default=False)


class UserSession(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(100), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    success: Mapped[bool] = mapped_column(Boolean)


class Fact(Base):
    __tablename__ = "facts"
    __table_args__ = (
        CheckConstraint("type IN ('list', 'text', 'yesno', 'number')", name="ck_facts_type"),
        CheckConstraint("status IN ('Draft', 'Confirmed', 'Retired')", name="ck_facts_status"),
    )
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    label: Mapped[str] = mapped_column(String(200))
    owner: Mapped[str] = mapped_column(String(60), index=True)
    type: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(10))
    value: Mapped[object] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(Text, default="")
    note: Mapped[str] = mapped_column(Text, default="")
    confirmed_by: Mapped[str] = mapped_column(String(200), default="")
    confirmed_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class FactVersion(Base):
    __tablename__ = "fact_versions"
    __table_args__ = (UniqueConstraint("fact_key", "v", name="uq_fact_versions_fact_key_v"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fact_key: Mapped[str] = mapped_column(ForeignKey("facts.key"), index=True)
    v: Mapped[int] = mapped_column(Integer)
    hash: Mapped[str] = mapped_column(String(8))
    value: Mapped[object] = mapped_column(JSON)
    confirmed_by: Mapped[str] = mapped_column(String(200), default="")
    date: Mapped[date] = mapped_column(Date)


class FactOwnerAssignment(Base):
    __tablename__ = "fact_owner_assignments"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    owner: Mapped[str] = mapped_column(String(60), primary_key=True)


class Answer(Base):
    __tablename__ = "answers"
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), primary_key=True)
    answer: Mapped[str] = mapped_column(Text, default="")
    evidence: Mapped[str] = mapped_column(Text, default="")
    respondent: Mapped[str] = mapped_column(String(500), default="")
    interview_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    answer_source: Mapped[str] = mapped_column(String(100), default="")
    agrees_with_facts: Mapped[str] = mapped_column(String(20), default="")
    disagreement_detail: Mapped[str] = mapped_column(Text, default="")
    carry_into_oracle: Mapped[str] = mapped_column(String(40), default="")
    fact_versions_used: Mapped[str] = mapped_column(Text, default="")
    facts_shown_stamp: Mapped[str] = mapped_column(Text, default="")
    superseded_answer: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_by: Mapped[str] = mapped_column(String(100), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class AnswerHistory(Base):
    __tablename__ = "answer_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    changed_by: Mapped[str] = mapped_column(String(100))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    changes: Mapped[dict] = mapped_column(JSON, default=dict)

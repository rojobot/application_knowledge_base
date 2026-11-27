from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from server.db.session import make_engine


def test_upgrade_head_creates_tables(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'm.db'}"
    monkeypatch.setenv("ERP_DATABASE_URL", url)
    command.upgrade(Config("alembic.ini"), "head")
    tables = set(inspect(make_engine(url)).get_table_names())
    assert {"users", "audit_log", "catalog_guides", "processes",
            "questionnaire_modules", "questions"} <= tables


def test_no_schema_drift_after_upgrade(tmp_path, monkeypatch):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from server.db import models  # noqa: F401
    from server.db.base import Base

    url = f"sqlite:///{tmp_path / 'drift.db'}"
    monkeypatch.setenv("ERP_DATABASE_URL", url)
    command.upgrade(Config("alembic.ini"), "head")
    with make_engine(url).connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []


def test_upgrade_creates_hardening_tables(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'h.db'}"
    monkeypatch.setenv("ERP_DATABASE_URL", url)
    command.upgrade(Config("alembic.ini"), "head")
    assert {"sessions", "login_attempts"} <= set(inspect(make_engine(url)).get_table_names())


def test_upgrade_creates_facts_and_answers_tables(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'fa.db'}"
    monkeypatch.setenv("ERP_DATABASE_URL", url)
    command.upgrade(Config("alembic.ini"), "head")
    assert {"facts", "fact_versions", "fact_owner_assignments", "answers",
            "answer_history"} <= set(inspect(make_engine(url)).get_table_names())

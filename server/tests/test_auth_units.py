import time

import pytest
from sqlalchemy.orm import Session

from server.audit import record
from server.auth.passwords import hash_password, verify_password
from server.auth.providers import LocalProvider, get_provider
from server.auth.sessions import issue_token, read_token
from server.config import Settings
from server.db.base import Base
from server.db.models import AuditLog, Role, User
from server.db.session import make_engine


@pytest.fixture
def db():
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def test_password_roundtrip():
    h = hash_password("correct horse battery")
    assert h != "correct horse battery"
    assert verify_password("correct horse battery", h)
    assert not verify_password("wrong", h)


def test_token_roundtrip_and_tamper():
    s = Settings(secret_key="k1")
    t = issue_token(s, "sid-1")
    assert read_token(s, t) == "sid-1"
    assert read_token(s, t + "x") is None
    assert read_token(Settings(secret_key="other"), t) is None
    assert read_token(s, None) is None


def test_token_expires():
    s = Settings(secret_key="k1", session_max_age=0)
    t = issue_token(s, "sid-1")
    time.sleep(1.1)
    assert read_token(s, t) is None


def test_local_provider(db):
    db.add(User(username="ann", password_hash=hash_password("pw-pw-pw-pw-1"),
                role=Role.editor.value))
    db.add(User(username="off", password_hash=hash_password("pw-pw-pw-pw-1"),
                role=Role.editor.value, active=False))
    db.commit()
    p = LocalProvider()
    assert p.authenticate(db, "ann", "pw-pw-pw-pw-1").username == "ann"
    assert p.authenticate(db, "ann", "bad") is None
    assert p.authenticate(db, "nobody", "pw-pw-pw-pw-1") is None
    assert p.authenticate(db, "off", "pw-pw-pw-pw-1") is None


def test_local_provider_equalises_timing(db, monkeypatch):
    import server.auth.providers as providers

    db.add(User(username="ann", password_hash=hash_password("pw-pw-pw-pw-1"),
                role=Role.editor.value))
    db.add(User(username="off", password_hash=hash_password("pw-pw-pw-pw-1"),
                role=Role.editor.value, active=False))
    db.commit()
    calls = []
    original = providers.verify_password

    def counting(password, hashed):
        calls.append(hashed)
        return original(password, hashed)

    monkeypatch.setattr(providers, "verify_password", counting)
    p = LocalProvider()
    assert p.authenticate(db, "nobody", "pw-pw-pw-pw-1") is None
    assert len(calls) == 1
    calls.clear()
    assert p.authenticate(db, "off", "pw-pw-pw-pw-1") is None
    assert len(calls) == 1
    calls.clear()
    assert p.authenticate(db, "ann", "bad") is None
    assert len(calls) == 1
    calls.clear()
    assert p.authenticate(db, "ann", "pw-pw-pw-pw-1").username == "ann"
    assert len(calls) == 1


def test_get_provider_unknown():
    assert isinstance(get_provider("local"), LocalProvider)
    with pytest.raises(ValueError):
        get_provider("nope")


def test_record_audit(db):
    record(db, "ann", "login", "ok")
    row = db.query(AuditLog).one()
    assert (row.actor, row.action, row.detail) == ("ann", "login", "ok")


def test_record_without_commit_is_rolled_back_with_the_caller(db):
    record(db, "ann", "login", commit=False)
    db.rollback()
    assert db.query(AuditLog).count() == 0

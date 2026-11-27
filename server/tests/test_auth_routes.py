import pytest
from sqlalchemy import select

from server.db.models import AuditLog, User

from .helpers import PASSWORD, login, make_user


def test_me_requires_login(client):
    assert client.get("/api/auth/me").status_code == 401


def test_login_logout_flow(app, client):
    make_user(app, "ann", "editor")
    login(client, "ann")
    me = client.get("/api/auth/me").json()
    assert me == {"username": "ann", "role": "editor"}
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401


def test_bad_login_is_401_and_audited(app, client):
    make_user(app, "ann", "editor")
    r = client.post("/api/auth/login", json={"username": "ann", "password": "nope"})
    assert r.status_code == 401
    with app.state.sessionmaker() as db:
        actions = [a.action for a in db.scalars(select(AuditLog))]
    assert "login_failed" in actions


def test_user_admin_requires_admin(app, client):
    make_user(app, "ed", "editor")
    login(client, "ed")
    r = client.post("/api/users", json={"username": "x", "password": PASSWORD, "role": "viewer"})
    assert r.status_code == 403
    assert client.get("/api/users").status_code == 403


def test_admin_creates_and_lists_users(app, client):
    make_user(app, "root", "admin")
    login(client, "root")
    r = client.post("/api/users", json={"username": "vi", "password": PASSWORD, "role": "viewer"})
    assert r.status_code == 201
    assert r.json() == {"username": "vi", "role": "viewer"}
    dup = client.post("/api/users", json={"username": "vi", "password": PASSWORD, "role": "viewer"})
    assert dup.status_code == 409
    names = {u["username"] for u in client.get("/api/users").json()}
    assert names == {"root", "vi"}


def test_rejects_short_password_and_bad_role(app, client):
    make_user(app, "root", "admin")
    login(client, "root")
    short = client.post("/api/users", json={"username": "a", "password": "short", "role": "viewer"})
    bad = client.post("/api/users", json={"username": "b", "password": PASSWORD, "role": "god"})
    assert short.status_code == 422
    assert bad.status_code == 422


def test_deactivated_user_session_stops_working(app, client):
    make_user(app, "ann", "editor")
    login(client, "ann")
    with app.state.sessionmaker() as db:
        db.scalar(select(User).where(User.username == "ann")).active = False
        db.commit()
    assert client.get("/api/auth/me").status_code == 401


def test_login_rejects_oversized_input_without_audit(app, client):
    r = client.post("/api/auth/login", json={"username": "u" * 101, "password": "x"})
    assert r.status_code == 422
    r = client.post("/api/auth/login", json={"username": "ann", "password": "p" * 201})
    assert r.status_code == 422
    with app.state.sessionmaker() as db:
        assert list(db.scalars(select(AuditLog))) == []


def test_user_creation_is_atomic_with_its_audit_row(app, client, monkeypatch):
    make_user(app, "root", "admin")
    login(client, "root")

    def boom(*args, **kwargs):
        raise RuntimeError("audit down")

    monkeypatch.setattr("server.routers.users.record", boom)
    with pytest.raises(RuntimeError):
        client.post("/api/users", json={"username": "vi", "password": PASSWORD, "role": "viewer"})
    with app.state.sessionmaker() as db:
        assert db.scalar(select(User).where(User.username == "vi")) is None


def test_duplicate_user_leaves_a_single_audit_row(app, client):
    make_user(app, "root", "admin")
    login(client, "root")
    body = {"username": "vi", "password": PASSWORD, "role": "viewer"}
    assert client.post("/api/users", json=body).status_code == 201
    assert client.post("/api/users", json=body).status_code == 409
    with app.state.sessionmaker() as db:
        n = len(list(db.scalars(select(AuditLog).where(AuditLog.action == "user_created"))))
    assert n == 1

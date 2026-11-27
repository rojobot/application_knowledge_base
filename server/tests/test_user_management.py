import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from server.db.models import User, UserSession

from .helpers import login, make_user


def test_viewer_cannot_patch_users(app, client):
    make_user(app, "vi", "viewer")
    login(client, "vi")
    assert client.patch("/api/users/vi", json={"active": False}).status_code == 403


def test_unknown_user_and_empty_body(app, client):
    make_user(app, "root", "admin")
    login(client, "root")
    assert client.patch("/api/users/nobody", json={"active": False}).status_code == 404
    assert client.patch("/api/users/root", json={}).status_code == 400


def test_extra_fields_and_bad_role_are_rejected(app, client):
    make_user(app, "root", "admin")
    login(client, "root")
    assert client.patch("/api/users/root", json={"password": "x"}).status_code == 422
    assert client.patch("/api/users/root", json={"role": "god"}).status_code == 422


def test_cannot_deactivate_or_demote_the_last_admin(app, client):
    make_user(app, "root", "admin")
    login(client, "root")
    assert client.patch("/api/users/root", json={"active": False}).status_code == 409
    assert client.patch("/api/users/root", json={"role": "editor"}).status_code == 409


def test_admin_can_be_demoted_when_another_admin_exists(app, client):
    make_user(app, "root", "admin")
    make_user(app, "root2", "admin")
    login(client, "root")
    r = client.patch("/api/users/root2", json={"role": "editor"})
    assert r.status_code == 200
    assert r.json() == {"username": "root2", "role": "editor", "active": True}


def test_deactivation_revokes_sessions_and_reactivation_allows_login(app, client):
    make_user(app, "root", "admin")
    make_user(app, "ann", "editor")
    from fastapi.testclient import TestClient

    with TestClient(app) as ann_client:
        login(ann_client, "ann")
        assert ann_client.get("/api/auth/me").status_code == 200
        login(client, "root")
        assert client.patch("/api/users/ann", json={"active": False}).status_code == 200
        assert ann_client.get("/api/auth/me").status_code == 401
        with app.state.sessionmaker() as db:
            rows = list(db.scalars(select(UserSession)))
            assert any(r.revoked_at is not None for r in rows)
        assert client.patch("/api/users/ann", json={"active": True}).status_code == 200
        login(ann_client, "ann")
        assert ann_client.get("/api/auth/me").status_code == 200


def test_role_change_is_audited_with_the_change(app, client):
    make_user(app, "root", "admin")
    make_user(app, "ann", "viewer")
    login(client, "root")
    client.patch("/api/users/ann", json={"role": "editor"})
    from server.db.models import AuditLog

    with app.state.sessionmaker() as db:
        actions = [a.action for a in db.scalars(select(AuditLog))]
    assert "user_updated" in actions


def test_role_check_constraint_rejects_unknown_roles(app):
    with app.state.sessionmaker() as db:
        db.add(User(username="x", password_hash="h", role="god"))
        with pytest.raises(IntegrityError):
            db.commit()

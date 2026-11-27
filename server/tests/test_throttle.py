from datetime import timedelta

from sqlalchemy import select

from server.db.models import AuditLog, LoginAttempt
from server.db.timeutil import utcnow

from .helpers import PASSWORD, login, make_user


def _bad(client, username="ann"):
    return client.post("/api/auth/login", json={"username": username, "password": "wrong-password-1"})


def test_five_failures_then_429_with_retry_after(app, client):
    make_user(app, "ann", "editor")
    for _ in range(5):
        assert _bad(client).status_code == 401
    r = _bad(client)
    assert r.status_code == 429
    assert int(r.headers["retry-after"]) >= 1


def test_correct_password_is_refused_while_locked(app, client):
    make_user(app, "ann", "editor")
    for _ in range(5):
        _bad(client)
    r = client.post("/api/auth/login", json={"username": "ann", "password": PASSWORD})
    assert r.status_code == 429


def test_success_resets_the_counter(app, client):
    make_user(app, "ann", "editor")
    for _ in range(4):
        _bad(client)
    login(client, "ann")
    client.post("/api/auth/logout")
    for _ in range(4):
        assert _bad(client).status_code == 401  # would be 429 if the earlier failures still counted


def test_usernames_are_case_insensitive(app, client):
    make_user(app, "ann", "editor")
    for name in ("ann", "ANN", "Ann", "aNn", "ann"):
        _bad(client, name)
    assert _bad(client, "ann").status_code == 429


def test_unknown_usernames_lock_the_same_way(app, client):
    for _ in range(5):
        assert _bad(client, "nobody").status_code == 401
    assert _bad(client, "nobody").status_code == 429


def test_lock_expires_after_the_window(app, client):
    make_user(app, "ann", "editor")
    for _ in range(5):
        _bad(client)
    assert _bad(client).status_code == 429
    with app.state.sessionmaker() as db:
        for row in db.scalars(select(LoginAttempt)):
            row.at = utcnow() - timedelta(seconds=app.state.settings.login_window_seconds + 1)
        db.commit()
    login(client, "ann")


def test_lock_is_audited_once_not_per_attempt(app, client):
    make_user(app, "ann", "editor")
    for _ in range(8):
        _bad(client)
    with app.state.sessionmaker() as db:
        locked = [a for a in db.scalars(select(AuditLog)) if a.action == "login_locked"]
    assert len(locked) == 1

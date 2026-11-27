from datetime import timedelta

from sqlalchemy import select

from server.auth.sessions import COOKIE_NAME, create_session, issue_token, revoke_user_sessions
from server.config import Settings
from server.db.models import User, UserSession
from server.db.timeutil import aware, utcnow

from .helpers import login, make_user


def _sessions(app):
    with app.state.sessionmaker() as db:
        return list(db.scalars(select(UserSession)))


def test_login_creates_a_session_row(app, client):
    make_user(app, "ann", "editor")
    login(client, "ann")
    rows = _sessions(app)
    assert len(rows) == 1 and rows[0].revoked_at is None
    assert aware(rows[0].expires_at) > utcnow()


def test_logout_revokes_the_session_server_side(app, client):
    make_user(app, "ann", "editor")
    login(client, "ann")
    token = client.cookies.get(COOKIE_NAME)
    assert client.post("/api/auth/logout").status_code == 200
    assert _sessions(app)[0].revoked_at is not None
    client.cookies.set(COOKIE_NAME, token)  # replay the old cookie
    assert client.get("/api/auth/me").status_code == 401


def test_expired_session_is_rejected(app, client):
    make_user(app, "ann", "editor")
    login(client, "ann")
    with app.state.sessionmaker() as db:
        row = db.scalars(select(UserSession)).one()
        row.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    assert client.get("/api/auth/me").status_code == 401


def test_unknown_session_id_is_rejected(app, client):
    client.cookies.set(COOKIE_NAME, issue_token(app.state.settings, "no-such-session"))
    assert client.get("/api/auth/me").status_code == 401


def test_revoke_user_sessions_kills_every_session(app, client):
    make_user(app, "ann", "editor")
    login(client, "ann")
    with app.state.sessionmaker() as db:
        uid = db.scalar(select(User.id).where(User.username == "ann"))
        revoke_user_sessions(db, uid)
        db.commit()
    assert client.get("/api/auth/me").status_code == 401


def test_create_session_purges_long_expired_rows(app):
    make_user(app, "ann", "editor")
    with app.state.sessionmaker() as db:
        user = db.scalar(select(User))
        db.add(UserSession(id="old", user_id=user.id, expires_at=utcnow() - timedelta(days=2)))
        db.commit()
        create_session(db, Settings(secret_key="k"), user)
        db.commit()
        ids = {s.id for s in db.scalars(select(UserSession))}
    assert "old" not in ids and len(ids) == 1


def test_logout_without_cookie_is_harmless(client):
    assert client.post("/api/auth/logout").status_code == 200

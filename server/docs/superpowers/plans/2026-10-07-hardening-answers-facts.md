# Phase 2 (A+B): Hardening, Answers and Facts Backend: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the server safe to accept edits (revocable sessions, CSRF defence, atomic audit, login throttling, user management), then move answers and facts into the database with a validated, conflict-detecting API, live Stale status, owner-based fact authority, and CLI import/export so the existing generator pipeline keeps working.

**Architecture:** New services under `server/server/services/` (`fact_logic`, `fact_store`, `facts`, `answers`, `answer_rules`, `facts_io`, `answers_io`, `generator_bridge`) behind thin routers. Stale status is computed on read from facts and versions; it is never stored. The generator's `vhash` and `PLACEHOLDER` are loaded by file path under a unique module name; stamp, stale-reason and display logic are reimplemented as pure functions and pinned by parity tests against `local/generator/facts.py`.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy 2.x, Alembic, openpyxl, PyYAML, pytest + httpx, Postgres 16 (SQLite in unit tests).

**Spec:** `server/docs/superpowers/specs/2026-10-07-answers-facts-backend-design.md` (approved). Two clarifications this plan makes where the spec was silent: (1) the schema ships as two migrations, `0002` (hardening tables + users role CHECK) and `0003` (facts/answers tables + `questions.reads_facts/confirms_facts`); (2) a save that changes nothing does not bump `version` or write history, and retired questions cannot be answered (400).

## Layout (current)

The repository was reorganised after Tasks 1-8 were committed (the move itself is not committed yet: see
Prerequisite P0). Every path in this plan is relative to the repo root and uses the NEW layout. Commands run
from `server/` unless they say otherwise.

| Was | Now |
|---|---|
| `server/*.py`, `server/{auth,db,routers,services}/` (the package) | `server/server/...` |
| `pyproject.toml`, `alembic.ini`, `migrations/` | `server/pyproject.toml`, `server/alembic.ini`, `server/migrations/` |
| `tests/server_api/` | `server/tests/` (flat) |
| `Dockerfile`, `docker-compose.yml`, `.dockerignore` | `server/Dockerfile`, `server/docker-compose.yml`, `server/Dockerfile.dockerignore` |
| `generator/` | `local/generator/` |
| `viewer/` and the viewer/generator tests | `local/viewer/`, `local/tests/` |
| `catalog/`, `roles/`, `questionnaires/`, `discovery.yaml` | `data/collected/catalog/`, `data/collected/roles/`, `data/collected/questionnaires/`, `data/collected/discovery.yaml` |
| `facts/`, `answers/`, `prefill/`, `source/` | `data/collected/facts/`, `data/collected/answers/`, `data/collected/prefill/`, `data/collected/source/` |
| uploads inbox | `data/uploaded/inbox/` |
| generated output (`dist/`, `archive/`) | `output/` |
| `docs/superpowers/{plans,specs}/` | `server/docs/superpowers/{plans,specs}/` |
| `.github/workflows/ci.yml` | same path, still on the old layout: fixed by Task 14 |

How the code finds things: `Settings.repo_root` is `parents[2]` of `server/server/config.py` in a checkout and
`ERP_REPO_ROOT=/app` in the container; catalog sync reads `data/collected/{catalog,questionnaires,roles}` and
`local/generator` under it; the Docker build context is the repo root (`server/docker-compose.yml`:
`context: ..`, `dockerfile: server/Dockerfile`).

## Task status and order

| Task | State |
|---|---|
| 1-7 | Done and reviewed (00819f1, c552014, 4953f5b + fix 44eca07, d5d15b5, 09ba60c, f10a625, 2599637), committed at the OLD paths |
| 8 | Implemented (849a4b7) at the old paths; review found an Important concurrency gap, fixed by Task 15 |
| 14 | Pending, run first: align code, CI and docs with the new layout (includes a container bug) |
| 15 | Pending: answer concurrency fix |
| 9-13 | Pending |

Order: P0, 14, 15, 9, 10, 11, 12, 13.

**Prerequisite P0 (controller, needs the user's approval):** commit the reorganisation as one commit (the moves
and `.gitignore`) so later `git add` paths are tracked moves rather than new files, and so CI can find
`data/collected/...`. Until then Tasks 1-8 exist in git only at the old paths.

## Global Constraints

- Work on branch `phase2-answers-facts`. The working tree has many unrelated uncommitted user changes: always `git add` explicit paths, never `git add -A` / `git add .`.
- `local/generator/`, `local/viewer/`, `data/collected/catalog/`, `data/collected/questionnaires/` and `local/README.md` are NOT modified.
- Roles are exactly `viewer < editor < admin`. Every `/api` route except `POST /api/auth/login` and `POST /api/auth/logout` requires a signed-in user (the existing `server/tests/test_route_auth.py` guard must keep passing as routes are added).
- Question IDs are frozen; answers key on `questions.id`.
- Writable answer fields, limits and enums are exactly the viewer's (spec 6.1): Answer 50000; Evidence / Interview Notes 50000; Respondent 500; Interview Date 10 (ISO `YYYY-MM-DD`); Answer Source 100; Agrees with Fact(s)? 20; Disagreement Detail 50000; Carry into Oracle? 40; Re-stamp? 3.
- Stamp format `key@<label>#<hash8>` joined by `; `; stale-reason text identical to `local/generator/facts.py` `stale_reasons`.
- Audit rows for a change are written in the same transaction as the change (`record(..., commit=False)` then one `commit`).
- Secrets only from `ERP_*` env vars. No vendor SDKs, no network calls.
- Test commands run from `server/` (SQLite): `python -m pytest tests -q`. The viewer and generator tests live in `local/tests/` and are not part of this plan's runs; run them separately from the repo root with `python -m pytest local/tests -q` when a task touches `local/`.
- Tests that need a database use `app`/`client` (full app) or `mem_db` (plain in-memory SQLite session; added in Task 7).

---

## File Structure

| File | Responsibility |
|---|---|
| `server/server/db/timeutil.py` | `utcnow()`, `aware()` (SQLite returns naive datetimes) |
| `server/server/db/models.py` | adds `UserSession`, `LoginAttempt`, `Fact`, `FactVersion`, `FactOwnerAssignment`, `Answer`, `AnswerHistory`; `Question.reads_facts/confirms_facts`; `ck_users_role` |
| `server/server/audit.py` | `record(..., commit=True)` |
| `server/server/auth/sessions.py` | signed token carrying a session id; `create_session`, `resolve_session`, `revoke_session`, `revoke_user_sessions` |
| `server/server/auth/throttle.py` | login failure counting and `retry_after` |
| `server/server/security.py` | CSRF middleware |
| `server/server/services/generator_bridge.py` | load a `local/generator/*.py` module by path under a unique name |
| `server/server/services/fact_logic.py` | pure fact functions + view dataclasses |
| `server/server/services/fact_store.py` | DB to `FactView` loading, fact dict serialisation |
| `server/server/services/facts.py` | fact create/update/confirm/retire/owners with authority rules |
| `server/server/services/answer_rules.py` | field whitelist, limits, enums, validation |
| `server/server/services/answers.py` | save with locking, status computation, views, history |
| `server/server/services/facts_io.py` | `import_facts`, `export_facts` |
| `server/server/services/answers_io.py` | `import_answers`, `export_answers` |
| `server/server/routers/facts.py`, `server/server/routers/answers.py` | HTTP layer |
| `server/server/routers/users.py`, `server/server/routers/auth.py` | modified (PATCH, fact-owners, sessions, throttle) |
| `server/server/cli.py` | adds `import-facts`, `export-facts`, `import-answers`, `export-answers` |
| `server/migrations/versions/0002_hardening.py`, `0003_facts_answers.py` | schema |
| `server/docker-compose.pg-test.yml`, `server/docs/server.md` | Postgres test mode and runbook |
| `server/tests/*` | tests per task |

---

### Task 1: Atomic audit helper

**Files:**
- Modify: `server/server/audit.py`, `server/server/routers/users.py`
- Test: `server/tests/test_auth_units.py` (append), `server/tests/test_auth_routes.py` (append)

**Interfaces:**
- Produces: `record(db: Session, actor: str, action: str, detail: str = "", *, commit: bool = True) -> None`.

- [ ] **Step 1: Write the failing tests**

Append to `server/tests/test_auth_units.py` (it already imports `record`, `AuditLog` and has the `db` fixture):

```python
def test_record_without_commit_is_rolled_back_with_the_caller(db):
    record(db, "ann", "login", commit=False)
    db.rollback()
    assert db.query(AuditLog).count() == 0
```

Append to `tests/test_auth_routes.py` (add `import pytest` at the top if missing):

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_auth_units.py::test_record_without_commit_is_rolled_back_with_the_caller tests/test_auth_routes.py::test_user_creation_is_atomic_with_its_audit_row -q`
Expected: FAIL (`TypeError: record() got an unexpected keyword argument 'commit'`; second test fails because the user is committed before the audit call).

- [ ] **Step 3: Implement**

`server/server/audit.py`:

```python
from sqlalchemy.orm import Session

from .db.models import AuditLog


def record(db: Session, actor: str, action: str, detail: str = "", *, commit: bool = True) -> None:
    """Add an audit row. Pass commit=False to make it part of the caller's transaction."""
    db.add(AuditLog(actor=actor, action=action, detail=detail))
    if commit:
        db.commit()
```

In `server/server/routers/users.py` replace the body of `create_user` (keep the decorator and signature) with:

```python
    db.add(User(username=body.username, password_hash=hash_password(body.password),
                role=body.role.value))
    record(db, admin.username, "user_created", f"{body.username}:{body.role.value}", commit=False)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="username already exists") from None
    return {"username": body.username, "role": body.role.value}
```

- [ ] **Step 4: Run to verify pass**

Run: `python -m pytest tests -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add server/server/audit.py server/server/routers/users.py server/tests/test_auth_units.py server/tests/test_auth_routes.py
git commit -m "feat(server): make audit rows part of the caller's transaction"
```

---

### Task 2: Revocable sessions

**Files:**
- Create: `server/server/db/timeutil.py`, `server/tests/test_sessions.py`
- Modify: `server/server/db/models.py` (append `UserSession`), `server/server/auth/sessions.py` (rewrite), `server/server/auth/deps.py`, `server/server/routers/auth.py`, `server/tests/test_auth_units.py` (replace two token tests)

**Interfaces:**
- Produces:
  - `utcnow() -> datetime` (aware UTC), `aware(dt: datetime | None) -> datetime | None`
  - model `UserSession(id: str pk, user_id: int fk, created_at, expires_at, revoked_at: datetime | None)`, table `sessions`
  - `issue_token(settings, sid: str) -> str`, `read_token(settings, token: str | None) -> str | None` (returns the session id)
  - `create_session(db, settings, user) -> str` (returns the signed cookie token; caller commits), `resolve_session(db, settings, token) -> User | None`, `revoke_session(db, settings, token) -> User | None` (caller commits), `revoke_user_sessions(db, user_id) -> None` (caller commits)
  - `COOKIE_NAME` unchanged.

- [ ] **Step 1: Write the failing tests**

Replace the two token tests in `server/tests/test_auth_units.py` (`test_token_roundtrip_and_tamper` and `test_token_expires`) with:

```python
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
```

`server/tests/test_sessions.py`:

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_sessions.py tests/test_auth_units.py -q`
Expected: FAIL (`ImportError: cannot import name 'create_session'` / `UserSession`).

- [ ] **Step 3: Implement**

`server/server/db/timeutil.py`:

```python
from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def aware(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; treat them as UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
```

Append to `server/server/db/models.py`:

```python
class UserSession(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
```

`server/server/auth/sessions.py`:

```python
import secrets
from datetime import timedelta

from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from ..config import Settings
from ..db.models import User, UserSession
from ..db.timeutil import aware, utcnow

COOKIE_NAME = "erp_session"
PURGE_AFTER = timedelta(days=1)


def _serializer(settings: Settings) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.secret_key, salt="erp-session")


def issue_token(settings: Settings, sid: str) -> str:
    return _serializer(settings).dumps({"sid": sid})


def read_token(settings: Settings, token: str | None) -> str | None:
    """Returns the session id carried by a validly signed, unexpired token."""
    if not token:
        return None
    try:
        data = _serializer(settings).loads(token, max_age=settings.session_max_age)
    except BadSignature:  # includes SignatureExpired
        return None
    sid = data.get("sid") if isinstance(data, dict) else None
    return sid if isinstance(sid, str) else None


def create_session(db: Session, settings: Settings, user: User) -> str:
    """Insert a session row and return the signed cookie token. The caller commits."""
    now = utcnow()
    db.execute(delete(UserSession).where(UserSession.expires_at < now - PURGE_AFTER))
    sid = secrets.token_urlsafe(32)
    db.add(UserSession(id=sid, user_id=user.id,
                       expires_at=now + timedelta(seconds=settings.session_max_age)))
    return issue_token(settings, sid)


def resolve_session(db: Session, settings: Settings, token: str | None) -> User | None:
    sid = read_token(settings, token)
    if sid is None:
        return None
    row = db.get(UserSession, sid)
    if row is None or row.revoked_at is not None or aware(row.expires_at) <= utcnow():
        return None
    user = db.get(User, row.user_id)
    return user if user is not None and user.active else None


def revoke_session(db: Session, settings: Settings, token: str | None) -> User | None:
    """Revoke the session a token refers to; returns its user, or None. The caller commits."""
    sid = read_token(settings, token)
    row = db.get(UserSession, sid) if sid else None
    if row is None:
        return None
    if row.revoked_at is None:
        row.revoked_at = utcnow()
    return db.get(User, row.user_id)


def revoke_user_sessions(db: Session, user_id: int) -> None:
    """Revoke every live session of a user. The caller commits."""
    db.execute(update(UserSession)
               .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
               .values(revoked_at=utcnow()))
```

In `server/server/auth/deps.py` replace the import line `from .sessions import COOKIE_NAME, read_token` with `from .sessions import COOKIE_NAME, resolve_session` and replace `current_user` with:

```python
def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = resolve_session(db, request.app.state.settings, request.cookies.get(COOKIE_NAME))
    if user is None:
        raise HTTPException(status_code=401, detail="not signed in")
    return user
```

`server/server/routers/auth.py` (full replacement):

```python
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..audit import record
from ..auth.deps import current_user, get_db
from ..auth.limits import PASSWORD_MAX, USERNAME_MAX
from ..auth.providers import get_provider
from ..auth.sessions import COOKIE_NAME, create_session, revoke_session
from ..db.models import User

router = APIRouter(prefix="/api/auth")


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=USERNAME_MAX)
    password: str = Field(min_length=1, max_length=PASSWORD_MAX)


@router.post("/login")
def login(body: LoginBody, request: Request, response: Response, db: Session = Depends(get_db)):
    settings = request.app.state.settings
    user = get_provider(settings.auth_provider).authenticate(db, body.username, body.password)
    if user is None:
        record(db, body.username, "login_failed")
        raise HTTPException(status_code=401, detail="invalid credentials")
    token = create_session(db, settings, user)
    record(db, user.username, "login", commit=False)
    db.commit()
    response.set_cookie(
        COOKIE_NAME, token, httponly=True, samesite="lax",
        secure=settings.cookie_secure, max_age=settings.session_max_age,
    )
    return {"username": user.username, "role": user.role}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    user = revoke_session(db, request.app.state.settings, request.cookies.get(COOKIE_NAME))
    if user is not None:
        record(db, user.username, "logout", commit=False)
    db.commit()
    response.delete_cookie(COOKIE_NAME)
    return {"status": "ok"}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"username": user.username, "role": user.role}
```

Search the tests for any other use of `issue_token`/`read_token` with an integer (`grep -rn "issue_token\|read_token" tests server`) and update them to the string session-id form; there should be none besides the ones replaced above.

- [ ] **Step 4: Run to verify pass**

Run: `python -m pytest tests -q`
Expected: all pass (the existing `test_deactivated_user_session_stops_working` still passes because `resolve_session` checks `active`).

- [ ] **Step 5: Commit**

```bash
git add server/server/db/timeutil.py server/server/db/models.py server/server/auth/sessions.py server/server/auth/deps.py server/server/routers/auth.py server/tests/test_sessions.py server/tests/test_auth_units.py
git commit -m "feat(server): server-side revocable sessions"
```

---

### Task 3: CSRF defence and strict cookies

**Files:**
- Create: `server/server/security.py`, `server/tests/test_csrf.py`
- Modify: `server/server/config.py`, `server/server/app.py`, `server/server/routers/auth.py`

**Interfaces:**
- Consumes: `Settings`, `create_app`.
- Produces: `Settings.allowed_origins: list[str]` (default `[]`); `install_csrf_guard(app: FastAPI, settings: Settings) -> None`; the session cookie is `SameSite=Strict`, and logout clears it with matching flags.

- [ ] **Step 1: Write the failing tests**

`server/tests/test_csrf.py`:

```python
from fastapi.testclient import TestClient

from server.app import create_app
from server.config import Settings

from .helpers import PASSWORD, make_user

LOGIN = {"username": "ann", "password": PASSWORD}


def test_cross_origin_post_is_rejected(app, client):
    make_user(app, "ann", "editor")
    r = client.post("/api/auth/login", json=LOGIN, headers={"Origin": "http://evil.example"})
    assert r.status_code == 403
    assert r.json() == {"detail": "cross-site request rejected"}


def test_same_origin_post_is_allowed(app, client):
    make_user(app, "ann", "editor")
    r = client.post("/api/auth/login", json=LOGIN, headers={"Origin": "http://testserver"})
    assert r.status_code == 200


def test_post_without_origin_is_allowed(app, client):
    make_user(app, "ann", "editor")
    assert client.post("/api/auth/login", json=LOGIN).status_code == 200


def test_sec_fetch_site_cross_site_is_rejected(app, client):
    make_user(app, "ann", "editor")
    r = client.post("/api/auth/login", json=LOGIN, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403
    ok = client.post("/api/auth/login", json=LOGIN, headers={"Sec-Fetch-Site": "same-origin"})
    assert ok.status_code == 200


def test_null_origin_is_rejected(client):
    r = client.post("/api/auth/login", json=LOGIN, headers={"Origin": "null"})
    assert r.status_code == 403


def test_get_requests_are_never_blocked(client):
    r = client.get("/healthz", headers={"Origin": "http://evil.example"})
    assert r.status_code == 200


def test_allowed_origins_setting_permits_a_listed_origin():
    from server.db import models  # noqa: F401
    from server.db.base import Base

    settings = Settings(database_url="sqlite://", secret_key="test-secret", env="test",
                        allowed_origins=["https://app.example"])
    app = create_app(settings)
    Base.metadata.create_all(app.state.engine)
    with TestClient(app) as c:
        listed = c.post("/api/auth/login", json=LOGIN, headers={"Origin": "https://app.example"})
        other = c.post("/api/auth/login", json=LOGIN, headers={"Origin": "https://other.example"})
    assert listed.status_code == 401  # got past the guard; credentials are unknown
    assert other.status_code == 403


def test_session_cookie_is_strict_and_httponly(app, client):
    make_user(app, "ann", "editor")
    r = client.post("/api/auth/login", json=LOGIN)
    header = r.headers["set-cookie"].lower()
    assert "samesite=strict" in header and "httponly" in header


def test_logout_clears_the_cookie_with_matching_flags(app, client):
    make_user(app, "ann", "editor")
    client.post("/api/auth/login", json=LOGIN)
    r = client.post("/api/auth/logout")
    header = r.headers["set-cookie"].lower()
    assert "samesite=strict" in header and "httponly" in header
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_csrf.py -q`
Expected: FAIL (cross-origin POST returns 401/200, `Settings` rejects `allowed_origins`, cookie says `lax`).

- [ ] **Step 3: Implement**

In `server/server/config.py` add the field inside `Settings` after `cookie_secure`:

```python
    allowed_origins: list[str] = []
```

`server/server/security.py`:

```python
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .config import Settings

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _origin_allowed(request: Request, settings: Settings) -> bool:
    origin = request.headers.get("origin")
    if origin is None:
        return True  # cross-site browser requests always carry an Origin
    if origin == "null":
        return False
    if origin in settings.allowed_origins:
        return True
    return urlsplit(origin).netloc == request.headers.get("host", "")


def install_csrf_guard(app: FastAPI, settings: Settings) -> None:
    """Reject cross-site state-changing requests (SameSite=Strict is the first line of defence)."""

    @app.middleware("http")
    async def csrf_guard(request: Request, call_next):
        if request.method not in SAFE_METHODS:
            cross = request.headers.get("sec-fetch-site") == "cross-site"
            if cross or not _origin_allowed(request, settings):
                return JSONResponse({"detail": "cross-site request rejected"}, status_code=403)
        return await call_next(request)
```

In `server/server/app.py` add `from .security import install_csrf_guard` and, right after `app.state.sessionmaker = ...`, add `install_csrf_guard(app, settings)`.

In `server/server/routers/auth.py` change `samesite="lax"` to `samesite="strict"` in `login`, and in `logout` replace `response.delete_cookie(COOKIE_NAME)` with:

```python
    settings = request.app.state.settings
    response.delete_cookie(COOKIE_NAME, httponly=True, samesite="strict", secure=settings.cookie_secure)
```

- [ ] **Step 4: Run to verify pass**

Run: `python -m pytest tests -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add server/server/security.py server/server/config.py server/server/app.py server/server/routers/auth.py server/tests/test_csrf.py
git commit -m "feat(server): CSRF origin guard and SameSite=Strict cookies"
```

---

### Task 4: Login throttling

**Files:**
- Create: `server/server/auth/throttle.py`, `server/tests/test_throttle.py`
- Modify: `server/server/db/models.py` (append `LoginAttempt`), `server/server/config.py`, `server/server/routers/auth.py`

**Interfaces:**
- Consumes: `utcnow`, `aware`, `create_session`, `record`.
- Produces: model `LoginAttempt(id, username, at, success)`; `Settings.login_max_failures: int = 5`, `Settings.login_window_seconds: int = 900`; `retry_after(db, settings, username) -> int | None`, `record_attempt(db, username, success) -> None`, `purge_old_attempts(db) -> None` (callers commit). Login returns 429 with a `Retry-After` header while locked.

- [ ] **Step 1: Write the failing tests**

`server/tests/test_throttle.py`:

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_throttle.py -q`
Expected: FAIL (no 429 is ever returned).

- [ ] **Step 3: Implement**

Append to `server/server/db/models.py`:

```python
class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(100), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    success: Mapped[bool] = mapped_column(Boolean)
```

In `server/server/config.py` add to `Settings`:

```python
    login_max_failures: int = 5
    login_window_seconds: int = 900
```

`server/server/auth/throttle.py`:

```python
import math
from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..config import Settings
from ..db.models import LoginAttempt
from ..db.timeutil import aware, utcnow


def _key(username: str) -> str:
    return username.strip().lower()[:100]


def retry_after(db: Session, settings: Settings, username: str) -> int | None:
    """Seconds until another login attempt is allowed, or None if not locked."""
    key, now = _key(username), utcnow()
    since = now - timedelta(seconds=settings.login_window_seconds)
    last_ok = aware(db.scalar(select(func.max(LoginAttempt.at))
                              .where(LoginAttempt.username == key, LoginAttempt.success.is_(True))))
    if last_ok is not None and last_ok > since:
        since = last_ok
    fails = [aware(t) for t in db.scalars(
        select(LoginAttempt.at)
        .where(LoginAttempt.username == key, LoginAttempt.success.is_(False), LoginAttempt.at > since)
        .order_by(LoginAttempt.at))]
    if len(fails) < settings.login_max_failures:
        return None
    oldest_counting = fails[len(fails) - settings.login_max_failures]
    wait = (oldest_counting + timedelta(seconds=settings.login_window_seconds) - now).total_seconds()
    return max(1, math.ceil(wait))


def record_attempt(db: Session, username: str, success: bool) -> None:
    db.add(LoginAttempt(username=_key(username), success=success))


def purge_old_attempts(db: Session) -> None:
    db.execute(delete(LoginAttempt).where(LoginAttempt.at < utcnow() - timedelta(days=1)))
```

In `server/server/routers/auth.py` add `from ..auth.throttle import purge_old_attempts, record_attempt, retry_after` and replace the `login` function with:

```python
@router.post("/login")
def login(body: LoginBody, request: Request, response: Response, db: Session = Depends(get_db)):
    settings = request.app.state.settings
    wait = retry_after(db, settings, body.username)
    if wait is not None:
        raise HTTPException(status_code=429, detail="too many failed attempts, try again later",
                            headers={"Retry-After": str(wait)})
    user = get_provider(settings.auth_provider).authenticate(db, body.username, body.password)
    record_attempt(db, body.username, user is not None)
    if user is None:
        record(db, body.username, "login_failed", commit=False)
        if retry_after(db, settings, body.username) is not None:
            record(db, body.username, "login_locked", commit=False)
        db.commit()
        raise HTTPException(status_code=401, detail="invalid credentials")
    purge_old_attempts(db)
    token = create_session(db, settings, user)
    record(db, user.username, "login", commit=False)
    db.commit()
    response.set_cookie(
        COOKIE_NAME, token, httponly=True, samesite="strict",
        secure=settings.cookie_secure, max_age=settings.session_max_age,
    )
    return {"username": user.username, "role": user.role}
```

- [ ] **Step 4: Run to verify pass**

Run: `python -m pytest tests -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add server/server/auth/throttle.py server/server/db/models.py server/server/config.py server/server/routers/auth.py server/tests/test_throttle.py
git commit -m "feat(server): throttle repeated failed logins per username"
```

---

### Task 5: User management, role CHECK, migration 0002

**Files:**
- Create: `server/migrations/versions/0002_hardening.py`, `server/tests/test_user_management.py`
- Modify: `server/server/db/models.py` (`User.__table_args__`), `server/server/routers/users.py`, `server/tests/test_migrations.py`

**Interfaces:**
- Consumes: `revoke_user_sessions`, `record`.
- Produces: `PATCH /api/users/{username}` (admin) body `{active?: bool, role?: Role}` returning `{username, role, active}`; 404 unknown user, 400 empty body, 409 when it would remove the last active admin; deactivation revokes sessions. Constraint `ck_users_role` on `users.role`. Migration `0002` (down_revision `0001`) creating `sessions`, `login_attempts` and the CHECK.

- [ ] **Step 1: Write the failing tests**

`server/tests/test_user_management.py`:

```python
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
```

Append to `server/tests/test_migrations.py`:

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_user_management.py tests/test_migrations.py -q`
Expected: FAIL (405 on PATCH; role `god` accepted; drift test reports the missing tables).

- [ ] **Step 3: Implement the model constraint and the route**

In `server/server/db/models.py` add `CheckConstraint` to the `sqlalchemy` import list and, inside `class User`, add after the columns:

```python
    __table_args__ = (
        CheckConstraint("role IN ('viewer', 'editor', 'admin')", name="ck_users_role"),
    )
```

In `server/server/routers/users.py` add `from pydantic import ConfigDict`, `from sqlalchemy import func`, `from ..auth.sessions import revoke_user_sessions` and append:

```python
class UserPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    active: bool | None = None
    role: Role | None = None


@router.patch("/{username}")
def patch_user(username: str, body: UserPatch, admin: User = Depends(require_role(Role.admin)),
               db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        raise HTTPException(status_code=404, detail="no such user")
    if body.active is None and body.role is None:
        raise HTTPException(status_code=400, detail="nothing to change")
    new_active = user.active if body.active is None else body.active
    new_role = user.role if body.role is None else body.role.value
    if user.role == Role.admin.value and user.active and (not new_active or new_role != "admin"):
        others = db.scalar(select(func.count()).select_from(User).where(
            User.role == "admin", User.active.is_(True), User.id != user.id))
        if not others:
            raise HTTPException(status_code=409, detail="cannot remove the last active admin")
    was_active = user.active
    user.active, user.role = new_active, new_role
    if was_active and not new_active:
        revoke_user_sessions(db, user.id)
    record(db, admin.username, "user_updated",
           f"{username}: active={new_active} role={new_role}", commit=False)
    db.commit()
    return {"username": user.username, "role": user.role, "active": user.active}
```

- [ ] **Step 4: Write migration 0002**

`server/migrations/versions/0002_hardening.py`:

```python
"""hardening: sessions, login attempts, users role check

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sessions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    op.create_table(
        "login_attempts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=100), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_login_attempts_username", "login_attempts", ["username"])
    with op.batch_alter_table("users") as batch:
        batch.create_check_constraint("ck_users_role", "role IN ('viewer', 'editor', 'admin')")


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint("ck_users_role", type_="check")
    op.drop_index("ix_login_attempts_username", table_name="login_attempts")
    op.drop_table("login_attempts")
    op.drop_index("ix_sessions_user_id", table_name="sessions")
    op.drop_table("sessions")
```

If `test_no_schema_drift_after_upgrade` reports a difference, change the migration (never the model) until the diff is empty.

- [ ] **Step 5: Run to verify pass**

Run: `python -m pytest tests -q`
Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add server/server/db/models.py server/server/routers/users.py server/migrations/versions/0002_hardening.py server/tests/test_user_management.py server/tests/test_migrations.py
git commit -m "feat(server): user activate/deactivate/role API, role CHECK, migration 0002"
```

---

### Task 6: Generator bridge and fact logic

**Files:**
- Create: `server/server/services/generator_bridge.py`, `server/server/services/fact_logic.py`, `server/tests/test_fact_logic.py`

**Interfaces:**
- Produces:
  - `load_generator_module(root: Path, name: str)` loads `<root>/local/generator/<name>.py` by path under a unique module name (cached per path)
  - `DEFAULT_ROOT: Path` (repo root derived from the file location)
  - `fact_logic`: dataclasses `FactVersionView(v: int, hash: str, value, confirmed_by: str, date: str)` and `FactView(key: str, owner: str, status: str, value, versions: tuple[FactVersionView, ...] = ())` with property `latest`; functions `vhash(value) -> str`, `norm(value)`, `placeholder_keys(text: str) -> list[str]`, `label(fact: FactView) -> str`, `stamp(facts: Mapping[str, FactView], keys) -> str`, `stale_reasons(facts, stamp_text: str) -> list[str]`, `display(fact: FactView, audience: str) -> str`.

- [ ] **Step 1: Write the failing parity tests**

`server/tests/test_fact_logic.py`:

```python
import json
from pathlib import Path

import pytest
import yaml

from server.services import fact_logic as fl
from server.services.generator_bridge import load_generator_module

ROOT = Path(__file__).resolve().parents[2]
GEN = load_generator_module(ROOT, "facts")

FACTS = {
    "business_units": {"label": "BUs", "owner": "GL", "type": "list", "status": "Confirmed",
                       "value": ["CLIENT_BU", "CLIENT_HOUSING_BU"]},
    "accounting_calendar": {"label": "Cal", "owner": "GL", "type": "text", "status": "Draft",
                            "value": "13 periods"},
    "grants_use": {"label": "Grants", "owner": "Finance", "type": "text", "status": "Confirmed",
                   "value": "Uses grants (edited since confirmation)"},
    "retired_one": {"label": "Old", "owner": "HR", "type": "text", "status": "Retired", "value": "x"},
}


def _state():
    return {
        "business_units": {"versions": [
            {"v": 1, "hash": GEN.vhash(["CLIENT_BU", "CLIENT_HOUSING_BU"]), "value": ["CLIENT_BU", "CLIENT_HOUSING_BU"],
             "date": "2026-10-01", "confirmed_by": "GL"}]},
        "grants_use": {"versions": [
            {"v": 1, "hash": GEN.vhash("Uses grants"), "value": "Uses grants",
             "date": "2026-10-02", "confirmed_by": "Finance"}]},
    }


@pytest.fixture
def pair(tmp_path):
    (tmp_path / "f.yaml").write_text(yaml.safe_dump({"facts": FACTS}, sort_keys=False), encoding="utf-8")
    (tmp_path / "s.json").write_text(json.dumps(_state()), encoding="utf-8")
    gen = GEN.Facts(tmp_path / "f.yaml", tmp_path / "s.json")
    state = _state()
    views = {
        k: fl.FactView(
            key=k, owner=f["owner"], status=f["status"], value=f["value"],
            versions=tuple(fl.FactVersionView(v=x["v"], hash=x["hash"], value=x["value"],
                                              confirmed_by=x["confirmed_by"], date=x["date"])
                           for x in state.get(k, {}).get("versions", [])))
        for k, f in FACTS.items()
    }
    return gen, views


def test_vhash_matches_generator():
    for value in (["a", " b "], "text ", 5):
        assert fl.vhash(value) == GEN.vhash(value)


def test_placeholder_keys():
    text = "Use {{fact:business_units}} and {{fact:business_units}} and {{fact:accounting_calendar}}"
    assert fl.placeholder_keys(text) == ["accounting_calendar", "business_units"]


@pytest.mark.parametrize("keys", [
    ["business_units"], ["accounting_calendar"], ["grants_use"],
    ["grants_use", "business_units", "accounting_calendar"], [],
])
def test_stamp_matches_generator(pair, keys):
    gen, views = pair
    assert fl.stamp(views, keys) == gen.stamp(keys)


def test_stamp_labels(pair):
    _, views = pair
    stamp = fl.stamp(views, ["business_units", "accounting_calendar", "grants_use"])
    assert "business_units@v1#" in stamp
    assert "accounting_calendar@draft#" in stamp
    assert "grants_use@draft#" in stamp  # value changed after the last confirmation


def test_unknown_key_is_skipped_when_stamping(pair):
    _, views = pair
    assert fl.stamp(views, ["no_such_fact"]) == ""


@pytest.mark.parametrize("stamp", [
    "business_units@v1#00000000",                       # stale: hash differs from confirmed v1
    "business_units@draft#" + GEN.vhash(["CLIENT_BU", "CLIENT_HOUSING_BU"]),  # same hash as confirmed: fine
    "accounting_calendar@draft#deadbeef",               # never confirmed: never stale
    "grants_use@draft#00000000; business_units@v1#00000000",
    "garbage",
    "",
])
def test_stale_reasons_match_generator(pair, stamp):
    gen, views = pair
    assert fl.stale_reasons(views, stamp) == gen.stale_reasons(stamp)


def test_stale_reason_text_names_the_version_and_owner(pair):
    _, views = pair
    reasons = fl.stale_reasons(views, "business_units@draft#00000000")
    assert reasons == ["business_units confirmed as v1 by GL on 2026-10-01 (answer given against draft)"]


@pytest.mark.parametrize("key", list(FACTS))
@pytest.mark.parametrize("audience", ["business", "analyst"])
def test_display_matches_generator(pair, key, audience):
    gen, views = pair
    assert fl.display(views[key], audience) == gen.display(key, audience)
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_fact_logic.py -q`
Expected: FAIL (`ModuleNotFoundError: No module named 'server.services.generator_bridge'`).

- [ ] **Step 3: Implement**

`server/server/services/generator_bridge.py`:

```python
"""Load a local/generator/*.py module by file path under a unique module name.

local/generator/ is not a package and its modules have generic names, so it is never put on
sys.path from here; each module is loaded once per path and registered under a private name.
"""
import importlib.util
import sys
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parents[3]  # repo root in a checkout (see repo_root() in Task 14)
_CACHE: dict[str, object] = {}


def load_generator_module(root: Path, name: str):
    path = (Path(root) / "local" / "generator" / f"{name}.py").resolve()
    key = str(path)
    if key in _CACHE:
        return _CACHE[key]
    mod_name = f"erp_generator_{name}_{len(_CACHE)}"
    spec = importlib.util.spec_from_file_location(mod_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(mod_name, None)
        raise
    _CACHE[key] = module
    return module
```

`server/server/services/fact_logic.py`:

```python
"""Pure fact logic over DB-shaped views. vhash and PLACEHOLDER come from local/generator/facts.py;
stamp, stale-reason and display rules are reimplemented here and pinned by parity tests."""
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from .generator_bridge import DEFAULT_ROOT, load_generator_module

_STAMP_PART = re.compile(r"([a-z0-9_]+)@([^#]+)#([0-9a-f]{8})")


def _gen():
    return load_generator_module(DEFAULT_ROOT, "facts")


@dataclass(frozen=True)
class FactVersionView:
    v: int
    hash: str
    value: Any
    confirmed_by: str
    date: str  # ISO YYYY-MM-DD


@dataclass(frozen=True)
class FactView:
    key: str
    owner: str
    status: str
    value: Any
    versions: tuple[FactVersionView, ...] = ()

    @property
    def latest(self) -> FactVersionView | None:
        return self.versions[-1] if self.versions else None


def vhash(value) -> str:
    return _gen().vhash(value)


def norm(value):
    if isinstance(value, list):
        return [str(v).strip() for v in value]
    return str(value).strip()


def placeholder_keys(text: str) -> list[str]:
    return sorted(set(_gen().PLACEHOLDER.findall(text or "")))


def label(fact: FactView) -> str:
    last = fact.latest
    if fact.status == "Confirmed" and last and last.hash == vhash(fact.value):
        return f"v{last.v}"
    return "draft"


def stamp(facts: Mapping[str, FactView], keys: Iterable[str]) -> str:
    parts = []
    for k in sorted(keys):
        f = facts.get(k)
        if f is None:
            continue
        parts.append(f"{k}@{label(f)}#{vhash(f.value)}")
    return "; ".join(parts)


def stale_reasons(facts: Mapping[str, FactView], stamp_text: str) -> list[str]:
    out = []
    for part in filter(None, (s.strip() for s in (stamp_text or "").split(";"))):
        m = _STAMP_PART.fullmatch(part)
        if not m:
            out.append(f"unreadable stamp '{part}'")
            continue
        key, lab, h = m.groups()
        fact = facts.get(key)
        last = fact.latest if fact else None
        if last and last.hash != h:
            out.append(f"{key} confirmed as v{last.v} by {fact.owner} on {last.date} "
                       f"(answer given against {lab})")
    return out


def _fmt(value) -> str:
    return "; ".join(norm(value)) if isinstance(value, list) else norm(value)


def display(fact: FactView, audience: str) -> str:
    """business: latest CONFIRMED value, else a placeholder. analyst: current value with its status."""
    last = fact.latest
    if audience == "business":
        return _fmt(last.value) if last else f"[to be confirmed by {fact.owner}]"
    tag = f"v{last.v}" if (fact.status == "Confirmed" and last) else fact.status
    return f"{_fmt(fact.value)} ({tag})"
```

- [ ] **Step 4: Run to verify pass**

Run: `python -m pytest tests/test_fact_logic.py -q`
Expected: all pass. If a parity test fails, the pure function is wrong: fix it, never the test.

- [ ] **Step 5: Commit**

```bash
git add server/server/services/generator_bridge.py server/server/services/fact_logic.py server/tests/test_fact_logic.py
git commit -m "feat(server): fact stamp/stale/display logic with generator parity tests"
```

---

### Task 7: Facts and answers tables, `reads_facts`, migration 0003

**Files:**
- Create: `server/migrations/versions/0003_facts_answers.py`, `server/tests/factories.py`, `server/tests/test_facts_models.py`
- Modify: `server/server/db/models.py`, `server/server/services/catalog_sync.py`, `server/tests/conftest.py`, `server/tests/test_migrations.py` (table list)

**Interfaces:**
- Consumes: `placeholder_keys` (Task 6), `load_generator_module` (not needed here).
- Produces: models `Fact`, `FactVersion`, `FactOwnerAssignment`, `Answer`, `AnswerHistory`; `Question.reads_facts: list`, `Question.confirms_facts: list`; catalog sync fills both; test fixture `mem_db`; factories `add_question(db, qid="ZZZ-A-Q1", module="ZZ", reads=(), confirms=(), text="t", retired=False)` and `add_fact(db, key, *, owner="GL", status="Draft", value="x", type="text", versions=())` where `versions` is a sequence of `(value, date)` giving versions v1..vn.

- [ ] **Step 1: Write the failing tests and test helpers**

Append to `server/tests/conftest.py`:

```python
@pytest.fixture
def mem_db():
    """A plain in-memory SQLite session with the full schema (no app)."""
    from sqlalchemy.orm import Session

    from server.db import models  # noqa: F401
    from server.db.base import Base
    from server.db.session import make_engine

    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
```

`server/tests/factories.py`:

```python
from server.db.models import Fact, FactVersion, Question, QuestionnaireModule
from server.services.fact_logic import norm, vhash


def add_question(db, qid="ZZZ-A-Q1", module="ZZ", reads=(), confirms=(), text="t", retired=False):
    if db.get(QuestionnaireModule, module) is None:
        db.add(QuestionnaireModule(prefix=module, title="Test", version="v1"))
        db.flush()
    db.add(Question(id=qid, module_prefix=module, section="S", process_code="ZZZ-A", text=text,
                    note="", catalog_refs=[], reads_facts=list(reads),
                    confirms_facts=list(confirms), retired=retired))
    db.flush()


def add_fact(db, key, *, owner="GL", status="Draft", value="x", type="text", versions=()):
    db.add(Fact(key=key, label=key, owner=owner, type=type, status=status, value=value,
                source="", note="", confirmed_by="", confirmed_date=None))
    db.flush()
    for n, (val, day) in enumerate(versions, start=1):
        db.add(FactVersion(fact_key=key, v=n, hash=vhash(val), value=norm(val),
                           confirmed_by="t", date=day))
    db.flush()
```

`server/tests/test_facts_models.py`:

```python
import shutil
from datetime import date
from pathlib import Path

import pytest
import yaml
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from server.db.base import Base
from server.db.models import (Answer, AnswerHistory, Fact, FactOwnerAssignment, FactVersion,
                              Question, User)
from server.db.session import make_engine
from server.services.catalog_sync import sync_catalog

from .factories import add_fact, add_question

ROOT = Path(__file__).resolve().parents[2]


def test_question_reads_and_confirms_facts_roundtrip(mem_db):
    add_question(mem_db, reads=["business_units"], confirms=["accounting_calendar"])
    q = mem_db.get(Question, "ZZZ-A-Q1")
    assert q.reads_facts == ["business_units"] and q.confirms_facts == ["accounting_calendar"]


def test_fact_versions_are_unique_per_fact(mem_db):
    add_fact(mem_db, "k", versions=[("a", date(2026, 10, 1))])
    mem_db.add(FactVersion(fact_key="k", v=1, hash="deadbeef", value="a", confirmed_by="", date=date(2026, 10, 2)))
    with pytest.raises(IntegrityError):
        mem_db.flush()


def test_fact_check_constraints(mem_db):
    mem_db.add(Fact(key="bad", label="b", owner="GL", type="blob", status="Draft", value="x"))
    with pytest.raises(IntegrityError):
        mem_db.flush()
    mem_db.rollback()
    mem_db.add(Fact(key="bad2", label="b", owner="GL", type="text", status="Maybe", value="x"))
    with pytest.raises(IntegrityError):
        mem_db.flush()


def test_owner_assignment_and_answer_rows(mem_db):
    mem_db.add(User(username="ann", password_hash="h", role="editor"))
    mem_db.flush()
    uid = mem_db.scalar(select(User.id))
    mem_db.add(FactOwnerAssignment(user_id=uid, owner="GL"))
    add_question(mem_db)
    mem_db.add(Answer(question_id="ZZZ-A-Q1", answer="yes", evidence="", respondent="", answer_source="",
                      agrees_with_facts="", disagreement_detail="", carry_into_oracle="",
                      fact_versions_used="", facts_shown_stamp="", superseded_answer="",
                      version=1, updated_by="ann"))
    mem_db.add(AnswerHistory(question_id="ZZZ-A-Q1", version=1, changed_by="ann",
                             changes={"Answer": ["", "yes"]}))
    mem_db.commit()
    assert mem_db.get(Answer, "ZZZ-A-Q1").interview_date is None
    assert mem_db.get(FactOwnerAssignment, (uid, "GL")) is not None


def _tmp_root(tmp_path):
    shutil.copytree(ROOT / "local" / "generator", tmp_path / "local" / "generator",
                    ignore=shutil.ignore_patterns("__pycache__"))
    collected = tmp_path / "data" / "collected"
    (collected / "roles").mkdir(parents=True)
    shutil.copy(ROOT / "data" / "collected" / "roles" / "oracle_roles.yaml",
                collected / "roles" / "oracle_roles.yaml")
    (collected / "catalog").mkdir()
    (collected / "questionnaires").mkdir()
    return tmp_path


def test_sync_records_reads_facts_and_confirms_facts(mem_db, tmp_path):
    root = _tmp_root(tmp_path)
    (root / "data" / "collected" / "questionnaires" / "zz_questions.yaml").write_text(yaml.safe_dump({
        "prefix": "ZZ", "title": "Test", "version": "v1",
        "sections": [{"name": "S", "process": "ZZZ-A", "questions": [
            {"id": "ZZZ-A-Q1", "text": "Do you use {{fact:business_units}} and {{fact:accounting_calendar}}?",
             "confirms_facts": ["business_units"]},
            {"id": "ZZZ-A-Q2", "text": "No facts here"},
        ]}],
    }), encoding="utf-8")
    report = sync_catalog(mem_db, root)
    assert report.skipped == [] and report.questions == 2
    q1, q2 = mem_db.get(Question, "ZZZ-A-Q1"), mem_db.get(Question, "ZZZ-A-Q2")
    assert q1.reads_facts == ["accounting_calendar", "business_units"]
    assert q1.confirms_facts == ["business_units"]
    assert q2.reads_facts == [] and q2.confirms_facts == []
```

In `server/tests/test_migrations.py` change `test_upgrade_creates_hardening_tables` into a table check that also covers 0003 by appending:

```python
def test_upgrade_creates_facts_and_answers_tables(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'fa.db'}"
    monkeypatch.setenv("ERP_DATABASE_URL", url)
    command.upgrade(Config("alembic.ini"), "head")
    assert {"facts", "fact_versions", "fact_owner_assignments", "answers",
            "answer_history"} <= set(inspect(make_engine(url)).get_table_names())
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_facts_models.py tests/test_migrations.py -q`
Expected: FAIL (`ImportError: cannot import name 'Fact'`).

- [ ] **Step 3: Implement the models**

In `server/server/db/models.py` extend the imports with `Date`, `UniqueConstraint` (keep existing ones) and add to `Question`:

```python
    reads_facts: Mapped[list] = mapped_column(JSON, default=list)
    confirms_facts: Mapped[list] = mapped_column(JSON, default=list)
```

Append to `server/server/db/models.py`:

```python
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
```

The attribute named `date` inside `FactVersion` shadows the `date` type for annotations evaluated later in that class body; if SQLAlchemy cannot resolve the annotation, import the type as `from datetime import date as Date_` and annotate with `Mapped[Date_]` for those two columns. Run `python -c "from server.db import models"` to confirm the module imports before continuing.

- [ ] **Step 4: Update catalog sync**

In `server/server/services/catalog_sync.py` add `from .fact_logic import placeholder_keys` and, in the `db.merge(Question(...))` call inside `_sync_questionnaires`, add the two arguments:

```python
                reads_facts=placeholder_keys(qd.get("text") or ""),
                confirms_facts=list(qd.get("confirms_facts") or []),
```

- [ ] **Step 5: Write migration 0003**

`server/migrations/versions/0003_facts_answers.py`:

```python
"""facts, fact versions, owner assignments, answers, answer history

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("questions", sa.Column("reads_facts", sa.JSON(), nullable=False,
                                         server_default=sa.text("'[]'")))
    op.add_column("questions", sa.Column("confirms_facts", sa.JSON(), nullable=False,
                                         server_default=sa.text("'[]'")))
    op.create_table(
        "facts",
        sa.Column("key", sa.String(length=60), nullable=False),
        sa.Column("label", sa.String(length=200), nullable=False),
        sa.Column("owner", sa.String(length=60), nullable=False),
        sa.Column("type", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("confirmed_by", sa.String(length=200), nullable=False),
        sa.Column("confirmed_date", sa.Date(), nullable=True),
        sa.CheckConstraint("type IN ('list', 'text', 'yesno', 'number')", name="ck_facts_type"),
        sa.CheckConstraint("status IN ('Draft', 'Confirmed', 'Retired')", name="ck_facts_status"),
        sa.PrimaryKeyConstraint("key"),
    )
    op.create_index("ix_facts_owner", "facts", ["owner"])
    op.create_table(
        "fact_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("fact_key", sa.String(length=60), nullable=False),
        sa.Column("v", sa.Integer(), nullable=False),
        sa.Column("hash", sa.String(length=8), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("confirmed_by", sa.String(length=200), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["fact_key"], ["facts.key"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("fact_key", "v", name="uq_fact_versions_fact_key_v"),
    )
    op.create_index("ix_fact_versions_fact_key", "fact_versions", ["fact_key"])
    op.create_table(
        "fact_owner_assignments",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("owner", sa.String(length=60), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("user_id", "owner"),
    )
    op.create_table(
        "answers",
        sa.Column("question_id", sa.String(length=60), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False),
        sa.Column("respondent", sa.String(length=500), nullable=False),
        sa.Column("interview_date", sa.Date(), nullable=True),
        sa.Column("answer_source", sa.String(length=100), nullable=False),
        sa.Column("agrees_with_facts", sa.String(length=20), nullable=False),
        sa.Column("disagreement_detail", sa.Text(), nullable=False),
        sa.Column("carry_into_oracle", sa.String(length=40), nullable=False),
        sa.Column("fact_versions_used", sa.Text(), nullable=False),
        sa.Column("facts_shown_stamp", sa.Text(), nullable=False),
        sa.Column("superseded_answer", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_by", sa.String(length=100), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["question_id"], ["questions.id"]),
        sa.PrimaryKeyConstraint("question_id"),
    )
    op.create_table(
        "answer_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.String(length=60), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("changed_by", sa.String(length=100), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("changes", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["question_id"], ["questions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_answer_history_question_id", "answer_history", ["question_id"])


def downgrade() -> None:
    op.drop_index("ix_answer_history_question_id", table_name="answer_history")
    op.drop_table("answer_history")
    op.drop_table("answers")
    op.drop_table("fact_owner_assignments")
    op.drop_index("ix_fact_versions_fact_key", table_name="fact_versions")
    op.drop_table("fact_versions")
    op.drop_index("ix_facts_owner", table_name="facts")
    op.drop_table("facts")
    op.drop_column("questions", "confirms_facts")
    op.drop_column("questions", "reads_facts")
```

- [ ] **Step 6: Run to verify pass**

Run: `python -m pytest tests -q`
Expected: all pass, including `test_no_schema_drift_after_upgrade` from Task 5 (it now covers 0003; fix the migration, never the model, if it reports a diff).

- [ ] **Step 7: Commit**

```bash
git add server/server/db/models.py server/server/services/catalog_sync.py server/migrations/versions/0003_facts_answers.py server/tests/conftest.py server/tests/factories.py server/tests/test_facts_models.py server/tests/test_migrations.py
git commit -m "feat(server): facts, versions, answers tables and reads_facts; migration 0003"
```

---

### Task 8: Answer rules and answers service

> **Status:** implemented and committed (849a4b7) at the old paths. Review found an Important gap (concurrent saves), fixed by Task 15.

**Files:**
- Create: `server/server/services/fact_store.py`, `server/server/services/answer_rules.py`, `server/server/services/answers.py`, `server/tests/test_answer_rules.py`, `server/tests/test_answers_service.py`

**Interfaces:**
- Consumes: `fact_logic` (Task 6), models (Task 7), `record(commit=False)`, `utcnow`.
- Produces:
  - `fact_store.load_fact_views(db) -> dict[str, FactView]`
  - `answer_rules`: `FIELDS: dict[str, tuple[str | None, int]]` (form field name -> (Answer attribute or None for Re-stamp?, max length)), `CHOICES: dict[str, set[str]]`, `ATTR_TO_FIELD: dict[str, str]`, `class AnswerValidationError(ValueError)`, `validate_updates(updates) -> tuple[dict[str, object], bool]` (attribute -> value, restamp flag)
  - `answers`: exceptions `AnswerNotFound(LookupError)`, `AnswerRetired(ValueError)`, `VersionConflict(Exception)` with `.current: int`; `save_answer(db, actor: str, question_id: str, updates: dict, expected_version: int) -> dict`; `answer_view(question, row, facts) -> dict`; `list_answers(db, module: str) -> list[dict]`; `get_answer(db, question_id: str) -> dict` (view plus `history`).
  - View dict keys: `question_id, module, section, text, reads_facts, version, status, stale_reason, fields, updated_by, updated_at`. `fields` is keyed by the form field names (Answer, Evidence / Interview Notes, Respondent, Interview Date, Answer Source, Agrees with Fact(s)?, Disagreement Detail, Carry into Oracle?) with `""` for empty and ISO text for the date; plus `fact_versions_used` and `superseded_answer` at the top level.

- [ ] **Step 1: Write the failing tests**

`server/tests/test_answer_rules.py`:

```python
import sys
from pathlib import Path

import pytest

from server.services.answer_rules import (ATTR_TO_FIELD, CHOICES, FIELDS, AnswerValidationError,
                                          validate_updates)

sys.path.insert(0, str(Path(__file__).resolve().parent))  # server/tests/ holds viewer_import.py
from viewer_import import load_viewer_server  # noqa: E402


def test_rules_match_the_viewer():
    viewer = load_viewer_server()
    limits = {name: limit for name, (_attr, limit) in FIELDS.items()}
    assert limits == dict(viewer.ANSWER_FIELDS)
    assert {k: set(v) for k, v in CHOICES.items()} == {k: set(v) for k, v in viewer.ANSWER_CHOICES.items()}


def test_enums_match_the_generator_lists():
    import answers  # local/generator/answers.py; on sys.path once local/viewer/server.py has been imported

    load_viewer_server()
    for field, allowed in answers.LISTS.items():
        assert CHOICES[field] - {""} == set(allowed)


def test_valid_updates_map_to_attributes():
    values, restamp = validate_updates({"Answer": "yes", "Interview Date": "2026-10-06",
                                        "Answer Source": "BA", "Re-stamp?": "Yes"})
    assert values["answer"] == "yes"
    assert str(values["interview_date"]) == "2026-10-06"
    assert values["answer_source"] == "BA" and restamp is True
    assert "Re-stamp?" not in ATTR_TO_FIELD.values()


def test_empty_string_clears_a_field():
    values, _ = validate_updates({"Interview Date": "", "Respondent": ""})
    assert values == {"interview_date": None, "respondent": ""}


@pytest.mark.parametrize("updates, message", [
    ({}, "at least one"),
    ("nope", "at least one"),
    ({"Answer Status": "x"}, "Unsupported answer fields"),
    ({"Answer": 5}, "must be text"),
    ({"Answer": "x" * 50001}, "50000 character limit"),
    ({"Interview Date": "06/10/2026"}, "YYYY-MM-DD"),
    ({"Answer Source": "Robot"}, "unsupported value"),
    ({"Agrees with Fact(s)?": "Maybe"}, "unsupported value"),
    ({"Carry into Oracle?": "Sure"}, "unsupported value"),
    ({"Re-stamp?": "No"}, "unsupported value"),
])
def test_invalid_updates_are_rejected(updates, message):
    with pytest.raises(AnswerValidationError, match=message):
        validate_updates(updates)
```

`server/tests/test_answers_service.py`:

```python
from datetime import date

import pytest
from sqlalchemy import select

from server.db.models import Answer, AnswerHistory, AuditLog, Fact, FactVersion
from server.services.answers import (AnswerNotFound, AnswerRetired, VersionConflict, get_answer,
                                     list_answers, save_answer)
from server.services.fact_logic import norm, vhash

from .factories import add_fact, add_question

D1, D2 = date(2026, 10, 1), date(2026, 10, 3)


def _seed(db, *, fact_status="Draft", versions=()):
    add_fact(db, "business_units", value=["CLIENT_BU", "CLIENT_HOUSING_BU"], status=fact_status, type="list",
             versions=versions)
    add_question(db, "ZZZ-A-Q1", reads=["business_units"])
    add_question(db, "ZZZ-A-Q2")
    db.commit()


def test_unanswered_question_has_version_zero(mem_db):
    _seed(mem_db)
    view = get_answer(mem_db, "ZZZ-A-Q1")
    assert view["version"] == 0 and view["status"] == "Unanswered"
    assert view["fields"]["Answer"] == "" and view["history"] == []


def test_first_save_stamps_the_facts_shown(mem_db):
    _seed(mem_db)
    view = save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes", "Respondent": "Bob"}, 0)
    assert view["version"] == 1 and view["status"] == "Captured"
    row = mem_db.get(Answer, "ZZZ-A-Q1")
    assert row.fact_versions_used == f"business_units@draft#{vhash(['CLIENT_BU', 'CLIENT_HOUSING_BU'])}"
    assert row.facts_shown_stamp == row.fact_versions_used
    assert row.updated_by == "ann"


def test_editing_a_draft_fact_does_not_make_answers_stale(mem_db):
    _seed(mem_db)
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    mem_db.get(Fact, "business_units").value = ["CLIENT_BU", "NEW"]
    mem_db.commit()
    assert get_answer(mem_db, "ZZZ-A-Q1")["status"] == "Captured"


def test_confirming_the_same_value_does_not_make_answers_stale(mem_db):
    _seed(mem_db)
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    fact = mem_db.get(Fact, "business_units")
    fact.status = "Confirmed"
    mem_db.add(FactVersion(fact_key="business_units", v=1, hash=vhash(fact.value),
                           value=norm(fact.value), confirmed_by="GL", date=D2))
    mem_db.commit()
    assert get_answer(mem_db, "ZZZ-A-Q1")["status"] == "Captured"


def test_confirming_a_changed_value_makes_only_dependent_answers_stale(mem_db):
    _seed(mem_db, fact_status="Confirmed", versions=[(["CLIENT_BU", "CLIENT_HOUSING_BU"], D1)])
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    save_answer(mem_db, "ann", "ZZZ-A-Q2", {"Answer": "Yes"}, 0)
    fact = mem_db.get(Fact, "business_units")
    fact.value = ["CLIENT_BU", "CLIENT_HOUSING_BU", "RMRCH"]
    mem_db.add(FactVersion(fact_key="business_units", v=2, hash=vhash(fact.value),
                           value=norm(fact.value), confirmed_by="GL", date=D2))
    mem_db.commit()
    stale = get_answer(mem_db, "ZZZ-A-Q1")
    assert stale["status"] == "Stale"
    assert "business_units confirmed as v2" in stale["stale_reason"]
    assert get_answer(mem_db, "ZZZ-A-Q2")["status"] == "Captured"  # reads no facts: never stale


def test_restamp_clears_stale_and_flag_is_not_stored(mem_db):
    _seed(mem_db, fact_status="Confirmed", versions=[(["CLIENT_BU", "CLIENT_HOUSING_BU"], D1)])
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    fact = mem_db.get(Fact, "business_units")
    fact.value = ["CLIENT_BU"]
    mem_db.add(FactVersion(fact_key="business_units", v=2, hash=vhash(fact.value),
                           value=norm(fact.value), confirmed_by="GL", date=D2))
    mem_db.commit()
    assert get_answer(mem_db, "ZZZ-A-Q1")["status"] == "Stale"
    view = save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Re-stamp?": "Yes"}, 1)
    assert view["status"] == "Captured" and view["version"] == 2
    assert "Re-stamp?" not in view["fields"]


def test_version_conflict(mem_db):
    _seed(mem_db)
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    with pytest.raises(VersionConflict) as err:
        save_answer(mem_db, "bob", "ZZZ-A-Q1", {"Answer": "No"}, 0)
    assert err.value.current == 1
    assert mem_db.get(Answer, "ZZZ-A-Q1").answer == "Yes"


def test_history_records_old_and_new_values(mem_db):
    _seed(mem_db)
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    save_answer(mem_db, "bob", "ZZZ-A-Q1", {"Answer": "No", "Interview Date": "2026-10-06"}, 1)
    history = get_answer(mem_db, "ZZZ-A-Q1")["history"]
    assert [h["version"] for h in history] == [2, 1]
    assert history[0]["changed_by"] == "bob"
    assert history[0]["changes"]["Answer"] == ["Yes", "No"]
    assert history[0]["changes"]["Interview Date"] == ["", "2026-10-06"]


def test_saving_nothing_new_does_not_bump_the_version(mem_db):
    _seed(mem_db)
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    view = save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 1)
    assert view["version"] == 1
    assert len(list(mem_db.scalars(select(AnswerHistory)))) == 1


def test_empty_first_save_creates_no_row(mem_db):
    _seed(mem_db)
    view = save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Respondent": ""}, 0)
    assert view["version"] == 0 and mem_db.get(Answer, "ZZZ-A-Q1") is None


def test_unknown_and_retired_questions(mem_db):
    _seed(mem_db)
    add_question(mem_db, "ZZZ-A-Q9", retired=True)
    mem_db.commit()
    with pytest.raises(AnswerNotFound):
        save_answer(mem_db, "ann", "NOPE-Q1", {"Answer": "x"}, 0)
    with pytest.raises(AnswerRetired):
        save_answer(mem_db, "ann", "ZZZ-A-Q9", {"Answer": "x"}, 0)


def test_save_writes_answer_history_and_audit_atomically(mem_db, monkeypatch):
    _seed(mem_db)

    def boom(*args, **kwargs):
        raise RuntimeError("audit down")

    monkeypatch.setattr("server.services.answers.record", boom)
    with pytest.raises(RuntimeError):
        save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    mem_db.rollback()
    assert mem_db.get(Answer, "ZZZ-A-Q1") is None
    assert list(mem_db.scalars(select(AnswerHistory))) == []
    assert list(mem_db.scalars(select(AuditLog))) == []


def test_successful_save_writes_one_audit_row(mem_db):
    _seed(mem_db)
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    rows = list(mem_db.scalars(select(AuditLog)))
    assert [(r.actor, r.action) for r in rows] == [("ann", "answer_saved")]


def test_list_answers_returns_every_active_question_with_status(mem_db):
    _seed(mem_db)
    add_question(mem_db, "ZZZ-A-Q9", retired=True)
    mem_db.commit()
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    rows = list_answers(mem_db, "ZZ")
    assert [(r["question_id"], r["status"]) for r in rows] == [
        ("ZZZ-A-Q1", "Captured"), ("ZZZ-A-Q2", "Unanswered")]
    assert list_answers(mem_db, "NOPE") == []
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_answer_rules.py tests/test_answers_service.py -q`
Expected: FAIL (`ModuleNotFoundError: No module named 'server.services.answer_rules'`).

- [ ] **Step 3: Implement**

If `viewer.ANSWER_FIELDS` / `ANSWER_CHOICES` have a different shape from the dict-of-limits / dict-of-sets assumed in `test_rules_match_the_viewer` (open `local/viewer/server.py` lines 52-68 to check), adapt only the comparison in that test, not the rules.

`server/server/services/fact_store.py`:

```python
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import Fact, FactVersion
from .fact_logic import FactVersionView, FactView


def load_fact_views(db: Session) -> dict[str, FactView]:
    versions = defaultdict(list)
    for x in db.scalars(select(FactVersion).order_by(FactVersion.fact_key, FactVersion.v)):
        versions[x.fact_key].append(FactVersionView(
            v=x.v, hash=x.hash, value=x.value, confirmed_by=x.confirmed_by, date=x.date.isoformat()))
    return {
        f.key: FactView(key=f.key, owner=f.owner, status=f.status, value=f.value,
                        versions=tuple(versions.get(f.key, ())))
        for f in db.scalars(select(Fact))
    }
```

`server/server/services/answer_rules.py`:

```python
"""Answer field whitelist, limits and enums: identical to local/viewer/server.py save_answer."""
from datetime import date

FIELDS: dict[str, tuple[str | None, int]] = {
    "Answer": ("answer", 50000),
    "Evidence / Interview Notes": ("evidence", 50000),
    "Respondent": ("respondent", 500),
    "Interview Date": ("interview_date", 10),
    "Answer Source": ("answer_source", 100),
    "Agrees with Fact(s)?": ("agrees_with_facts", 20),
    "Disagreement Detail": ("disagreement_detail", 50000),
    "Carry into Oracle?": ("carry_into_oracle", 40),
    "Re-stamp?": (None, 3),
}
CHOICES: dict[str, set[str]] = {
    "Answer Source": {"", "BA", "AI-assisted (BA reviewed)", "AI-conducted (respondent confirmed)"},
    "Agrees with Fact(s)?": {"", "Yes", "No", "Partly", "n/a"},
    "Carry into Oracle?": {"", "Yes - as is", "Yes - changed", "No - interim only", "Undecided"},
    "Re-stamp?": {"", "Yes"},
}
ATTR_TO_FIELD = {attr: name for name, (attr, _limit) in FIELDS.items() if attr}


class AnswerValidationError(ValueError):
    pass


def validate_updates(updates) -> tuple[dict[str, object], bool]:
    """Returns ({attribute: value}, restamp_requested). Empty strings clear a field."""
    if not isinstance(updates, dict) or not updates:
        raise AnswerValidationError("Provide at least one answer field to save.")
    unknown = sorted(set(updates) - set(FIELDS))
    if unknown:
        raise AnswerValidationError(f"Unsupported answer fields: {', '.join(unknown)}.")
    values: dict[str, object] = {}
    restamp = False
    for name, raw in updates.items():
        attr, limit = FIELDS[name]
        if not isinstance(raw, str):
            raise AnswerValidationError(f"{name} must be text.")
        if len(raw) > limit:
            raise AnswerValidationError(f"{name} exceeds the {limit} character limit.")
        parsed_date = None
        if name == "Interview Date" and raw:
            try:
                parsed_date = date.fromisoformat(raw)
            except ValueError:
                raise AnswerValidationError("Interview Date must use YYYY-MM-DD format.") from None
        if name in CHOICES and raw not in CHOICES[name]:
            raise AnswerValidationError(f"{name} has an unsupported value.")
        if name == "Re-stamp?":
            restamp = raw == "Yes"
        elif name == "Interview Date":
            values[attr] = parsed_date
        else:
            values[attr] = raw
    return values, restamp
```

`server/server/services/answers.py`:

```python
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
```

- [ ] **Step 4: Run to verify pass**

Run: `python -m pytest tests/test_answer_rules.py tests/test_answers_service.py -q`
Expected: all pass. The `Interview Date` history assertion expects `["", "2026-10-06"]`; the status-parity tests are the contract with the generator.

- [ ] **Step 5: Commit**

```bash
git add server/server/services/fact_store.py server/server/services/answer_rules.py server/server/services/answers.py server/tests/test_answer_rules.py server/tests/test_answers_service.py
git commit -m "feat(server): answer validation, optimistic locking and live status"
```

---

### Task 14: Align code, CI and docs with the new layout

**Files:**
- Create: `server/tests/test_repo_root.py`, `data/uploaded/.gitkeep`
- Modify: `server/server/services/generator_bridge.py`, `server/server/services/fact_logic.py`, `.github/workflows/ci.yml`, `server/pyproject.toml`, `server/server/services/answer_rules.py`, `server/server/services/catalog_sync.py`, `server/tests/test_answer_rules.py`, `server/docs/superpowers/specs/2026-10-07-server-migration-overview.md`, `server/docs/superpowers/specs/2026-10-07-answers-facts-backend-design.md`

**Interfaces:**
- Produces: `generator_bridge.repo_root(environ=None) -> Path`: `ERP_REPO_ROOT` when set, else `DEFAULT_ROOT`. `fact_logic` resolves the generator through it.

**Why:** in the image the package sits at `/app/server/services/generator_bridge.py`, so `DEFAULT_ROOT` (`parents[3]`, correct in a checkout) resolves to `/` and `/local/generator` does not exist; only `Settings.repo_root` is overridden by `ERP_REPO_ROOT=/app`. The first call into `fact_logic` (every answer status computation) would fail inside the container. CI also still points at the old layout.

- [ ] **Step 1: Write the failing tests**

`server/tests/test_repo_root.py`:

```python
import os
import shutil
import subprocess
import sys
from pathlib import Path

from server.services import fact_logic, generator_bridge

ROOT = Path(__file__).resolve().parents[2]


def test_repo_root_defaults_to_the_checkout():
    assert generator_bridge.repo_root({}) == ROOT


def test_repo_root_prefers_erp_repo_root(tmp_path):
    assert generator_bridge.repo_root({"ERP_REPO_ROOT": str(tmp_path)}) == tmp_path


def test_fact_logic_uses_the_configured_root(tmp_path, monkeypatch):
    gen = tmp_path / "local" / "generator"
    gen.mkdir(parents=True)
    shutil.copy(ROOT / "local" / "generator" / "facts.py", gen / "facts.py")
    monkeypatch.setenv("ERP_REPO_ROOT", str(tmp_path))
    assert Path(fact_logic._gen().__file__).resolve() == (gen / "facts.py").resolve()


def test_fact_logic_works_in_the_image_layout(tmp_path):
    """The container copies the package to /app/server and the generator to /app/local/generator."""
    app = tmp_path / "app"
    ignore = shutil.ignore_patterns("__pycache__")
    shutil.copytree(ROOT / "server" / "server", app / "server", ignore=ignore)
    shutil.copytree(ROOT / "local" / "generator", app / "local" / "generator", ignore=ignore)
    code = "from server.services import fact_logic; print(fact_logic.vhash('x'))"
    without = {k: v for k, v in os.environ.items() if k != "ERP_REPO_ROOT"}
    bad = subprocess.run([sys.executable, "-c", code], cwd=app, capture_output=True, text=True, env=without)
    assert bad.returncode != 0  # DEFAULT_ROOT lands outside the image: the bug this task fixes
    ok = subprocess.run([sys.executable, "-c", code], cwd=app, capture_output=True, text=True,
                        env={**without, "ERP_REPO_ROOT": str(app)})
    assert ok.returncode == 0, ok.stderr
    assert ok.stdout.strip() == fact_logic.vhash("x")
```

- [ ] **Step 2: Run to verify failure**

Run (from `server/`): `python -m pytest tests/test_repo_root.py -q`
Expected: FAIL (`AttributeError: module 'server.services.generator_bridge' has no attribute 'repo_root'`; the image-layout test fails on its `ok` run).

- [ ] **Step 3: Implement**

In `server/server/services/generator_bridge.py` add `import os` to the imports and, after `DEFAULT_ROOT = ...`:

```python
def repo_root(environ=None) -> Path:
    """The repository root: ERP_REPO_ROOT when set (the container sets /app), else DEFAULT_ROOT."""
    environ = os.environ if environ is None else environ
    value = environ.get("ERP_REPO_ROOT")
    return Path(value) if value else DEFAULT_ROOT
```

In `server/server/services/fact_logic.py` change the import to `from .generator_bridge import load_generator_module, repo_root` and `_gen()` to:

```python
def _gen():
    return load_generator_module(repo_root(), "facts")
```

- [ ] **Step 4: Fix CI**

`.github/workflows/ci.yml` (full replacement):

```yaml
name: ci
on: [push, pull_request]
jobs:
  server:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: server
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: python -m pip install -e ".[dev]"
      - run: python -m pytest tests -q
```

The suite reads `data/collected/catalog/glg.yaml`, `data/collected/roles/oracle_roles.yaml` and `data/collected/questionnaires/gl_questions.yaml`, so those must be tracked (Prerequisite P0).

- [ ] **Step 5: Update stale comments, docstrings and docs (no behaviour change)**

| File | Replace | With |
|---|---|---|
| `server/pyproject.toml` | `# generator/ imports these` | `# local/generator/ imports these` |
| `server/tests/test_answer_rules.py` | comment `# generator/answers.py` and `tests/ for viewer_import` | `# local/generator/answers.py` and `server/tests/ holds viewer_import.py` |
| `server/server/services/answer_rules.py` | `viewer/server.py` in the module docstring | `local/viewer/server.py` |
| `server/server/services/fact_logic.py` | `generator/facts.py` in the module docstring | `local/generator/facts.py` |
| `server/server/services/generator_bridge.py` | `generator/ is not a package` | `local/generator/ is not a package` |
| `server/server/services/catalog_sync.py` | `generator/rexflow.py` and `generator/render_questionnaire.py` in the docstring | the `local/generator/...` paths |

In `server/docs/superpowers/specs/2026-10-07-server-migration-overview.md`: the link `../plans/2026-10-07-server-foundation.md` points at a file that is not in the repository (remove the link and say the Phase 1 plan was not preserved); the link `../../../AI_BACKLOG.md` becomes `../../../../docs/AI_BACKLOG.md`; the current-state paths `answers/`, `facts/shared_facts.yaml`, `viewer/server.py` and `viewer/process_flags.yaml` in sections 1, 4 and 5 become `data/collected/answers/`, `data/collected/facts/shared_facts.yaml`, `local/viewer/server.py` and `local/viewer/process_flags.yaml`; `uploads/inbox/` becomes `data/uploaded/inbox/`.

In `server/docs/superpowers/specs/2026-10-07-answers-facts-backend-design.md`: `viewer/server.py` becomes `local/viewer/server.py`; `generator/` becomes `local/generator/`; the CLI defaults `facts/shared_facts.yaml`, `facts/.fact_state.json` and `[--dir answers]` become `data/collected/facts/...` and `data/collected/answers`; the testing section's `tests/test_discovery.py` and `tests/test_viewer_answers.py` become `local/tests/test_discovery.py` and `local/tests/test_viewer_answers.py`, and its run command becomes `python -m pytest tests -q` from `server/`.

Create the empty file `data/uploaded/.gitkeep` (the `.gitignore` allows it).

- [ ] **Step 6: Verify**

Run (from `server/`): `python -m pytest tests/test_repo_root.py -q` then `python -m pytest tests -q`
Expected: all pass.
Run (from the repo root): `python -c "import yaml; print(yaml.safe_load(open('.github/workflows/ci.yml'))['jobs']['server']['defaults'])"` prints the `working-directory`; `python -m pytest local/tests --co -q` collects without errors (report the count; do not run the long suite).

- [ ] **Step 7: Commit**

```bash
git add server/server/services/generator_bridge.py server/server/services/fact_logic.py server/tests/test_repo_root.py .github/workflows/ci.yml server/pyproject.toml server/server/services/answer_rules.py server/server/services/catalog_sync.py server/tests/test_answer_rules.py server/docs/superpowers/specs/2026-10-07-server-migration-overview.md server/docs/superpowers/specs/2026-10-07-answers-facts-backend-design.md data/uploaded/.gitkeep
git commit -m "fix(server): resolve the generator through ERP_REPO_ROOT; point CI and docs at the new layout"
```

---

### Task 15: Turn concurrent answer saves into version conflicts

**Files:**
- Modify: `server/server/db/models.py`, `server/server/services/answers.py`, `server/tests/test_answers_service.py`

**Interfaces:**
- Consumes: `save_answer`, `VersionConflict` (Task 8).
- Produces: no new names. `save_answer` raises `VersionConflict(current)` when another writer got there first (a duplicate first save or a stale update) instead of a 500 or a silent overwrite.

**Why (review of Task 8, spec 6.2):** two writers can both read version N and both write N+1. Two first saves of the same question end in an unhandled `IntegrityError` (500); two saves of an existing row silently overwrite each other.

- [ ] **Step 1: Write the failing tests**

Add to `server/tests/test_answers_service.py` (adjust imports as needed: `from sqlalchemy import insert, update`, `from sqlalchemy.orm import Session`, `from server.db.base import Base`, `from server.db.session import make_engine`, `from server.db.timeutil import utcnow`, `import server.services.answers as svc`). The competing writer must be a SECOND session on a file database, because a write made through the same session would be rolled back together with the loser:

```python
def _two_sessions(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'race.db'}")
    Base.metadata.create_all(engine)
    return engine, Session(engine), Session(engine)


def _answer_row(**overrides):
    row = dict(question_id="ZZZ-A-Q1", answer="theirs", evidence="", respondent="", answer_source="",
               agrees_with_facts="", disagreement_detail="", carry_into_oracle="", fact_versions_used="",
               facts_shown_stamp="", superseded_answer="", version=1, updated_by="bob", updated_at=utcnow())
    return {**row, **overrides}


def test_concurrent_first_save_is_a_conflict_not_a_500(tmp_path, monkeypatch):
    engine, a, b = _two_sessions(tmp_path)
    _seed(a)
    real = svc.record

    def other_writer_first(*args, **kwargs):
        b.execute(insert(Answer.__table__).values(**_answer_row()))
        b.commit()
        return real(*args, **kwargs)

    monkeypatch.setattr(svc, "record", other_writer_first)
    with pytest.raises(VersionConflict) as err:
        save_answer(a, "ann", "ZZZ-A-Q1", {"Answer": "mine"}, 0)
    assert err.value.current == 1
    with Session(engine) as c:
        assert c.get(Answer, "ZZZ-A-Q1").answer == "theirs"
        assert list(c.scalars(select(AnswerHistory))) == []
        assert [r.action for r in c.scalars(select(AuditLog))] == []


def test_concurrent_update_is_a_conflict_not_a_lost_update(tmp_path, monkeypatch):
    engine, a, b = _two_sessions(tmp_path)
    _seed(a)
    save_answer(a, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    real = svc.record

    def other_writer_first(*args, **kwargs):
        b.execute(update(Answer.__table__).where(Answer.__table__.c.question_id == "ZZZ-A-Q1")
                  .values(version=2, answer="theirs"))
        b.commit()
        return real(*args, **kwargs)

    monkeypatch.setattr(svc, "record", other_writer_first)
    with pytest.raises(VersionConflict) as err:
        save_answer(a, "ann", "ZZZ-A-Q1", {"Answer": "No"}, 1)
    assert err.value.current == 2
    with Session(engine) as c:
        assert c.get(Answer, "ZZZ-A-Q1").answer == "theirs"


def test_first_save_with_empty_answer_on_fact_question_sets_no_stamp(mem_db):
    _seed(mem_db)
    view = save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Respondent": "Bob"}, 0)
    assert view["status"] == "Unanswered"
    assert mem_db.get(Answer, "ZZZ-A-Q1").fact_versions_used == ""


def test_first_save_with_restamp_sets_the_stamp(mem_db):
    _seed(mem_db)
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes", "Re-stamp?": "Yes"}, 0)
    assert mem_db.get(Answer, "ZZZ-A-Q1").fact_versions_used.startswith("business_units@")
```

The monkeypatch of `svc.record` runs the competing commit right before `save_answer`'s own commit; `_seed` and the imports for `select`, `AnswerHistory`, `AuditLog` already exist in that file. The last two tests are coverage the review asked for and may already pass.

- [ ] **Step 2: Run to verify failure**

Run (from `server/`): `python -m pytest tests/test_answers_service.py -q`
Expected: the two concurrency tests FAIL (the first with an `IntegrityError`, the second because no conflict is raised).

- [ ] **Step 3: Implement**

In `server/server/db/models.py`, class `Answer`: make `version` the optimistic-lock column with a manually managed value, by adding after the column definitions:

```python
    __mapper_args__ = {"version_id_col": version, "version_id_generator": False}
```

(`version` is the class attribute already defined as `mapped_column(Integer, default=1)`; with `version_id_generator=False` the ORM does not bump it, `save_answer` keeps assigning `row.version = current + 1`, and every UPDATE gets `WHERE version = <old>`, raising `sqlalchemy.orm.exc.StaleDataError` when no row matches.) No migration is needed; `test_no_schema_drift_after_upgrade` must still pass.

In `server/server/services/answers.py` add `from sqlalchemy.exc import IntegrityError` and `from sqlalchemy.orm.exc import StaleDataError`, and replace the final `db.commit()` of `save_answer` with:

```python
    try:
        db.commit()
    except (IntegrityError, StaleDataError):
        db.rollback()
        current = db.scalar(select(Answer.version).where(Answer.question_id == question_id)) or 0
        raise VersionConflict(current) from None
```

- [ ] **Step 4: Run to verify pass**

Run (from `server/`): `python -m pytest tests/test_answers_service.py tests/test_migrations.py -q` then `python -m pytest tests -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add server/server/db/models.py server/server/services/answers.py server/tests/test_answers_service.py
git commit -m "fix(server): turn concurrent answer saves into version conflicts"
```

---

### Task 9: Facts service and owner assignments

**Files:**
- Create: `server/server/services/facts.py`, `server/tests/test_facts_service.py`
- Modify: `server/server/services/fact_store.py` (add `fact_dict`)

**Interfaces:**
- Consumes: `fact_logic`, models, `record`.
- Produces:
  - exceptions `FactNotFound(LookupError)`, `FactForbidden(PermissionError)`, `FactInvalid(ValueError)`, `FactConflict(ValueError)`
  - `can_edit(db, user: User, fact: Fact) -> bool` (admin always; editor only with a `fact_owner_assignments` row for `fact.owner`; viewer never)
  - `create_fact(db, user, *, key, label, owner, type, value, source="", note="") -> dict` (admin only)
  - `update_fact(db, user, key, changes: dict) -> dict` (`changes` keys: `label`, `value`, `source`, `note`)
  - `confirm_fact(db, user, key, today: date | None = None) -> dict`, `retire_fact(db, user, key) -> dict`
  - `list_facts(db, owner: str | None = None) -> list[dict]`, `get_fact(db, key) -> dict`
  - `set_owners(db, admin: User, username: str, owners: list[str]) -> list[str]`
  - `fact_store.fact_dict(fact, versions) -> dict` with keys `key, label, owner, type, status, value, source, note, confirmed_by, confirmed_date, stamp_label, versions` (each version `{v, hash, value, confirmed_by, date}`).

- [ ] **Step 1: Write the failing tests**

`server/tests/test_facts_service.py`:

```python
from datetime import date

import pytest
from sqlalchemy import select

from server.db.models import AuditLog, Fact, FactOwnerAssignment, FactVersion, User
from server.services.facts import (FactConflict, FactForbidden, FactInvalid, FactNotFound,
                                   can_edit, confirm_fact, create_fact, get_fact, list_facts,
                                   retire_fact, set_owners, update_fact)

TODAY = date(2026, 10, 7)


def _user(db, name, role):
    u = User(username=name, password_hash="h", role=role)
    db.add(u)
    db.flush()
    return u


@pytest.fixture
def people(mem_db):
    admin, gl, hr, viewer = (_user(mem_db, "root", "admin"), _user(mem_db, "gl_ed", "editor"),
                             _user(mem_db, "hr_ed", "editor"), _user(mem_db, "vi", "viewer"))
    mem_db.add_all([FactOwnerAssignment(user_id=gl.id, owner="GL"),
                    FactOwnerAssignment(user_id=hr.id, owner="HR")])
    mem_db.commit()
    return admin, gl, hr, viewer


def _make(db, admin, key="business_units", owner="GL", type="list", value=("CLIENT_BU", "CLIENT_HOUSING_BU")):
    return create_fact(db, admin, key=key, label=key, owner=owner, type=type, value=list(value) if type == "list" else value)


def test_create_is_admin_only_and_starts_as_draft(mem_db, people):
    admin, gl, _hr, _vi = people
    fact = _make(mem_db, admin)
    assert fact["status"] == "Draft" and fact["versions"] == []
    with pytest.raises(FactForbidden):
        _make(mem_db, gl, key="other")


def test_create_validates_key_type_and_value(mem_db, people):
    admin = people[0]
    with pytest.raises(FactInvalid):
        create_fact(mem_db, admin, key="Bad Key", label="x", owner="GL", type="text", value="v")
    with pytest.raises(FactInvalid):
        create_fact(mem_db, admin, key="k1", label="x", owner="GL", type="blob", value="v")
    with pytest.raises(FactInvalid):
        create_fact(mem_db, admin, key="k2", label="x", owner="GL", type="list", value="not a list")
    with pytest.raises(FactInvalid):
        create_fact(mem_db, admin, key="k3", label="x", owner="", type="text", value="v")


def test_duplicate_key_conflicts(mem_db, people):
    admin = people[0]
    _make(mem_db, admin)
    with pytest.raises(FactConflict):
        _make(mem_db, admin)


def test_authority_matrix(mem_db, people):
    admin, gl, hr, viewer = people
    _make(mem_db, admin)
    fact = mem_db.get(Fact, "business_units")
    assert can_edit(mem_db, admin, fact)
    assert can_edit(mem_db, gl, fact)
    assert not can_edit(mem_db, hr, fact)
    assert not can_edit(mem_db, viewer, fact)
    with pytest.raises(FactForbidden):
        update_fact(mem_db, hr, "business_units", {"note": "mine now"})
    with pytest.raises(FactForbidden):
        confirm_fact(mem_db, viewer, "business_units", today=TODAY)
    assert update_fact(mem_db, gl, "business_units", {"note": "ok"})["note"] == "ok"


def test_unknown_fact(mem_db, people):
    with pytest.raises(FactNotFound):
        get_fact(mem_db, "nope")
    with pytest.raises(FactNotFound):
        confirm_fact(mem_db, people[0], "nope", today=TODAY)


def test_confirm_creates_v1_and_records_who_and_when(mem_db, people):
    admin, gl, _hr, _vi = people
    _make(mem_db, admin)
    fact = confirm_fact(mem_db, gl, "business_units", today=TODAY)
    assert fact["status"] == "Confirmed" and fact["confirmed_by"] == "gl_ed"
    assert fact["confirmed_date"] == "2026-10-07"
    assert [(v["v"], v["confirmed_by"], v["date"]) for v in fact["versions"]] == [(1, "gl_ed", "2026-10-07")]
    assert fact["stamp_label"] == "v1"


def test_confirming_an_unchanged_value_does_not_add_a_version(mem_db, people):
    admin, gl, *_ = people
    _make(mem_db, admin)
    confirm_fact(mem_db, gl, "business_units", today=TODAY)
    again = confirm_fact(mem_db, gl, "business_units", today=date(2026, 10, 9))
    assert len(again["versions"]) == 1


def test_editing_a_confirmed_value_reverts_it_to_draft_until_reconfirmed(mem_db, people):
    admin, gl, *_ = people
    _make(mem_db, admin)
    confirm_fact(mem_db, gl, "business_units", today=TODAY)
    edited = update_fact(mem_db, gl, "business_units", {"value": ["CLIENT_BU", "CLIENT_HOUSING_BU", "RMRCH"]})
    assert edited["status"] == "Draft" and edited["stamp_label"] == "draft"
    assert len(edited["versions"]) == 1  # the last confirmed version stays authoritative
    v2 = confirm_fact(mem_db, gl, "business_units", today=date(2026, 10, 9))
    assert [v["v"] for v in v2["versions"]] == [1, 2] and v2["stamp_label"] == "v2"


def test_editing_note_of_a_confirmed_fact_keeps_it_confirmed(mem_db, people):
    admin, gl, *_ = people
    _make(mem_db, admin)
    confirm_fact(mem_db, gl, "business_units", today=TODAY)
    assert update_fact(mem_db, gl, "business_units", {"note": "n"})["status"] == "Confirmed"


def test_update_rejects_unknown_fields_and_bad_values(mem_db, people):
    admin, gl, *_ = people
    _make(mem_db, admin)
    with pytest.raises(FactInvalid):
        update_fact(mem_db, gl, "business_units", {"owner": "HR"})
    with pytest.raises(FactInvalid):
        update_fact(mem_db, gl, "business_units", {"value": "not a list"})


def test_retired_facts_cannot_be_edited_or_confirmed(mem_db, people):
    admin, gl, *_ = people
    _make(mem_db, admin)
    assert retire_fact(mem_db, gl, "business_units")["status"] == "Retired"
    with pytest.raises(FactConflict):
        update_fact(mem_db, gl, "business_units", {"note": "x"})
    with pytest.raises(FactConflict):
        confirm_fact(mem_db, gl, "business_units", today=TODAY)


def test_list_facts_filters_by_owner(mem_db, people):
    admin = people[0]
    _make(mem_db, admin)
    _make(mem_db, admin, key="payroll_cycle", owner="Payroll", type="text", value="biweekly")
    assert [f["key"] for f in list_facts(mem_db)] == ["business_units", "payroll_cycle"]
    assert [f["key"] for f in list_facts(mem_db, owner="Payroll")] == ["payroll_cycle"]


def test_set_owners_replaces_the_set_and_is_admin_only(mem_db, people):
    admin, gl, hr, _vi = people
    assert set_owners(mem_db, admin, "gl_ed", ["GL", "Finance"]) == ["Finance", "GL"]
    assert set_owners(mem_db, admin, "gl_ed", ["Finance"]) == ["Finance"]
    with pytest.raises(FactForbidden):
        set_owners(mem_db, gl, "hr_ed", ["GL"])
    with pytest.raises(FactNotFound):
        set_owners(mem_db, admin, "nobody", ["GL"])
    with pytest.raises(FactInvalid):
        set_owners(mem_db, admin, "gl_ed", [""])


def test_every_change_writes_an_audit_row(mem_db, people):
    admin, gl, *_ = people
    _make(mem_db, admin)
    update_fact(mem_db, gl, "business_units", {"note": "n"})
    confirm_fact(mem_db, gl, "business_units", today=TODAY)
    retire_fact(mem_db, gl, "business_units")
    actions = [a.action for a in mem_db.scalars(select(AuditLog))]
    assert actions == ["fact_created", "fact_updated", "fact_confirmed", "fact_retired"]
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_facts_service.py -q`
Expected: FAIL (`ModuleNotFoundError: No module named 'server.services.facts'`).

- [ ] **Step 3: Implement**

Append to `server/server/services/fact_store.py`:

```python
from . import fact_logic as _fl


def fact_dict(fact: Fact, versions: list[FactVersion]) -> dict:
    view = _fl.FactView(
        key=fact.key, owner=fact.owner, status=fact.status, value=fact.value,
        versions=tuple(_fl.FactVersionView(v=x.v, hash=x.hash, value=x.value,
                                           confirmed_by=x.confirmed_by, date=x.date.isoformat())
                       for x in versions))
    return {
        "key": fact.key, "label": fact.label, "owner": fact.owner, "type": fact.type,
        "status": fact.status, "value": fact.value, "source": fact.source, "note": fact.note,
        "confirmed_by": fact.confirmed_by,
        "confirmed_date": fact.confirmed_date.isoformat() if fact.confirmed_date else None,
        "stamp_label": _fl.label(view),
        "versions": [{"v": x.v, "hash": x.hash, "value": x.value, "confirmed_by": x.confirmed_by,
                      "date": x.date} for x in view.versions],
    }
```

`server/server/services/facts.py`:

```python
import json
import re
from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..audit import record
from ..db.models import Fact, FactOwnerAssignment, FactVersion, Role, User
from . import fact_logic as fl
from .fact_store import fact_dict

KEY_RE = re.compile(r"[a-z0-9_]+")
TYPES = ("list", "text", "yesno", "number")
EDITABLE = {"label", "value", "source", "note"}
MAX_JSON = 20000


class FactNotFound(LookupError):
    pass


class FactForbidden(PermissionError):
    pass


class FactInvalid(ValueError):
    pass


class FactConflict(ValueError):
    pass


def _check_value(ftype: str, value) -> None:
    if ftype == "list":
        if not isinstance(value, list) or any(v is None or isinstance(v, (list, dict)) for v in value):
            raise FactInvalid("a list fact needs a list of simple values")
    elif ftype in ("text", "yesno"):
        if not isinstance(value, str) or not value.strip():
            raise FactInvalid(f"a {ftype} fact needs non-empty text")
    elif ftype == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise FactInvalid("a number fact needs a number")
    if len(json.dumps(value)) > MAX_JSON:
        raise FactInvalid("value is too long")


def _versions(db: Session, key: str) -> list[FactVersion]:
    return list(db.scalars(select(FactVersion).where(FactVersion.fact_key == key)
                           .order_by(FactVersion.v)))


def _load(db: Session, key: str) -> Fact:
    fact = db.get(Fact, key)
    if fact is None:
        raise FactNotFound(f"no such fact: {key}")
    return fact


def can_edit(db: Session, user: User, fact: Fact) -> bool:
    role = Role(user.role)
    if role is Role.admin:
        return True
    if role is Role.editor:
        return db.get(FactOwnerAssignment, (user.id, fact.owner)) is not None
    return False


def _editable_fact(db: Session, user: User, key: str) -> Fact:
    fact = _load(db, key)
    if not can_edit(db, user, fact):
        raise FactForbidden("you do not own this fact's module")
    if fact.status == "Retired":
        raise FactConflict("a retired fact cannot be changed")
    return fact


def create_fact(db: Session, user: User, *, key: str, label: str, owner: str, type: str, value,
                source: str = "", note: str = "") -> dict:
    if Role(user.role) is not Role.admin:
        raise FactForbidden("only an admin can create facts")
    if not KEY_RE.fullmatch(key or ""):
        raise FactInvalid("key must be lower_snake_case ([a-z0-9_]+)")
    if type not in TYPES:
        raise FactInvalid(f"type must be one of {', '.join(TYPES)}")
    if not (label or "").strip() or not (owner or "").strip():
        raise FactInvalid("label and owner are required")
    _check_value(type, value)
    if db.get(Fact, key) is not None:
        raise FactConflict(f"fact {key} already exists")
    fact = Fact(key=key, label=label.strip(), owner=owner.strip(), type=type, status="Draft",
                value=value, source=source, note=note, confirmed_by="", confirmed_date=None)
    db.add(fact)
    record(db, user.username, "fact_created", key, commit=False)
    db.commit()
    return fact_dict(fact, [])


def update_fact(db: Session, user: User, key: str, changes: dict) -> dict:
    fact = _editable_fact(db, user, key)
    unknown = sorted(set(changes) - EDITABLE)
    if unknown:
        raise FactInvalid(f"cannot change: {', '.join(unknown)}")
    if not changes:
        raise FactInvalid("nothing to change")
    if "value" in changes:
        _check_value(fact.type, changes["value"])
        if fl.vhash(changes["value"]) != fl.vhash(fact.value) and fact.status == "Confirmed":
            fact.status = "Draft"  # the last confirmed version stays authoritative until reconfirmed
        fact.value = changes["value"]
    for name in ("label", "source", "note"):
        if name in changes:
            if not isinstance(changes[name], str) or (name == "label" and not changes[name].strip()):
                raise FactInvalid(f"{name} must be text")
            setattr(fact, name, changes[name])
    record(db, user.username, "fact_updated", f"{key}: {', '.join(sorted(changes))}", commit=False)
    db.commit()
    return fact_dict(fact, _versions(db, key))


def confirm_fact(db: Session, user: User, key: str, today: date | None = None) -> dict:
    fact = _editable_fact(db, user, key)
    today = today or date.today()
    versions = _versions(db, key)
    h, last = fl.vhash(fact.value), (versions[-1] if versions else None)
    if last is None or last.hash != h:
        db.add(FactVersion(fact_key=key, v=(last.v if last else 0) + 1, hash=h,
                           value=fl.norm(fact.value), confirmed_by=user.username, date=today))
    fact.status = "Confirmed"
    fact.confirmed_by = user.username
    fact.confirmed_date = today
    record(db, user.username, "fact_confirmed", key, commit=False)
    db.commit()
    return fact_dict(fact, _versions(db, key))


def retire_fact(db: Session, user: User, key: str) -> dict:
    fact = _editable_fact(db, user, key)
    fact.status = "Retired"
    record(db, user.username, "fact_retired", key, commit=False)
    db.commit()
    return fact_dict(fact, _versions(db, key))


def list_facts(db: Session, owner: str | None = None) -> list[dict]:
    stmt = select(Fact).order_by(Fact.key)
    if owner:
        stmt = stmt.where(Fact.owner == owner)
    return [fact_dict(f, _versions(db, f.key)) for f in db.scalars(stmt)]


def get_fact(db: Session, key: str) -> dict:
    return fact_dict(_load(db, key), _versions(db, key))


def set_owners(db: Session, admin: User, username: str, owners: list[str]) -> list[str]:
    if Role(admin.role) is not Role.admin:
        raise FactForbidden("only an admin can assign fact owners")
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        raise FactNotFound(f"no such user: {username}")
    cleaned = sorted({o.strip() for o in owners})
    if any(not o or len(o) > 60 for o in cleaned):
        raise FactInvalid("owner names must be 1-60 characters")
    db.execute(delete(FactOwnerAssignment).where(FactOwnerAssignment.user_id == user.id))
    db.add_all(FactOwnerAssignment(user_id=user.id, owner=o) for o in cleaned)
    record(db, admin.username, "fact_owners_set", f"{username}: {', '.join(cleaned)}", commit=False)
    db.commit()
    return cleaned
```

- [ ] **Step 4: Run to verify pass**

Run: `python -m pytest tests/test_facts_service.py -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add server/server/services/fact_store.py server/server/services/facts.py server/tests/test_facts_service.py
git commit -m "feat(server): facts service with owner-based authority and versioned confirmation"
```

---

### Task 10: HTTP routes for facts and answers

**Files:**
- Create: `server/server/routers/facts.py`, `server/server/routers/answers.py`, `server/tests/test_facts_api.py`, `server/tests/test_answers_api.py`
- Modify: `server/server/routers/users.py` (fact-owners route), `server/server/app.py` (register routers)

**Interfaces:**
- Consumes: services from Tasks 8-9, `current_user`, `require_role`.
- Produces routes: `GET /api/facts?owner=`, `GET /api/facts/{key}`, `POST /api/facts` (admin), `PUT /api/facts/{key}`, `POST /api/facts/{key}/confirm`, `POST /api/facts/{key}/retire`, `PUT /api/users/{username}/fact-owners` (admin, body `{owners: [...]}`, returns `{owners: [...]}`), `GET /api/answers?module=`, `GET /api/answers/{qid}`, `PUT /api/answers/{qid}` (editor+, body `{updates: {...}, expected_version: int >= 0}`). Status codes: 400 validation or retired question, 403 authority, 404, 409 conflicts (answer conflicts return `detail = {"message": ..., "current_version": n}`), 422 schema.

- [ ] **Step 1: Write the failing tests**

`server/tests/test_facts_api.py`:

```python
from sqlalchemy import select

from server.db.models import User

from .helpers import login, make_user

FACT = {"key": "business_units", "label": "Business units", "owner": "GL", "type": "list",
        "value": ["CLIENT_BU", "CLIENT_HOUSING_BU"]}


def _admin(app, client):
    make_user(app, "root", "admin")
    login(client, "root")


def test_facts_require_sign_in(client):
    assert client.get("/api/facts").status_code == 401
    assert client.post("/api/facts", json=FACT).status_code == 401


def test_only_admin_creates_facts(app, client):
    make_user(app, "ed", "editor")
    login(client, "ed")
    assert client.post("/api/facts", json=FACT).status_code == 403


def test_create_get_list_and_filter(app, client):
    _admin(app, client)
    r = client.post("/api/facts", json=FACT)
    assert r.status_code == 201 and r.json()["status"] == "Draft"
    assert client.post("/api/facts", json=FACT).status_code == 409
    assert client.get("/api/facts/business_units").json()["owner"] == "GL"
    assert [f["key"] for f in client.get("/api/facts", params={"owner": "GL"}).json()] == ["business_units"]
    assert client.get("/api/facts", params={"owner": "HR"}).json() == []
    assert client.get("/api/facts/nope").status_code == 404


def test_bad_fact_payloads(app, client):
    _admin(app, client)
    assert client.post("/api/facts", json={**FACT, "key": "Bad Key"}).status_code == 400
    assert client.post("/api/facts", json={**FACT, "type": "blob"}).status_code == 400
    assert client.post("/api/facts", json={**FACT, "value": "not a list"}).status_code == 400
    assert client.post("/api/facts", json={"key": "k"}).status_code == 422


def test_viewer_reads_but_cannot_change(app, client):
    _admin(app, client)
    client.post("/api/facts", json=FACT)
    client.post("/api/auth/logout")
    make_user(app, "vi", "viewer")
    login(client, "vi")
    assert client.get("/api/facts").status_code == 200
    assert client.put("/api/facts/business_units", json={"note": "x"}).status_code == 403
    assert client.post("/api/facts/business_units/confirm").status_code == 403
    assert client.post("/api/facts/business_units/retire").status_code == 403


def test_owner_editor_can_edit_confirm_but_other_editor_cannot(app, client):
    _admin(app, client)
    client.post("/api/facts", json=FACT)
    make_user(app, "gl_ed", "editor")
    make_user(app, "hr_ed", "editor")
    assert client.put("/api/users/gl_ed/fact-owners", json={"owners": ["GL"]}).json() == {"owners": ["GL"]}
    client.post("/api/auth/logout")

    login(client, "hr_ed")
    assert client.put("/api/facts/business_units", json={"note": "x"}).status_code == 403
    assert client.post("/api/facts/business_units/confirm").status_code == 403
    client.post("/api/auth/logout")

    login(client, "gl_ed")
    assert client.put("/api/facts/business_units", json={"note": "ok"}).status_code == 200
    r = client.post("/api/facts/business_units/confirm")
    assert r.status_code == 200
    assert r.json()["status"] == "Confirmed" and r.json()["versions"][0]["confirmed_by"] == "gl_ed"
    assert client.post("/api/facts/business_units/retire").json()["status"] == "Retired"
    assert client.put("/api/facts/business_units", json={"note": "late"}).status_code == 409


def test_update_rejects_unknown_fields_and_empty_body(app, client):
    _admin(app, client)
    client.post("/api/facts", json=FACT)
    assert client.put("/api/facts/business_units", json={"owner": "HR"}).status_code == 422
    assert client.put("/api/facts/business_units", json={}).status_code == 400


def test_fact_owner_assignment_is_admin_only_and_validated(app, client):
    make_user(app, "ed", "editor")
    login(client, "ed")
    assert client.put("/api/users/ed/fact-owners", json={"owners": ["GL"]}).status_code == 403
    client.post("/api/auth/logout")
    _admin(app, client)
    assert client.put("/api/users/nobody/fact-owners", json={"owners": ["GL"]}).status_code == 404
    assert client.put("/api/users/ed/fact-owners", json={"owners": [""]}).status_code == 400
```

`server/tests/test_answers_api.py`:

```python
from datetime import date

from .factories import add_fact, add_question
from .helpers import login, make_user


def _seed(app, *, confirmed=False):
    with app.state.sessionmaker() as db:
        add_fact(db, "business_units", owner="GL", type="list", value=["CLIENT_BU"],
                 status="Confirmed" if confirmed else "Draft",
                 versions=[(["CLIENT_BU"], date(2026, 10, 1))] if confirmed else ())
        add_question(db, "ZZZ-A-Q1", reads=["business_units"])
        add_question(db, "ZZZ-A-Q2")
        db.commit()


def _put(client, qid, updates, version):
    return client.put(f"/api/answers/{qid}", json={"updates": updates, "expected_version": version})


def test_answers_require_sign_in(client):
    assert client.get("/api/answers", params={"module": "ZZ"}).status_code == 401
    assert _put(client, "ZZZ-A-Q1", {"Answer": "x"}, 0).status_code == 401


def test_viewer_reads_but_cannot_save(app, client):
    _seed(app)
    make_user(app, "vi", "viewer")
    login(client, "vi")
    assert client.get("/api/answers", params={"module": "ZZ"}).status_code == 200
    assert _put(client, "ZZZ-A-Q1", {"Answer": "x"}, 0).status_code == 403


def test_editor_saves_and_lists(app, client):
    _seed(app)
    make_user(app, "ann", "editor")
    login(client, "ann")
    r = _put(client, "ZZZ-A-Q1", {"Answer": "Yes", "Respondent": "Bob", "Interview Date": "2026-10-06"}, 0)
    assert r.status_code == 200
    body = r.json()
    assert body["version"] == 1 and body["status"] == "Captured"
    assert body["fields"]["Interview Date"] == "2026-10-06" and body["updated_by"] == "ann"
    listing = client.get("/api/answers", params={"module": "ZZ"}).json()
    assert [(a["question_id"], a["status"], a["version"]) for a in listing] == [
        ("ZZZ-A-Q1", "Captured", 1), ("ZZZ-A-Q2", "Unanswered", 0)]


def test_get_one_includes_history(app, client):
    _seed(app)
    make_user(app, "ann", "editor")
    login(client, "ann")
    _put(client, "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    _put(client, "ZZZ-A-Q1", {"Answer": "No"}, 1)
    one = client.get("/api/answers/ZZZ-A-Q1").json()
    assert [h["version"] for h in one["history"]] == [2, 1]
    assert client.get("/api/answers/NOPE").status_code == 404


def test_conflict_returns_409_with_current_version(app, client):
    _seed(app)
    make_user(app, "ann", "editor")
    login(client, "ann")
    _put(client, "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    r = _put(client, "ZZZ-A-Q1", {"Answer": "No"}, 0)
    assert r.status_code == 409
    assert r.json()["detail"]["current_version"] == 1


def test_validation_errors_are_400(app, client):
    _seed(app)
    make_user(app, "ann", "editor")
    login(client, "ann")
    assert _put(client, "ZZZ-A-Q1", {"Answer Status": "Captured"}, 0).status_code == 400
    assert _put(client, "ZZZ-A-Q1", {"Interview Date": "06/10/2026"}, 0).status_code == 400
    assert _put(client, "ZZZ-A-Q1", {"Answer Source": "Robot"}, 0).status_code == 400
    assert _put(client, "ZZZ-A-Q1", {"Answer": 5}, 0).status_code == 400
    assert _put(client, "NOPE", {"Answer": "x"}, 0).status_code == 404
    assert client.put("/api/answers/ZZZ-A-Q1", json={"updates": {"Answer": "x"}}).status_code == 422
    assert client.put("/api/answers/ZZZ-A-Q1",
                      json={"updates": {"Answer": "x"}, "expected_version": -1}).status_code == 422


def test_retired_question_cannot_be_answered(app, client):
    with app.state.sessionmaker() as db:
        add_question(db, "ZZZ-A-Q9", retired=True)
        db.commit()
    make_user(app, "ann", "editor")
    login(client, "ann")
    assert _put(client, "ZZZ-A-Q9", {"Answer": "x"}, 0).status_code == 400


def test_confirming_a_changed_fact_over_http_makes_the_answer_stale(app, client):
    _seed(app, confirmed=True)
    make_user(app, "root", "admin")
    login(client, "root")
    assert _put(client, "ZZZ-A-Q1", {"Answer": "Yes"}, 0).json()["status"] == "Captured"
    assert client.put("/api/facts/business_units", json={"value": ["CLIENT_BU", "RMRCH"]}).json()["status"] == "Draft"
    assert client.get("/api/answers/ZZZ-A-Q1").json()["status"] == "Captured"  # Draft edits never make stale
    assert client.post("/api/facts/business_units/confirm").status_code == 200
    stale = client.get("/api/answers/ZZZ-A-Q1").json()
    assert stale["status"] == "Stale" and "business_units confirmed as v2" in stale["stale_reason"]
    restamped = _put(client, "ZZZ-A-Q1", {"Re-stamp?": "Yes"}, 1).json()
    assert restamped["status"] == "Captured"
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_facts_api.py tests/test_answers_api.py -q`
Expected: FAIL (404s: routes do not exist).

- [ ] **Step 3: Implement the routers**

`server/server/routers/facts.py`:

```python
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ..auth.deps import current_user, get_db, require_role
from ..db.models import Role, User
from ..services import facts as svc

router = APIRouter(prefix="/api/facts")


class NewFact(BaseModel):
    key: str = Field(max_length=60)
    label: str = Field(max_length=200)
    owner: str = Field(max_length=60)
    type: str = Field(max_length=10)
    value: Any
    source: str = Field(default="", max_length=5000)
    note: str = Field(default="", max_length=5000)


class FactUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str | None = Field(default=None, max_length=200)
    value: Any = None
    source: str | None = Field(default=None, max_length=5000)
    note: str | None = Field(default=None, max_length=5000)


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except svc.FactNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from None
    except svc.FactForbidden as e:
        raise HTTPException(status_code=403, detail=str(e)) from None
    except svc.FactConflict as e:
        raise HTTPException(status_code=409, detail=str(e)) from None
    except svc.FactInvalid as e:
        raise HTTPException(status_code=400, detail=str(e)) from None


@router.get("")
def list_facts(owner: str | None = None, _: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.list_facts(db, owner)


@router.get("/{key}")
def get_fact(key: str, _: User = Depends(current_user), db: Session = Depends(get_db)):
    return _call(svc.get_fact, db, key)


@router.post("", status_code=201)
def create_fact(body: NewFact, admin: User = Depends(require_role(Role.admin)),
                db: Session = Depends(get_db)):
    return _call(svc.create_fact, db, admin, **body.model_dump())


@router.put("/{key}")
def update_fact(key: str, body: FactUpdate, user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    return _call(svc.update_fact, db, user, key, body.model_dump(exclude_unset=True))


@router.post("/{key}/confirm")
def confirm_fact(key: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _call(svc.confirm_fact, db, user, key)


@router.post("/{key}/retire")
def retire_fact(key: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _call(svc.retire_fact, db, user, key)
```

`server/server/routers/answers.py`:

```python
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth.deps import current_user, get_db, require_role
from ..db.models import Role, User
from ..services import answers as svc
from ..services.answer_rules import AnswerValidationError

router = APIRouter(prefix="/api/answers")


class AnswerUpdate(BaseModel):
    updates: dict[str, Any]
    expected_version: int = Field(ge=0)


@router.get("")
def list_answers(module: str, _: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.list_answers(db, module)


@router.get("/{question_id}")
def get_answer(question_id: str, _: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        return svc.get_answer(db, question_id)
    except svc.AnswerNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from None


@router.put("/{question_id}")
def save_answer(question_id: str, body: AnswerUpdate,
                user: User = Depends(require_role(Role.editor)), db: Session = Depends(get_db)):
    try:
        return svc.save_answer(db, user.username, question_id, body.updates, body.expected_version)
    except svc.AnswerNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from None
    except (svc.AnswerRetired, AnswerValidationError) as e:
        raise HTTPException(status_code=400, detail=str(e)) from None
    except svc.VersionConflict as e:
        raise HTTPException(status_code=409, detail={
            "message": "The answer changed since you loaded it. Reload and try again.",
            "current_version": e.current}) from None
```

In `server/server/routers/users.py` add `from ..services import facts as fact_svc`, and append:

```python
class FactOwners(BaseModel):
    owners: list[str] = Field(max_length=100)


@router.put("/{username}/fact-owners")
def set_fact_owners(username: str, body: FactOwners, admin: User = Depends(require_role(Role.admin)),
                    db: Session = Depends(get_db)):
    try:
        return {"owners": fact_svc.set_owners(db, admin, username, body.owners)}
    except fact_svc.FactNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from None
    except fact_svc.FactInvalid as e:
        raise HTTPException(status_code=400, detail=str(e)) from None
```

In `server/server/app.py` change the router import to `from .routers import answers, auth, catalog, facts, users` and add `app.include_router(facts.router)` and `app.include_router(answers.router)` after the existing includes.

- [ ] **Step 4: Run to verify pass**

Run: `python -m pytest tests -q`
Expected: all pass, including `test_route_auth.py` (every new `/api` route returns 401 unauthenticated).

- [ ] **Step 5: Commit**

```bash
git add server/server/routers/facts.py server/server/routers/answers.py server/server/routers/users.py server/server/app.py server/tests/test_facts_api.py server/tests/test_answers_api.py
git commit -m "feat(server): facts, owner-assignment and answers HTTP routes"
```

---

### Task 11: Facts import/export CLI

**Files:**
- Create: `server/server/services/facts_io.py`, `server/tests/test_facts_io.py`
- Modify: `server/server/cli.py` (rewrite with the command table below)

**Interfaces:**
- Consumes: `load_generator_module`, `fact_logic.norm/vhash`, models, `record`.
- Produces:
  - `IoReport` dataclass `(created: int = 0, updated: int = 0, skipped: int = 0, problems: list[str] = [])`
  - `import_facts(db, root: Path, facts_path: Path, state_path: Path, *, overwrite: bool = False, today: str | None = None) -> IoReport` (raises `ValueError` with the generator's validation message for an invalid file)
  - `export_facts(db, facts_out: Path, state_out: Path, *, force: bool = False) -> list[Path]` (returns the backup files it made; raises `FileExistsError` without `force`)
  - CLI commands `import-facts [--facts PATH] [--state PATH] [--overwrite]` and `export-facts [--out PATH] [--state-out PATH] [--force]` (defaults `data/collected/facts/shared_facts.yaml` and `data/collected/facts/.fact_state.json` under `Settings.repo_root`), keeping `create-user` and `sync-catalog` unchanged.

- [ ] **Step 1: Write the failing tests**

`server/tests/test_facts_io.py`:

```python
import json
from datetime import date
from pathlib import Path

import pytest
import yaml
from sqlalchemy import select

from server import cli
from server.db.base import Base
from server.db.models import Fact, FactVersion
from server.db.session import make_engine
from server.services.facts_io import export_facts, import_facts
from server.services.generator_bridge import load_generator_module

ROOT = Path(__file__).resolve().parents[2]
GEN = load_generator_module(ROOT, "facts")

FACTS = {
    "business_units": {"label": "Business units", "owner": "GL", "type": "list", "status": "Draft",
                       "value": ["CLIENT_BU", "CLIENT_HOUSING_BU"], "source": "NetSuite design", "note": "n"},
    "accounting_calendar": {"label": "Calendar", "owner": "GL", "type": "text", "status": "Draft",
                            "value": "13 periods"},
    "grants_use": {"label": "Grants", "owner": "Finance", "type": "text", "status": "Confirmed",
                   "value": "Uses grants", "confirmed_by": "CLIENT_NAME",
                   "confirmed_date": date(2026, 10, 5)},
    "payroll_cycle": {"label": "Cycle", "owner": "Payroll", "type": "text", "status": "Confirmed",
                      "value": "biweekly v2", "confirmed_by": "Payroll"},
}
STATE = {"payroll_cycle": {"versions": [
    {"v": 1, "hash": GEN.vhash("biweekly"), "value": "biweekly", "date": "2026-09-01", "confirmed_by": "Payroll"}]}}


def _write(tmp_path, facts=FACTS, state=STATE):
    f, s = tmp_path / "shared_facts.yaml", tmp_path / ".fact_state.json"
    f.write_text("# header comment\n" + yaml.safe_dump({"facts": facts}, sort_keys=False), encoding="utf-8")
    s.write_text(json.dumps(state), encoding="utf-8")
    return f, s


def test_import_creates_facts_and_versions(mem_db, tmp_path):
    f, s = _write(tmp_path)
    report = import_facts(mem_db, ROOT, f, s, today="2026-10-07")
    assert (report.created, report.skipped, report.problems) == (4, 0, [])
    grants = mem_db.get(Fact, "grants_use")
    assert grants.status == "Confirmed" and grants.confirmed_date == date(2026, 10, 5)
    versions = {(v.fact_key, v.v): v for v in mem_db.scalars(select(FactVersion))}
    assert versions[("grants_use", 1)].date == date(2026, 10, 5) or versions[("grants_use", 1)].date == date(2026, 10, 7)
    # payroll_cycle: YAML value differs from last confirmed version -> the pipeline's next run would add v2
    assert [k for k in versions if k[0] == "payroll_cycle"] == [("payroll_cycle", 1), ("payroll_cycle", 2)]
    assert ("business_units", 1) not in versions  # Draft facts get no version


def test_import_is_idempotent_and_overwrite_replaces(mem_db, tmp_path):
    f, s = _write(tmp_path)
    import_facts(mem_db, ROOT, f, s, today="2026-10-07")
    again = import_facts(mem_db, ROOT, f, s, today="2026-10-07")
    assert (again.created, again.skipped) == (0, 4)
    changed = {**FACTS, "accounting_calendar": {**FACTS["accounting_calendar"], "value": "12 periods"}}
    f2, s2 = _write(tmp_path, changed)
    assert import_facts(mem_db, ROOT, f2, s2, today="2026-10-07").skipped == 4
    over = import_facts(mem_db, ROOT, f2, s2, overwrite=True, today="2026-10-07")
    assert over.updated == 4
    mem_db.expire_all()
    assert mem_db.get(Fact, "accounting_calendar").value == "12 periods"


def test_import_rejects_an_invalid_file(mem_db, tmp_path):
    bad = {"Bad Key": {"label": "x", "owner": "GL", "type": "text", "status": "Draft", "value": "v"}}
    f, s = _write(tmp_path, bad, {})
    with pytest.raises(ValueError, match="lower_snake_case"):
        import_facts(mem_db, ROOT, f, s)


def test_export_refuses_to_overwrite_without_force(mem_db, tmp_path):
    f, s = _write(tmp_path)
    import_facts(mem_db, ROOT, f, s, today="2026-10-07")
    with pytest.raises(FileExistsError):
        export_facts(mem_db, f, s)


def test_export_force_backs_up_and_roundtrips_through_the_generator(mem_db, tmp_path):
    f, s = _write(tmp_path)
    import_facts(mem_db, ROOT, f, s, today="2026-10-07")
    out = tmp_path / "out"
    out.mkdir()
    f2, s2 = out / "shared_facts.yaml", out / ".fact_state.json"
    assert export_facts(mem_db, f2, s2) == []  # nothing existed, nothing to back up
    gen = GEN.Facts(f2, s2)  # the generator accepts the exported files
    assert set(gen.facts) == set(FACTS)
    for key, spec in FACTS.items():
        for field in ("label", "owner", "type", "status", "value"):
            assert gen.facts[key][field] == spec[field], (key, field)
    assert gen.facts["business_units"]["source"] == "NetSuite design"
    assert gen.facts["grants_use"]["confirmed_by"] == "CLIENT_NAME"
    assert [v["v"] for v in gen.versions("payroll_cycle")] == [1, 2]
    backups = export_facts(mem_db, f2, s2, force=True)
    assert len(backups) == 2 and all(b.parent.name == ".backup" and b.exists() for b in backups)


def test_cli_import_and_export(tmp_path, monkeypatch, capsys):
    url = f"sqlite:///{tmp_path / 'c.db'}"
    monkeypatch.setenv("ERP_DATABASE_URL", url)
    Base.metadata.create_all(make_engine(url))
    f, s = _write(tmp_path)
    assert cli.main(["import-facts", "--facts", str(f), "--state", str(s)]) == 0
    assert "created=4" in capsys.readouterr().out
    out = tmp_path / "exp"
    out.mkdir()
    assert cli.main(["export-facts", "--out", str(out / "f.yaml"), "--state-out", str(out / "s.json")]) == 0
    assert (out / "f.yaml").exists() and (out / "s.json").exists()
    assert cli.main(["export-facts", "--out", str(out / "f.yaml"), "--state-out", str(out / "s.json")]) == 1
    assert "already exists" in capsys.readouterr().err
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_facts_io.py -q`
Expected: FAIL (`ModuleNotFoundError: No module named 'server.services.facts_io'`).

- [ ] **Step 3: Implement the service**

`server/server/services/facts_io.py`:

```python
import json
import shutil
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import yaml
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..audit import record
from ..db.models import Fact, FactVersion
from .fact_logic import norm, vhash
from .generator_bridge import load_generator_module


@dataclass
class IoReport:
    created: int = 0
    updated: int = 0
    skipped: int = 0
    problems: list[str] = field(default_factory=list)


def _to_date(value) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def import_facts(db: Session, root: Path, facts_path: Path, state_path: Path, *,
                 overwrite: bool = False, today: str | None = None) -> IoReport:
    gen = load_generator_module(root, "facts")
    try:
        loaded = gen.Facts(Path(facts_path), Path(state_path))
    except gen.FactsError as e:
        raise ValueError(str(e)) from None
    loaded.update_state(today)  # the version the pipeline would record on its next run
    report = IoReport()
    for key, spec in loaded.facts.items():
        existing = db.get(Fact, key)
        if existing is not None and not overwrite:
            report.skipped += 1
            continue
        values = dict(
            label=str(spec["label"]), owner=str(spec["owner"]), type=spec["type"],
            status=spec["status"], value=spec["value"], source=str(spec.get("source") or ""),
            note=str(spec.get("note") or ""), confirmed_by=str(spec.get("confirmed_by") or ""),
            confirmed_date=_to_date(spec.get("confirmed_date")))
        if existing is None:
            db.add(Fact(key=key, **values))
            report.created += 1
        else:
            for name, val in values.items():
                setattr(existing, name, val)
            db.execute(delete(FactVersion).where(FactVersion.fact_key == key))
            report.updated += 1
        db.flush()
        for ver in loaded.versions(key):
            db.add(FactVersion(fact_key=key, v=ver["v"], hash=ver["hash"], value=ver["value"],
                               confirmed_by=str(ver.get("confirmed_by") or ""),
                               date=_to_date(ver["date"])))
    record(db, "cli", "facts_imported",
           f"created={report.created} updated={report.updated} skipped={report.skipped}", commit=False)
    db.commit()
    return report


def _backup(path: Path) -> Path:
    folder = path.parent / ".backup"
    folder.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    target = folder / f"{path.stem}_{stamp}{path.suffix}"
    shutil.copy2(path, target)
    return target


def export_facts(db: Session, facts_out: Path, state_out: Path, *, force: bool = False) -> list[Path]:
    facts_out, state_out = Path(facts_out), Path(state_out)
    existing = [p for p in (facts_out, state_out) if p.exists()]
    if existing and not force:
        raise FileExistsError(f"{existing[0]} already exists; pass --force to overwrite (a backup is kept)")
    backups = [_backup(p) for p in existing]
    doc, state = {}, {}
    for fact in db.scalars(select(Fact).order_by(Fact.key)):
        entry = {"label": fact.label, "owner": fact.owner, "type": fact.type,
                 "status": fact.status, "value": fact.value}
        if fact.source:
            entry["source"] = fact.source
        if fact.note:
            entry["note"] = fact.note
        if fact.confirmed_by:
            entry["confirmed_by"] = fact.confirmed_by
        if fact.confirmed_date:
            entry["confirmed_date"] = fact.confirmed_date
        doc[fact.key] = entry
        versions = list(db.scalars(select(FactVersion).where(FactVersion.fact_key == fact.key)
                                   .order_by(FactVersion.v)))
        if versions:
            state[fact.key] = {"versions": [
                {"v": v.v, "hash": v.hash, "value": norm(v.value), "date": v.date.isoformat(),
                 "confirmed_by": v.confirmed_by} for v in versions]}
    header = (f"# Exported from the ERP Discovery server on {date.today().isoformat()}.\n"
              "# Facts are edited in the app; edits made to this file are overwritten by the next export.\n")
    facts_out.write_text(header + yaml.safe_dump({"facts": doc}, sort_keys=False, allow_unicode=True),
                         encoding="utf-8")
    state_out.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    return backups
```

`vhash` is imported for parity with callers that verify hashes; if the linter flags it unused, remove it from the import.

- [ ] **Step 4: Rewrite the CLI**

`server/server/cli.py` (full replacement; the existing `create-user` and `sync-catalog` behaviour and messages stay identical):

```python
"""python -m server.cli <command>: create-user, sync-catalog, import-facts, export-facts."""
import argparse
import getpass
import sys
from pathlib import Path

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth.limits import PASSWORD_MIN
from .auth.passwords import hash_password
from .config import Settings
from .db.models import Role, User
from .db.session import make_engine
from .services.catalog_sync import sync_catalog
from .services.facts_io import export_facts, import_facts


def _create_user(db: Session, args, settings: Settings) -> int:
    pw = getpass.getpass(f"Password (min {PASSWORD_MIN} chars): ")
    if len(pw) < PASSWORD_MIN:
        print("password too short", file=sys.stderr)
        return 1
    db.add(User(username=args.username, password_hash=hash_password(pw), role=args.role))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        print("username already exists", file=sys.stderr)
        return 1
    print(f"created {args.username} ({args.role})")
    return 0


def _sync_catalog(db: Session, args, settings: Settings) -> int:
    r = sync_catalog(db, settings.repo_root)
    print(f"guides={r.guides} processes={r.processes} modules={r.modules} "
          f"questions={r.questions} skipped={len(r.skipped)}")
    for s in r.skipped:
        print("  skipped:", s)
    return 0


def _facts_paths(args, settings: Settings) -> tuple[Path, Path]:
    facts = Path(getattr(args, "facts", None) or getattr(args, "out", None)
                 or settings.repo_root / "data" / "collected" / "facts" / "shared_facts.yaml")
    state = Path(getattr(args, "state", None) or getattr(args, "state_out", None)
                 or settings.repo_root / "data" / "collected" / "facts" / ".fact_state.json")
    return facts, state


def _import_facts(db: Session, args, settings: Settings) -> int:
    facts, state = _facts_paths(args, settings)
    try:
        r = import_facts(db, settings.repo_root, facts, state, overwrite=args.overwrite)
    except (ValueError, OSError) as e:
        print(f"import failed: {e}", file=sys.stderr)
        return 1
    print(f"created={r.created} updated={r.updated} skipped={r.skipped}")
    return 0


def _export_facts(db: Session, args, settings: Settings) -> int:
    facts, state = _facts_paths(args, settings)
    try:
        backups = export_facts(db, facts, state, force=args.force)
    except (FileExistsError, OSError) as e:
        print(f"export failed: {e}", file=sys.stderr)
        return 1
    for b in backups:
        print("backup:", b)
    print(f"wrote {facts} and {state}")
    return 0


HANDLERS = {
    "create-user": _create_user,
    "sync-catalog": _sync_catalog,
    "import-facts": _import_facts,
    "export-facts": _export_facts,
}


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="server.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    cu = sub.add_parser("create-user")
    cu.add_argument("username")
    cu.add_argument("role", choices=[r.value for r in Role])
    sub.add_parser("sync-catalog")
    imp = sub.add_parser("import-facts")
    imp.add_argument("--facts")
    imp.add_argument("--state")
    imp.add_argument("--overwrite", action="store_true")
    exp = sub.add_parser("export-facts")
    exp.add_argument("--out")
    exp.add_argument("--state-out")
    exp.add_argument("--force", action="store_true")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = Settings()
    engine = make_engine(settings.database_url)
    with Session(engine) as db:
        return HANDLERS[args.cmd](db, args, settings)


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 5: Run to verify pass**

Run: `python -m pytest tests/test_facts_io.py tests/test_cli.py -q`
Expected: all pass (the Phase 1 CLI tests must still pass unchanged).

- [ ] **Step 6: Commit**

```bash
git add server/server/services/facts_io.py server/server/cli.py server/tests/test_facts_io.py
git commit -m "feat(server): import/export facts between the DB and the generator's YAML"
```

---

### Task 12: Answers import/export CLI

**Files:**
- Create: `server/server/services/answers_io.py`, `server/tests/test_answers_io.py`
- Modify: `server/server/cli.py` (add two commands)

**Interfaces:**
- Consumes: `answer_rules.FIELDS/validate_updates`, models, `IoReport` (Task 11), `record`.
- Produces:
  - `read_workbook_rows(path: Path) -> dict[str, dict]` (Question ID -> row dict keyed by header, from the `Answers` sheet; raises `ValueError` if the sheet or `Question ID` column is missing)
  - `import_answers(db, answers_dir: Path, *, overwrite: bool = False) -> IoReport` plus attribute `report.missing: list[str]` (questions not in the DB); imports every `*_answers.xlsx` (not under `.backup`), creates `Answer` rows with `version=1`, `updated_by="import"`, copies `Fact Versions Used`, `Facts Shown Stamp`, `Superseded Answer`, ignores `Re-stamp?`, validates with `validate_updates`
  - `export_answers(db, answers_dir: Path) -> ExportReport(workbooks: int, rows: int, unmatched: list[str], problems: list[str], backups: list[Path])`: backs up each workbook to `<dir>/.backup/<stem>_export_<ts>.xlsx`, writes the DB's input and pipeline columns into rows matched by Question ID (Interview Date as a real date cell, `Re-stamp?` cleared), leaves every other sheet, column and formula untouched, saves via a temp file and `os.replace`
  - CLI `import-answers [--dir PATH] [--overwrite]` and `export-answers [--dir PATH]` (default `<repo_root>/data/collected/answers`)

- [ ] **Step 1: Write the failing tests**

`server/tests/test_answers_io.py`:

```python
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from sqlalchemy import select

from server import cli
from server.db.base import Base
from server.db.models import Answer, Fact
from server.db.session import make_engine
from server.services.answers import get_answer, save_answer
from server.services.answers_io import export_answers, import_answers, read_workbook_rows

from .factories import add_fact, add_question

HEADERS = ["Question ID", "Section", "Question", "Answer", "Evidence / Interview Notes", "Respondent",
           "Interview Date", "Answer Source", "Agrees with Fact(s)?", "Disagreement Detail",
           "Carry into Oracle?", "Re-stamp?", "Fact Versions Used", "Answer Status", "Stale Reason",
           "Superseded Answer", "Facts Shown Stamp"]


def _workbook(path: Path, rows):
    wb = Workbook()
    ws = wb.active
    ws.title = "Answers"
    ws.append(HEADERS)
    for rec in rows:
        ws.append([rec.get(h) for h in HEADERS])
    summary = wb.create_sheet("Summary")
    summary["A1"] = '=COUNTIF(Answers!N:N,"Captured")'
    wb.create_sheet("Archive")
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def _seed(db):
    add_fact(db, "business_units", value=["CLIENT_BU"], type="list")
    add_question(db, "ZZZ-A-Q1", reads=["business_units"])
    add_question(db, "ZZZ-A-Q2")
    add_question(db, "ZZZ-A-Q3")
    db.commit()


ROWS = [
    {"Question ID": "ZZZ-A-Q1", "Answer": "Yes", "Evidence / Interview Notes": "n", "Respondent": "Bob",
     "Interview Date": datetime(2026, 10, 6), "Answer Source": "BA", "Agrees with Fact(s)?": "Yes",
     "Carry into Oracle?": "Yes - as is", "Re-stamp?": "Yes",
     "Fact Versions Used": "business_units@draft#abcd1234", "Answer Status": "Captured",
     "Facts Shown Stamp": "business_units@draft#abcd1234"},
    {"Question ID": "ZZZ-A-Q2"},                                    # nothing typed: not imported
    {"Question ID": "ZZZ-A-Q3", "Answer": "Maybe", "Interview Date": "2026-10-02"},
    {"Question ID": "GONE-Q1", "Answer": "orphan"},                  # not in the DB
]


def test_read_workbook_rows(tmp_path):
    _workbook(tmp_path / "ZZ_answers.xlsx", ROWS)
    rows = read_workbook_rows(tmp_path / "ZZ_answers.xlsx")
    assert set(rows) == {"ZZZ-A-Q1", "ZZZ-A-Q2", "ZZZ-A-Q3", "GONE-Q1"}
    assert rows["ZZZ-A-Q1"]["Respondent"] == "Bob"


def test_import_creates_answers_and_reports_the_rest(mem_db, tmp_path):
    _seed(mem_db)
    _workbook(tmp_path / "ZZ_answers.xlsx", ROWS)
    report = import_answers(mem_db, tmp_path)
    assert (report.created, report.skipped) == (2, 0)
    assert report.missing == ["GONE-Q1"]
    a = mem_db.get(Answer, "ZZZ-A-Q1")
    assert (a.answer, a.respondent, a.interview_date, a.answer_source) == ("Yes", "Bob", date(2026, 10, 6), "BA")
    assert a.version == 1 and a.updated_by == "import"
    assert a.fact_versions_used == "business_units@draft#abcd1234"
    assert mem_db.get(Answer, "ZZZ-A-Q2") is None
    assert mem_db.get(Answer, "ZZZ-A-Q3").interview_date == date(2026, 10, 2)


def test_import_skips_existing_unless_overwrite_and_reports_bad_rows(mem_db, tmp_path):
    _seed(mem_db)
    bad = [{"Question ID": "ZZZ-A-Q1", "Answer": "x", "Answer Source": "Robot"}]
    _workbook(tmp_path / "ZZ_answers.xlsx", bad)
    report = import_answers(mem_db, tmp_path)
    assert report.created == 0 and any("ZZZ-A-Q1" in p and "unsupported value" in p for p in report.problems)
    _workbook(tmp_path / "ZZ_answers.xlsx", ROWS)
    import_answers(mem_db, tmp_path)
    again = import_answers(mem_db, tmp_path)
    assert again.created == 0 and again.skipped == 2
    save_answer(mem_db, "ann", "ZZZ-A-Q3", {"Answer": "Changed"}, 1)
    over = import_answers(mem_db, tmp_path, overwrite=True)
    assert over.updated == 2
    mem_db.expire_all()
    assert mem_db.get(Answer, "ZZZ-A-Q3").answer == "Maybe" and mem_db.get(Answer, "ZZZ-A-Q3").version == 3


def test_import_ignores_backup_folder(mem_db, tmp_path):
    _seed(mem_db)
    _workbook(tmp_path / ".backup" / "ZZ_answers_old.xlsx", ROWS)
    assert import_answers(mem_db, tmp_path).created == 0


def test_export_writes_db_values_and_preserves_everything_else(mem_db, tmp_path):
    _seed(mem_db)
    _workbook(tmp_path / "ZZ_answers.xlsx", ROWS)
    import_answers(mem_db, tmp_path)
    save_answer(mem_db, "ann", "ZZZ-A-Q3", {"Answer": "Final", "Interview Date": "2026-10-09"}, 1)
    save_answer(mem_db, "ann", "ZZZ-A-Q2", {"Answer": "New", "Respondent": "Eve"}, 0)  # not typed in the workbook before
    report = export_answers(mem_db, tmp_path)
    assert (report.workbooks, report.rows) == (1, 3)
    assert report.problems == [] and len(report.backups) == 1 and report.backups[0].exists()
    wb = load_workbook(tmp_path / "ZZ_answers.xlsx")
    assert wb["Summary"]["A1"].value.startswith("=COUNTIF")  # formulas survive
    assert wb.sheetnames == ["Answers", "Summary", "Archive"]
    ws = wb["Answers"]
    header = [c.value for c in ws[1]]
    rows = {r[0].value: {h: c.value for h, c in zip(header, r)} for r in ws.iter_rows(min_row=2)}
    assert rows["ZZZ-A-Q3"]["Answer"] == "Final"
    assert rows["ZZZ-A-Q3"]["Interview Date"] == datetime(2026, 10, 9)
    assert rows["ZZZ-A-Q2"]["Answer"] == "New" and rows["ZZZ-A-Q2"]["Respondent"] == "Eve"
    assert rows["ZZZ-A-Q1"]["Re-stamp?"] is None
    assert rows["GONE-Q1"]["Answer"] == "orphan"  # rows the DB knows nothing about are untouched
    assert rows["ZZZ-A-Q1"]["Answer Status"] == "Captured"  # pipeline-owned columns are not written


def test_export_reports_answers_without_a_workbook_row(mem_db, tmp_path):
    _seed(mem_db)
    _workbook(tmp_path / "ZZ_answers.xlsx", [{"Question ID": "ZZZ-A-Q1"}])
    save_answer(mem_db, "ann", "ZZZ-A-Q3", {"Answer": "x"}, 0)
    report = export_answers(mem_db, tmp_path)
    assert report.unmatched == ["ZZZ-A-Q3"]


def test_round_trip_keeps_input_columns(mem_db, tmp_path):
    _seed(mem_db)
    _workbook(tmp_path / "ZZ_answers.xlsx", ROWS)
    import_answers(mem_db, tmp_path)
    export_answers(mem_db, tmp_path)
    again = read_workbook_rows(tmp_path / "ZZ_answers.xlsx")
    q1 = again["ZZZ-A-Q1"]
    assert (q1["Answer"], q1["Respondent"], q1["Answer Source"], q1["Carry into Oracle?"]) == (
        "Yes", "Bob", "BA", "Yes - as is")
    assert get_answer(mem_db, "ZZZ-A-Q1")["status"] == "Captured"


def test_cli_roundtrip(tmp_path, monkeypatch, capsys):
    url = f"sqlite:///{tmp_path / 'c.db'}"
    monkeypatch.setenv("ERP_DATABASE_URL", url)
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    from sqlalchemy.orm import Session

    with Session(engine) as db:
        _seed(db)
    folder = tmp_path / "answers"
    _workbook(folder / "ZZ_answers.xlsx", ROWS)
    assert cli.main(["import-answers", "--dir", str(folder)]) == 0
    assert "created=2" in capsys.readouterr().out
    assert cli.main(["export-answers", "--dir", str(folder)]) == 0
    assert "workbooks=1" in capsys.readouterr().out
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_answers_io.py -q`
Expected: FAIL (`ModuleNotFoundError: No module named 'server.services.answers_io'`).

- [ ] **Step 3: Implement**

`server/server/services/answers_io.py`:

```python
import os
import shutil
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from ..audit import record
from ..db.models import Answer, AnswerHistory, Question
from ..db.timeutil import utcnow
from .answer_rules import ATTR_TO_FIELD, FIELDS, AnswerValidationError, validate_updates
from .facts_io import IoReport

PIPE_ATTRS = {"Fact Versions Used": "fact_versions_used", "Facts Shown Stamp": "facts_shown_stamp",
              "Superseded Answer": "superseded_answer"}
INPUT_FIELDS = [name for name, (attr, _l) in FIELDS.items() if attr]  # excludes Re-stamp?


@dataclass
class ImportReport(IoReport):
    missing: list[str] = field(default_factory=list)


@dataclass
class ExportReport:
    workbooks: int = 0
    rows: int = 0
    unmatched: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    backups: list[Path] = field(default_factory=list)


def _cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def _workbooks(answers_dir: Path) -> list[Path]:
    return sorted(p for p in Path(answers_dir).glob("*_answers.xlsx") if not p.name.startswith("~"))


def read_workbook_rows(path: Path) -> dict[str, dict]:
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        if "Answers" not in wb.sheetnames:
            raise ValueError(f"{Path(path).name}: no Answers sheet")
        rows = wb["Answers"].iter_rows(values_only=True)
        header = next(rows, None) or ()
        if "Question ID" not in header:
            raise ValueError(f"{Path(path).name}: no Question ID column")
        out = {}
        for r in rows:
            rec = {h: v for h, v in zip(header, r) if h}
            if rec.get("Question ID"):
                out[str(rec["Question ID"]).strip()] = rec
        return out
    finally:
        wb.close()


def import_answers(db: Session, answers_dir: Path, *, overwrite: bool = False) -> ImportReport:
    report = ImportReport()
    for path in _workbooks(answers_dir):
        try:
            rows = read_workbook_rows(path)
        except (ValueError, OSError) as e:
            report.problems.append(str(e))
            continue
        for qid, rec in rows.items():
            typed = {name: _cell_text(rec.get(name)) for name in INPUT_FIELDS}
            typed = {k: v for k, v in typed.items() if v}
            if not typed:
                continue
            if db.get(Question, qid) is None:
                report.missing.append(qid)
                continue
            try:
                values, _restamp = validate_updates(typed)
            except AnswerValidationError as e:
                report.problems.append(f"{path.name} {qid}: {e}")
                continue
            for name, attr in PIPE_ATTRS.items():
                values[attr] = _cell_text(rec.get(name))
            existing = db.get(Answer, qid)
            if existing is not None and not overwrite:
                report.skipped += 1
                continue
            changes = {ATTR_TO_FIELD[a]: ["" if existing is None else _cell_text(getattr(existing, a)),
                                          _cell_text(v)] for a, v in values.items() if a in ATTR_TO_FIELD}
            if existing is None:
                row = Answer(question_id=qid, version=1, updated_by="import", updated_at=utcnow(),
                             **{a: ("" if v is None and a != "interview_date" else v)
                                for a, v in values.items()})
                db.add(row)
                report.created += 1
            else:
                for attr, v in values.items():
                    setattr(existing, attr, v)
                existing.version += 1
                existing.updated_by, existing.updated_at = "import", utcnow()
                row = existing
                report.updated += 1
            db.flush()
            db.add(AnswerHistory(question_id=qid, version=row.version, changed_by="import",
                                 changes=changes))
    record(db, "cli", "answers_imported",
           f"created={report.created} updated={report.updated} skipped={report.skipped} "
           f"missing={len(report.missing)}", commit=False)
    db.commit()
    return report


def export_answers(db: Session, answers_dir: Path) -> ExportReport:
    report = ExportReport()
    db_rows = {a.question_id: a for a in db.query(Answer).all()}
    matched: set[str] = set()
    for path in _workbooks(answers_dir):
        try:
            wb = load_workbook(path)
            if "Answers" not in wb.sheetnames:
                raise ValueError("no Answers sheet")
            ws = wb["Answers"]
            cols = {c.value: c.column for c in ws[1] if c.value}
            if "Question ID" not in cols:
                raise ValueError("no Question ID column")
            changed = 0
            for r in range(2, ws.max_row + 1):
                qid = ws.cell(row=r, column=cols["Question ID"]).value
                row = db_rows.get(str(qid).strip()) if qid else None
                if row is None:
                    continue
                matched.add(row.question_id)
                for name in INPUT_FIELDS:
                    if name not in cols:
                        continue
                    value = getattr(row, FIELDS[name][0])
                    cell = ws.cell(row=r, column=cols[name])
                    if name == "Interview Date":
                        cell.value = value
                        if value is not None:
                            cell.number_format = "yyyy-mm-dd"
                    else:
                        cell.value = value or None
                for name, attr in PIPE_ATTRS.items():
                    if name in cols:
                        ws.cell(row=r, column=cols[name]).value = getattr(row, attr) or None
                if "Re-stamp?" in cols:
                    ws.cell(row=r, column=cols["Re-stamp?"]).value = None
                changed += 1
            folder = path.parent / ".backup"
            folder.mkdir(exist_ok=True)
            backup = folder / f"{path.stem}_export_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.xlsx"
            shutil.copy2(path, backup)
            tmp = path.with_name(f"~{path.name}")
            wb.save(tmp)
            os.replace(tmp, path)
            report.backups.append(backup)
            report.workbooks += 1
            report.rows += changed
        except (ValueError, OSError) as e:  # includes PermissionError when Excel has the file open
            report.problems.append(f"{path.name}: {e}")
    report.unmatched = sorted(set(db_rows) - matched)
    return report
```

Add to `server/server/cli.py`: imports `from .services.answers_io import export_answers, import_answers`, the handlers

```python
def _answers_dir(args, settings: Settings) -> Path:
    return Path(args.dir or settings.repo_root / "data" / "collected" / "answers")


def _import_answers(db: Session, args, settings: Settings) -> int:
    r = import_answers(db, _answers_dir(args, settings), overwrite=args.overwrite)
    print(f"created={r.created} updated={r.updated} skipped={r.skipped} missing={len(r.missing)}")
    for q in r.missing:
        print("  not in the catalog:", q)
    for p in r.problems:
        print("  problem:", p)
    return 0


def _export_answers(db: Session, args, settings: Settings) -> int:
    r = export_answers(db, _answers_dir(args, settings))
    print(f"workbooks={r.workbooks} rows={r.rows} unmatched={len(r.unmatched)}")
    for q in r.unmatched:
        print("  no workbook row:", q)
    for p in r.problems:
        print("  problem:", p)
    return 1 if r.problems else 0
```

register them in `HANDLERS` as `"import-answers"` and `"export-answers"`, and add to `build_parser`:

```python
    ia = sub.add_parser("import-answers")
    ia.add_argument("--dir")
    ia.add_argument("--overwrite", action="store_true")
    ea = sub.add_parser("export-answers")
    ea.add_argument("--dir")
```

- [ ] **Step 4: Run to verify pass**

Run: `python -m pytest tests/test_answers_io.py tests/test_facts_io.py tests/test_cli.py -q`
Expected: all pass. If `test_export_writes_db_values_and_preserves_everything_else` fails on the datetime comparison, openpyxl returns `datetime` for date cells; compare accordingly rather than changing what is written.

- [ ] **Step 5: Commit**

```bash
git add server/server/services/answers_io.py server/server/cli.py server/tests/test_answers_io.py
git commit -m "feat(server): import/export answers between the DB and the answer workbooks"
```

---

### Task 13: Postgres test mode, runbook, container polish

**Files:**
- Create: `server/docker-compose.pg-test.yml`, `server/docs/server.md`, `server/tests/test_postgres_only.py`
- Modify: `server/tests/conftest.py`, `server/Dockerfile`
- (`.gitignore` is already updated for the new layout and needs no change.)

**Interfaces:**
- Consumes: Alembic migrations 0001-0003, `app`/`client` fixtures.
- Produces: when `ERP_TEST_DATABASE_URL` is set, the `app` fixture runs against that Postgres database (schema built by `alembic upgrade head`, all tables truncated before every test); the URL's database name must end in `_test`, otherwise the test session aborts. Postgres-only tests are skipped without the variable.

- [ ] **Step 1: Write the Postgres-only tests**

`server/tests/test_postgres_only.py`:

```python
import os
from datetime import timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DataError, IntegrityError

from server.db.models import AuditLog, Fact, User, UserSession
from server.db.timeutil import utcnow

pytestmark = pytest.mark.skipif(not os.environ.get("ERP_TEST_DATABASE_URL"),
                                reason="needs ERP_TEST_DATABASE_URL (a Postgres database named *_test)")


def test_actor_longer_than_100_chars_is_rejected(app):
    with app.state.sessionmaker() as db:
        db.add(AuditLog(actor="a" * 150, action="x", detail=""))
        with pytest.raises(DataError):
            db.commit()


def test_role_check_constraint_is_enforced(app):
    with app.state.sessionmaker() as db:
        db.add(User(username="x", password_hash="h", role="god"))
        with pytest.raises(IntegrityError):
            db.commit()


def test_fact_status_check_constraint_is_enforced(app):
    with app.state.sessionmaker() as db:
        db.add(Fact(key="k", label="k", owner="GL", type="text", status="Maybe", value="v"))
        with pytest.raises(IntegrityError):
            db.commit()


def test_duplicate_username_is_a_unique_violation(app):
    with app.state.sessionmaker() as db:
        db.add(User(username="a", password_hash="h", role="viewer"))
        db.commit()
        db.add(User(username="a", password_hash="h", role="viewer"))
        with pytest.raises(IntegrityError):
            db.commit()


def test_timestamps_round_trip_timezone_aware(app):
    with app.state.sessionmaker() as db:
        db.add(User(username="a", password_hash="h", role="viewer"))
        db.flush()
        uid = db.scalar(select(User.id))
        db.add(UserSession(id="s1", user_id=uid, expires_at=utcnow() + timedelta(hours=1)))
        db.commit()
        row = db.get(UserSession, "s1")
        assert row.expires_at.tzinfo is not None


def test_json_columns_are_native_json(app):
    with app.state.sessionmaker() as db:
        kinds = {r[0] for r in db.execute(text(
            "select data_type from information_schema.columns "
            "where table_name in ('questions','facts','answer_history') "
            "and column_name in ('catalog_refs','reads_facts','confirms_facts','value','changes')"))}
    assert kinds == {"json"}
```

- [ ] **Step 2: Run to verify skip, then implement the fixtures**

Run: `python -m pytest tests/test_postgres_only.py -q`
Expected: all skipped.

Replace `server/tests/conftest.py` with:

```python
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url

from server.app import create_app
from server.config import Settings

PG_URL = os.environ.get("ERP_TEST_DATABASE_URL")


@pytest.fixture(scope="session")
def _pg_schema():
    """With ERP_TEST_DATABASE_URL set: rebuild the schema once per session from the Alembic migrations."""
    if not PG_URL:
        yield
        return
    from alembic import command
    from alembic.config import Config

    from server.db.session import make_engine

    name = make_url(PG_URL).database or ""
    if not name.endswith("_test"):
        pytest.exit(f"refusing to wipe database '{name}': ERP_TEST_DATABASE_URL must name a *_test database",
                    returncode=2)
    engine = make_engine(PG_URL)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    previous = os.environ.get("ERP_DATABASE_URL")
    os.environ["ERP_DATABASE_URL"] = PG_URL
    try:
        command.upgrade(Config("alembic.ini"), "head")
    finally:
        if previous is None:
            os.environ.pop("ERP_DATABASE_URL", None)
        else:
            os.environ["ERP_DATABASE_URL"] = previous
    yield
    engine.dispose()


@pytest.fixture
def settings():
    return Settings(database_url=PG_URL or "sqlite://", secret_key="test-secret", env="test")


@pytest.fixture
def app(settings, _pg_schema):
    from server.db import models  # noqa: F401  (register tables)
    from server.db.base import Base

    app = create_app(settings)
    if PG_URL:
        names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
        with app.state.engine.begin() as conn:
            conn.execute(text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))
    else:
        Base.metadata.create_all(app.state.engine)
    yield app
    if PG_URL:
        app.state.engine.dispose()


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def mem_db():
    """A plain in-memory SQLite session with the full schema (no app)."""
    from sqlalchemy.orm import Session

    from server.db import models  # noqa: F401
    from server.db.base import Base
    from server.db.session import make_engine

    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
```

- [ ] **Step 3: Add compose override, Dockerfile logging, runbook** (commands in this task run from `server/`)

`server/docker-compose.pg-test.yml`:

```yaml
# Publishes the compose Postgres on 127.0.0.1:55432 for the test suite only.
#   ERP_DB_PASSWORD=devpass docker compose -f docker-compose.yml -f docker-compose.pg-test.yml up -d db
services:
  db:
    ports:
      - "127.0.0.1:55432:5432"
```

In `server/Dockerfile` replace the `CMD` line with:

```dockerfile
CMD ["sh", "-c", "echo 'applying migrations' && python -m alembic upgrade head && echo 'migrations applied' && uvicorn server.app:create_app --factory --host 0.0.0.0 --port 8000"]
```

`server/docs/server.md`:

````markdown
# ERP Discovery server: runbook

All commands run from the `server/` folder. The compose build context is the repository root
(`context: ..`), so the image gets `local/generator`, `data/collected/{catalog,questionnaires,roles}`
and `local/viewer` from the checkout. Facts and answers are never baked into the image.

## Run locally with Docker (Postgres)

```bash
export ERP_DB_PASSWORD=devpass
export ERP_SECRET_KEY=$(python -c "import secrets;print(secrets.token_urlsafe(48))")
export ERP_COOKIE_SECURE=false          # plain-HTTP testing only; production needs a TLS proxy
docker compose up --build -d
docker compose exec app python -m server.cli create-user admin admin   # prompts for a password
docker compose exec app python -m server.cli sync-catalog              # about 2-3 minutes
```

The app listens on `127.0.0.1:8000` only. Build from a clean checkout so uncommitted edits do not
end up in the image.

Behind a reverse proxy that rewrites the Host header, same-origin writes are rejected (403) until
the public origin is listed in `ERP_ALLOWED_ORIGINS`. It is a JSON list, for example
`ERP_ALLOWED_ORIGINS='["https://erp.example.org"]'` (a comma-separated value fails at startup);
entries are compared as exact strings, without a trailing slash.

## Move existing facts and answers into the server (one-time cutover)

```bash
docker compose cp ../data/collected/facts/. app:/app/data/collected/facts/      # shared_facts.yaml, .fact_state.json
docker compose cp ../data/collected/answers/. app:/app/data/collected/answers/  # the <PREFIX>_answers.xlsx workbooks
docker compose exec app python -m server.cli import-facts
docker compose exec app python -m server.cli import-answers
```

Then assign module owners so editors can confirm their facts:
`PUT /api/users/<username>/fact-owners` with `{"owners": ["GL", "Finance"]}` (admin).

## Keep the existing pipeline working

After editing in the app, export before running `run_discovery.py`:

```bash
docker compose exec app python -m server.cli export-facts --force
docker compose exec app python -m server.cli export-answers
docker compose cp app:/app/data/collected/facts/. ../data/collected/facts/
docker compose cp app:/app/data/collected/answers/. ../data/collected/answers/
```

`export-facts --force` overwrites `shared_facts.yaml` (a backup goes to `data/collected/facts/.backup/`).
Hand edits to that file are lost.

## Tests

```bash
python -m pytest tests -q                       # SQLite, from server/

# Against the real Postgres (database name must end in _test):
ERP_DB_PASSWORD=devpass docker compose -f docker-compose.yml -f docker-compose.pg-test.yml up -d db
docker compose exec db psql -U erp -c "CREATE DATABASE erp_test"
ERP_TEST_DATABASE_URL=postgresql+psycopg://erp:devpass@127.0.0.1:55432/erp_test python -m pytest tests -q
```

The viewer and generator tests live in `local/tests/` and run from the repository root:
`python -m pytest local/tests -q`.
````

- [ ] **Step 4: Verify on SQLite and on Postgres** (from `server/`)

Run: `python -m pytest tests -q`
Expected: all pass; `test_postgres_only.py` skipped.

Then, with Docker running (use a throwaway password and the project name `erpverify` so other containers are untouched):

```bash
ERP_DB_PASSWORD=devpass ERP_SECRET_KEY=$(python -c "import secrets;print(secrets.token_urlsafe(48))") docker compose -p erpverify -f docker-compose.yml -f docker-compose.pg-test.yml up -d db
docker compose -p erpverify exec -T db psql -U erp -c "CREATE DATABASE erp_test"
ERP_TEST_DATABASE_URL=postgresql+psycopg://erp:devpass@127.0.0.1:55432/erp_test python -m pytest tests -q
docker compose -p erpverify down -v
```

Then, with the compose stack for the app itself up (`docker compose -p erpverify up -d --build`), prove the image layout works for fact logic, which resolves the generator through `ERP_REPO_ROOT` (Task 14): `docker compose -p erpverify exec -T app python -c "from server.services import fact_logic as f; print(f.vhash('x'))"` must print an 8-character hash; then `docker compose -p erpverify down -v`.

Expected: the suite passes on Postgres including `test_postgres_only.py` (6 tests). Any test that fails only on Postgres is a real defect to fix in the code under test (record it in the commit message); do not skip it. If Docker is not running, say so and report that the Postgres run was not performed.

- [ ] **Step 5: Commit**

```bash
git add server/docker-compose.pg-test.yml server/docs/server.md server/Dockerfile server/tests/conftest.py server/tests/test_postgres_only.py
git commit -m "test(server): run the API suite against real Postgres; add runbook"
```

---

## Self-Review

**Spec coverage:** 4.1 sessions (Task 2); 4.2 CSRF + Strict cookie (Task 3); 4.3 atomic audit (Task 1, used in every later service); 4.4 throttling (Task 4); 4.5 user management + last-admin guard (Task 5); 4.6 role CHECK (Task 5, migration 0002); 5 data model (Task 7, migration 0003; `reads_facts` filled by sync); 6.1 validation (Task 8, with local/viewer/generator parity tests); 6.2 locking (Task 8); 6.3 status/staleness, re-stamp, first-save stamp (Tasks 6 and 8); 6.4 facts authority, confirm/edit semantics, owners (Task 9); 7 API table (Tasks 5, 10); 8 CLI import/export (Tasks 11, 12); 9 testing: generator parity (Tasks 6, 8), validation parity (Task 8), locking and atomicity (Task 8), authorization matrix (Tasks 9, 10, plus the existing route-auth guard), hardening (Tasks 2-5), round trips (Tasks 11, 12), migration drift (Task 5, extended in 7), real Postgres (Task 13). Out of scope as in the spec: UI, catalog-sync speedups, questionnaire rendering from the DB, the consolidated workbook, Entra ID.

**Placeholder scan:** every code step carries complete code; the only conditional instructions are about an attribute-name clash in `FactVersion` (Task 7 step 3), the viewer constants' exact shape (Task 8 step 3) and openpyxl datetime handling (Task 12 step 4), each with a concrete fallback.

**Type consistency:** `record(..., commit=False)` is used identically in Tasks 1, 5, 8, 9, 11, 12. `create_session/resolve_session/revoke_session/revoke_user_sessions` (Task 2) are used by Tasks 4 and 5 with the same signatures. `FactView/FactVersionView` fields (Task 6) match `load_fact_views` and `fact_dict` (Tasks 8-9) and the factories (Task 7). `save_answer(db, actor, question_id, updates, expected_version)` (Task 8) is called identically by the router (Task 10). `IoReport` (Task 11) is the base of `ImportReport` (Task 12). Migration table and column definitions are checked against the models by `test_no_schema_drift_after_upgrade` (Tasks 5 and 7).

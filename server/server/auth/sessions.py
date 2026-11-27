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

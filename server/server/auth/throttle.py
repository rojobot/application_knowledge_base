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

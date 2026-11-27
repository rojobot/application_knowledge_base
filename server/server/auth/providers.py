from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import User
from .passwords import hash_password, verify_password

# Verified against when the user is unknown/inactive so timing does not reveal valid usernames.
_DUMMY_HASH = hash_password("dummy-password-for-timing-equalisation")


class AuthProvider(Protocol):
    def authenticate(self, db: Session, username: str, password: str) -> User | None: ...


class LocalProvider:
    """Username + argon2 password stored in the users table."""

    def authenticate(self, db: Session, username: str, password: str) -> User | None:
        user = db.scalar(select(User).where(User.username == username))
        if user is None or not user.active:
            verify_password(password, _DUMMY_HASH)
            return None
        return user if verify_password(password, user.password_hash) else None


_PROVIDERS = {"local": LocalProvider}  # an "entra" provider is added here later


def get_provider(name: str) -> AuthProvider:
    try:
        return _PROVIDERS[name]()
    except KeyError:
        raise ValueError(f"unknown auth provider: {name}") from None

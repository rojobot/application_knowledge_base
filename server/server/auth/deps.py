from collections.abc import Iterator

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..db.models import ROLE_RANK, Role, User
from .sessions import COOKIE_NAME, resolve_session


def get_db(request: Request) -> Iterator[Session]:
    db = request.app.state.sessionmaker()
    try:
        yield db
    finally:
        db.close()


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = resolve_session(db, request.app.state.settings, request.cookies.get(COOKIE_NAME))
    if user is None:
        raise HTTPException(status_code=401, detail="not signed in")
    return user


def require_role(minimum: Role):
    def dep(user: User = Depends(current_user)) -> User:
        if ROLE_RANK[Role(user.role)] < ROLE_RANK[minimum]:
            raise HTTPException(status_code=403, detail="insufficient role")
        return user

    return dep

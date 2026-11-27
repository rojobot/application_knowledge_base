from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..audit import record
from ..auth.deps import current_user, get_db
from ..auth.limits import PASSWORD_MAX, USERNAME_MAX
from ..auth.providers import get_provider
from ..auth.sessions import COOKIE_NAME, create_session, revoke_session
from ..auth.throttle import purge_old_attempts, record_attempt, retry_after
from ..db.models import User

router = APIRouter(prefix="/api/auth")


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=USERNAME_MAX)
    password: str = Field(min_length=1, max_length=PASSWORD_MAX)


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


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    settings = request.app.state.settings
    user = revoke_session(db, settings, request.cookies.get(COOKIE_NAME))
    if user is not None:
        record(db, user.username, "logout", commit=False)
    db.commit()
    response.delete_cookie(COOKIE_NAME, httponly=True, samesite="strict", secure=settings.cookie_secure)
    return {"status": "ok"}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"username": user.username, "role": user.role}

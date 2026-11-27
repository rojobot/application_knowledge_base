from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..audit import record
from ..auth.deps import get_db, require_role
from ..auth.limits import PASSWORD_MAX, PASSWORD_MIN, USERNAME_MAX
from ..auth.passwords import hash_password
from ..auth.sessions import revoke_user_sessions
from ..db.models import Role, User

router = APIRouter(prefix="/api/users")


class NewUser(BaseModel):
    username: str = Field(min_length=1, max_length=USERNAME_MAX)
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)
    role: Role


@router.post("", status_code=201)
def create_user(body: NewUser, admin: User = Depends(require_role(Role.admin)),
                db: Session = Depends(get_db)):
    db.add(User(username=body.username, password_hash=hash_password(body.password),
                role=body.role.value))
    record(db, admin.username, "user_created", f"{body.username}:{body.role.value}", commit=False)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="username already exists") from None
    return {"username": body.username, "role": body.role.value}


@router.get("")
def list_users(_: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    return [{"username": u.username, "role": u.role, "active": u.active}
            for u in db.scalars(select(User).order_by(User.username))]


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

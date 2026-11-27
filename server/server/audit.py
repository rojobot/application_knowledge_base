from sqlalchemy.orm import Session

from .db.models import AuditLog


def record(db: Session, actor: str, action: str, detail: str = "", *, commit: bool = True) -> None:
    """Add an audit row. Pass commit=False to make it part of the caller's transaction."""
    db.add(AuditLog(actor=actor, action=action, detail=detail))
    if commit:
        db.commit()

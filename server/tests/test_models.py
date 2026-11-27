from sqlalchemy.orm import Session

from server.db.base import Base
from server.db.models import Question, QuestionnaireModule, ROLE_RANK, Role, User
from server.db.session import make_engine


def test_roles_are_ordered():
    assert ROLE_RANK[Role.viewer] < ROLE_RANK[Role.editor] < ROLE_RANK[Role.admin]


def test_question_roundtrip():
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(username="a", password_hash="x", role=Role.admin.value))
        db.add(QuestionnaireModule(prefix="GL", title="General Ledger", version="v1"))
        db.add(Question(id="GLG-ENT-Q1", module_prefix="GL", section="S",
                        process_code="GLG-ENT", text="t", note="n",
                        catalog_refs=["GLG-ENT-01"]))
        db.commit()
        q = db.get(Question, "GLG-ENT-Q1")
        assert q.catalog_refs == ["GLG-ENT-01"]
        assert q.retired is False

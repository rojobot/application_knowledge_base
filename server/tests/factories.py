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

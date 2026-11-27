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

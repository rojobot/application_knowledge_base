import pytest
from fastapi.testclient import TestClient

from server.app import create_app
from server.config import Settings


@pytest.fixture
def settings():
    return Settings(database_url="sqlite://", secret_key="test-secret", env="test")


@pytest.fixture
def app(settings):
    from server.db.base import Base
    from server.db import models  # noqa: F401  (register tables)

    app = create_app(settings)
    Base.metadata.create_all(app.state.engine)
    return app


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def mem_db():
    """A plain in-memory SQLite session with the full schema (no app)."""
    from sqlalchemy.orm import Session

    from server.db import models  # noqa: F401
    from server.db.base import Base
    from server.db.session import make_engine

    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session

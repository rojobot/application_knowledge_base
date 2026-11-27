import pytest
from pydantic import ValidationError

from server.app import create_app
from server.config import DEFAULT_SECRET, Settings


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_prod_refuses_default_secret():
    with pytest.raises(RuntimeError, match="ERP_SECRET_KEY"):
        create_app(Settings(database_url="sqlite://", env="prod", secret_key=DEFAULT_SECRET))


def test_unknown_env_fails_validation():
    with pytest.raises(ValidationError):
        Settings(env="production")


def test_prod_refuses_short_secret():
    with pytest.raises(RuntimeError, match="ERP_SECRET_KEY"):
        create_app(Settings(database_url="sqlite://", env="prod", secret_key="x" * 10))


def test_prod_accepts_long_secret():
    app = create_app(Settings(database_url="sqlite://", env="prod", secret_key="x" * 32))
    assert app is not None

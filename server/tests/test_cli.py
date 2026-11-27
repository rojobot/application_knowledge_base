from sqlalchemy import select
from sqlalchemy.orm import Session

from server import cli
from server.auth.passwords import verify_password
from server.db.base import Base
from server.db.models import User
from server.db.session import make_engine


def test_create_user_cli(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'c.db'}"
    monkeypatch.setenv("ERP_DATABASE_URL", url)
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    monkeypatch.setattr("getpass.getpass", lambda prompt="": "pw-pw-pw-pw-1")
    assert cli.main(["create-user", "boss", "admin"]) == 0
    with Session(engine) as db:
        u = db.scalar(select(User).where(User.username == "boss"))
        assert u.role == "admin"
        assert verify_password("pw-pw-pw-pw-1", u.password_hash)


def test_create_user_cli_rejects_short_password(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'c.db'}"
    monkeypatch.setenv("ERP_DATABASE_URL", url)
    Base.metadata.create_all(make_engine(url))
    monkeypatch.setattr("getpass.getpass", lambda prompt="": "short")
    assert cli.main(["create-user", "boss", "admin"]) == 1

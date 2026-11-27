from server.auth.passwords import hash_password
from server.db.models import User

PASSWORD = "pw-pw-pw-pw-1"


def make_user(app, username, role, password=PASSWORD):
    with app.state.sessionmaker() as db:
        db.add(User(username=username, password_hash=hash_password(password), role=role))
        db.commit()


def login(client, username, password=PASSWORD):
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text

from fastapi.testclient import TestClient

from server.app import create_app
from server.config import Settings

from .helpers import PASSWORD, make_user

LOGIN = {"username": "ann", "password": PASSWORD}


def test_cross_origin_post_is_rejected(app, client):
    make_user(app, "ann", "editor")
    r = client.post("/api/auth/login", json=LOGIN, headers={"Origin": "http://evil.example"})
    assert r.status_code == 403
    assert r.json() == {"detail": "cross-site request rejected"}


def test_same_origin_post_is_allowed(app, client):
    make_user(app, "ann", "editor")
    r = client.post("/api/auth/login", json=LOGIN, headers={"Origin": "http://testserver"})
    assert r.status_code == 200


def test_post_without_origin_is_allowed(app, client):
    make_user(app, "ann", "editor")
    assert client.post("/api/auth/login", json=LOGIN).status_code == 200


def test_sec_fetch_site_cross_site_is_rejected(app, client):
    make_user(app, "ann", "editor")
    r = client.post("/api/auth/login", json=LOGIN, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403
    ok = client.post("/api/auth/login", json=LOGIN, headers={"Sec-Fetch-Site": "same-origin"})
    assert ok.status_code == 200


def test_null_origin_is_rejected(client):
    r = client.post("/api/auth/login", json=LOGIN, headers={"Origin": "null"})
    assert r.status_code == 403


def test_get_requests_are_never_blocked(client):
    r = client.get("/healthz", headers={"Origin": "http://evil.example"})
    assert r.status_code == 200


def test_allowed_origins_setting_permits_a_listed_origin():
    from server.db import models  # noqa: F401
    from server.db.base import Base

    settings = Settings(database_url="sqlite://", secret_key="test-secret", env="test",
                        allowed_origins=["https://app.example"])
    app = create_app(settings)
    Base.metadata.create_all(app.state.engine)
    with TestClient(app) as c:
        listed = c.post("/api/auth/login", json=LOGIN, headers={"Origin": "https://app.example"})
        other = c.post("/api/auth/login", json=LOGIN, headers={"Origin": "https://other.example"})
    assert listed.status_code == 401  # got past the guard; credentials are unknown
    assert other.status_code == 403


def test_session_cookie_is_strict_and_httponly(app, client):
    make_user(app, "ann", "editor")
    r = client.post("/api/auth/login", json=LOGIN)
    header = r.headers["set-cookie"].lower()
    assert "samesite=strict" in header and "httponly" in header


def test_logout_clears_the_cookie_with_matching_flags(app, client):
    make_user(app, "ann", "editor")
    client.post("/api/auth/login", json=LOGIN)
    r = client.post("/api/auth/logout")
    header = r.headers["set-cookie"].lower()
    assert "samesite=strict" in header and "httponly" in header


def test_malformed_origin_is_rejected_not_a_500(client):
    """Malformed Origin header (e.g., http://[) must return 403, not 500."""
    r = client.post("/api/auth/login", json=LOGIN, headers={"Origin": "http://["})
    assert r.status_code == 403
    assert r.json() == {"detail": "cross-site request rejected"}


def test_empty_origin_is_rejected(client):
    """Empty Origin header must be rejected."""
    r = client.post("/api/auth/login", json=LOGIN, headers={"Origin": ""})
    assert r.status_code == 403
    assert r.json() == {"detail": "cross-site request rejected"}


def test_put_patch_and_delete_are_guarded(client):
    """PUT, PATCH, and DELETE with cross-origin must be rejected; same requests without Origin must reach routing."""
    evil_origin = "http://evil.example"
    # With Origin header: all should be rejected with 403
    assert client.put("/api/nope", json={}, headers={"Origin": evil_origin}).status_code == 403
    assert client.patch("/api/nope", json={}, headers={"Origin": evil_origin}).status_code == 403
    assert client.delete("/api/nope", headers={"Origin": evil_origin}).status_code == 403

    # Without Origin header: all should reach routing (404 or 405, not 403)
    assert client.put("/api/nope", json={}).status_code in (404, 405)
    assert client.patch("/api/nope", json={}).status_code in (404, 405)
    assert client.delete("/api/nope").status_code in (404, 405)


def test_secure_cookie_flag_follows_settings(app):
    """When cookie_secure=True, Set-Cookie must include secure flag."""
    from server.db.base import Base
    from server.db import models  # noqa: F401

    settings = Settings(database_url="sqlite://", secret_key="test-secret", env="test", cookie_secure=True)
    secure_app = create_app(settings)
    Base.metadata.create_all(secure_app.state.engine)
    make_user(secure_app, "ann", "editor")
    with TestClient(secure_app) as c:
        r = c.post("/api/auth/login", json=LOGIN)
        assert r.status_code == 200
        header = r.headers["set-cookie"].lower()
        assert "secure" in header and "httponly" in header and "samesite=strict" in header


def test_logout_expires_the_cookie(app, client):
    """Logout Set-Cookie must include max-age=0; with cookie_secure=True it must also include secure."""
    make_user(app, "ann", "editor")
    client.post("/api/auth/login", json=LOGIN)
    r = client.post("/api/auth/logout")
    header = r.headers["set-cookie"].lower()
    assert "max-age=0" in header

    # Also test with secure cookies
    from server.db.base import Base
    from server.db import models  # noqa: F401

    settings = Settings(database_url="sqlite://", secret_key="test-secret", env="test", cookie_secure=True)
    secure_app = create_app(settings)
    Base.metadata.create_all(secure_app.state.engine)
    make_user(secure_app, "ann", "editor")
    with TestClient(secure_app) as c:
        c.post("/api/auth/login", json=LOGIN)
        r = c.post("/api/auth/logout")
        header = r.headers["set-cookie"].lower()
        assert "max-age=0" in header and "secure" in header

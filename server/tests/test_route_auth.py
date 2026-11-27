import re

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from server.app import create_app
from server.config import Settings

# POST /api/auth/login must be open (it creates the session). POST /api/auth/logout
# is intentionally unauthenticated: it only clears the caller's own cookie.
OPEN = {("POST", "/api/auth/login"), ("POST", "/api/auth/logout")}


def test_every_api_route_requires_auth(app, client):
    checked = 0
    for route in app.routes:
        if not isinstance(route, APIRoute) or not route.path.startswith("/api/"):
            continue
        for method in route.methods - {"HEAD", "OPTIONS"}:
            if (method, route.path) in OPEN:
                continue
            path = re.sub(r"\{[^}]+\}", "dummy", route.path)
            r = client.request(method, path)
            assert r.status_code == 401, f"{method} {route.path} -> {r.status_code}"
            checked += 1
    assert checked > 0


def test_prod_hides_docs_routes():
    app = create_app(Settings(database_url="sqlite://", env="prod", secret_key="x" * 40))
    c = TestClient(app)
    for p in ("/docs", "/redoc", "/openapi.json"):
        assert c.get(p).status_code == 404, p

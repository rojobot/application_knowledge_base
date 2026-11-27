from .helpers import login, make_user


def _seed(client, app):
    make_user(app, "root", "admin")
    login(client, "root")
    r = client.post("/api/admin/catalog/sync", params={"only": "glg", "questionnaires": "gl"})
    assert r.status_code == 200, r.text
    return r.json()


def test_catalog_requires_login(client):
    assert client.get("/api/guides").status_code == 401


def test_sync_endpoint_admin_only(app, client):
    make_user(app, "ed", "editor")
    login(client, "ed")
    assert client.post("/api/admin/catalog/sync").status_code == 403


def test_read_endpoints(app, client):
    report = _seed(client, app)
    assert report["guides"] == 1
    guides = client.get("/api/guides").json()
    assert [g["id"] for g in guides] == ["GLG"]
    procs = client.get("/api/processes", params={"guide": "GLG"}).json()
    assert any(p["id"] == "GLG-ENT-01" for p in procs)
    qs = client.get("/api/questions", params={"module": "GL"}).json()
    assert any(q["id"] == "GLG-ENT-Q1" for q in qs)
    assert all(not q["retired"] for q in qs)


def test_viewer_can_read(app, client):
    _seed(client, app)
    client.post("/api/auth/logout")
    make_user(app, "vi", "viewer")
    login(client, "vi")
    assert client.get("/api/guides").status_code == 200

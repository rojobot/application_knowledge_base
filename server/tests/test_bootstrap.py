from server.bootstrap import ensure_env


def test_ensure_env_fills_placeholder_secret(tmp_path):
    (tmp_path / ".env.example").write_text(
        "ERP_SECRET_KEY=CHANGE-ME\nERP_DATABASE_URL=sqlite:///./erp.db\n", encoding="utf-8")
    ensure_env(tmp_path)
    text = (tmp_path / ".env").read_text(encoding="utf-8")
    secret = text.split("ERP_SECRET_KEY=", 1)[1].splitlines()[0]
    assert secret != "CHANGE-ME"
    assert len(secret) >= 32
    assert "sqlite:///./erp.db" in text


def test_ensure_env_keeps_an_existing_secret(tmp_path):
    original = "ERP_SECRET_KEY=" + ("k" * 40) + "\nERP_DATABASE_URL=sqlite:///./erp.db\n"
    (tmp_path / ".env").write_text(original, encoding="utf-8")
    ensure_env(tmp_path)
    assert (tmp_path / ".env").read_text(encoding="utf-8") == original

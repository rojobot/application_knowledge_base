"""First-run preparation for a copied IIS folder: write .env if needed, then migrate the database.

HttpPlatformHandler starts `python -m server.serve`, which calls prepare(). The scripts that create a user or
load the catalog call `python -m server.bootstrap` first, so they see the same database.
"""
from __future__ import annotations

import os
import re
import secrets
from pathlib import Path

_PLACEHOLDER = re.compile(r"(?m)^ERP_SECRET_KEY=CHANGE-ME\s*$")
_FALLBACK_ENV = "ERP_SECRET_KEY=CHANGE-ME\nERP_DATABASE_URL=sqlite:///./erp.db\n"


def site_root() -> Path:
    """Folder that contains server/, migrations/ and alembic.ini. In dist/server that is the IIS site root."""
    return Path(__file__).resolve().parents[1]


def ensure_env(root: Path) -> None:
    """Create .env from .env.example, and replace a placeholder secret. An existing secret is left as it is."""
    path = root / ".env"
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        if not _PLACEHOLDER.search(text):
            return
    else:
        example = root / ".env.example"
        text = example.read_text(encoding="utf-8") if example.is_file() else _FALLBACK_ENV
    key = secrets.token_urlsafe(48)
    if not _PLACEHOLDER.search(text):
        text = f"ERP_SECRET_KEY={key}\n" + text
    else:
        text = _PLACEHOLDER.sub(f"ERP_SECRET_KEY={key}", text, count=1)
    path.write_text(text, encoding="utf-8")


def prepare(root: Path | None = None) -> Path:
    """Make the site folder ready to serve. Safe to run again: the secret and the database are kept."""
    root = root or site_root()
    os.chdir(root)
    ensure_env(root)
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "migrations"))
    command.upgrade(cfg, "head")
    return root


if __name__ == "__main__":
    prepare()

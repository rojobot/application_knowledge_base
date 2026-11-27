from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET = "dev-only-change-me"


def find_repo_root() -> Path:
    """The folder that holds local/generator and data/collected: the repository root, or the root of dist/server.
    Found by walking up from this file, so it works wherever the package sits."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "local" / "generator").is_dir():
            return parent
    return here.parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ERP_", env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./erp.db"
    secret_key: str = DEFAULT_SECRET
    env: Literal["dev", "test", "prod"] = "dev"
    auth_provider: str = "local"
    session_max_age: int = 8 * 3600
    cookie_secure: bool = False
    allowed_origins: list[str] = []
    repo_root: Path = find_repo_root()
    login_max_failures: int = 5
    login_window_seconds: int = 900

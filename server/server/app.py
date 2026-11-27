from fastapi import FastAPI

from .config import DEFAULT_SECRET, Settings
from .db.session import make_engine, make_sessionmaker
from .routers import auth, catalog, users
from .security import install_csrf_guard


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    prod = settings.env == "prod"
    if prod and (settings.secret_key == DEFAULT_SECRET or len(settings.secret_key) < 32):
        raise RuntimeError("ERP_SECRET_KEY must be set to at least 32 characters when ERP_ENV=prod")
    docs = {"docs_url": None, "redoc_url": None, "openapi_url": None} if prod else {}
    app = FastAPI(title="ERP Discovery", **docs)
    app.state.settings = settings
    app.state.engine = make_engine(settings.database_url)
    app.state.sessionmaker = make_sessionmaker(app.state.engine)
    install_csrf_guard(app, settings)

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(catalog.router)
    return app

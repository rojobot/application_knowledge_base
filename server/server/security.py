from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .config import Settings

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _origin_allowed(request: Request, settings: Settings) -> bool:
    origin = request.headers.get("origin")
    if origin is None:
        return True  # cross-site browser requests always carry an Origin
    if origin == "null":
        return False
    if origin in settings.allowed_origins:
        return True
    try:
        return urlsplit(origin).netloc == request.headers.get("host", "")
    except ValueError:
        return False


def install_csrf_guard(app: FastAPI, settings: Settings) -> None:
    """Reject cross-site state-changing requests (SameSite=Strict is the first line of defence)."""

    @app.middleware("http")
    async def csrf_guard(request: Request, call_next):
        if request.method not in SAFE_METHODS:
            cross = request.headers.get("sec-fetch-site") == "cross-site"
            if cross or not _origin_allowed(request, settings):
                return JSONResponse({"detail": "cross-site request rejected"}, status_code=403)
        return await call_next(request)

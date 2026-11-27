"""Process entry for IIS. web.config runs: python -m server.serve

The port comes from HTTP_PLATFORM_PORT, which HttpPlatformHandler sets. Preparing the folder (secret and
database migrations) happens here so copying the folder is enough.
"""
from __future__ import annotations

import os

import uvicorn

from .bootstrap import prepare


def main() -> None:
    prepare()
    port = int(os.environ.get("HTTP_PLATFORM_PORT", "8000"))
    uvicorn.run(
        "server.app:create_app",
        factory=True,
        host="127.0.0.1",
        port=port,
        proxy_headers=True,
        forwarded_allow_ips="127.0.0.1",
    )


if __name__ == "__main__":
    main()

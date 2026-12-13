"""ASGI entry point, shared by uvicorn (local) and the Cloudflare Worker.

On Cloudflare, settings come from ``request.scope["env"]`` (the Worker bindings and secrets),
so setting or deleting the OPENROUTER_API_KEY secret turns live mode on or off without a
redeploy of code. Locally they come from ``os.environ``.
"""

from __future__ import annotations

import os

from fastapi import Request

from .adapters.inbound.http_api import create_app
from .bootstrap import Container, Settings, build_container


def _services_for(request: Request) -> Container:
    return build_container(request.scope.get("env") or os.environ)


app = create_app(_services_for, list(Settings.from_env(os.environ).allowed_origins))

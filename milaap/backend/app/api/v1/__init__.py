"""Version 1 of the HTTP API.

Every module in this package that defines a module-level ``router`` is included, in module
name order. Add an endpoint group by creating a module here; nothing else needs to change.
"""

import sys

from fastapi import APIRouter

from app.core.discovery import import_submodules


def collect_routers(modules: list[object]) -> APIRouter:
    combined = APIRouter()
    for module in modules:
        router = getattr(module, "router", None)
        if isinstance(router, APIRouter):
            combined.include_router(router)
    return combined


api_router = collect_routers(list(import_submodules(sys.modules[__name__])))

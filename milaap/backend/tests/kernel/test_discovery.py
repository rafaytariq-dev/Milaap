"""Routers and models are discovered from their packages without a central list."""

import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import APIRouter, FastAPI

from app.api.v1 import api_router, collect_routers
from app.core.discovery import import_submodules
from app.db.base import Base
from app.main import app


@pytest.fixture
def temp_package(tmp_path: Path) -> Iterator[str]:
    package = tmp_path / "dropin_pkg"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "b_feature.py").write_text(
        "from fastapi import APIRouter, FastAPI\n"
        "router = APIRouter(prefix='/dropped-in')\n"
        "@router.get('')\n"
        "async def dropped() -> dict[str, str]:\n"
        "    return {'ok': 'yes'}\n",
        encoding="utf-8",
    )
    (package / "a_helpers.py").write_text("VALUE = 1\n", encoding="utf-8")
    sys.path.insert(0, str(tmp_path))
    yield "dropin_pkg"
    sys.path.remove(str(tmp_path))
    for name in [m for m in sys.modules if m.startswith("dropin_pkg")]:
        del sys.modules[name]


def test_dropped_in_module_is_imported_and_its_router_included(temp_package: str) -> None:
    __import__(temp_package)
    modules = import_submodules(sys.modules[temp_package])
    assert [m.__name__ for m in modules] == ["dropin_pkg.a_helpers", "dropin_pkg.b_feature"]

    combined = collect_routers(list(modules))
    assert isinstance(combined, APIRouter)
    application = FastAPI()
    application.include_router(combined)
    assert "/dropped-in" in application.openapi()["paths"]


def test_real_routers_are_registered() -> None:
    paths = set(app.openapi()["paths"])
    assert {"/api/v1/health", "/api/v1/auth/login", "/api/v1/auth/me", "/api/v1/camps"} <= paths
    assert api_router.routes


def test_real_models_are_registered() -> None:
    assert {"users", "camps", "audit_log"} <= set(Base.metadata.tables)

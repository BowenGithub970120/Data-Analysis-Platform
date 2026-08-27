from __future__ import annotations

import asyncio
import importlib
import inspect

import pytest

from backend.core.config import settings
from backend.src.apps.crawler.cattle_global.infrastructure.shared.country_adapter_base import (
    BaseCountryAdapter,
)

THREE_COUNTRIES = [
    ("mexico", "backend.src.apps.crawler.cattle_global.infrastructure.adapters.mexico_senasica", "fetch_mexico"),
    ("paraguay", "backend.src.apps.crawler.cattle_global.infrastructure.adapters.paraguay_senacsa", "fetch_paraguay"),
    (
        "south_africa",
        "backend.src.apps.crawler.cattle_global.infrastructure.adapters.south_africa_daff",
        "fetch_south_africa",
    ),
]
REQUIRED_KEYS = {"inserted", "skipped", "errors", "success", "error_message"}


@pytest.fixture
def isolated_settings(monkeypatch, tmp_path):
    comtrade_db = tmp_path / "cattle_comtrade.db"
    comtrade_db.touch()
    # settings.DB_PATHS 是只读 @property（无 setter），必须在类上替换描述符。
    paths = {
        "comtrade": str(comtrade_db),
        "mexico": str(tmp_path / "m.db"),
        "paraguay": str(tmp_path / "p.db"),
        "south_africa": str(tmp_path / "sa.db"),
    }
    monkeypatch.setattr(type(settings), "DB_PATHS", property(lambda self: paths))
    return tmp_path


@pytest.mark.parametrize("country,mod_name,func_name", THREE_COUNTRIES)
def test_three_fetch_signatures_identical(country, mod_name, func_name):
    func = getattr(importlib.import_module(mod_name), func_name)
    params = inspect.signature(func).parameters
    assert list(params)[0] == "source_db_path"
    assert "full_refresh" in params and params["full_refresh"].default is False
    assert asyncio.iscoroutinefunction(func)


@pytest.mark.parametrize("country,mod_name,func_name", THREE_COUNTRIES)
def test_three_return_key_set_identical(country, mod_name, func_name, monkeypatch, isolated_settings):
    async def _stub(self, source_db_path, full_refresh=False):
        return {"inserted": 0, "skipped": 0, "errors": 0, "success": True, "error_message": None}

    monkeypatch.setattr(BaseCountryAdapter, "fetch", _stub)
    func = getattr(importlib.import_module(mod_name), func_name)
    result = asyncio.run(func(str(isolated_settings / f"{country}.db"), full_refresh=True))
    assert isinstance(result, dict) and set(result.keys()) == REQUIRED_KEYS


@pytest.mark.parametrize("country,mod_name,func_name", THREE_COUNTRIES)
def test_three_fetch_delegates_to_base_adapter(country, mod_name, func_name, monkeypatch, isolated_settings):
    calls = []

    async def _counting_stub(self, source_db_path, full_refresh=False):
        calls.append((self, full_refresh))
        return {"inserted": 0, "skipped": 1, "errors": 0, "success": True, "error_message": None}

    monkeypatch.setattr(BaseCountryAdapter, "fetch", _counting_stub)
    func = getattr(importlib.import_module(mod_name), func_name)
    result = asyncio.run(func(str(isolated_settings / f"{country}.db"), full_refresh=True))
    assert len(calls) == 1 and calls[0][1] is True and set(result.keys()) == REQUIRED_KEYS

"""测试夹具 - 应用公共依赖

提供 mock xtquant 模块、Mock 数据库会话及其他测试公共依赖。
mock xtquant 确保 easyxt 模块的 data_api 等代码可在无 QMT 环境下导入与测试。
"""

from __future__ import annotations

import sys
import types
from unittest.mock import MagicMock

import pytest


# ── mock xtquant 模块 ──────────────────────────────────────────────────────────
# easyxt/core/data_api_utils.py 在模块加载时尝试 importlib.import_module("xtquant.xtdata")。
# 在无 QMT 环境下 xtquant 不存在，虽然代码有 try/except 兜底，
# 但显式注入 mock 模块可让测试完全控制 xtquant 行为（如 get_full_tick / get_market_data）。

def _install_mock_xtquant() -> None:
    """向 sys.modules 注入 mock xtquant 包及其 xtdata 子模块。"""
    if "xtquant" in sys.modules:
        return

    # 创建 xtquant 包
    xtquant_pkg = types.ModuleType("xtquant")
    xtquant_pkg.__path__ = []  # type: ignore[attr-defined]

    # 创建 xtdata 子模块
    xtdata_mod = types.ModuleType("xtquant.xtdata")

    # 为 xtdata 提供常用的 mock 方法
    mock_xtdata = MagicMock()
    mock_xtdata.get_full_tick = MagicMock(return_value={})
    mock_xtdata.get_market_data = MagicMock(return_value={})
    mock_xtdata.get_local_data = MagicMock(return_value={})
    mock_xtdata.get_stock_list_in_sector = MagicMock(return_value=[])

    # 将 mock 方法复制到模块对象上
    for attr_name in dir(mock_xtdata):
        if not attr_name.startswith("_"):
            setattr(xtdata_mod, attr_name, getattr(mock_xtdata, attr_name))

    # 注册到 sys.modules
    sys.modules["xtquant"] = xtquant_pkg
    sys.modules["xtquant.xtdata"] = xtdata_mod


# 在模块加载时安装 mock（确保 easyxt 模块导入前 xtquant 已就绪）
_install_mock_xtquant()


@pytest.fixture
def mock_session():
    """Mock SQLAlchemy session"""
    return MagicMock()


@pytest.fixture
def mock_db(mock_session):
    """Mock database dependency"""
    yield mock_session


@pytest.fixture
def mock_xtdata():
    """返回 mock xtquant.xtdata 模块实例。

    测试可通过此 fixture 重新配置 xtdata 的返回值，
    例如 mock_xtdata.get_full_tick.return_value = {...}
    """
    return sys.modules.get("xtquant.xtdata", MagicMock())


@pytest.fixture
def mock_data_repo():
    """Mock MarketDataRepository"""
    return MagicMock()


@pytest.fixture
def mock_symbol_repo():
    """Mock SymbolRepository"""
    return MagicMock()

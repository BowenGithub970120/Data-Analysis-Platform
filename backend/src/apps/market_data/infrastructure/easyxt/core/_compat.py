"""
数据源兼容性检测 — 公共常量

统一管理 akshare / tushare / xtquant 等第三方数据源的可选导入，
避免各模块重复 try-except 样板代码。

用法::

    from backend.src.apps.market_data.infrastructure.easyxt.core._compat import akshare_available, get_akshare, AK

    if akshare_available():
        df = AK().stock_zh_a_hist(...)
"""

import logging
import os

logger = logging.getLogger(__name__)

# ── akshare ────────────────────────────────────────────────────────────────────
try:
    import akshare as _ak

    _AKSHARE_AVAILABLE = True
except ImportError:
    _ak = None  # type: ignore[assignment]
    _AKSHARE_AVAILABLE = False


def akshare_available() -> bool:
    """akshare 是否已安装且可导入"""
    return _AKSHARE_AVAILABLE


def get_akshare():
    """返回 akshare 模块；不可用时返回 None"""
    return _ak


# 模块级快捷引用，供需要频繁调用的场景
# 用法: from backend.src.apps.market_data.infrastructure.easyxt.core._compat import AK
AK = _ak


# ── tushare ────────────────────────────────────────────────────────────────────
try:
    import tushare as _ts

    _TUSHARE_TOKEN = os.environ.get("TUSHARE_TOKEN", "")
    if _TUSHARE_TOKEN:
        _ts.set_token(_TUSHARE_TOKEN)
        _TUSHARE_PRO = _ts.pro_api()
        _TUSHARE_AVAILABLE = True
    else:
        _TUSHARE_PRO = None  # type: ignore[assignment]
        _TUSHARE_AVAILABLE = False
except ImportError:
    _ts = None  # type: ignore[assignment]
    _TUSHARE_PRO = None
    _TUSHARE_AVAILABLE = False


def tushare_available() -> bool:
    """tushare 是否已安装且 token 已配置"""
    return _TUSHARE_AVAILABLE


def get_tushare():
    """返回 tushare pro_api 对象；不可用时返回 None"""
    return _TUSHARE_PRO


TS = _TUSHARE_PRO

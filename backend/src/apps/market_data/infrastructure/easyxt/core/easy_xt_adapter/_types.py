"""
类型定义 + 工具函数
==================
easy_xt 可用性检测、DataFrame → List[Dict] 转换等公共工具。
"""

import logging
import os
import sys
from typing import Any

logger = logging.getLogger(__name__)

# ── easy_xt 可用性 ────────────────────────────────────────────────
# easy_xt 已内嵌到 backend/easyxt_core/easy_xt/ 目录
# 通过 __file__ 自动推导路径，不再依赖用户桌面的外部副本
_EASY_XT_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _EASY_XT_PARENT not in sys.path:
    sys.path.insert(0, _EASY_XT_PARENT)

_easy_xt_available = False
_EasyXTDataAPI = None
_EasyXTEnhanced = None

try:
    from easy_xt.data_api import DataAPI as _ExtDataAPI

    _EasyXTDataAPI = _ExtDataAPI
    _easy_xt_available = True
except ImportError:
    logger.debug("[easy_xt_adapter] easy_xt.data_api 不可用")

try:
    from easy_xt.enhanced_data_api import EnhancedDataAPI as _ExtEnhanced

    _EasyXTEnhanced = _ExtEnhanced
except ImportError:
    logger.debug("[easy_xt_adapter] easy_xt.enhanced_data_api 不可用")


def is_available() -> bool:
    """检查 easy_xt 是否可用"""
    return _easy_xt_available


# ── DataFrame → List[Dict] 转换 ──────────────────────────────────
def df_to_list(df) -> list[dict[str, Any]]:
    """将 pandas DataFrame 转为 List[Dict]，处理 NaN"""
    if df is None:
        return []
    import pandas as pd

    if not isinstance(df, pd.DataFrame):
        return [df] if isinstance(df, dict) else []
    if df.empty:
        return []
    return df.where(df.notna(), None).to_dict(orient="records")


def df_row_to_dict(df, index=0) -> dict[str, Any]:
    """将 DataFrame 单行转为 dict"""
    import pandas as pd

    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return {}
    row = df.iloc[index]
    return row.where(row.notna(), None).to_dict()


def normalize_date(d: str | None) -> str:
    """标准化日期字符串：去除横线、空格"""
    if not d:
        return ""
    return d.replace("-", "").replace("/", "").replace(" ", "").strip()


# ── 懒加载 easy_xt DataAPI 单例 ─────────────────────────────────
_api_instance = None
_api_lock = __import__("threading").Lock()


def _get_data_api():
    """获取 easy_xt.DataAPI 单例（懒加载+线程安全）"""
    global _api_instance
    if _api_instance is None and _EasyXTDataAPI is not None:
        with _api_lock:
            if _api_instance is None:
                try:
                    api = _EasyXTDataAPI()
                    connected = api.connect()
                    if connected:
                        _api_instance = api
                        logger.info("[easy_xt_adapter] easy_xt.DataAPI 连接成功, source=%s", api.get_active_source())
                    else:
                        logger.warning("[easy_xt_adapter] easy_xt.DataAPI 连接失败")
                except Exception as e:
                    logger.error("[easy_xt_adapter] easy_xt.DataAPI 初始化异常: %s", e)
    return _api_instance


def _get_enhanced_api():
    """获取 easy_xt.EnhancedDataAPI 单例"""
    if _EasyXTEnhanced is None:
        return None
    try:
        return _EasyXTEnhanced()
    except Exception as e:
        logger.error("[easy_xt_adapter] EnhancedDataAPI 初始化失败: %s", e)
        return None

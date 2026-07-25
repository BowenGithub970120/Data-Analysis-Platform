"""
EasyXT 辅助函数：客户端管理、数据源解析、运行时检测
"""

import contextlib
import logging
import os
import sys
from typing import Any

from backend.utils.quant_source import normalize_quant_source

logger = logging.getLogger(__name__)

# ── 延迟导入，避免无 QMT 时报错 ──────────────────────────────────────────────

_easyxt_client = None


def _preferred_python_executable() -> str:
    # FIXME: 建议改用 sys.executable 替代硬编码路径，当前保留降级逻辑兼容旧环境
    venv_python = "C:/ML/.venv/Scripts/python.exe"
    if os.path.exists(venv_python):
        return venv_python
    return os.getenv("EASYXT_PYTHON", sys.executable if "sys" in globals() else "python")


def get_easyxt_client(prefer_data_source: str | None = None):
    """
    延迟获取 EasyXT 客户端实例，支持自动降级。

    降级策略：
    1. 尝试用户指定的数据源
    2. 失败后依次尝试: xtquant → akshare → xqshare
    3. 全部失败则抛出异常
    """
    global _easyxt_client
    normalized_source = normalize_quant_source(prefer_data_source)
    if _easyxt_client is None or getattr(_easyxt_client, "_prefer_data_source", None) != normalized_source:
        from backend.easyxt_core.api import EasyXT

        # 降级尝试链
        fallback_chain = [normalized_source]
        for fallback in ["xtquant", "akshare", "xqshare"]:
            if fallback not in fallback_chain:
                fallback_chain.append(fallback)

        last_error = None
        for source in fallback_chain:
            try:
                _easyxt_client = EasyXT(prefer_data_source=source)
                _easyxt_client._prefer_data_source = normalized_source  # 记住原始请求源
                if source != normalized_source:
                    logger.warning("[EasyXT Router] 数据源 %s 不可用，已降级到 %s", normalized_source, source)
                else:
                    logger.info("[EasyXT Router] EasyXT 客户端初始化成功，数据源=%s", source)
                return _easyxt_client
            except Exception as e:
                last_error = e
                logger.warning("[EasyXT Router] 数据源 %s 初始化失败: %s", source, e)
                continue

        # 所有数据源都失败
        logger.error("[EasyXT Router] 所有数据源均不可用，最后错误: %s", last_error)
        raise last_error or RuntimeError("EasyXT 客户端初始化失败，无可用数据源")
    return _easyxt_client


def _resolve_source(source: str | None) -> str:
    return normalize_quant_source(source)


def _normalize_qmt_data_path(raw_path: str | None) -> str | None:
    if not raw_path:
        return None
    normalized = raw_path.replace("\\", "/")
    if "/../" in normalized:
        normalized = os.path.normpath(normalized)
    return normalized.replace("\\", "/")


def _detect_xtquant_runtime_info() -> dict[str, Any]:
    info: dict[str, Any] = {
        "xtquant_available": False,
        "xtquant_path": None,
        "data_dir": None,
        "venv_python": _preferred_python_executable(),
    }
    try:
        from backend.easyxt_core.data_api import _ensure_xtquant_loaded, _xtdata

        if not _ensure_xtquant_loaded():
            return info

        import xtquant

        info["xtquant_available"] = True
        info["xtquant_path"] = list(getattr(xtquant, "__path__", []))[0] if getattr(xtquant, "__path__", None) else None
        data_dir = None
        if _xtdata is not None:
            with contextlib.suppress(Exception):
                _xtdata.get_full_tick(["000001.SZ"])
            if hasattr(_xtdata, "get_data_dir"):
                try:
                    data_dir = _xtdata.get_data_dir()
                except Exception as _exc:
                    logger.exception("Suppressed error in helpers")
                    data_dir = None
            if not data_dir:
                for attr in ("data_dir", "data_path", "client_path", "__data_dir_from_server", "default_data_dir"):
                    value = getattr(_xtdata, attr, None)
                    if isinstance(value, str) and value.strip():
                        data_dir = value
                        break
        info["data_dir"] = _normalize_qmt_data_path(data_dir)
    except Exception as e:
        info["error"] = str(e)
    return info

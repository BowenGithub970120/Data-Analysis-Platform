"""代理配置管理 —— 加拿大 StatCan 等需要 VPN 代理的数据源。

从原始项目 src/common/config.py 迁移，
提供统一的 API Key 和代理配置获取。
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from backend.src.shared.core.paths import BACKEND_DIR

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# .env 加载（轻量，不依赖 python-dotenv）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_ENV_LOADED = False


def _load_env() -> None:
    """从 cattle_global 项目根目录加载 .env 和 .env.local 文件。

    优先加载 .env，然后加载 .env.local（覆盖/追加敏感配置）。
    查找路径覆盖 backend/、crawler/ 和当前工作目录。
    """
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    _ENV_LOADED = True

    # 尝试多个可能的 .env 路径（优先 backend/ 根目录）
    base_dirs = [
        BACKEND_DIR,  # backend/
        Path(__file__).resolve().parent.parent.parent.parent,  # crawler/
        Path(os.getcwd()),
    ]

    loaded_files = []
    for env_name in (".env", ".env.local"):
        for base_dir in base_dirs:
            env_path = base_dir / env_name
            if env_path.exists():
                for line in env_path.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    # .env.local 覆盖 .env 中的值
                    if env_name == ".env.local":
                        os.environ[k.strip()] = v.strip()
                    else:
                        os.environ.setdefault(k.strip(), v.strip())
                loaded_files.append(str(env_path))
                break  # 每个 env_name 只加载找到的第一个

    if loaded_files:
        logger.debug("Loaded env from: %s", ", ".join(loaded_files))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# API Key 映射
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

KEY_ENV_NAMES: dict[str, str] = {
    "new_zealand": "STATS_NZ_API_KEY",
    "korea": "KOSIS_API_KEY",
}
# ⚠ MLA 不需要 API key（官方 "not restricted by authentication"），
# 已从 KEY_ENV_NAMES 移除。australia_mla.py 裸调 /report/{id} 全通。


def get_api_key(source: str) -> str:
    """获取数据源的 API Key。

    Args:
        source: 数据源标识符（如 "new_zealand"）

    Returns:
        API Key 字符串

    Raises:
        KeyError: 未知的数据源
        RuntimeError: API Key 未配置
    """
    _load_env()
    env_name = KEY_ENV_NAMES.get(source)
    if not env_name:
        raise KeyError(f"Unknown source: {source}")
    val = os.environ.get(env_name, "").strip()
    if not val:
        raise RuntimeError(
            f"Missing {env_name} for source '{source}'.\n"
            f"Obtain the API key for '{source}', then set env var: {env_name}=<your-key>"
        )
    return val


def mask_key(key: str) -> str:
    """脱敏 API Key 用于日志输出（保留前4+后4）。"""
    if len(key) <= 8:
        return "****"
    return key[:4] + "****" + key[-4:]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# VPN 代理配置（加拿大 StatCan）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def get_statcan_proxy() -> str | None:
    """获取加拿大 StatCan VPN 代理地址。

    Returns:
        代理 URL（如 "http://127.0.0.1:17891"），
        如果未配置则返回 None（直接连接）。
    """
    _load_env()
    proxy = os.environ.get("STATCAN_PROXY", "").strip()
    return proxy or None


def get_yfinance_proxy() -> str | None:
    """获取 yfinance (Yahoo Finance) 代理地址。

    Yahoo 对非代理出口 IP 有严格限流（实测 YFRateLimitError: Too Many Requests），
    需经 VPN/代理访问。优先读取 ``YF_PROXY``，回退到通用 ``PROXY_HTTP``/``PROXY_HTTPS``
    （.env.local 已配置为 http://127.0.0.1:17891）；均未配置时返回 None（直连，可能被限流）。

    Returns:
        代理 URL，或 None（未配置）。
    """
    _load_env()
    for name in ("YF_PROXY", "PROXY_HTTP", "PROXY_HTTPS"):
        proxy = os.environ.get(name, "").strip()
        if proxy:
            return proxy
    return None


def get_proxy_for_source(source: str) -> str | None:
    """根据数据源获取代理配置。

    Args:
        source: 数据源标识符

    Returns:
        代理 URL 或 None
    """
    if source == "canada":
        return get_statcan_proxy()
    return None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 预测年份配置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _get_forecast_start_year() -> int:
    """读取预测起始年份(支持环境变量 FORECAST_START_YEAR 覆盖,默认 2025)。"""
    _load_env()
    val = os.environ.get("FORECAST_START_YEAR", "2025").strip()
    try:
        return int(val)
    except (TypeError, ValueError):
        logger.warning("FORECAST_START_YEAR is not a valid integer '%s', falling back to 2025", val)
        return 2025


FORECAST_START_YEAR: int = _get_forecast_start_year()

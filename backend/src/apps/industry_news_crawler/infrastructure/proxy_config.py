"""
代理配置 — 代理可用就用，不可用直连，不强制。

配置方式（.env 文件或环境变量）：
  PROXY_HTTP=http://127.0.0.1:7897
  PROXY_HTTPS=http://127.0.0.1:7897
  CLASH_HTTP_PROXY=http://127.0.0.1:7897   # Clash 本地代理（需显式配置）

未配置 PROXY_HTTP/PROXY_HTTPS 时，会自动探测 Clash 端口（3 秒超时）。
CLASH_HTTP_PROXY 需显式配置，否则默认直连。
"""

import logging

logger = logging.getLogger(__name__)


import os
import socket
import time
from urllib.parse import urlparse

from backend.src.apps.industry_news_crawler.infrastructure.persistence import database as db

# ── 配置常量 ─────────────────────────────────────────────────────────
# 注：代理配置是运维级别的运行时环境变量，使用 os.getenv() 直接读取。
# 如需统一管理，可在 settings 中添加 PROXY_HTTP/PROXY_HTTPS 字段。

PROXY_HTTP = os.getenv("PROXY_HTTP", "")
PROXY_HTTPS = os.getenv("PROXY_HTTPS", "") or PROXY_HTTP  # HTTPS 回退到 HTTP

CLASH_HTTP_PROXY = os.getenv("CLASH_HTTP_PROXY", "")
CLASH_HTTPS_PROXY = os.getenv("CLASH_HTTPS_PROXY", CLASH_HTTP_PROXY)

# 需要代理或在代理下更稳定的爬虫名称集合
REQUIRE_PROXY_SPIDERS: set[str] = {
    "drovers",
    "fegasacruz",
    "globo_rural",
    "inac",
    "rss_beef",
    "scot_consultoria",
    "subrayado",
    "usda_fas",
}

# Clash 端口探测结果缓存 TTL（秒），避免每次请求都做 TCP 探测
_PROBE_CACHE_TTL: float = 60.0

# Clash 端口探测结果缓存（TTL = 60 秒，避免每次请求都做 TCP 探测）
_probe_cache: dict | None = None
_probe_cache_time: float = 0.0


# ── 公开接口 ─────────────────────────────────────────────────────────


def get_proxy() -> dict | None:
    """
    获取当前可用的代理配置。

    优先级：
    1. 前端保存到数据库的代理配置
    2. 环境变量 PROXY_HTTP / PROXY_HTTPS（显式配置）
    3. Clash 本地端口探测（自动检测）
    4. 返回 None → 直连

    Returns:
        {"http": url, "https": url}  或  None
    """
    # 1. 前端配置优先
    try:
        scheduler_config = db.get_scheduler_config()
        proxy_enabled = bool(scheduler_config.get("proxy_enabled"))
        proxy_url = str(scheduler_config.get("proxy_url") or "").strip()
        if proxy_enabled and proxy_url:
            return {"http": proxy_url, "https": proxy_url}
    except Exception as _exc:
        logger.exception("Suppressed error in proxy_config")
        pass

    # 2. 显式配置优先
    if PROXY_HTTP or PROXY_HTTPS:
        proxy: dict[str, str] = {}
        if PROXY_HTTP:
            proxy["http"] = PROXY_HTTP
        if PROXY_HTTPS:
            proxy["https"] = PROXY_HTTPS
        return proxy

    # 2. 探测 Clash 端口（带缓存，TTL=60s）
    global _probe_cache, _probe_cache_time
    now = time.monotonic()
    if now - _probe_cache_time < _PROBE_CACHE_TTL:
        return _probe_cache  # 返回缓存结果（可能是 dict 或 None）

    result: dict | None = None
    try:
        host = CLASH_HTTP_PROXY.split("://")[-1].split(":")[0]
        port = int(CLASH_HTTP_PROXY.rsplit(":", 1)[-1])
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(3)
        reachable = sock.connect_ex((host, port)) == 0
        sock.close()
        if reachable:
            result = {"http": CLASH_HTTP_PROXY, "https": CLASH_HTTPS_PROXY}
    except Exception as _exc:
        logger.exception("Suppressed error in proxy_config")
        pass

    _probe_cache = result
    _probe_cache_time = now
    return result


def get_proxy_for_url(url: str) -> dict | None:
    """按 URL 协议返回可用代理配置，不关心具体 spider。"""
    proxy = get_proxy()
    if not proxy:
        return None
    parsed = urlparse(url)
    scheme = (parsed.scheme or "https").lower()
    selected = proxy.get(scheme) or proxy.get("https") or proxy.get("http")
    if not selected:
        return None
    return {"http": selected, "https": selected}


def should_use_proxy(spider_name: str) -> bool:
    """该爬虫是否需要代理"""
    return spider_name in REQUIRE_PROXY_SPIDERS


def get_proxy_for_spider(spider_name: str) -> dict | None:
    """按需返回爬虫的代理配置，不需要代理的爬虫直接返回 None"""
    if should_use_proxy(spider_name):
        return get_proxy()
    return None

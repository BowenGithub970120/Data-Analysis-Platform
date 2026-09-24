"""
缓存配置模块
统一管理缓存的默认配置，支持通过环境变量和 JSON 文件覆盖

配置优先级：
1. 环境变量（如 REDIS_URL）
2. JSON 配置文件（cache_config.json）
3. 代码默认值
"""

import os
from typing import Any

# ── 默认配置 ──────────────────────────────────────────────────────────────────

CACHE_DEFAULTS: dict[str, Any] = {
    # 全局开关
    "enable_cache": True,
    # L1 内存缓存
    "ttl": 300,  # 默认 5 分钟
    "memory_cache_size": 200,  # L1 最大条目数
    # L2 Redis 缓存
    "redis_ttl": 3600,  # Redis 默认 1 小时
    "redis_url": "",  # 空字符串表示不启用 Redis
    "key_prefix": "art:",  # Redis key 前缀
    # 连接配置
    "redis_connect_timeout": 3,
    "redis_socket_timeout": 3,
}


# ── 环境变量映射 ──────────────────────────────────────────────────────────────

ENV_MAPPING: dict[str, str] = {
    "REDIS_URL": ("redis_url", str),
    "REDIS_TTL": ("redis_ttl", int),
    "CACHE_TTL": ("ttl", int),
    "CACHE_MAX_SIZE": ("memory_cache_size", int),
    "CACHE_KEY_PREFIX": ("key_prefix", str),
    "ENABLE_CACHE": ("enable_cache", lambda v: v.lower() in ("1", "true", "yes")),
}


def get_cache_config() -> dict[str, Any]:
    """
    获取完整的缓存配置

    配置来源（优先级从高到低）：
    1. 环境变量
    2. JSON 配置文件
    3. 代码默认值

    Returns:
        包含 cache 配置的字典，用于传入 CacheManager
    """
    import json

    config: dict[str, Any] = {"cache": CACHE_DEFAULTS.copy()}

    # 1. 从 JSON 文件加载
    from backend.src.shared.core.paths import CACHE_CONFIG_FILE

    config_path = str(CACHE_CONFIG_FILE)
    try:
        with open(config_path, encoding="utf-8") as f:
            file_config: dict = json.load(f)
            if "cache" in file_config:
                config["cache"].update(file_config["cache"])
    except FileNotFoundError:
        pass

    # 2. 环境变量覆盖（深度覆盖）
    cache_cfg = config["cache"]
    for env_var, (key, type_func) in ENV_MAPPING.items():
        env_value = os.getenv(env_var)
        if env_value is not None:
            try:  # noqa: SIM105
                cache_cfg[key] = type_func(env_value)
            except (ValueError, TypeError):
                pass  # 忽略无效的环境变量值

    return config


def get_default_ttl() -> int:
    """获取默认 TTL"""
    return CACHE_DEFAULTS["ttl"]


def get_redis_ttl() -> int:
    """获取 Redis 默认 TTL"""
    return CACHE_DEFAULTS["redis_ttl"]


def get_key_prefix() -> str:
    """获取默认 key 前缀"""
    return CACHE_DEFAULTS["key_prefix"]


def is_cache_enabled() -> bool:
    """检查缓存是否默认启用"""
    return CACHE_DEFAULTS["enable_cache"]

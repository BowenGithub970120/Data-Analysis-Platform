"""
数据库路径统一管理

所有数据库路径通过此模块获取，禁止在 Router 中硬编码路径。

用法：
    from backend.src.shared.common.db_path import get_db_path
    db_path = get_db_path("quant_strategy.db")
    crawler_path = get_db_path("roujiaosuo_products.db", db_dir="crawler")
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

# 已知存放在 data/crawler/ 下的数据库文件名白名单
_CRAWLER_DB_NAMES: frozenset[str] = frozenset(
    {
        "roujiaosuo_products.db",
        "beeftochina_prices.db",
        "mooket_products.db",
        "wechat_miniapp.db",
        "wechat_oa.db",
        "beef_cattle_articles.db",
    }
)

# 已知存放在 data/crawler/ 下的非数据库文件名白名单
_CRAWLER_FILE_NAMES: frozenset[str] = frozenset(
    {
        "mooket_auth.json",
        "mooket_qrcode_status.json",
    }
)

# 已知存放在 database/data/ 下的文件白名单（已废弃，过渡期保留空集）
_DATABASE_DATA_NAMES: frozenset[str] = frozenset({})


def get_db_path(
    db_filename: str, is_cache: bool = False, db_dir: Literal["app", "crawler", "database", "auto"] = "auto"
) -> str:
    """
    获取数据库文件的统一路径（绝对路径）。

    :param db_filename: 数据库文件名（如：base_data.db）
    :param is_cache: 是否为缓存数据库
    :param db_dir: 数据库目录
        - "app" → data/app/
        - "crawler" → data/crawler/
        - "database" → database/data/
        - "auto" → 自动检测：先查白名单，再查实际文件位置，默认 data/app/
    :return: 完整绝对路径
    """
    from backend.src.shared.core.config import settings

    if is_cache:
        cache_dir = settings.DB_DIR / "cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        return str(cache_dir.resolve() / db_filename)

    base_dir: Path

    if db_dir == "auto":
        if db_filename in _CRAWLER_DB_NAMES or db_filename in _CRAWLER_FILE_NAMES:
            base_dir = settings.DB_DIR_CRAWLER
        elif db_filename in _DATABASE_DATA_NAMES:
            base_dir = settings._PROJECT_ROOT / "database" / "data"
        else:
            base_dir = settings.DB_DIR
    elif db_dir == "crawler":
        base_dir = settings.DB_DIR_CRAWLER
    elif db_dir == "database":
        base_dir = settings._PROJECT_ROOT / "database" / "data"
    else:
        base_dir = settings.DB_DIR

    settings.ensure_db_dir()
    return str((base_dir / db_filename).resolve())

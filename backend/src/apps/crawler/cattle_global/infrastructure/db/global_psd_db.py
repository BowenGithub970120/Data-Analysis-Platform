"""USDA FAS PS&D 独立数据库模块。

存储全球供需平衡表原始数据,前端实时计算派生指标。
路径: backend/database/data/global_psd.db (通过 settings.DB_PATH_GLOBAL_PSD 配置)

表结构:
- psd_countries: 11 国元数据(iso_code / name_zh / name_en / region / is_eu / psd_code)
- psd_commodities: 商品元数据(目前仅 Beef and Veal = 0111000)
- psd_raw: 原始 PS&D 数据(每条 = 1 国 × 1 年 × 1 指标)
- psd_pull_log: 拉取日志(每次拉取的状态/记录数/耗时)
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


# ━━━ Schema 定义 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

SCHEMA_SQL: list[str] = [
    """
    CREATE TABLE IF NOT EXISTS psd_countries (
        iso_code    TEXT PRIMARY KEY,
        name_zh     TEXT NOT NULL,
        name_en     TEXT,
        region      TEXT,
        is_eu       INTEGER DEFAULT 0,
        psd_code    TEXT,
        data_source TEXT DEFAULT 'usda_api',
        created_at  TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS psd_commodities (
        code        TEXT PRIMARY KEY,
        name_zh     TEXT,
        name_en     TEXT,
        unit        TEXT,
        created_at  TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS psd_raw (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        country_code    TEXT NOT NULL,
        commodity_code  TEXT NOT NULL,
        market_year     INTEGER NOT NULL,
        attribute_id    INTEGER,
        attribute_label TEXT NOT NULL,
        unit_id         INTEGER,
        unit_desc       TEXT,
        value           REAL,
        source          TEXT,
        is_forecast     INTEGER DEFAULT 0,
        fetched_at      TEXT NOT NULL,
        UNIQUE(country_code, commodity_code, market_year, attribute_label)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_psd_raw_country ON psd_raw(country_code)",
    "CREATE INDEX IF NOT EXISTS idx_psd_raw_year ON psd_raw(market_year)",
    "CREATE INDEX IF NOT EXISTS idx_psd_raw_label ON psd_raw(attribute_label)",
    """
    CREATE TABLE IF NOT EXISTS psd_pull_log (
        id                    INTEGER PRIMARY KEY AUTOINCREMENT,
        pull_at               TEXT NOT NULL,
        trigger               TEXT,
        status                TEXT,
        countries_attempted   INTEGER DEFAULT 0,
        countries_succeeded   INTEGER DEFAULT 0,
        records_inserted      INTEGER DEFAULT 0,
        records_updated       INTEGER DEFAULT 0,
        error_message         TEXT,
        duration_seconds      REAL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_pull_log_pull_at ON psd_pull_log(pull_at DESC)",
]


# ━━━ 11 国元数据(初始化用) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

INIT_COUNTRIES: list[dict[str, Any]] = [
    {
        "iso_code": "US",
        "name_zh": "美国",
        "name_en": "United States",
        "region": "North America",
        "is_eu": 0,
        "psd_code": "US",
        "data_source": "usda_api",
    },
    {
        "iso_code": "BR",
        "name_zh": "巴西",
        "name_en": "Brazil",
        "region": "South America",
        "is_eu": 0,
        "psd_code": "BR",
        "data_source": "usda_api",
    },
    {
        "iso_code": "AR",
        "name_zh": "阿根廷",
        "name_en": "Argentina",
        "region": "South America",
        "is_eu": 0,
        "psd_code": "AR",
        "data_source": "usda_api",
    },
    {
        "iso_code": "UY",
        "name_zh": "乌拉圭",
        "name_en": "Uruguay",
        "region": "South America",
        "is_eu": 0,
        "psd_code": "UY",
        "data_source": "usda_api",
    },
    {
        "iso_code": "AU",
        "name_zh": "澳大利亚",
        "name_en": "Australia",
        "region": "Oceania",
        "is_eu": 0,
        "psd_code": "AS",
        "data_source": "usda_api",
    },
    {
        "iso_code": "NZ",
        "name_zh": "新西兰",
        "name_en": "New Zealand",
        "region": "Oceania",
        "is_eu": 0,
        "psd_code": "NZ",
        "data_source": "usda_api",
    },
    {
        "iso_code": "EU",
        "name_zh": "欧盟",
        "name_en": "European Union",
        "region": "Europe",
        "is_eu": 1,
        "psd_code": "E4",
        "data_source": "usda_api",
    },
    {
        "iso_code": "IN",
        "name_zh": "印度",
        "name_en": "India",
        "region": "Asia",
        "is_eu": 0,
        "psd_code": "IN",
        "data_source": "usda_api",
    },
    {
        "iso_code": "MX",
        "name_zh": "墨西哥",
        "name_en": "Mexico",
        "region": "North America",
        "is_eu": 0,
        "psd_code": "MX",
        "data_source": "usda_api",
    },
    {
        "iso_code": "RU",
        "name_zh": "俄罗斯",
        "name_en": "Russia",
        "region": "Europe",
        "is_eu": 0,
        "psd_code": "RS",
        "data_source": "usda_api",
    },
    {
        "iso_code": "CH",
        "name_zh": "中国",
        "name_en": "China",
        "region": "亚洲",
        "is_eu": 0,
        "psd_code": "CH",
        "data_source": "usda_api",
    },
]


# ━━━ 商品元数据(初始化用) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

INIT_COMMODITIES: list[dict[str, Any]] = [
    {
        "code": "0111000",
        "name_zh": "牛肉及小牛肉",
        "name_en": "Meat, Beef and Veal",
        "unit": "1000 MT CWE (Carcass Weight Equivalent)",
    },
    {
        "code": "0011000",
        "name_zh": "活牛及小牛",
        "name_en": "Cattle and Calves",
        "unit": "1000 Head (千头)",
    },
]


# ━━━ 连接管理 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def get_db_path() -> Path:
    """获取全球 PSD 数据库路径(从 settings 读取)。"""
    from backend.core.config import settings  # 避免循环导入

    return settings.DB_PATH_GLOBAL_PSD


def ensure_db_dir(db_path: Path | None = None) -> Path:
    """确保数据库目录存在,返回路径。"""
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """获取 SQLite 连接(单连接,短生命周期,自动关闭)。

    Args:
        db_path: 数据库路径,None 时使用 settings.DB_PATH_GLOBAL_PSD

    Returns:
        sqlite3.Connection(设置了 row_factory = sqlite3.Row)
    """
    path = ensure_db_dir(db_path)
    conn = sqlite3.connect(str(path), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_schema(db_path: Path | None = None) -> None:
    """初始化数据库 schema + 11 国元数据 + 2 商品元数据。

    幂等: 可重复调用,不会清空已有数据。
    """
    conn = get_connection(db_path)
    try:
        cur = conn.cursor()
        for stmt in SCHEMA_SQL:
            cur.execute(stmt)

        # 初始化国家元数据
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for c in INIT_COUNTRIES:
            cur.execute(
                """
                INSERT OR IGNORE INTO psd_countries
                (iso_code, name_zh, name_en, region, is_eu, psd_code, data_source, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    c["iso_code"],
                    c["name_zh"],
                    c["name_en"],
                    c["region"],
                    c["is_eu"],
                    c["psd_code"],
                    c.get("data_source", "usda_api"),
                    now,
                ),
            )
            # UPDATE existing records that may have stale psd_code or data_source
            # (e.g. AU/EU/RU previously had "manual" data_source and 4-digit psd_code)
            cur.execute(
                """
                UPDATE psd_countries
                SET psd_code = ?, data_source = ?
                WHERE iso_code = ?
                """,
                (c["psd_code"], c.get("data_source", "usda_api"), c["iso_code"]),
            )

        # 初始化商品元数据
        for com in INIT_COMMODITIES:
            cur.execute(
                """
                INSERT OR IGNORE INTO psd_commodities
                (code, name_zh, name_en, unit, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (com["code"], com["name_zh"], com["name_en"], com["unit"], now),
            )

        conn.commit()
        logger.info("Global PSD DB schema initialized at %s", get_db_path())
    finally:
        conn.close()

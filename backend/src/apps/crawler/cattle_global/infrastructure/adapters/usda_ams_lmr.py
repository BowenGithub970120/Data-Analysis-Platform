"""USDA AMS LMR (Livestock Mandatory Reporting) 数据下载适配器。

数据来源：USDA AMS LMPRS API
- Base URL: https://mpr.datamart.ams.usda.gov/services/v1.1/reports/
- 无需认证，公开访问，返回 JSON 格式
- 中国大陆需通过代理访问

拉取的报告（牛产业链核心）：
- LM_CT100: 5 Area Daily Weighted Average Direct Slaughter Cattle - Negotiated
- LM_CT106: National Weekly Boxed Beef Cutout and Boxed Beef Cuts
- LM_CT154: National Weekly Direct Slaughter Cattle - Prior Week
- LM_CT155: National Weekly Direct Slaughter Cattle - Formulated & Forward Contract

写入 cattle_usa.db 的：
- ams_lmr_cattle_prices: 活牛价格（直接交易、远期合同）
- ams_lmr_boxed_beef: 箱装牛肉切块价格
- usda_lmprs_prices: 活牛价格映射表（供 usda_market_price_db.py 查询层使用）
"""

from __future__ import annotations

import datetime
import logging
import os
import re
import sqlite3
from pathlib import Path
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    request_fallback,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (  # noqa: I001
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

# ━━━ LMR API 配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

LMR_BASE_URL: str = "https://mpr.datamart.ams.usda.gov/services/v1.1/reports"

# 报告配置：slug_id → 表名映射
# USDA 已从旧 LM_CTxxx slug 迁移到数字 slug_id（约 2025-12 之后）
# 旧 slug 返回 "Invalid slug id"
LMR_REPORTS: list[dict[str, str]] = [
    {
        "slug": "2466",  # 原 LM_CT100
        "table": "ams_lmr_cattle_prices",
        "desc": "5 Area Daily Direct Slaughter Cattle - Negotiated (活牛直接交易-议价)",
    },
    {
        "slug": "2481",  # 原 LM_CT154
        "table": "ams_lmr_cattle_prices",
        "desc": "National Weekly Direct Slaughter Cattle - Prior Week (上周直接交易汇总)",
    },
    {
        "slug": "2482",  # 原 LM_CT155
        "table": "ams_lmr_cattle_prices",
        "desc": "National Weekly Direct Slaughter Cattle - Formulated & Forward (公式/远期合同)",
    },
    {
        "slug": "2656",  # 原 LM_CT106
        "table": "ams_lmr_cattle_prices",
        "desc": "National Daily Slaughter Cattle - Committed & Delivered (日度活牛履约数据)",
    },
    {
        "slug": "2461",  # LM_XB459
        "table": "ams_lmr_boxed_beef",
        "desc": "National Weekly Boxed Beef Cutout & Boxed Beef Cuts - Negotiated Sales (箱装牛肉切块价格)",
        # boxed beef 为超宽透视表，单次拉 365 周响应过大（易 OOM/超时），单独限窗
        "last_reports": 120,
    },
]

# allSections=true 需要 lastReports 或 q= 参数，否则返回错误
LMR_LAST_REPORTS: int = 365

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_LMR_CATTLE_PRICES_DDL: str = """
CREATE TABLE IF NOT EXISTS ams_lmr_cattle_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    report_slug TEXT NOT NULL,
    report_end_date TEXT,
    published_at TEXT,
    category TEXT NOT NULL DEFAULT '',
    quality_grade TEXT NOT NULL DEFAULT '',
    weight_range TEXT NOT NULL DEFAULT '',
    trade_type TEXT NOT NULL DEFAULT '',
    price_type TEXT NOT NULL DEFAULT 'weighted_avg',
    price_dollars_per_cwt REAL,
    head_count INTEGER DEFAULT 0,
    avg_weight_lbs REAL,
    avg_dress_pct REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, report_slug, category, quality_grade, weight_range, trade_type)
)
"""

_LMR_BOXED_BEEF_DDL: str = """
CREATE TABLE IF NOT EXISTS ams_lmr_boxed_beef (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    report_slug TEXT NOT NULL DEFAULT 'LM_CT106',
    report_end_date TEXT,
    published_at TEXT,
    cutout_name TEXT NOT NULL,
    quality_grade TEXT NOT NULL DEFAULT '',
    cut_type TEXT NOT NULL DEFAULT '',
    price_type TEXT NOT NULL DEFAULT 'cutout_value',
    price_dollars_per_cwt REAL,
    load_count INTEGER DEFAULT 0,
    change_prev_week REAL,
    change_prev_year REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, cutout_name, quality_grade, price_type)
)
"""

# 箱装牛肉明细切块表（[6]-[11] 明细级 section：Choice/Select Cuts、Ground Beef、Trimmings 等）
# 与 ams_lmr_boxed_beef（周级汇总 cutout 时间序列）结构不同，单独成表避免污染时间序列图表。
# UNIQUE 含 quality_grade：避免 [8] Choice and Select Cuts 段内同描述不同等级被静默丢行（#4 修复）。
_LMR_BOXED_BEEF_CUTS_DDL: str = """
CREATE TABLE IF NOT EXISTS ams_lmr_boxed_beef_cuts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    report_slug TEXT NOT NULL DEFAULT 'LM_CT106',
    section_name TEXT NOT NULL DEFAULT '',
    cut_description TEXT NOT NULL,
    quality_grade TEXT NOT NULL DEFAULT '',
    price_dollars_per_cwt REAL,
    price_range_low REAL,
    price_range_high REAL,
    number_trades INTEGER DEFAULT 0,
    total_pounds INTEGER DEFAULT 0,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, section_name, cut_description, quality_grade)
)
"""

# ━━━ 维度表：section 规范映射（#8/#10 维表化） ━━━━━━━━━━━━━━━━━━━━━━━━━━━━
_LMR_SECTIONS_DDL: str = """
CREATE TABLE IF NOT EXISTS ams_lmr_sections (
    section_slug TEXT NOT NULL PRIMARY KEY,
    display_name TEXT NOT NULL,
    quality_grade TEXT NOT NULL DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 0,
    report_slug TEXT NOT NULL DEFAULT 'LM_CT106',
    needs_review INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
)
"""

# 箱装牛肉明细切块表 V2：新增 section_slug 规范键（指向 ams_lmr_sections），
# UNIQUE 改用 section_slug（#10 根治：大小写差异在约束层归一并去重）。
# 索引在迁移/ensure 处单独 CREATE（SQLite execute 不支持多语句）。
_LMR_BOXED_BEEF_CUTS_DDL_V2: str = """
CREATE TABLE IF NOT EXISTS ams_lmr_boxed_beef_cuts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    report_slug TEXT NOT NULL DEFAULT 'LM_CT106',
    section_name TEXT NOT NULL DEFAULT '',
    section_slug TEXT NOT NULL DEFAULT '',
    cut_description TEXT NOT NULL,
    quality_grade TEXT NOT NULL DEFAULT '',
    price_dollars_per_cwt REAL,
    price_range_low REAL,
    price_range_high REAL,
    number_trades INTEGER DEFAULT 0,
    total_pounds INTEGER DEFAULT 0,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, section_slug, cut_description, quality_grade)
)
"""

# usda_lmprs_prices 表 DDL — 供 usda_market_price_db.py 查询层使用
# AMS LMR 活牛价格数据映射到此表，解决「幽灵表」问题
_LMR_PRICES_DDL: str = """
CREATE TABLE IF NOT EXISTS usda_lmprs_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_type TEXT NOT NULL,
    report_begin_date TEXT NOT NULL,
    report_end_date TEXT,
    price_dollars_per_cwt REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_type, report_begin_date)
)
"""


# ━━━ cuts 表 UNIQUE 迁移（#4 修复） ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    """判断表是否存在（迁移崩溃自愈守卫用）。"""
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def _heal_crashed_rename(conn: sqlite3.Connection, canonical: str, temp: str) -> None:
    """RENAME→重建在线迁移的崩溃自愈守卫，须在任何幂等守卫之前调用。

    迁移流程为「RENAME canonical→temp → 重建 canonical(V2) → 拷贝 → DROP temp」。
    若进程在 RENAME 之后、DROP 之前崩溃，temp 持有唯一副本且 canonical 缺失——
    此时裸 DROP temp 会直接销毁数据。本守卫按三分支处理（禁用裸 DROP）：

      1) temp 存在且 canonical 不存在 -> 崩溃发生在 RENAME 之后、重建之前：
         唯一副本在 temp，ALTER RENAME 救回 canonical，再由下方幂等守卫重跑迁移。
      2) temp 存在且 canonical 也存在 -> temp 是上轮成功后的残留，canonical 为权威副本：
         安全 DROP temp。
      3) temp 不存在 -> 无残留无需处理；但若 canonical 也不存在则无法恢复，fail-loud。
    """
    temp_exists = _table_exists(conn, temp)
    canonical_exists = _table_exists(conn, canonical)
    if temp_exists and not canonical_exists:
        conn.execute(f"ALTER TABLE {temp} RENAME TO {canonical}")  # 1) 救回唯一副本
    elif temp_exists and canonical_exists:
        conn.execute(f"DROP TABLE {temp}")  # 2) 清残留
    elif not temp_exists and not canonical_exists:
        raise RuntimeError(f"LMR 迁移自愈失败：{canonical!r} 与 {temp!r} 均不存在，无法恢复，请人工介入")
    # 3) 仅 canonical 存在：正常态，无需处理


def _migrate_cuts_unique(conn: sqlite3.Connection) -> None:
    """将 ams_lmr_boxed_beef_cuts 的 UNIQUE 扩展到含 quality_grade（#4 修复）。

    旧的 UNIQUE(report_date, section_name, cut_description) 在 [8] Choice and Select
    Cuts 段可能因「同描述不同等级」被 INSERT OR IGNORE 静默丢行。

    SQLite 不支持 ALTER UNIQUE，故采用「改名旧表 → 重建新表 → 拷贝数据 → 删旧表」
    的安全迁移（列集不变，旧表已含 quality_grade 列，数据完整保留）。
    幂等：若新 UNIQUE 已含 quality_grade 则直接跳过。
    """
    # 崩溃自愈守卫（restore-then-drop，禁用裸 DROP）：必须在幂等守卫之前调用。
    _heal_crashed_rename(conn, "ams_lmr_boxed_beef_cuts", "_cuts_old")
    try:
        idxs = conn.execute("PRAGMA index_list(ams_lmr_boxed_beef_cuts)").fetchall()
    except sqlite3.OperationalError:
        return
    for idx in idxs:
        # idx 行：(seq, name, unique, origin, partial)
        if not idx[2]:
            continue
        col_names = [c[2] for c in conn.execute(f"PRAGMA index_info({idx[1]})").fetchall()]
        if "quality_grade" in col_names and "report_date" in col_names:
            return  # 已是新约束，跳过
    logger.info("LMR: migrating ams_lmr_boxed_beef_cuts UNIQUE to include quality_grade")
    conn.execute("ALTER TABLE ams_lmr_boxed_beef_cuts RENAME TO _cuts_old")
    conn.execute(_LMR_BOXED_BEEF_CUTS_DDL)
    # 仅拷贝数据列，让新表的 report_slug / inserted_at DEFAULT 生效；
    # 否则旧行这两列若为 NULL 会触发 NOT NULL 约束被 INSERT OR IGNORE 静默丢弃。
    conn.execute(
        """
        INSERT OR IGNORE INTO ams_lmr_boxed_beef_cuts
            (report_date, section_name, cut_description, quality_grade,
             price_dollars_per_cwt, price_range_low, price_range_high,
             number_trades, total_pounds)
        SELECT report_date, section_name, cut_description, quality_grade,
             price_dollars_per_cwt, price_range_low, price_range_high,
             number_trades, total_pounds
        FROM _cuts_old
        """
    )
    conn.execute("DROP TABLE _cuts_old")
    conn.commit()


# ━━━ section 维度表（#8/#10 维表化） ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def derive_slug(raw: str) -> str:
    """将原始 section_name 派生成稳定、大小写无关的规范 slug。

    "Choice Cuts" / "choice cuts" / "CHOICE CUTS" → 同为 "choice_cuts"。
    用于根治 #10：大小写差异在约束层（UNIQUE(section_slug)）归一并去重。
    """
    s = (raw or "").strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    s = s.strip("_")
    return s or "__unspecified__"


def _heuristic_grade(raw_section_name: str) -> str:
    """沿用旧子串逻辑推导 grade，仅作为未知段的兜底（#8 维表化前的行为）。"""
    sn = (raw_section_name or "").lower()
    if "choice" in sn and "select" in sn:
        return "Choice/Select"
    if "choice" in sn:
        return "Choice"
    if "select" in sn:
        return "Select"
    return ""


# 已知段的人工校准映射（slug → (display_name, quality_grade, sort_order)）。
# 真实库 6 段已验证无碰撞；新增 USDA 段时在此扩展或依赖 upsert + needs_review。
_CURATED_SECTIONS: dict[str, tuple[str, str, int]] = {
    "choice_and_select_cuts": ("Choice and Select Cuts", "Choice/Select", 1),
    "choice_cuts": ("Choice Cuts", "Choice", 2),
    "select_cuts": ("Select Cuts", "Select", 3),
    "ground_beef": ("Ground Beef", "", 4),
    "blended_ground_beef": ("Blended Ground Beef", "", 5),
    "beef_trimmings": ("Beef Trimmings", "", 6),
}

# slug -> (display_name, quality_grade, needs_review)；运行时由 _load_section_cache 填充。
_SECTION_CACHE: dict[str, tuple[str, str, int]] = {}


def _load_section_cache(conn: sqlite3.Connection) -> None:
    """加载维度表全量到内存缓存（仅 ~6 行），供 _resolve_section 命中。"""
    _SECTION_CACHE.clear()
    for r in conn.execute("SELECT section_slug, display_name, quality_grade, needs_review FROM ams_lmr_sections"):
        _SECTION_CACHE[r["section_slug"]] = (r["display_name"], r["quality_grade"], r["needs_review"])


def _resolve_section(conn: sqlite3.Connection, raw_section_name: str) -> tuple[str, str, str]:
    """将原始 section_name 解析为 (display_name, quality_grade, section_slug)。

    - 已知段：从维度表/缓存取（集中维护、可人工校准），写入路径不再有脆弱子串（#8 根治）。
    - 未知段：自动 upsert 到维度表并标 needs_review=1（而非静默成空），避免 USDA 更名时丢等级。
    - 返回规范 slug 供 INSERT 写入 cuts.section_slug。
    """
    slug = derive_slug(raw_section_name)
    sec = _SECTION_CACHE.get(slug)
    if sec is not None:
        return sec[0], sec[1], slug
    # 缓存未命中：先查库（兼容未按计划预加载缓存的路径），命中则回填缓存。
    row = conn.execute(
        "SELECT display_name, quality_grade, needs_review FROM ams_lmr_sections WHERE section_slug=?",
        (slug,),
    ).fetchone()
    if row is not None:
        _SECTION_CACHE[slug] = (row["display_name"], row["quality_grade"], row["needs_review"])
        return row["display_name"], row["quality_grade"], slug
    # 真正未知段：upsert + 告警，降级为旧子串 grade。
    display = (raw_section_name or "").strip() or "(未分类)"
    grade = _heuristic_grade(raw_section_name)
    conn.execute(
        "INSERT OR IGNORE INTO ams_lmr_sections "
        "(section_slug, display_name, quality_grade, sort_order, needs_review, updated_at) "
        "VALUES (?, ?, ?, 999, 1, datetime('now'))",
        (slug, display, grade),
    )
    try:
        conn.commit()
    except sqlite3.OperationalError:
        pass
    _SECTION_CACHE[slug] = (display, grade, 1)
    logger.warning("LMR: auto-created unknown section slug=%r (needs_review=1)", slug)
    return display, grade, slug


def _cuts_has_column(conn: sqlite3.Connection, name: str) -> bool:
    cols = [c["name"] for c in conn.execute("PRAGMA table_info(ams_lmr_boxed_beef_cuts)").fetchall()]
    return name in cols


def _cuts_has_slug_unique(conn: sqlite3.Connection) -> bool:
    """判断 cuts 表唯一约束是否已切换到含 section_slug 的 V2。"""
    try:
        idxs = conn.execute("PRAGMA index_list(ams_lmr_boxed_beef_cuts)").fetchall()
    except sqlite3.OperationalError:
        return False
    for idx in idxs:
        if not idx[2]:  # 非 unique 索引跳过
            continue
        col_names = [c[2] for c in conn.execute(f"PRAGMA index_info({idx[1]})").fetchall()]
        if "section_slug" in col_names and "report_date" in col_names and "cut_description" in col_names:
            return True
    return False


def _assert_slug_injective(conn: sqlite3.Connection) -> None:
    """迁移前置安全校验：raw section_name → slug 必须单射，否则中止。"""
    rows = [r[0] for r in conn.execute("SELECT DISTINCT section_name FROM ams_lmr_boxed_beef_cuts").fetchall()]
    slugs = [derive_slug(r) for r in rows]
    if len(slugs) != len(set(slugs)):
        raise RuntimeError("LMR: section slug collision among existing rows; abort dimension migration")


def _seed_sections(conn: sqlite3.Connection) -> None:
    """幂等种子：从 cuts 现有 distinct section_name 扫描，curated 优先，未知兜底。

    维护陷阱修复：维度表非空时不再整体提前返回，而是对「needs_review=1 且 slug
    命中 _CURATED_SECTIONS」的已自动创建行回填人工校准值——这样后续扩展
    _CURATED_SECTIONS 词条能修正历史自动创建的未知段，而非被旧行永久盖住。
    """
    existing = conn.execute("SELECT COUNT(*) c FROM ams_lmr_sections").fetchone()["c"]
    if existing == 0:
        # 首次种子：扫描 cuts 的 distinct section_name，curated 优先，未知兜底。
        for (raw,) in conn.execute("SELECT DISTINCT section_name FROM ams_lmr_boxed_beef_cuts").fetchall():
            slug = derive_slug(raw)
            if slug in _CURATED_SECTIONS:
                display, grade, order = _CURATED_SECTIONS[slug]
                review = 0
            else:
                display = (raw or "").strip() or "(未分类)"
                grade = _heuristic_grade(raw)
                order, review = 999, 1
            conn.execute(
                "INSERT OR IGNORE INTO ams_lmr_sections "
                "(section_slug, display_name, quality_grade, sort_order, needs_review) "
                "VALUES (?, ?, ?, ?, ?)",
                (slug, display, grade, order, review),
            )
        conn.commit()
        return
    # 已存在维度行：回填「待审且命中 curated」的行（人工校准生效路径）。
    for slug, (display, grade, order) in _CURATED_SECTIONS.items():
        conn.execute(
            "UPDATE ams_lmr_sections "
            "SET display_name=?, quality_grade=?, sort_order=?, needs_review=0, updated_at=datetime('now') "
            "WHERE section_slug=? AND needs_review=1",
            (display, grade, order, slug),
        )
    conn.commit()


def _normalize_cuts_rows(conn: sqlite3.Connection) -> None:
    """幂等归一：把现有 cuts 行的 section_name/grade 对齐到维度表，并填 section_slug。"""
    for (raw,) in conn.execute("SELECT DISTINCT section_name FROM ams_lmr_boxed_beef_cuts").fetchall():
        slug = derive_slug(raw)
        sec = conn.execute(
            "SELECT display_name, quality_grade FROM ams_lmr_sections WHERE section_slug=?", (slug,)
        ).fetchone()
        if not sec:
            continue
        conn.execute(
            "UPDATE ams_lmr_boxed_beef_cuts SET section_slug=?, section_name=?, quality_grade=? WHERE section_name=?",
            (slug, sec["display_name"], sec["quality_grade"], raw),
        )
    conn.commit()


def _migrate_cuts_dimension(conn: sqlite3.Connection) -> None:
    """维表化在线迁移（#8/#10 修复）。

    顺序关键：先加列并归一填好 slug，再改 UNIQUE（RENAME 重建 V2）——避免拷贝阶段
    section_slug 为空触发 UNIQUE 静默丢行。幂等：重跑安全。
    """
    # 崩溃自愈守卫（restore-then-drop，禁用裸 DROP）：必须在幂等守卫之前调用。
    _heal_crashed_rename(conn, "ams_lmr_boxed_beef_cuts", "_cuts_old")

    conn.execute(_LMR_SECTIONS_DDL)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_sections_display ON ams_lmr_sections(display_name)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_sections_report ON ams_lmr_sections(report_slug)")

    _seed_sections(conn)  # 幂等种子（含 curated 回填）

    if not _cuts_has_slug_unique(conn):
        # 仅当尚未切到 V2 时才进入危险步骤（RENAME 重建）；此时才需要 slug 单射断言。
        # 已 V2 后短路跳过，避免每次 fetch 全表 DISTINCT 扫描。
        _assert_slug_injective(conn)  # 安全前置：slug 单射（防归一时 UNIQUE 冲突）

        if not _cuts_has_column(conn, "section_slug"):
            conn.execute("ALTER TABLE ams_lmr_boxed_beef_cuts ADD COLUMN section_slug TEXT NOT NULL DEFAULT ''")

        _normalize_cuts_rows(conn)  # 归一 slug + 对齐 name/grade（幂等）

        logger.info("LMR: migrating ams_lmr_boxed_beef_cuts UNIQUE to use section_slug")
        conn.execute("ALTER TABLE ams_lmr_boxed_beef_cuts RENAME TO _cuts_old")
        conn.execute(_LMR_BOXED_BEEF_CUTS_DDL_V2)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_cuts_section_slug ON ams_lmr_boxed_beef_cuts(section_slug)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_cuts_section_name ON ams_lmr_boxed_beef_cuts(section_name)")
        conn.execute(
            """
            INSERT OR IGNORE INTO ams_lmr_boxed_beef_cuts
                (report_date, report_slug, section_name, section_slug, cut_description,
                 quality_grade, price_dollars_per_cwt, price_range_low, price_range_high,
                 number_trades, total_pounds)
            SELECT report_date, report_slug, section_name, section_slug, cut_description,
                 quality_grade, price_dollars_per_cwt, price_range_low, price_range_high,
                 number_trades, total_pounds FROM _cuts_old
            """
        )
        conn.execute("DROP TABLE _cuts_old")
    conn.commit()


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_ams_lmr(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 USDA AMS LMR API 拉取牛价数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.row_factory = sqlite3.Row

    try:
        # 确保表存在
        conn.execute(_LMR_CATTLE_PRICES_DDL)
        conn.execute(_LMR_BOXED_BEEF_DDL)
        conn.execute(_LMR_BOXED_BEEF_CUTS_DDL)
        conn.execute(_LMR_PRICES_DDL)
        conn.commit()

        # #4 修复：将 cuts 表 UNIQUE 扩展到含 quality_grade（旧库在线迁移，数据不丢）
        _migrate_cuts_unique(conn)

        # #8/#10 维表化：引入 ams_lmr_sections 维度表 + cuts 增加 section_slug 规范键
        _migrate_cuts_dimension(conn)
        _load_section_cache(conn)

        # 增量：时间窗口检查（避免短时间内重复调用）
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "usda_ams_lmr", min_interval_hours=6):
                    logger.info("LMR: skipped due to recent fetch within 6h")
                    return {"inserted": 0, "skipped": 0, "errors": 0}
            except Exception as exc:
                logger.debug("LMR: time-window check failed, proceeding: %s", exc)

        # 获取代理配置（中国大陆需代理访问 USDA API）
        from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

        _load_env()
        proxy_url: str | None = os.environ.get("PROXY_HTTP") or os.environ.get("HTTP_PROXY") or None

        timeout = aiohttp.ClientTimeout(total=60)
        headers: dict[str, str] = {
            "User-Agent": "cattle-global/1.0",
            "Accept": "application/json",
        }

        async with guarded_session(headers=headers, timeout=timeout) as session:
            for report_info in LMR_REPORTS:
                slug: str = report_info["slug"]
                table: str = report_info["table"]
                desc: str = report_info["desc"]

                logger.info("LMR: fetching %s (%s) — %s", slug, table, desc)

                try:
                    inserted, skipped, errors = await _fetch_single_lmr_report(
                        session=session,
                        slug=slug,
                        table=table,
                        conn=conn,
                        proxy_url=proxy_url,
                        full_refresh=full_refresh,
                        last_reports=int(report_info.get("last_reports", LMR_LAST_REPORTS)),
                    )
                    total_inserted += inserted
                    total_skipped += skipped
                    total_errors += errors
                    logger.info(
                        "LMR %s: inserted=%d, skipped=%d, errors=%d",
                        slug,
                        inserted,
                        skipped,
                        errors,
                    )
                except Exception as exc:
                    logger.exception("LMR %s: fetch failed: %s", slug, exc)
                    total_errors += 1

        # 记录获取元数据
        try:
            last_date = get_last_date(conn, "ams_lmr_cattle_prices", "report_date")
            record_fetch_meta(conn, "usda_ams_lmr", last_date=last_date)
        except Exception as exc:
            logger.debug("LMR: failed to record fetch meta: %s", exc)

    finally:
        conn.close()

    logger.info(
        "LMR fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ 单报告拉取 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_single_lmr_report(
    session: aiohttp.ClientSession,
    slug: str,
    table: str,
    conn: sqlite3.Connection,
    proxy_url: str | None = None,
    full_refresh: bool = False,
    last_reports: int = LMR_LAST_REPORTS,
) -> tuple[int, int, int]:
    """拉取单个 LMR 报告数据并写入 DB。

    使用 allSections=true + lastReports=N 参数获取完整结构化数据。
    USDA API 在 2025-12 后迁移到数字 slug_id，响应格式也变为顶层 list。
    """
    url: str = f"{LMR_BASE_URL}/{slug}"
    params: dict[str, str | int] = {
        "allSections": "true",
        "lastReports": last_reports,
    }

    async with request_fallback(session, "GET", url, proxy_url=proxy_url, params=params) as resp:
        if resp.status != 200:
            logger.warning("LMR %s: HTTP %d", slug, resp.status)
            return 0, 0, 1

        data: Any = await resp.json()

    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    # LMR API 返回格式已变更（2025-12 后）：
    # 新格式: [{"reportSection": "Summary", "results": [...]}, {"reportSection": "Detail", "results": [...]}, ...]
    # 旧格式: {"results": [...], ...} 或 {"reportSections": [...]}
    # 保留 section 名，区分「汇总/primal 段」(走 ams_lmr_boxed_beef) 与
    # 「明细切块段」(Choice/Select Cuts、Ground Beef、Trimmings 等，走 ams_lmr_boxed_beef_cuts)。
    sections_data: list[tuple[str, list[dict[str, Any]]]] = []

    if isinstance(data, list):
        # 新格式：顶层是 list，每个元素是 section dict
        for section in data:
            if isinstance(section, dict):
                section_results = section.get("results", [])
                sname = _safe_str(section.get("reportSection") or section.get("name") or "")
                if isinstance(section_results, list):
                    sections_data.append((sname, section_results))
    elif isinstance(data, dict):
        # 旧格式兼容
        direct_results = data.get("results", [])
        if direct_results:
            sections_data.append(("", direct_results))
        else:
            for section in data.get("reportSections", []):
                sname = _safe_str(section.get("reportSection") or section.get("name") or "")
                sections_data.append((sname, section.get("results", [])))

    if not sections_data:
        logger.debug("LMR %s: no results found in response", slug)
        return 0, 0, 0

    # 增量：查询已有最新日期，跳过已存在的记录
    last_date: str | None = None
    if not full_refresh:
        try:
            last_date = get_last_date(conn, table, "report_date")
            # #6 修复：boxed beef 报告同时写 ams_lmr_boxed_beef 与 ams_lmr_boxed_beef_cuts
            # 两张表，跳过阈值应取两者中更早者，避免 cuts 因滞后而永不补录旧日期。
            if table == "ams_lmr_boxed_beef":
                try:
                    cuts_last = get_last_date(conn, "ams_lmr_boxed_beef_cuts", "report_date")
                    if cuts_last and (last_date is None or cuts_last < last_date):
                        last_date = cuts_last
                except Exception as _e:
                    logger.warning(
                        "Swallowed exception (non-fatal, observability added): %s",
                        _e,
                        exc_info=True,
                    )
        except Exception:
            last_date = None

    for section_name, section_results in sections_data:
        if not isinstance(section_results, list):
            continue
        for item in section_results:
            # 增量跳过：跳过 report_date <= last_date 的记录
            # 日期字段兼容：slug 2656（Committed & Delivered）接口返回 report_date_end
            # 而非 report_date，两字段都试（优先 report_date）。
            if last_date:
                item_date = _normalize_date(_safe_str(item.get("report_date", "") or item.get("report_date_end", "")))
                if item_date and item_date <= last_date:
                    skipped += 1
                    continue
            try:
                if table == "ams_lmr_cattle_prices":
                    # _insert_cattle_price 返回 False 表示该行无价格字段被跳过（计 skipped，非 errors）
                    if _insert_cattle_price(conn, item, slug):
                        inserted += 1
                    else:
                        skipped += 1
                elif table == "ams_lmr_boxed_beef":
                    if _is_boxed_beef_detail(item):
                        ok = _insert_boxed_beef_cut(conn, item, slug, section_name)
                        if not ok:
                            # #5 修复：明细行若因缺价等无法写入 cuts 表，回退尝试宽表路由，
                            # 避免「两表都不落库」的静默丢失；两者皆失败则记日志。
                            ok = _insert_boxed_beef(conn, item, slug)
                            if not ok:
                                logger.debug(
                                    "LMR: dropped unparseable detail row (no price): %s",
                                    _safe_str(item.get("item_description") or item.get("trim_description")),
                                )
                        if ok:
                            inserted += 1
                    else:
                        if _insert_boxed_beef(conn, item, slug):
                            inserted += 1
                else:
                    inserted += 1
            except sqlite3.IntegrityError:
                skipped += 1
            except Exception as exc:
                logger.debug("LMR %s: insert error: %s", slug, exc)
                errors += 1

    conn.commit()
    return inserted, skipped, errors


# ━━━ 数据插入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _insert_cattle_price(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug: str,
) -> bool:
    """插入一条活牛价格记录。

    适配 USDA AMS API 2025-12 后新字段名：
    - 旧字段: category, quality_grade, weight_range, trade_type, price_dollars_per_cwt
    - 新字段: class_description, grade_description, weight_range_low/high/avg,
              selling_basis_description, weighted_avg_price

    同时兼容旧格式字段名（以旧字段为 fallback）。
    report_date 从 MM/DD/YYYY 转为 YYYY-MM-DD。

    Returns:
        True 表示已写入价格行；False 表示该行无价格字段被跳过（由外层计 skipped，而非 errors）。
    """
    # 日期字段兼容：slug 2656（Committed & Delivered）接口返回 report_date_end
    # 而非 report_date，两字段都试（优先 report_date）。
    report_date: str = _normalize_date(_safe_str(item.get("report_date", "") or item.get("report_date_end", "")))
    report_end_date: str = _normalize_date(_safe_str(item.get("report_end_date", "")))
    published_at: str = _safe_str(item.get("published_at", ""))

    # 新 API 字段 → 旧 DB 字段映射（新字段优先，旧字段 fallback）
    category: str = _safe_str(
        item.get("class_description", "") or item.get("category", "") or item.get("cattle_type", "")
    )
    quality_grade: str = _safe_str(
        item.get("grade_description", "") or item.get("quality_grade", "") or item.get("grade", "")
    )
    # weight_range: 新 API 拆分为 low/high/avg，拼接为 "low-high (avg avg)"
    weight_low = _safe_float(item.get("weight_range_low"))
    weight_high = _safe_float(item.get("weight_range_high"))
    weight_avg = _safe_float(item.get("weight_range_avg"))
    if weight_low is not None and weight_high is not None:
        if weight_avg is not None:
            weight_range = f"{int(weight_low)}-{int(weight_high)} (avg {int(weight_avg)})"
        else:
            weight_range = f"{int(weight_low)}-{int(weight_high)}"
    else:
        weight_range = _safe_str(item.get("weight_range", "") or item.get("weight", ""))
    trade_type: str = _safe_str(
        item.get("selling_basis_description", "") or item.get("trade_type", "") or item.get("purchase_type", "")
    )
    price_type: str = _safe_str(item.get("price_type", "weighted_avg"))
    # 新 API: weighted_avg_price，旧 API: price_dollars_per_cwt / price
    price: float | None = _safe_float(
        item.get("weighted_avg_price") or item.get("price_dollars_per_cwt") or item.get("price")
    )
    head_count: int = _safe_int(item.get("head_count", 0))
    avg_weight: float | None = _safe_float(item.get("avg_weight_lbs") or item.get("avg_weight"))
    avg_dress: float | None = _safe_float(item.get("avg_dress_pct") or item.get("dress_pct"))

    if not report_date:
        raise ValueError("Missing report_date")

    # slug 2656（National Daily Slaughter Cattle - Committed & Delivered）为日度
    # 成交量报告，行内通常无价格语义字段（current_volume/week_ago_volume 等）。
    # 无价格字段的行不写入价格表，返回 False 由外层计 skipped（而非 errors），
    # 避免向价格表写入无价格垃圾行（#1 修复取舍：写入保留有价格的行）。
    if price is None:
        return False

    conn.execute(
        """
        INSERT OR IGNORE INTO ams_lmr_cattle_prices (
            report_date, report_slug, report_end_date, published_at,
            category, quality_grade, weight_range, trade_type, price_type,
            price_dollars_per_cwt, head_count, avg_weight_lbs, avg_dress_pct
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report_date,
            slug,
            report_end_date,
            published_at,
            category,
            quality_grade,
            weight_range,
            trade_type,
            price_type,
            price,
            head_count,
            avg_weight,
            avg_dress,
        ),
    )

    # 同步映射到 usda_lmprs_prices 表（供 usda_market_price_db.py 查询层使用）
    if price is not None:
        parts = [p for p in (category, quality_grade, weight_range, trade_type) if p]
        report_type = " ".join(parts) if parts else slug
        _insert_lmprs_price(conn, report_type, report_date, report_end_date, price)

    return True


def _insert_lmprs_price(
    conn: sqlite3.Connection,
    report_type: str,
    report_begin_date: str,
    report_end_date: str,
    price_dollars_per_cwt: float,
) -> None:
    """将活牛价格映射写入 usda_lmprs_prices 表。

    此表是 usda_market_price_db.py 查询层所期望的表，
    之前因无人写入而成为「幽灵表」。
    """
    conn.execute(
        """
        INSERT INTO usda_lmprs_prices (report_type, report_begin_date, report_end_date, price_dollars_per_cwt)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(report_type, report_begin_date) DO UPDATE SET
            report_end_date = excluded.report_end_date,
            price_dollars_per_cwt = excluded.price_dollars_per_cwt
        """,
        (report_type, report_begin_date, report_end_date, price_dollars_per_cwt),
    )


_PRICE_COL_RE = re.compile(r"^(choice|select)_(\d+)_(\d+)$")


def _insert_boxed_beef(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug: str,
) -> bool:
    """插入箱装牛肉切块价格记录（归一化宽透视表 → 长表）。

    USDA AMS slug 2461 真实返回为「宽透视表」：每个 section 的 results 行内
    直接包含 ``choice_600_900`` / ``select_600_750`` 这类
    ``{等级}_{重量下限}_{重量上限}`` 的预计算价格列，部位信息在 ``primal_desc``
    （仅 Weekly Composite Primal Values 段存在）。该报告**没有** ``cutout_name``
    字段——旧代码硬性要求此字段，导致每行 ValueError、0 落库。

    此处把每条宽行拆成多条长行写入 ams_lmr_boxed_beef：
        cutout_name = "{Grade} {lo}-{hi}"  (+ " · {primal_desc}" 若有部位)
        quality_grade = Grade (Choice/Select)
        cut_type     = primal_desc 或 重量区间
        price_dollars_per_cwt = 该价格列数值
    有效日期优先用 ``rp_date``（日级，补 report_date 的年份），否则用 report_date，
    以避免 Weekly Summary 段多行因同 report_date 触发 UNIQUE 冲突。
    无任何价格列的行（Summary/平均值/明细段）直接跳过，不抛异常。
    """
    report_date_raw = _safe_str(item.get("report_date", ""))
    rp_date_raw = _safe_str(item.get("rp_date", ""))
    norm_rd = _normalize_date(report_date_raw)
    base_year = norm_rd[:4] if len(norm_rd) >= 4 else ""
    eff_date = _normalize_rp_date(rp_date_raw, base_year) or norm_rd
    if not eff_date:
        return False

    # 丢弃未来日期（API 偶发把部分 Weekly Summary 行的 rp_date 解析到年末，
    # 属异常数据，不应进入时间序列；留 7 天容忍时区/发布延迟）
    try:
        _eff = datetime.date.fromisoformat(eff_date)
        if _eff > datetime.date.today() + datetime.timedelta(days=7):
            return False
    except ValueError:
        pass

    published_at = _safe_str(item.get("published_at", "")) or _safe_str(item.get("published_date", ""))
    primal = _safe_str(item.get("primal_desc", ""))

    inserted_any = False
    for key, val in item.items():
        m = _PRICE_COL_RE.match(key)
        if not m:
            continue
        grade = m.group(1).title()  # Choice / Select
        lo, hi = m.group(2), m.group(3)
        price = _safe_float(val)
        if price is None:
            continue
        weight_range = f"{int(lo)}-{int(hi)}"
        cutout_name = f"{grade} {weight_range}"
        if primal:
            cutout_name = f"{cutout_name} · {primal}"
        cut_type = primal or weight_range
        conn.execute(
            """
            INSERT OR IGNORE INTO ams_lmr_boxed_beef (
                report_date, report_slug, report_end_date, published_at,
                cutout_name, quality_grade, cut_type, price_type,
                price_dollars_per_cwt, load_count,
                change_prev_week, change_prev_year
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                eff_date,
                slug,
                eff_date,
                published_at,
                cutout_name,
                grade,
                cut_type,
                "cutout_value",
                price,
                0,
                None,
                None,
            ),
        )
        inserted_any = True
    return inserted_any


def _normalize_rp_date(val: str, base_year: str) -> str:
    """将 rp_date（MM/DD 或 MM/DD/YYYY）转为 YYYY-MM-DD。

    报告内 Weekly Summary 段用 rp_date 表示具体生效日（如 '08/14'），
    需补上 report_date 的年份。无法解析则返回空串。
    """
    if not val:
        return ""
    parts = val.split("/")
    try:
        if len(parts) == 3:
            month, day, year = parts
            return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
        if len(parts) == 2 and base_year:
            month, day = parts
            return f"{base_year}-{int(month):02d}-{int(day):02d}"
    except (ValueError, TypeError):
        pass
    return ""


def _is_boxed_beef_detail(item: dict[str, Any]) -> bool:
    """判断一行是否属于 boxed beef 明细级 section。

    USDA AMS slug 2461 的明细段（[6] Choice Cuts、[7] Select Cuts、
    [8] Choice and Select Cuts、[9] Ground Beef、[10] Blended Ground Beef、
    [11] Beef Trimmings）用 ``item_description``（[6]/[7]）或
    ``trim_description``（[8]-[11]）描述具体切块，价格用 ``weighted_average``，
    与汇总段（含 choice_*/select_* 价格列）结构不同。

    返回 True 即路由到 ams_lmr_boxed_beef_cuts；同时排除含 choice_*/select_*
    价格列的汇总/primal 行，避免误判。
    """
    if not isinstance(item, dict):
        return False
    if not ("item_description" in item or "trim_description" in item):
        return False
    return all(not _PRICE_COL_RE.match(key) for key in item)


def _insert_boxed_beef_cut(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug: str,
    section_name: str,
) -> bool:
    """插入箱装牛肉明细切块记录（[6]-[11] 明细级 section）。

    明细段每行描述一个具体切块：
      - Choice Cuts / Select Cuts：``item_description``
        （如 'Rib, ribeye, lip-on, bn-in (109E 1)'）
      - Choice and Select Cuts / Ground Beef / Blended Ground Beef / Beef Trimmings：
        ``trim_description``（如 'Ground Beef 73%' / 'Fresh 50% lean trimmings'）
    价格字段为 ``weighted_average``（含 ``price_range_low/high``），另含
    ``number_trades``、``total_pounds``。质量等级由段名推导
    （Choice / Select / Choice/Select，Ground/Trimmings 为空）。

    明细结构与周级汇总 cutout 完全不同，单独落 ams_lmr_boxed_beef_cuts 表，
    避免污染 ams_lmr_boxed_beef 的时间序列图表。
    """
    report_date_raw = _safe_str(item.get("report_date", ""))
    eff_date = _normalize_date(report_date_raw)
    if not eff_date:
        return False

    # 维表化迁移契约：插入需要 cuts 表已含 section_slug 列（由 fetch_ams_lmr 迁移保证）。
    # 若迁移未跑（旧库/独立调用/单测），此处不应静默抛 OperationalError 被外层 except 吞掉，
    # 而是显式告警并跳过该行，避免明细切块整体静默丢失且无明确告警（Cody 审查 # 回归项）。
    if not _cuts_has_column(conn, "section_slug"):
        logger.warning(
            "LMR: ams_lmr_boxed_beef_cuts 缺少 section_slug 列（维表化迁移未执行）；"
            "请先运行 fetch_ams_lmr 初始化。跳过明细段 %r",
            section_name,
        )
        return False

    # 未来日期护栏（与汇总段一致）
    try:
        _eff = datetime.date.fromisoformat(eff_date)
        if _eff > datetime.date.today() + datetime.timedelta(days=7):
            logger.debug("LMR: skipped future-dated cuts row %s (beyond +7d guard)", eff_date)
            return False
    except ValueError:
        pass

    cut_desc = _safe_str(item.get("item_description") or item.get("trim_description"))
    if not cut_desc:
        logger.debug("LMR: skipped cuts row with empty cut_description")
        return False
    price = _safe_float(item.get("weighted_average"))
    if price is None:
        logger.debug("LMR: skipped cuts row %r (missing weighted_average)", cut_desc)
        return False
    price_low = _safe_float(item.get("price_range_low"))
    price_high = _safe_float(item.get("price_range_high"))
    number_trades = _safe_int(item.get("number_trades"))
    # #7 修复：total_pounds 可能是浮点串（如 "12345.5"），_safe_int 会静默变 0；
    # 改为 _safe_float 后四舍五入取整。
    _tp_raw = _safe_float(_safe_str(item.get("total_pounds", "")).replace(",", ""))
    total_pounds = int(round(_tp_raw)) if _tp_raw is not None else 0

    # 质量等级与规范 slug 由维度表解析（#8/#10 维表化修复）：
    # 已知段取维度表（集中维护、可人工校准）；未知段自动 upsert 并标 needs_review。
    display_name, quality_grade, section_slug = _resolve_section(conn, section_name)

    conn.execute(
        """
        INSERT OR IGNORE INTO ams_lmr_boxed_beef_cuts (
            report_date, report_slug, section_name, section_slug, cut_description,
            quality_grade, price_dollars_per_cwt, price_range_low,
            price_range_high, number_trades, total_pounds
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            eff_date,
            slug,
            display_name,
            section_slug,
            cut_desc,
            quality_grade,
            price,
            price_low,
            price_high,
            number_trades,
            total_pounds,
        ),
    )
    return True


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _normalize_date(val: str) -> str:
    """将 MM/DD/YYYY 格式转换为 YYYY-MM-DD，兼容已有 YYYY-MM-DD 格式。

    新 API 返回 MM/DD/YYYY（如 "01/15/2026"），
    DB 期望 YYYY-MM-DD（如 "2026-01-15"）。
    """
    if not val:
        return ""
    # 已是 YYYY-MM-DD 格式
    if len(val) == 10 and val[4] == "-":
        return val
    # 尝试解析 MM/DD/YYYY
    parts = val.split("/")
    if len(parts) == 3:
        try:
            month, day, year = parts
            return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
        except (ValueError, TypeError):
            pass
    # 无法识别格式，原样返回
    logger.debug("_normalize_date: unrecognized date format: %r", val)
    return val


def _safe_str(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip()


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _safe_int(val: Any) -> int:
    if val is None:
        return 0
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0

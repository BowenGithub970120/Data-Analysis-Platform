"""FAOSTAT 批量数据源适配器。

本适配器保留 **FAOSTAT Trade 独立源**（faostat_trade：全部国家牛肉进出口吨数），
以及 fao_prices（由 remaining_sources.fetch_fao 承载，独立于本文件）。

2026-08-27 政策收紧（数据真实性红线）：
FAOSTAT 4 国 QCL 替代表同步（korea/mexico/paraguay/south_africa 的
korea_hanwoo/korea_inventory/mexico_slaughter/mexico_inventory/
paraguay_slaughter/paraguay_inventory/south_africa_slaughter/
south_africa_inventory 共 8 张表）已**整体删除**：
- `run_faostat_sync` / `sync_faostat_cattle` / `parse_qcl_cattle` 等 QCL 写入机制
  全部移除，任何国家都不再从 FAOSTAT 同步替代数据；
- 4 国数据只应来自各自真实源（KREI/SENASICA/SENACSA/DAFF）；
- 存量 8 张替代表已由数据清理删除，代码不再创建/写入。

注意：改动前遵循项目铁律做在线备份（conn.backup）。
"""

from __future__ import annotations

from backend.src.shared.core.paths import PROJECT_ROOT
import csv
import io
import logging
import sqlite3
import zipfile
from datetime import datetime
from pathlib import Path

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    request_fallback,
)

logger = logging.getLogger(__name__)

# ━━━ 常量 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# FAOSTAT 标签（实测精确名称；ITEM_BEEF 同时被 Trade 域使用）
ITEM_BEEF: str = "Beef and Buffalo Meat, primary"

# 覆盖的年份范围（FAOSTAT Trade 含 1961..当年；此前硬编码 2024 导致解析静默截断——
# 上游批量 ZIP 已更新至 2026-07，但 parse_faostat_trade 只读 ≤2024 的年，见 2026-08-31 修复）
_YEAR_MIN: int = 1961
_YEAR_MAX: int = datetime.now().year


# ━━━ 路径 / 下载 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def default_cache_dir() -> Path:
    """缓存目录：<项目根>/data/cattle_global/_faostat_cache。"""
    # backend/src/apps/crawler/cattle_global/infrastructure/adapters/faostat_adapter.py
    base = PROJECT_ROOT  # parents[6]=backend, [7]=项目根
    return base / "data" / "cattle_global" / "_faostat_cache"


# ━━━ 备份 / schema 迁移（Trade 域共用）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _has_source_unique(conn: sqlite3.Connection, table: str) -> bool:
    """判断表是否已有「含 source 的复合 UNIQUE」（含 sqlite_autoindex 自动索引）。"""
    for idx in conn.execute(f'PRAGMA index_list("{table}")').fetchall():
        # PRAGMA index_list 行: (seq, name, unique, origin, partial)
        if not idx[2]:
            continue
        cols = [r[2] for r in conn.execute(f'PRAGMA index_info("{idx[1]}")').fetchall() if r[2] is not None]
        if len(cols) > 1 and "source" in cols:
            return True
    return False


def _ensure_source_schema(conn: sqlite3.Connection, table: str, ddl: str | None) -> None:
    """将 slaughter/inventory 表迁移到「含不可变 source 列 + 含 source 的复合 UNIQUE」形态。

    目的：满足「单一数据源隔离」铁律——FAOSTAT 只动自己写入的行，绝不清空/覆盖
    其他数据源（如未来的 KREI 价格行）写入同一张表的数据。

    幂等：已含 source 列 **且** 复合 UNIQUE 含 source 则直接返回；否则用新 DDL 在
    临时表上重建并回拷现有行（现有行归属 FAOSTAT，source 默认填充 'FAOSTAT'）。

    注意：幂等判断必须同时校验 UNIQUE——历史遗留库存在「ALTER 补了 source 列但
    UNIQUE 仍是 (date)」的形态（此前兜底仅补列所致），若不重建 UNIQUE，隔离铁律
    形同虚设（跨源写入同一 date 会被静默覆盖）。
    """
    info = conn.execute(f"PRAGMA table_info({table})").fetchall()
    has_source = any(r[1] == "source" for r in info)
    unique_ok = _has_source_unique(conn, table)
    if has_source and unique_ok:
        return

    if not ddl:
        # 拿不到新 DDL：无法保证重建「含 source 的复合 UNIQUE」。
        # 静默降级为「仅补列」会让隔离铁律形同虚设（表有 source 列却无 UNIQUE 约束）。
        # 改为 fail-fast，强制调用方传入含 source 复合 UNIQUE 的正确 DDL
        # （见 sync_faostat_trade 的 ddl 参数；所有已知调用方均已传入）。
        raise RuntimeError(
            f"FAOSTAT: table {table!r} needs migration (source col: {has_source}, "
            f"source-inclusive UNIQUE: {unique_ok}) but no DDL was supplied; "
            f"cannot rebuild the source-inclusive composite UNIQUE. "
            f"Pass the correct DDL when calling sync_faostat_trade()."
        )

    tmp = f"_mig_{table}"
    conn.execute(f"DROP TABLE IF EXISTS {tmp}")
    tmp_ddl = ddl.replace(
        f"CREATE TABLE IF NOT EXISTS {table}",
        f"CREATE TABLE IF NOT EXISTS {tmp}",
    )
    conn.execute(tmp_ddl)
    cols = [
        r[1]
        for r in conn.execute(f"PRAGMA table_info({tmp})").fetchall()
        if r[1] not in ("id", "source", "inserted_at")
    ]
    col_list = ",".join(cols)
    conn.execute(f"INSERT INTO {tmp} ({col_list}) SELECT {col_list} FROM {table}")
    conn.execute(f"DROP TABLE {table}")
    conn.execute(f"ALTER TABLE {tmp} RENAME TO {table}")
    # 提交迁移，避免后续 backup_db(conn.backup) 因未提交事务而自死锁
    conn.commit()


def backup_db(conn: sqlite3.Connection, db_path: str) -> str | None:
    """在线备份当前连接（遵循铁律：改动前先备份）。返回备份路径。"""
    try:
        db_p = Path(db_path)
        backup_dir = db_p.parent / "_backups_faostat"
        backup_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = backup_dir / f"{db_p.stem}_{ts}.db"
        b = sqlite3.connect(str(dest))
        conn.backup(b)
        b.close()
        logger.info("FAOSTAT: backed up %s -> %s", db_path, dest)
        return str(dest)
    except Exception as exc:  # noqa: BLE001
        logger.warning("FAOSTAT: backup failed for %s: %s", db_path, exc)
        return None


# ═══════════════════════════════════════════════════════════════════════════════
# FAOSTAT Trade 域（全国家牛肉进出口，吨）——决策：decision-india-trade-data-source-2026-08-21.md
#
# 数据源：bulks-faostat.fao.org/production/Trade_Crops_Livestock_E_All_Data.zip（与 QCL 同域同机制）
# 口径：Item='Beef and Buffalo Meat, primary' × Element='Import Quantity'/'Export Quantity'（吨）
# 覆盖：FAOSTAT 全部国家（M49 与 Comtrade reporter_code 对齐，中国=156、印度=356）
#
# 架构注记（对决策文档的细化）：
#   决策文档原拟按国家建 <country>_trade 表；为满足「覆盖全部国家」且避免 16+ 张表爆炸，
#   采用统一表 faostat_trade（country_code 为主键维度，M49 编码）。落库位置原拟 cattle_comtrade.db
#   （贸易域聚合库），2026-08-24 按数据归属规范修订为 cattle_fao.db（联合国 FAO 数据单独归类，
#   见下方 2026-08-24 归属规范修订注释；comtrade_trade 仍留在 cattle_comtrade.db）。
# ═══════════════════════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════════════════════
# 2026-08-24 归属规范修订：
#   - 落库位置改为 cattle_fao.db（联合国 FAO 数据单独归类，见 data-ownership 规范）
#   - 下载 URL 更新为官方批量下载索引（datasets_E.json）中的 TCL 数据集地址
#     Trade_CropsLivestock_E_All_Data_(Normalized).zip（旧路径 Trade_Crops_Livestock_...
#     已返回 403）；267MB / 1714 万行 / 2026-07-24 更新
# ═══════════════════════════════════════════════════════════════════════════════

FAOSTAT_TRADE_URL: str = "https://bulks-faostat.fao.org/production/Trade_CropsLivestock_E_All_Data_(Normalized).zip"
TRADE_ZIP_NAME: str = "trade.zip"
ELEM_IMPORT_QTY: str = "Import Quantity"
ELEM_EXPORT_QTY: str = "Export Quantity"

# FAOSTAT Trade 数据集中的非国家聚合实体（M49 码），审计 #30 打标用。
# 来源：cattle_fao.db 的 FAOSTAT 官方 areacodes 参考表（area_code >= 5000 的分组实体），
# 2026-08-29 推导；34 个覆盖 World / 各大洲及其子区域 / 经济联盟（EU27、LDCs、LLDCs、
# SIDS、LIFDCs、NFIDCs）。它们是 FAOSTAT 的合法 area（真实数据，不可删），但混在国家
# 维度会污染「国家排名」类查询——写入时打 is_aggregate=1，查询侧 WHERE is_aggregate=0 取纯国家。
AGGREGATE_M49: frozenset[int] = frozenset(
    {
        1,
        2,
        5,
        9,
        11,
        13,
        14,
        15,
        17,
        18,
        19,
        21,
        29,
        30,
        34,
        35,
        39,
        53,
        54,
        57,
        61,
        97,
        142,
        143,
        145,
        150,
        151,
        154,
        155,
        199,
        432,
        722,
        901,
        902,
    }
)


def _trade_csv_name(z: zipfile.ZipFile) -> str:
    """定位 Trade zip 内的数据 CSV（容忍文件名后缀差异，如 (Normalized)/NOFLAG）。"""
    for n in z.namelist():
        if n.lower().endswith(".csv") and "trade_crops_livestock" in n.lower():
            return n
    for n in z.namelist():
        if n.lower().endswith(".csv"):
            return n
    raise RuntimeError(f"FAOSTAT Trade zip 内未找到 CSV：{z.namelist()}")


async def ensure_trade_zip(
    cache_dir: Path | None = None,
    proxy_url: str | None = None,
    force: bool = False,
) -> Path:
    """确保 Trade zip 存在；缺失或 force 时经代理下载（全国家牛肉贸易，约几十 MB）。"""
    cache_dir = Path(cache_dir) if cache_dir else default_cache_dir()
    cache_dir.mkdir(parents=True, exist_ok=True)
    zip_path = cache_dir / TRADE_ZIP_NAME
    if zip_path.exists() and not force:
        return zip_path

    logger.info("FAOSTAT: downloading Trade bulk CSV via proxy=%s", bool(proxy_url))
    timeout = aiohttp.ClientTimeout(total=600)
    async with guarded_session(timeout=timeout) as session:
        async with request_fallback(session, "GET", FAOSTAT_TRADE_URL, proxy_url=proxy_url) as resp:
            resp.raise_for_status()
            data = await resp.read()
    zip_path.write_bytes(data)
    logger.info("FAOSTAT: Trade zip saved %s (%d bytes)", zip_path, len(data))
    return zip_path


def _read_year_value(row: dict[str, str], field: str, year: int) -> float | None:
    """宽格式取 Y{year} 值；兼容长格式（Value 列 + Year Code/Year 列）。"""
    raw = (row.get(f"Y{year}") or "").strip()
    if raw:
        try:
            return float(raw)
        except ValueError:
            return None
    # 长格式兼容：本行即 (area,item,element) 单年值
    if field in row and (row.get("Year Code") == str(year) or row.get("Year") == str(year)):
        try:
            return float((row.get(field) or "").strip() or 0)
        except ValueError:
            return None
    return None


def parse_faostat_trade(
    zip_path: str | Path,
    years: tuple[int, int] | None = None,
) -> dict[str, dict]:
    """解析 FAOSTAT Trade CSV，返回全部国家的牛肉进出口年度吨数。

    Returns:
      { area_name: {"code": int(M49), "years": {year: {"import_tonnes": float, "export_tonnes": float}}} }
    M49 取官方「Area Code (M49)」列；缺失列时回退 _area_m49()。
    """
    zip_path = Path(zip_path)
    y_min, y_max = years or (_YEAR_MIN, _YEAR_MAX)
    result: dict[str, dict] = {}

    # 流式读取：全量 CSV 解压后约 2.4GB（1714 万行），不可一次性 z.read() 进内存。
    with zipfile.ZipFile(zip_path) as z:
        csv_name = _trade_csv_name(z)
        with z.open(csv_name) as f:
            reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"))
            for r in reader:
                if (r.get("Item") or "") != ITEM_BEEF:
                    continue
                # FAOSTAT Trade 数据集 Element 实际为小写（"Import quantity"/"Export quantity"），
                # 归一化小写比较，避免字面量大小写不匹配导致全量被过滤（2026-08-24 修复：曾因
                # "Import Quantity" 大写 Q 与源 "Import quantity" 不匹配，落地 0 行）。
                elem = (r.get("Element") or "").strip().lower()
                if elem not in (ELEM_IMPORT_QTY.lower(), ELEM_EXPORT_QTY.lower()):
                    continue
                area = r.get("Area") or ""
                if not area:
                    continue
                # M49 源值形如 "'004"（前导撇号，防 Excel 转数字），剥离后再判数字；
                # 否则 .isdigit() 恒 False → code 全为 0 → 仅手工映射的少数国家可落库（2026-08-25 修复）。
                code_raw = (r.get("Area Code (M49)") or "").strip().lstrip("'").strip()
                code = int(code_raw) if code_raw.isdigit() else 0
                entry = result.setdefault(area, {"code": code, "years": {}})
                if entry["code"] == 0 and code:
                    entry["code"] = code
                for y in range(y_min, y_max + 1):
                    val = _read_year_value(r, "Value", y)
                    if val is None or val == 0:
                        continue
                    d = entry["years"].setdefault(y, {"import_tonnes": 0.0, "export_tonnes": 0.0})
                    if elem == ELEM_IMPORT_QTY.lower():
                        d["import_tonnes"] += val
                    else:
                        d["export_tonnes"] += val

    # 兜底：CSV 无 M49 列时回退映射表
    for area, entry in result.items():
        if entry["code"] == 0:
            entry["code"] = _area_m49(area)
    return result


def _faostat_trade_ddl() -> str:
    return """
    CREATE TABLE IF NOT EXISTS faostat_trade (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        country_code INTEGER NOT NULL,
        country_name TEXT DEFAULT '',
        date TEXT NOT NULL,
        import_tonnes REAL DEFAULT 0,
        export_tonnes REAL DEFAULT 0,
        source TEXT NOT NULL DEFAULT 'FAOSTAT',
        is_aggregate INTEGER DEFAULT 0,
        inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(country_code, date, source)
    )
    """


def _ensure_is_aggregate_col(conn: sqlite3.Connection) -> None:
    """faostat_trade 幂等迁移：加 is_aggregate 列并按现有数据回填聚合标记。

    审计 #30：FAOSTAT Trade 数据集把 World/大洲/欧盟等聚合实体作为合法 area
    收录（真实数据不可删），此前混在国家维度里会污染「国家排名」类查询。
    备份由 sync_faostat_trade 在检测到需要迁移时统一执行
    （_needs_faostat_trade_migration），本函数不再重复备份。

    幂等：列已存在则跳过 ALTER；UPDATE 回填重复执行无害。
    """
    cols = [r[1] for r in conn.execute("PRAGMA table_info(faostat_trade)")]
    if "is_aggregate" not in cols:
        conn.execute("ALTER TABLE faostat_trade ADD COLUMN is_aggregate INTEGER DEFAULT 0")
        conn.commit()
        logger.info("FAOSTAT: faostat_trade 增加 is_aggregate 列")

    # 回填（重灌前先按现有 country_code 打标；重灌后 INSERT OR REPLACE 会按新值覆盖）
    placeholders = ",".join("?" for _ in AGGREGATE_M49)
    conn.execute(
        f"UPDATE faostat_trade SET is_aggregate=1 WHERE country_code IN ({placeholders})",
        tuple(AGGREGATE_M49),
    )
    conn.commit()


def _needs_faostat_trade_migration(conn: sqlite3.Connection, table: str) -> bool:
    """faostat_trade 是否需要 schema 迁移（决定是否先做全库备份）。

    满足「source 列 + 含 source 的复合 UNIQUE + is_aggregate 列」则无需迁移，
    后续纯幂等 upsert 不备份；任一缺失则有 DROP 重建 / ALTER 风险，需先备份。
    """
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    if not {"source", "is_aggregate"} <= cols:
        return True
    return not _has_source_unique(conn, table)


def sync_faostat_trade(
    conn: sqlite3.Connection,
    db_path: str,
    zip_path: str | Path,
    countries: list[int] | None = None,
    years: tuple[int, int] | None = None,
) -> dict[str, int]:
    """将 FAOSTAT Trade 全部国家（或指定 countries，M49 列表）牛肉进出口写入 faostat_trade 表。

    upsert 式写入：按 UNIQUE(country_code, date, source) 做 INSERT OR REPLACE，
    仅覆盖 FAOSTAT 自有行、保留其他源行（隔离铁律不变）；
    不再先 DELETE source='FAOSTAT' 行，解析失败/灌数失败时旧数据原样保留。
    幂等；仅当检测到 schema 迁移需要时才全库备份（见 _needs_faostat_trade_migration）。
    countries=None 时覆盖全部国家（满足「全部国家」需求）。
    聚合实体（AGGREGATE_M49）写入时打 is_aggregate=1（审计 #30）。
    """
    table = "faostat_trade"
    conn.execute(_faostat_trade_ddl())
    # 铁律：破坏性写入前备份。幂等 upsert（INSERT OR REPLACE）不破坏数据，
    # 仅当表结构需要迁移（缺 source 复合 UNIQUE / 缺 is_aggregate 列）时才有
    # DROP 重建 / ALTER 风险，此时才做全库备份——避免每次更新都生成 565MB
    # 备份撑爆磁盘（审计 #30 补充，2026-08-29 实测每次 sync 都生成一份）。
    if _needs_faostat_trade_migration(conn, table):
        backup_db(conn, db_path)
    _ensure_source_schema(conn, table, _faostat_trade_ddl())
    _ensure_is_aggregate_col(conn)

    data = parse_faostat_trade(zip_path, years=years)

    # 不再先清 source='FAOSTAT' 自有行：写入路径按 UNIQUE(country_code, date, source)
    # 做 INSERT OR REPLACE，仅覆盖 FAOSTAT 自有行、保留其他源行（隔离语义不变），
    # 且解析失败/灌数失败时旧数据原样保留。
    sql = (
        f"INSERT OR REPLACE INTO {table} "
        f"(country_code, country_name, date, import_tonnes, export_tonnes, "
        f"source, is_aggregate) "
        f"VALUES (?, ?, ?, ?, ?, 'FAOSTAT', ?)"
    )
    cnt = 0
    skipped_code0 = 0
    for area, entry in data.items():
        code = entry["code"]
        if countries is not None and code not in countries:
            continue
        if code == 0:
            skipped_code0 += 1  # M49 缺失的国家不写，避免 country_code=0 脏数据
            continue
        is_agg = 1 if code in AGGREGATE_M49 else 0
        for year, v in entry["years"].items():
            conn.execute(
                sql,
                (code, area, f"{year}-01-01", v["import_tonnes"], v["export_tonnes"], is_agg),
            )
            cnt += 1
    conn.commit()
    logger.info(
        "FAOSTAT: trade synced — %d (country,year) rows, M49-unknown areas skipped=%d",
        cnt,
        skipped_code0,
    )
    return {"rows": cnt, "skipped_no_m49": skipped_code0}


def run_faostat_trade_sync(
    db_path: str,
    proxy_url: str | None = None,
    cache_dir: str | Path | None = None,
    force_download: bool = False,
    countries: list[int] | None = None,
    years: tuple[int, int] | None = None,
) -> dict[str, int]:
    """独立入口：对 cattle_fao.db 执行一次 FAOSTAT Trade 全国家覆盖（用于采集/校验）。"""
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()
    if proxy_url is None:
        proxy_url = __import__("os").environ.get("PROXY_HTTP") or __import__("os").environ.get("HTTP_PROXY") or None

    zip_path = None
    if not force_download:
        cand = (Path(cache_dir) if cache_dir else default_cache_dir()) / TRADE_ZIP_NAME
        if cand.exists():
            zip_path = cand
    if zip_path is None:
        import asyncio

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop:
            zip_path = loop.run_until_complete(ensure_trade_zip(cache_dir, proxy_url, force=force_download))
        else:
            zip_path = asyncio.run(ensure_trade_zip(cache_dir, proxy_url, force=force_download))

    db_p = Path(db_path)
    db_p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_p))
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=OFF")
        return sync_faostat_trade(conn, str(db_p), zip_path, countries=countries, years=years)
    finally:
        conn.close()


_area_m49_cache: dict[str, int] = {}


def _area_m49(area_name: str) -> int:
    """Area 名称 → M49 国家码。

    优先精确匹配，回退前缀匹配（FAOSTAT 国家名偶带区域后缀）；未知返回 0（避免误配对）。
    注意：FAOSTAT 明细（如 'China, mainland'）与标准 M49 不同名，需手工映射表兜底。
    """
    if area_name in _area_m49_cache:
        return _area_m49_cache[area_name]
    # 手工映射（FAOSTAT Area 名 → M49），覆盖本项目目标国 + 常见别名
    mapping = {
        "Mexico": 484,
        "Paraguay": 600,
        "South Africa": 710,
        "Republic of Korea": 410,
        "Japan": 392,
        "Brazil": 76,
        "Argentina": 32,
        "United States of America": 840,
        "Uruguay": 858,
        "New Zealand": 554,
        "Canada": 124,
        "United Kingdom": 826,
        "China, mainland": 156,
        "China": 156,
        "India": 356,
        "EU27": 97,
        "Australia": 36,
        "European Union (27)": 97,
    }
    code = mapping.get(area_name, 0)
    _area_m49_cache[area_name] = code
    return code

"""FAOSTAT QCL 批量数据源适配器。

从联合国粮农组织 FAOSTAT 批量 CSV（Production_Crops_Livestock_E_All_Data）
提取 4 国（墨西哥 / 巴拉圭 / 南非 / 韩国）牛屠宰、牛肉产量、牛存栏的**真实年度数据**，
用于覆盖原 seed 脚本（random.Random(42)）生成的合成数据。

数据口径（实测确认）：
- 屠宰头数 : Item='Beef and Buffalo Meat, primary' × Element='Producing Animals/Slaughtered' (An)
- 牛肉产量 : Item='Beef and Buffalo Meat, primary' × Element='Production'               (t)
- 牛存栏头数: Item='Cattle'                          × Element='Stocks'                   (An)

数据流向：
  fetch_<country>(full_refresh=True)
    → run_faostat_sync() / sync_faostat_cattle()
    → 写入 cattle_<country>.db 的 <country>_slaughter / <country>_inventory 表（全量覆盖，幂等）

约定（重要）：
  slaughter 表的 carcass_weight_kg 列在本适配器中承载「牛肉产量(吨) × 1000」，
  以复用前端 extractSlaughterProduction 中 `carcass_weight_kg / 1000 → 吨` 的既有口径，
  这样无需改动前端即可让 production 折线显示真实吨数。
  存栏数据写入独立的 <country>_inventory 表（date, head_count），避免再把屠宰数当存栏数。

注意：改动前遵循项目铁律做在线备份（conn.backup）。
"""

from __future__ import annotations

import csv
import importlib
import io
import logging
import sqlite3
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

# ━━━ 常量 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

FAOSTAT_BULK_URL: str = "https://bulks-faostat.fao.org/production/Production_Crops_Livestock_E_All_Data.zip"
QCL_CSV_NAME: str = "Production_Crops_Livestock_E_All_Data.csv"

# 目标国 → FAOSTAT Area 名称（按名称匹配，规避 M49 返回带单引号前缀的问题）
COUNTRY_FAO_AREA: dict[str, str] = {
    "mexico": "Mexico",
    "paraguay": "Paraguay",
    "south_africa": "South Africa",
    "korea": "Republic of Korea",
}

# FAOSTAT 标签（实测精确名称）
ITEM_BEEF: str = "Beef and Buffalo Meat, primary"
ELEM_SLAUGHTER: str = "Producing Animals/Slaughtered"
ELEM_PRODUCTION: str = "Production"
ITEM_CATTLE: str = "Cattle"
ELEM_STOCKS: str = "Stocks"

# 各适配器模块中声明的 slaughter 表 DDL（延迟 import，避免环形依赖）
_SLAUGHTER_DDL_REF: dict[str, tuple[str, str]] = {
    "mexico": ("mexico_senasica", "_MEXICO_SLAUGHTER_DDL"),
    "paraguay": ("paraguay_senacsa", "_PARAGUAY_SLAUGHTER_DDL"),
    "south_africa": ("south_africa_daff", "_SA_SLAUGHTER_DDL"),
    "korea": ("korea_krei", "_KOREA_HANWOO_DDL"),
}

# 各表写入规格：表名 + slaughter 列默认值（其余列 INSERT 时留默认）
WRITE_SPECS: dict[str, dict[str, Any]] = {
    "mexico": {
        "slaughter_table": "mexico_slaughter",
        "inventory_table": "mexico_inventory",
        "slaughter_defaults": {"state": "National", "species": "Cattle", "category": "All", "unit": "HEAD"},
    },
    "paraguay": {
        "slaughter_table": "paraguay_slaughter",
        "inventory_table": "paraguay_inventory",
        "slaughter_defaults": {"species": "Cattle", "category": "All"},
    },
    "south_africa": {
        "slaughter_table": "south_africa_slaughter",
        "inventory_table": "south_africa_inventory",
        "slaughter_defaults": {"province": "National", "species": "Cattle", "category": "All"},
    },
    "korea": {
        "slaughter_table": "korea_hanwoo",
        "inventory_table": "korea_inventory",
        "slaughter_defaults": {"category": "All", "grade": ""},
    },
}

# 覆盖的年份范围（FAOSTAT QCL 当前含 1961..2024）
_YEAR_MIN: int = 1961
_YEAR_MAX: int = 2024


# ━━━ 路径 / 下载 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def default_cache_dir() -> Path:
    """缓存目录：<项目根>/data/cattle_global/_faostat_cache。"""
    # backend/src/apps/crawler/cattle_global/infrastructure/adapters/faostat_adapter.py
    base = Path(__file__).resolve().parents[7]  # parents[6]=backend, [7]=项目根
    return base / "data" / "cattle_global" / "_faostat_cache"


async def ensure_qcl_zip(
    cache_dir: Path | None = None,
    proxy_url: str | None = None,
    force: bool = False,
) -> Path:
    """确保 QCL zip 存在；缺失或 force 时经代理下载（约 25MB）。"""
    cache_dir = Path(cache_dir) if cache_dir else default_cache_dir()
    cache_dir.mkdir(parents=True, exist_ok=True)
    zip_path = cache_dir / "qcl.zip"
    if zip_path.exists() and not force:
        return zip_path

    logger.info("FAOSTAT: downloading QCL bulk CSV via proxy=%s", bool(proxy_url))
    timeout = aiohttp.ClientTimeout(total=300)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(FAOSTAT_BULK_URL, proxy=proxy_url) as resp:
            resp.raise_for_status()
            data = await resp.read()
    zip_path.write_bytes(data)
    logger.info("FAOSTAT: QCL zip saved %s (%d bytes)", zip_path, len(data))
    return zip_path


# ━━━ 解析 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def parse_qcl_cattle(
    zip_path: str | Path,
) -> dict[str, dict[str, list[tuple[int, float]]]]:
    """解析 QCL CSV，返回 4 国的年度序列。

    返回结构：
      { country_key: {
            "slaughter":  [(year, heads), ...],   # 屠宰头数
            "production": [(year, tonnes), ...],  # 牛肉产量(吨)
            "stocks":     [(year, heads), ...],   # 存栏头数
        } }
    """
    zip_path = Path(zip_path)
    with zipfile.ZipFile(zip_path) as z:
        text = z.read(QCL_CSV_NAME).decode("utf-8", errors="replace")

    area_to_key = {v: k for k, v in COUNTRY_FAO_AREA.items()}
    result: dict[str, dict[str, list[tuple[int, float]]]] = {
        k: {"slaughter": [], "production": [], "stocks": []} for k in COUNTRY_FAO_AREA
    }

    reader = csv.DictReader(io.StringIO(text))
    for r in reader:
        area = r.get("Area") or ""
        if area not in area_to_key:
            continue
        key = area_to_key[area]
        item = r.get("Item") or ""
        elem = r.get("Element") or ""

        if item == ITEM_BEEF and elem == ELEM_SLAUGHTER:
            series = "slaughter"
        elif item == ITEM_BEEF and elem == ELEM_PRODUCTION:
            series = "production"
        elif item == ITEM_CATTLE and elem == ELEM_STOCKS:
            series = "stocks"
        else:
            continue

        for y in range(_YEAR_MIN, _YEAR_MAX + 1):
            raw = r.get(f"Y{y}")
            if not raw:
                continue
            try:
                v = float(raw)
            except ValueError:
                # FAOSTAT 缺失旗标（如 'M'）无法转 float → 跳过
                continue
            if v == 0:
                # FAOSTAT 以 0 表示无产量/无存栏，跳过避免污染
                continue
            result[key][series].append((y, v))

    # 按年份排序，保证时序稳定
    for k in result:
        for s in result[k]:
            result[k][s].sort(key=lambda t: t[0])
    return result


# ━━━ 备份 / 写入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _inventory_ddl(table: str) -> str:
    return f"""
    CREATE TABLE IF NOT EXISTS {table} (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        head_count INTEGER DEFAULT 0,
        source TEXT NOT NULL DEFAULT 'FAOSTAT',
        inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(date, source)
    )
    """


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
        # （见 sync_faostat_cattle 的 slaughter_ddl 参数；所有已知调用方均已传入）。
        raise RuntimeError(
            f"FAOSTAT: table {table!r} needs migration (source col: {has_source}, "
            f"source-inclusive UNIQUE: {unique_ok}) but no DDL was supplied; "
            f"cannot rebuild the source-inclusive composite UNIQUE. "
            f"Pass the correct slaughter_ddl when calling sync_faostat_cattle()."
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


def _is_seed_like(conn: sqlite3.Connection, table: str) -> bool:
    """判断 slaughter 表是否仍是 seed 假数据（月度 YYYY-MM-01）。

    真实 FAOSTAT 数据为年度（YYYY-01-01）。若表为空或首行月份≠01，视为需覆盖。
    """
    try:
        row = conn.execute(f"SELECT date FROM {table} ORDER BY date LIMIT 1").fetchone()
    except sqlite3.Error:
        return True
    if not row or not row[0]:
        return True
    d = str(row[0])
    return len(d) < 7 or d[5:7] != "01"


def sync_faostat_cattle(
    conn: sqlite3.Connection,
    db_path: str,
    country_key: str,
    zip_path: str | Path,
    slaughter_ddl: str | None = None,
) -> dict[str, int]:
    """将 FAOSTAT 真实年度数据写入指定国家的 slaughter / inventory 表。

    覆盖式写入（先按 source 作用域 DELETE 再 INSERT OR REPLACE），幂等。

    满足「单一数据源隔离」铁律：DELETE 仅清除 source='FAOSTAT' 的行，绝不触碰
    同一张表中其他数据源（如未来 KREI 写入 korea_hanwoo 的价格行）的数据；
    每行都带不可变 source='FAOSTAT' 标记。
    """
    if country_key not in WRITE_SPECS:
        raise ValueError(f"FAOSTAT: unsupported country_key={country_key}")
    spec = WRITE_SPECS[country_key]
    data = parse_qcl_cattle(zip_path)
    ann = data[country_key]

    slaughter_table = spec["slaughter_table"]
    inventory_table = spec["inventory_table"]

    if slaughter_ddl:
        conn.execute(slaughter_ddl)
    conn.execute(_inventory_ddl(inventory_table))
    # 迁移：确保 slaughter 与 inventory 表均带 source 列 + 含 source 的复合 UNIQUE（铁律前置条件）。
    # inventory 表同样需要迁移——历史库可能存在「ALTER 补了 source 列但 UNIQUE 仍是 (date)」的形态。
    _ensure_source_schema(conn, slaughter_table, slaughter_ddl)
    _ensure_source_schema(conn, inventory_table, _inventory_ddl(inventory_table))

    # 改动前备份
    backup_db(conn, db_path)

    # ── slaughter 表：仅清除 FAOSTAT 自有行（保留其他数据源行），写入真实年度屠宰 + 产量 ──
    conn.execute(f"DELETE FROM {slaughter_table} WHERE source = 'FAOSTAT'")
    defs = spec["slaughter_defaults"]
    cols = ["date"] + list(defs.keys()) + ["head_count", "carcass_weight_kg", "source"]
    placeholders = ",".join("?" * len(cols))
    sql = f"INSERT OR REPLACE INTO {slaughter_table} ({','.join(cols)}) VALUES ({placeholders})"
    prod_by_year = {y: v for (y, v) in ann["production"]}
    s_count = 0
    for year, heads in ann["slaughter"]:
        prod_t = prod_by_year.get(year)
        # carcass_weight_kg 承载「产量(吨) × 1000」，复用前端 /1000 口径
        cw = int(round((prod_t or 0) * 1000))
        params = [f"{year}-01-01"] + list(defs.values()) + [int(round(heads)), cw, "FAOSTAT"]
        conn.execute(sql, params)
        s_count += 1

    # ── inventory 表：仅清除 FAOSTAT 自有行，写入真实年度存栏 ──
    conn.execute(f"DELETE FROM {inventory_table} WHERE source = 'FAOSTAT'")
    i_count = 0
    for year, heads in ann["stocks"]:
        conn.execute(
            f"INSERT OR REPLACE INTO {inventory_table} (date, head_count, source) VALUES (?, ?, ?)",
            (f"{year}-01-01", int(round(heads)), "FAOSTAT"),
        )
        i_count += 1

    conn.commit()
    logger.info(
        "FAOSTAT: %s synced — slaughter=%d rows, inventory=%d rows",
        country_key,
        s_count,
        i_count,
    )
    return {"slaughter": s_count, "inventory": i_count}


# ━━━ 对外便捷入口 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _load_slaughter_ddl(country_key: str) -> str | None:
    mod_name, attr = _SLAUGHTER_DDL_REF[country_key]
    try:
        mod = importlib.import_module(f"backend.src.apps.crawler.cattle_global.infrastructure.adapters.{mod_name}")
        return getattr(mod, attr, None)
    except Exception as exc:  # noqa: BLE001
        logger.warning("FAOSTAT: failed to load DDL for %s: %s", country_key, exc)
        return None


def run_faostat_sync(
    db_path: str,
    country_key: str,
    proxy_url: str | None = None,
    cache_dir: str | Path | None = None,
    force_download: bool = False,
) -> dict[str, int]:
    """独立入口：对某国 DB 执行一次 FAOSTAT 真实数据覆盖（用于采集/校验）。

    自行打开连接、确保缓存 zip（缺失则经代理下载）、备份、写入。
    """
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()
    if proxy_url is None:
        proxy_url = __import__("os").environ.get("PROXY_HTTP") or __import__("os").environ.get("HTTP_PROXY") or None

    zip_path = None
    if not force_download:
        cand = (Path(cache_dir) if cache_dir else default_cache_dir()) / "qcl.zip"
        if cand.exists():
            zip_path = cand
    if zip_path is None:
        # 同步等待下载（在事件循环外调用时也能工作）
        import asyncio

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop:
            zip_path = loop.run_until_complete(ensure_qcl_zip(cache_dir, proxy_url, force=force_download))
        else:
            zip_path = asyncio.run(ensure_qcl_zip(cache_dir, proxy_url, force=force_download))

    db_p = Path(db_path)
    db_p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_p))
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=OFF")
        ddl = _load_slaughter_ddl(country_key)
        return sync_faostat_cattle(conn, str(db_p), country_key, zip_path, slaughter_ddl=ddl)
    finally:
        conn.close()


def needs_faostat_sync(conn: sqlite3.Connection, country_key: str) -> bool:
    """判断是否需要执行 FAOSTAT 覆盖（表为空或仍是月度 seed 假数据）。"""
    spec = WRITE_SPECS[country_key]
    return _is_seed_like(conn, spec["slaughter_table"])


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

FAOSTAT_TRADE_URL: str = (
    "https://bulks-faostat.fao.org/production/Trade_CropsLivestock_E_All_Data_(Normalized).zip"
)
TRADE_ZIP_NAME: str = "trade.zip"
ELEM_IMPORT_QTY: str = "Import Quantity"
ELEM_EXPORT_QTY: str = "Export Quantity"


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
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(FAOSTAT_TRADE_URL, proxy=proxy_url) as resp:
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
        inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(country_code, date, source)
    )
    """


def sync_faostat_trade(
    conn: sqlite3.Connection,
    db_path: str,
    zip_path: str | Path,
    countries: list[int] | None = None,
    years: tuple[int, int] | None = None,
) -> dict[str, int]:
    """将 FAOSTAT Trade 全部国家（或指定 countries，M49 列表）牛肉进出口写入 faostat_trade 表。

    覆盖式写入（仅清 source='FAOSTAT' 行），幂等；改动前在线备份（铁律）。
    countries=None 时覆盖全部国家（满足「全部国家」需求）。
    """
    table = "faostat_trade"
    conn.execute(_faostat_trade_ddl())
    _ensure_source_schema(conn, table, _faostat_trade_ddl())

    backup_db(conn, db_path)

    data = parse_faostat_trade(zip_path, years=years)

    # 仅清 source='FAOSTAT' 自有行（隔离铁律），再全量覆盖
    conn.execute(f"DELETE FROM {table} WHERE source = 'FAOSTAT'")

    sql = (
        f"INSERT OR REPLACE INTO {table} "
        f"(country_code, country_name, date, import_tonnes, export_tonnes, source) "
        f"VALUES (?, ?, ?, ?, ?, 'FAOSTAT')"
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
        for year, v in entry["years"].items():
            conn.execute(
                sql,
                (code, area, f"{year}-01-01", v["import_tonnes"], v["export_tonnes"]),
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

"""巴拉圭 SENACSA 数据下载适配器。

数据来源：
- 主: SENACSA (Servicio Nacional de Calidad y Salud Animal)
  - 屠宰: Google Sheets 发布（FAENA E INDUSTRIALIZACION 目录 + 各年度数据表）
- 降级: UN Comtrade (牛肉贸易 HS 0201/0202)

写入 cattle_paraguay.db。

重构（审计 #9）：统一流程已抽取至 shared/country_adapter_base.BaseCountryAdapter，
本模块仅保留 schema（DDL，作为数据最透明地留在此处）+ CountryAdapterConfig 配置
+ ParaguayAdapter（覆写本土源屠宰抽取为 SENACSA Google Sheets）+ 顶层瘦包装函数。

SENACSA 屠宰数据接入（2026-09-04）：
- SENACSA 通过 Google Sheets 发布月度牛屠宰（FAENA DE BOVINOS EN FRIGORÍFICOS
  POR FINALIDAD），目录表（FAENA_INDUSTRIALIZACION）列出各年度数据表 URL。
- 目录表经 gid 指定 sheet 后可直接 CSV 导出；各年度数据表按"含 NOVILLO+TOTAL
  的表头行"定位 TOTAL 列，按月名（西语，含 Setiembre 变体）解析。
- 写入 source='SENACSA'；存量 FAOSTAT 占位数据被同 (date,species,category) 覆盖。

干净独立源接入（2026-09-15）：`_fetch_local_slaughter` 优先读取环境变量
`PARAGUAY_SENACSA_DATA_URL`（官方真实 CSV/XLSX 的**本地路径**或 HTTP 直链），
由共享 `fetch_local_slaughter` 解析并写入 `source='SENACSA'` 到 `paraguay_slaughter`，
**绝不回退 FAOSTAT / Comtrade**（那属"混源"，违反数据真实性铁律）。该 env 未配置时才
走原 SENACSA Google Sheets 路径（当前需登录、不可达）。用户把官方 Excel/CSV 放到本地后
设 `PARAGUAY_SENACSA_DATA_URL=<本地路径>` 即可接入；CSV 需含单一日期列
（如 `periodo` = YYYY-MM 或西语月份名）与屠宰/重量列（含 `sacrificio`/`cabezas`、
`peso`/`carcass` 等关键字）。
"""

from __future__ import annotations

import csv
import io
import logging
import os
import re
import sqlite3
from typing import Any

import aiohttp

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    request_fallback,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.country_adapter_base import (
    BaseCountryAdapter,
    CountryAdapterConfig,
)

logger = logging.getLogger(__name__)

_PARAGUAY_SLAUGHTER_DDL: str = """
CREATE TABLE IF NOT EXISTS paraguay_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    species TEXT NOT NULL DEFAULT 'Cattle',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    carcass_weight_kg REAL,
    source TEXT NOT NULL DEFAULT 'FAOSTAT',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, species, category)
)
"""

_PARAGUAY_EXPORTS_DDL: str = """
CREATE TABLE IF NOT EXISTS paraguay_exports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    destination TEXT NOT NULL,
    product TEXT NOT NULL DEFAULT 'Beef',
    value_usd REAL,
    quantity_kg REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, destination, product)
)
"""

_CONFIG = CountryAdapterConfig(
    module_name="paraguay_senacsa",
    log_module_prefix="Paraguay SENACSA",
    country_name="Paraguay",
    source_label="SENACSA",
    slaughter_ddl=_PARAGUAY_SLAUGHTER_DDL,
    exports_ddl=_PARAGUAY_EXPORTS_DDL,
    slaughter_table="paraguay_slaughter",
    exports_table="paraguay_exports",
    geo_column="",
    env_url_var="PARAGUAY_SENACSA_DATA_URL",
    candidate_urls=[
        "https://www.senacsa.gov.py/estadisticas",
        "https://www.senacsa.gov.py/sitio/index/estadisticas",
    ],
    reporter_m49=600,
    fallback_message="本土源(SENACSA)暂无可解析数据 + Comtrade 无记录（如实 0 行，不臆造）",
)

# SENACSA Google Sheets 目录（FAENA E INDUSTRIALIZACION sheet，gid 经实测定位）
_MASTER_SHEET_ID = "1dRUndkyyCidunm14Q5toXuY80aj0pAyQ6aRLrT5CkuM"
_MASTER_SHEET_GID = "201753672"

_MONTHS: dict[str, int] = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "setiembre": 9,  # 2020-2023 表用此拼写
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}


def _num(raw: Any) -> float | None:
    if raw is None:
        return None
    s = re.sub(r"[^0-9\.\-]", "", str(raw).replace(",", ""))
    try:
        return float(s)
    except ValueError:
        return None


def _find_total_idx(rows: list[list[str]]) -> int | None:
    """定位"含 NOVILLO+TOTAL 的表头行"中的 TOTAL 列索引。

    各年度表首段（按类别 NOVILLO/TORO/VACA/VAQUILLA）表头同时含 NOVILLO 与 TOTAL；
    底部汇总行/第二段（按 FINALIDAD）虽含 TOTAL 但不含 NOVILLO，故可唯一识别。
    """
    for r in rows:
        norm = [(c or "").strip().upper() for c in r]
        if "TOTAL" in norm and "NOVILLO" in norm:
            return norm.index("TOTAL")
    return None


def _parse_senacsa_sheet(text: str, year: int) -> list[dict[str, Any]]:
    """解析 SENACSA 牛屠宰表 CSV → 月度记录列表（date/species/category/head_count/kg/source）。"""
    reader = csv.reader(io.StringIO(text))
    rows = [r for r in reader]
    total_idx = _find_total_idx(rows)
    if total_idx is None:
        return []
    out: list[dict[str, Any]] = []
    for r in rows:
        norm = [(c or "").strip().upper() for c in r]
        month = None
        for c in norm[:2]:
            if c.lower() in _MONTHS:
                month = _MONTHS[c.lower()]
                break
        if month is None:
            continue
        heads = _num(r[total_idx]) if len(r) > total_idx else None
        kg = _num(r[total_idx + 1]) if len(r) > total_idx + 1 else None
        if heads is None or heads <= 0:
            continue
        out.append(
            {
                "date": f"{year}-{month:02d}-01",
                "species": "Cattle",
                "category": "All",
                "head_count": int(heads),
                "carcass_weight_kg": kg,
                "source": "SENACSA",
            }
        )
    return out


def _discover_senacsa_sheets(catalog_text: str) -> dict[int, tuple[str, str]]:
    """从目录 CSV 发现各年度牛屠宰表 → {year: (periodo, sheet_id)}。

    筛选 TIPO 含 FAENA 且 TITULO 含 BOVINOS+FINALIDAD；同年多版本（ENE-ABR/AGO/DIC）
    取 PERIODO 字典序最大（最完整）者。
    """
    reader = csv.reader(io.StringIO(catalog_text))
    header = next(reader, None)
    if not header:
        return {}
    idx = {name.strip().upper(): i for i, name in enumerate(header)}
    by_year: dict[int, tuple[str, str]] = {}
    for r in reader:
        if len(r) <= max(idx.values()):
            continue
        tipo = (r[idx["TIPO"]] or "").upper()
        titulo = (r[idx["TITULO"]] or "").upper()
        if "FAENA" not in tipo or "BOVINOS" not in titulo or "FINALIDAD" not in titulo:
            continue
        try:
            year = int(r[idx["ANO"]])
        except (ValueError, TypeError):
            continue
        periodo = (r[idx["PERIODO"]] or "").strip().upper()
        m = re.search(r"/d/([A-Za-z0-9_-]+)", r[idx["URL"]] or "")
        if not m:
            continue
        sid = m.group(1)
        cur = by_year.get(year)
        if cur is None or periodo > cur[0]:
            by_year[year] = (periodo, sid)
    return by_year


class ParaguayAdapter(BaseCountryAdapter):
    """巴拉圭适配器：本土源屠宰走 SENACSA Google Sheets，出口走 Comtrade。"""

    def _post_schema_setup(self, conn: sqlite3.Connection) -> None:
        """存量表迁移：补 source 列（保持 UNIQUE(date, species, category) 单行/月）。"""
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({self.config.slaughter_table})")}
        if "source" not in cols:
            conn.execute(f"ALTER TABLE {self.config.slaughter_table} ADD COLUMN source TEXT NOT NULL DEFAULT 'FAOSTAT'")
            conn.commit()
            self.logger.info("Paraguay SENACSA: added source column to %s", self.config.slaughter_table)

    async def _fetch_local_slaughter(
        self,
        session: aiohttp.ClientSession,
        conn: sqlite3.Connection,
        proxy_url: str | None,
    ) -> tuple[int, int, int]:
        inserted = skipped = errors = 0
        # ── 干净独立源优先：PARAGUAY_SENACSA_DATA_URL ──
        # 用户把官方真实 CSV/XLSX（本地文件路径或 HTTP 直链）设到该 env var，
        # 由共享 fetch_local_slaughter 解析并写入 source='SENACSA' 到 paraguay_slaughter。
        # 复用既有共享机制（不新写一套）。绝不回退 FAOSTAT / Comtrade 去填该表
        # （那属"混源"，违反数据真实性铁律）。
        env_url = os.environ.get(self.config.env_url_var, "").strip()
        if env_url:
            try:
                from backend.src.apps.crawler.cattle_global.infrastructure.shared.local_slaughter import (
                    fetch_local_slaughter,
                )

                ins, skp, err = await fetch_local_slaughter(
                    session=session,
                    conn=conn,
                    table=self.config.slaughter_table,
                    geo_column=self.config.geo_column,
                    candidate_urls=[env_url],
                    proxy_url=proxy_url,
                    source_label=self.config.source_label,
                )
                inserted += ins
                skipped += skp
                errors += err
                if inserted > 0:
                    self.logger.info(
                        "Paraguay SENACSA: 干净源(%s)写入 %d 行 source=%s（不混源）",
                        self.config.env_url_var,
                        inserted,
                        self.config.source_label,
                    )
                    return inserted, skipped, errors
                # env 设了但解析 0 行：如实报，不臆造、也不回退 Google Sheets。
                self.logger.warning(
                    "Paraguay SENACSA: %s 指向的数据解析 0 行（非官方数据文件或表头无法识别），"
                    "本轮 paraguay_slaughter 不更新（不臆造、不混源）。",
                    self.config.env_url_var,
                )
                return inserted, skipped, errors
            except Exception as exc:  # noqa: BLE001
                self.logger.exception("Paraguay SENACSA: 读取 %s 失败: %s", self.config.env_url_var, exc)
                return 0, 0, 1

        # ── 未配置 env_url：维持原 Google Sheets 路径（当前不可达，如实 0 行）──
        try:
            catalog = await self._fetch_text(
                session,
                f"https://docs.google.com/spreadsheets/d/{_MASTER_SHEET_ID}/export?format=csv&gid={_MASTER_SHEET_GID}",
                proxy_url,
            )
            if not catalog:
                # 2026-09-14 根因核实（非代码 bug，属上游/环境不可用）：
                #   1) docs.google.com 本机直连超时；经代理重试会 302 到
                #      accounts.google.com（Google 登录页）→ 该 SENACSA 目录表
                #      **已不再公开**（需登录），程序化取不到 CSV；
                #   2) www.senacsa.gov.py 直连超时，经代理返回 HTTP 403。
                # 因此本土屠宰源当前**客观不可达**。原实现在此计 1 个 row error，
                # 导致 paraguay 整源被判 FAIL（尽管 paraguay_exports 经 Comtrade
                # 正常更新 451 行）。改为记 skipped + ERROR 级日志：
                # 「上游不可达」与「解析出 0 行的真错误」区分开，出口数据照常入库。
                self.logger.error(
                    "Paraguay SENACSA: 本土屠宰源不可达（Google Sheets 目录已需登录 / "
                    "senacsa.gov.py 403），本轮跳过 paraguay_slaughter 更新。"
                    "人工处置：① 重新公开 SENACSA 目录表并更新 _MASTER_SHEET_ID；"
                    "② 或配置 PARAGUAY_SENACSA_DATA_URL 指向可直连的 CSV/XLSX。"
                )
                return 0, 1, 0
            sheets = _discover_senacsa_sheets(catalog)
            if not sheets:
                self.logger.warning("Paraguay SENACSA: 目录中未发现牛屠宰表（0 行）")
                return 0, 0, 1
            for year in sorted(sheets):
                _periodo, sid = sheets[year]
                text = await self._fetch_text(
                    session,
                    f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv",
                    proxy_url,
                )
                if not text:
                    errors += 1
                    continue
                recs = _parse_senacsa_sheet(text, year)
                if not recs:
                    self.logger.warning("Paraguay SENACSA: %d 年表解析 0 行", year)
                    errors += 1
                    continue
                for rec in recs:
                    try:
                        conn.execute(
                            f"INSERT INTO {self.config.slaughter_table} "
                            "(date, species, category, head_count, carcass_weight_kg, source) "
                            "VALUES (?, ?, ?, ?, ?, ?) "
                            "ON CONFLICT(date, species, category) DO UPDATE SET "
                            "head_count=excluded.head_count, "
                            "carcass_weight_kg=excluded.carcass_weight_kg, "
                            "source=excluded.source",
                            (
                                rec["date"],
                                rec["species"],
                                rec["category"],
                                rec["head_count"],
                                rec["carcass_weight_kg"],
                                rec["source"],
                            ),
                        )
                        inserted += 1
                    except sqlite3.IntegrityError:
                        skipped += 1
                    except Exception as exc:  # noqa: BLE001
                        self.logger.debug("Paraguay SENACSA: insert error: %s", exc)
                        errors += 1
            conn.commit()
            self.logger.info(
                "Paraguay SENACSA: 真实数据写入 inserted=%d skipped=%d errors=%d",
                inserted,
                skipped,
                errors,
            )
            return inserted, skipped, errors
        except Exception as exc:  # noqa: BLE001
            self.logger.exception("Paraguay SENACSA: fetch failed: %s", exc)
            return 0, 0, 1

    async def _fetch_text(
        self,
        session: aiohttp.ClientSession,
        url: str,
        proxy_url: str | None,
    ) -> str | None:
        try:
            async with request_fallback(
                session, "GET", url, proxy_url=proxy_url, timeout=aiohttp.ClientTimeout(total=45)
            ) as resp:
                if resp.status != 200:
                    self.logger.debug("Paraguay SENACSA: %s -> HTTP %d", url, resp.status)
                    return None
                return await resp.text(errors="ignore")
        except Exception as exc:  # noqa: BLE001
            self.logger.debug("Paraguay SENACSA: GET %s failed: %s", url, exc)
            return None


_ADAPTER = ParaguayAdapter(_CONFIG, logger=logging.getLogger(__name__))


async def fetch_paraguay(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从巴拉圭公开数据源拉取牛产业数据（委托共享基类，行为与原实现等价）。"""
    return await _ADAPTER.fetch(source_db_path, full_refresh)


# UN Comtrade 辅助逻辑已迁移至 infrastructure/shared/comtrade_exports.py
# （exports 表改从 cattle_comtrade.db.comtrade_trade_by_partner 投影，避免重复打 API）

"""欧盟 Agridata API 数据获取适配器。

API: https://api.tech.ec.europa.eu/agrifood
无需 API Key。

支持端点（P0）：
- /api/beef/prices — 牛肉价格
- /api/cereal/prices — 谷物价格（注意：单数 cereal）

P1/P2 预留端点（已实现但暂不调用）：
- /api/pigmeat/prices
- /api/sheepAndGoat/prices
- /api/dairy/prices
- /api/rawMilk/prices
- /api/taxud/weeklyData/import

数据清洗规则：
- 日期格式：dd/mm/yyyy → YYYY-MM-DD
- 价格格式："€178,63" → 178.63（欧洲小数点逗号）
- 过滤 price == null 的记录
- member_state_code 保持 API 原始值（如 "EU", "DE", "FR"）
"""

from __future__ import annotations

import asyncio
import logging
import re
import sqlite3
from datetime import datetime
from typing import Any

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient
from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

SOURCE = "agridata"

# ━━━ SQL 标识符净化（审计 #21 列名白名单）━━━


def _safe_identifier(name: Any, *, fallback: str = "col") -> str:
    """净化 SQL 标识符（列名/表名）：剔除注入字符 + 白名单校验，非法回退 fallback。

    与 base_collector._safe_identifier 等价实现：动态建表/插入路径必须走白名单，
    禁止把上游列名直接拼进 CREATE TABLE / INSERT。
    """
    cleaned = str(name).replace('"', "").replace(";", "").replace("'", "").replace("`", "")
    cleaned = cleaned.strip()
    if not cleaned:
        return fallback
    if cleaned[0].isalpha() or cleaned[0] == "_":
        if all(c.isalnum() or c == "_" for c in cleaned):
            return cleaned
    return fallback


def _to_int_or_none(value: Any) -> int | None:
    """周次/序号字段清洗：上游可能为 int、"34"、"34.0" 或 None，统一转 int（失败返回 None）。

    仅用于有 INTEGER 列的表（beef/cereal 的 week_number），避免把脏值写进 INTEGER 列。
    """
    if value is None or value == "":
        return None
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        try:
            return int(float(value))
        except (TypeError, ValueError):
            logger.debug("Agridata: unparseable integer value: %r", value)
            return None


AGRI_DATA_BASE_URL = "https://api.tech.ec.europa.eu/agrifood"

# 默认请求间隔（秒），避免触发限流
DEFAULT_DELAY = 2.0
# 429 限流最大重试次数（10 轮，配合 5min 降级等待覆盖更长恢复窗口）
MAX_RATE_LIMIT_RETRIES = 10

# 429 降级阈值：连续 429 超过此轮数后，等待间隔从指数退避切换为 5min 固定等待
_RATE_LIMIT_DEGRADE_THRESHOLD = 3


def _get_conflict_columns(conn: sqlite3.Connection, table_name: str) -> list[str] | None:
    """动态发现表的 UNIQUE 约束列，用于 ON CONFLICT 目标。

    Args:
        conn: SQLite 连接
        table_name: 目标表名

    Returns:
        UNIQUE 约束列名列表，无约束时返回 None
    """
    cur = conn.execute(f'PRAGMA index_list("{table_name}")')
    for row in cur.fetchall():
        idx_name = row[1]
        is_unique = row[2]
        if not is_unique:
            continue
        cur2 = conn.execute(f'PRAGMA index_info("{idx_name}")')
        cols = [r[2] for r in cur2.fetchall()]
        if cols:
            return cols
    return None


class AgridataAdapter:
    """Agridata API 适配器 —— HTTP 调用 + 数据清洗 + 写入 SQLite。

    Usage:
        client = HttpClient(delay=2.0, max_retries=5, timeout=600)
        adapter = AgridataAdapter(client)
        result = await adapter.fetch_beef_prices("/path/to/cattle_europe.db")
        await client.close()
    """

    def __init__(self, http_client: HttpClient) -> None:
        self._client = http_client
        self._base_url: str = AGRI_DATA_BASE_URL

    # ═══════════════════════════════════════════════════════════════════════════
    # P0 公共方法
    # ═══════════════════════════════════════════════════════════════════════════

    async def fetch_beef_prices(self, db_path: str, full_refresh: bool = False) -> dict[str, int]:
        """拉取牛肉价格，写入 agridata_beef_prices 表。

        API: /api/beef/prices

        注意：不要传 categories 查询参数。2026-08 实测 EU AgriFood API 对
        ``categories=liveAnimals,carcasses``（或任意非法类别值）返回 HTTP 500
        ``One or more carcass category has a mismatch.``；不带 categories 的普通
        GET 会返回全部牛肉类别（Cows/Young bulls/Heifers/Bulls/Steers 等），
        与库内 agridata_beef_prices 的 product_category 分布一致。

        Args:
            db_path: SQLite 数据库路径
            full_refresh: 是否全量刷新

        Returns:
            {"inserted": N, "skipped": M, "errors": E}
        """
        return await self._fetch_endpoint(
            endpoint="/api/beef/prices",
            db_path=db_path,
            table_name="agridata_beef_prices",
            full_refresh=full_refresh,
        )

    async def fetch_cereal_prices(self, db_path: str, full_refresh: bool = False) -> dict[str, int]:
        """拉取谷物价格，写入 agridata_cereal_prices 表。

        API: /api/cereal/prices（注意：单数 cereal）

        Args:
            db_path: SQLite 数据库路径
            full_refresh: 是否全量刷新

        Returns:
            {"inserted": N, "skipped": M, "errors": E}
        """
        return await self._fetch_endpoint(
            endpoint="/api/cereal/prices",
            db_path=db_path,
            table_name="agridata_cereal_prices",
            full_refresh=full_refresh,
        )

    # ═══════════════════════════════════════════════════════════════════════════
    # P1 预留方法（已实现，暂不调用）
    # ═══════════════════════════════════════════════════════════════════════════

    async def fetch_pigmeat_prices(self, db_path: str, full_refresh: bool = False) -> dict[str, int]:
        """拉取猪肉价格，写入 agridata_pigmeat_prices 表（P1 预留）。

        API: /api/pigmeat/prices
        """
        return await self._fetch_endpoint(
            endpoint="/api/pigmeat/prices",
            db_path=db_path,
            table_name="agridata_pigmeat_prices",
            full_refresh=full_refresh,
        )

    async def fetch_sheep_prices(self, db_path: str, full_refresh: bool = False) -> dict[str, int]:
        """拉取羊肉价格，写入 agridata_sheep_prices 表（P1 预留）。

        API: /api/sheepAndGoat/prices
        """
        return await self._fetch_endpoint(
            endpoint="/api/sheepAndGoat/prices",
            db_path=db_path,
            table_name="agridata_sheep_prices",
            full_refresh=full_refresh,
        )

    async def fetch_dairy_prices(self, db_path: str, full_refresh: bool = False) -> dict[str, int]:
        """拉取乳制品价格，写入 agridata_dairy_prices 表（P2 预留）。

        API: /api/dairy/prices
        """
        return await self._fetch_endpoint(
            endpoint="/api/dairy/prices",
            db_path=db_path,
            table_name="agridata_dairy_prices",
            full_refresh=full_refresh,
        )

    async def fetch_raw_milk_prices(self, db_path: str, full_refresh: bool = False) -> dict[str, int]:
        """拉取原奶价格，写入 agridata_raw_milk_prices 表（P2 预留）。

        API: /api/rawMilk/prices
        """
        return await self._fetch_endpoint(
            endpoint="/api/rawMilk/prices",
            db_path=db_path,
            table_name="agridata_raw_milk_prices",
            full_refresh=full_refresh,
        )

    async def fetch_taxud_data(self, db_path: str, full_refresh: bool = False) -> dict[str, int]:
        """拉取海关进口周数据，写入 agridata_taxud_import 表（P2 预留）。

        API: /api/taxud/weeklyData/import
        """
        return await self._fetch_endpoint(
            endpoint="/api/taxud/weeklyData/import",
            db_path=db_path,
            table_name="agridata_taxud_import",
            full_refresh=full_refresh,
        )

    # ═══════════════════════════════════════════════════════════════════════════
    # 内部私有方法
    # ═══════════════════════════════════════════════════════════════════════════

    async def _fetch_endpoint(
        self,
        endpoint: str,
        db_path: str,
        table_name: str,
        full_refresh: bool = False,
        extra_params_fn: callable | None = None,
    ) -> dict[str, int]:
        """通用分页拉取 + 写入逻辑。

        遍历 API 分页，清洗数据，写入目标表。

        Args:
            endpoint: API 端点路径（如 /api/beef/prices）
            db_path: SQLite 数据库路径
            table_name: 目标表名
            full_refresh: 是否全量刷新
            extra_params_fn: 可选，返回额外查询参数的函数

        Returns:
            {"inserted": N, "skipped": M, "errors": E}
        """
        url: str = f"{self._base_url}{endpoint}"
        total_inserted: int = 0
        total_skipped: int = 0
        total_errors: int = 0
        page: int = 0

        # 连接数据库，确保表存在
        conn: sqlite3.Connection = sqlite3.connect(db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=OFF")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            self._ensure_table(conn, table_name)

            # 全量刷新：备份后以幂等 upsert 覆盖（铁律：不得先清表再灌数，
            # 避免上游报错/灌数失败时把存量数据清空。_upsert_rows 按 UNIQUE 键
            # ON CONFLICT DO UPDATE，旧数据原样保留。）
            if full_refresh:
                backup_db(db_path, "agridata_full_refresh")
                logger.info("Agridata: full refresh — upsert overwrite (table='%s')", table_name)

            # 增量检查：12h 间隔跳过
            if not full_refresh:
                if should_skip_api_call(conn, SOURCE, min_interval_hours=12):
                    logger.info("Agridata: skipped — within 12h interval (table='%s')", table_name)
                    return {"inserted": 0, "skipped": 1, "errors": 0}

            # 增量模式下使用已有数据的最新日期作为 beginDate
            begin_date_api = "01/01/2010"
            if not full_refresh:
                last_date = get_last_date(conn, table_name, "begin_date")
                if last_date:
                    try:
                        parts = last_date.split("-")
                        if len(parts) == 3:
                            begin_date_api = f"{parts[2]}/{parts[1]}/{parts[0]}"
                    except Exception as _e:
                        logger.warning(
                            "Swallowed exception (non-fatal, observability added): %s",
                            _e, exc_info=True,
                        )

            # endDate 动态化：2026-08 修复——原硬编码 "01/07/2026" 会把数据截断在 7 月初，
            # 而 API 实际已发布到 8 月中旬（week 33, beginDate=10/08/2026）。
            # 取当天日期；API 对超出已发布范围的（未来）endDate 不报错，只返回已发布数据。
            end_date_api: str = datetime.now().strftime("%d/%m/%Y")

            while True:
                params: dict[str, Any] = {
                    "page": page,
                    "beginDate": begin_date_api,
                    "endDate": end_date_api,
                }

                # 应用额外的查询参数（如 beef 的 categories）
                if extra_params_fn is not None:
                    params.update(extra_params_fn())

                logger.debug(
                    "Agridata: fetching %s page=%d params=%s",
                    endpoint,
                    page,
                    params,
                )

                try:
                    data = await self._fetch_with_rate_limit(url, params)
                except Exception as e:
                    logger.exception(
                        "Agridata: failed to fetch %s page=%d: %s",
                        endpoint,
                        page,
                        e,
                    )
                    total_errors += 1
                    break

                # 提取数据行
                rows_raw: list[dict[str, Any]] = self._extract_data_rows(data, endpoint)
                if not rows_raw:
                    logger.debug(
                        "Agridata: no more data at %s page=%d",
                        endpoint,
                        page,
                    )
                    break

                # 清洗并写入
                clean_rows: list[dict[str, Any]] = []
                for row in rows_raw:
                    cleaned: dict[str, Any] | None = self._clean_row(row, table_name)
                    if cleaned is not None:
                        clean_rows.append(cleaned)
                    else:
                        total_skipped += 1

                if clean_rows:
                    inserted: int = self._upsert_rows(conn, table_name, clean_rows)
                    total_inserted += inserted

                logger.info(
                    "Agridata: %s page=%d — cleaned=%d, inserted=%d",
                    endpoint,
                    page,
                    len(clean_rows),
                    inserted if clean_rows else 0,
                )

                # 检查是否有下一页
                if not self._has_next_page(data):
                    break

                page += 1
                await asyncio.sleep(DEFAULT_DELAY)

            # 记录获取元数据
            try:
                last_date = get_last_date(conn, table_name, "begin_date")
                cur = conn.execute(f'SELECT COUNT(*) FROM "{table_name}"')
                row_count = cur.fetchone()[0]
                record_fetch_meta(conn, SOURCE, last_date=last_date, row_count=row_count)
            except Exception as exc:
                logger.debug("Agridata: record_fetch_meta error: %s", exc)

        finally:
            conn.close()

        logger.info(
            "Agridata: %s → %s — inserted=%d, skipped=%d, errors=%d",
            endpoint,
            table_name,
            total_inserted,
            total_skipped,
            total_errors,
        )
        return {
            "inserted": total_inserted,
            "skipped": total_skipped,
            "errors": total_errors,
        }

    async def _fetch_with_rate_limit(
        self,
        url: str,
        params: dict[str, Any],
    ) -> Any:
        """带 429 限流处理的 HTTP GET JSON 请求。

        API 返回 429 时有 nextAccessTime 字段，等待指定秒数后重试。

        降级策略：
        - 前 3 轮：指数退避等待 60s / 120s / 180s
        - 第 4 轮起：固定等待 300s（5 分钟），给 API 更长的恢复窗口

        Args:
            url: 请求 URL
            params: 查询参数

        Returns:
            解析后的 JSON 数据
        """
        for attempt in range(MAX_RATE_LIMIT_RETRIES):
            try:
                return await self._client.get_json(url, params=params)
            except Exception as e:
                # 检查是否是 429 错误（通过错误信息匹配）
                err_msg: str = str(e).lower()
                if "429" in err_msg and attempt < MAX_RATE_LIMIT_RETRIES - 1:
                    # 降级策略：前 N 轮指数退避，之后切换为 5min 固定等待
                    if attempt < _RATE_LIMIT_DEGRADE_THRESHOLD:
                        wait_sec: float = 60.0 * (attempt + 1)
                        strategy: str = "exponential backoff"
                    else:
                        wait_sec = 300.0  # 5 分钟降级等待
                        strategy = "5min degradation"
                    logger.warning(
                        "Agridata: 429 rate limited for %s, %s — waiting %.0fs (attempt %d/%d)",
                        url,
                        strategy,
                        wait_sec,
                        attempt + 1,
                        MAX_RATE_LIMIT_RETRIES,
                    )
                    await asyncio.sleep(wait_sec)
                else:
                    raise

        raise RuntimeError(f"Agridata: max rate-limit retries ({MAX_RATE_LIMIT_RETRIES}) exceeded for {url}")

    def _extract_data_rows(self, data: Any, endpoint: str) -> list[dict[str, Any]]:
        """从 API 响应中提取数据行列表。

        适配不同的 API 响应结构：
        - 标准格式: {"data": [...], "total": N}
        - 分页格式: {"content": [...], "totalElements": N}

        Args:
            data: API 响应 JSON
            endpoint: API 端点（用于日志）

        Returns:
            数据行列表
        """
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            # 尝试常见的数据字段名
            for key in ("data", "content", "results", "items"):
                if key in data and isinstance(data[key], list):
                    return data[key]
        logger.warning("Agridata: unexpected response structure from %s: %s", endpoint, type(data).__name__)
        return []

    def _has_next_page(self, data: Any) -> bool:
        """判断 API 响应是否有下一页。

        Args:
            data: API 响应 JSON

        Returns:
            是否有下一页
        """
        if isinstance(data, dict):
            # 检查各种分页字段
            if "nextPage" in data:
                return data["nextPage"] is not None
            if "hasNext" in data:
                return bool(data["hasNext"])
            if "totalPages" in data and "page" in data:
                current: int = int(data.get("page", 0))
                total: int = int(data.get("totalPages", 0))
                return current < total - 1
            if "totalElements" in data and "number" in data and "size" in data:
                number: int = int(data.get("number", 0))
                size: int = int(data.get("size", 0))
                total_elements: int = int(data.get("totalElements", 0))
                return (number + 1) * size < total_elements
        return False

    def _clean_row(self, row: dict[str, Any], table_name: str) -> dict[str, Any] | None:
        """清洗单行数据。

        1. 过滤 price == null 的记录
        2. 日期格式转换 dd/mm/yyyy → YYYY-MM-DD
        3. 价格格式转换 "€178,63" → 178.63

        Args:
            row: 原始数据行
            table_name: 目标表名

        Returns:
            清洗后的行，如果应被过滤则返回 None
        """
        # 提取价格
        raw_price: Any = row.get("price")
        price: float | None = self._clean_price(raw_price)

        # 过滤 null 价格
        if price is None:
            return None

        # 日期转换
        begin_date_raw: str | None = row.get("beginDate") or row.get("begin_date")
        end_date_raw: str | None = row.get("endDate") or row.get("end_date")

        begin_date: str | None = self._parse_date(begin_date_raw) if begin_date_raw else None
        end_date: str | None = self._parse_date(end_date_raw) if end_date_raw else None

        # 如果没有 begin_date，跳过
        if begin_date is None:
            logger.debug("Agridata: skipping row with unparseable beginDate: %s", begin_date_raw)
            return None

        # 构建清洗后行
        # 注意：week_number 仅 agridata_beef_prices / agridata_cereal_prices 两张表
        # 建有该列（pigmeat/sheep/dairy/raw_milk 建表无此列），故不能无差别填充，
        # 否则 INSERT 会报 "table has no column named week_number"（见下方分支）。
        cleaned: dict[str, Any] = {
            "member_state_code": str(row.get("memberStateCode", row.get("member_state_code", ""))),
            "member_state_name": str(row.get("memberStateName", row.get("member_state_name", "")) or ""),
            "begin_date": begin_date,
            "end_date": end_date,
            "price": price,
        }

        # 根据表类型添加特定字段
        if table_name in ("agridata_beef_prices", "agridata_pigmeat_prices", "agridata_sheep_prices"):
            cleaned["product_category"] = str(
                row.get("productCategory", row.get("category", row.get("product_category", "")))
            )
            cleaned["product_name"] = str(
                row.get("productName", row.get("product", row.get("product_name", "")))
            )
            # 2026-09-02 修复：weekNumber 此前只在 cereal 分支提取，
            # 导致 beef 表 week_number 列 133955 行全为 NULL。
            if table_name == "agridata_beef_prices":
                cleaned["week_number"] = _to_int_or_none(row.get("weekNumber", row.get("week_number")))
        elif table_name == "agridata_cereal_prices":
            cleaned["product_name"] = str(
                row.get("productName", row.get("product", row.get("product_name", "")))
            )
            cleaned["market_name"] = str(row.get("marketName") or row.get("market") or row.get("market_name") or "")
            cleaned["stage_name"] = str(row.get("stageName") or row.get("stage") or row.get("stage_name") or "")
            cleaned["week_number"] = _to_int_or_none(row.get("weekNumber", row.get("week_number")))
        elif table_name in ("agridata_dairy_prices", "agridata_raw_milk_prices"):
            cleaned["product_name"] = str(
                row.get("productName", row.get("product", row.get("product_name", "")))
            )
        elif table_name == "agridata_taxud_import":
            cleaned["product_name"] = str(
                row.get("productName", row.get("product", row.get("product_name", "")))
            )
            cleaned["partner_country"] = str(
                row.get("partnerCountry") or row.get("partner_country") or ""
            )

        return cleaned

    @staticmethod
    def _parse_date(ddmmyyyy: str) -> str | None:
        """日期格式转换：dd/mm/yyyy → YYYY-MM-DD。

        Args:
            ddmmyyyy: dd/mm/yyyy 格式日期字符串

        Returns:
            YYYY-MM-DD 格式字符串，解析失败返回 None
        """
        if not ddmmyyyy or not isinstance(ddmmyyyy, str):
            return None

        # 尝试 dd/mm/yyyy 格式
        match = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", ddmmyyyy.strip())
        if match:
            day: str = match.group(1).zfill(2)
            month: str = match.group(2).zfill(2)
            year: str = match.group(3)
            return f"{year}-{month}-{day}"

        # 尝试已经是 YYYY-MM-DD 格式
        match2 = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", ddmmyyyy.strip())
        if match2:
            return ddmmyyyy.strip()

        # 尝试 yyyy-mm-dd hh:mm:ss 格式
        match3 = re.match(r"^(\d{4})-(\d{2})-(\d{2})", ddmmyyyy.strip())
        if match3:
            return f"{match3.group(1)}-{match3.group(2)}-{match3.group(3)}"

        logger.debug("Agridata: unparseable date format: '%s'", ddmmyyyy)
        return None

    @staticmethod
    def _clean_price(raw_price: Any) -> float | None:
        """价格清洗：处理欧洲逗号小数点格式。

        支持格式：
        - "€178,63" → 178.63
        - "178.63" → 178.63
        - "178,63" → 178.63
        - 178.63 → 178.63
        - null / None / "" → None

        Args:
            raw_price: 原始价格值

        Returns:
            浮点数价格，无效/空值时返回 None
        """
        if raw_price is None:
            return None

        if isinstance(raw_price, (int, float)):
            return float(raw_price)

        if not isinstance(raw_price, str):
            return None

        s: str = raw_price.strip()
        if not s:
            return None

        # 移除欧元符号和空格
        s = s.replace("€", "").replace("EUR", "").replace(" ", "").strip()
        if not s:
            return None

        # 检查是否包含逗号（欧洲小数格式）
        if "," in s:
            # 如果同时有逗号和点号，逗号是千位分隔符，点号是小数点
            # 例如 "1,234.56" → 1234.56
            if "." in s:
                s = s.replace(",", "")
            else:
                # 仅逗号：可能是 "178,63" → 178.63 或 "1,234" → 1234
                # 启发式：如果逗号后正好有 2 位数字，视为小数点
                if re.match(r"^-?\d+,\d{2}$", s):
                    s = s.replace(",", ".")
                else:
                    # 逗号后不是 2 位，可能是千位分隔符
                    s = s.replace(",", "")

        try:
            return float(s)
        except (ValueError, TypeError):
            logger.debug("Agridata: unparseable price value: '%s'", raw_price)
            return None

    # ═══════════════════════════════════════════════════════════════════════════
    # 数据库操作
    # ═══════════════════════════════════════════════════════════════════════════

    @staticmethod
    def _ensure_table(conn: sqlite3.Connection, table_name: str) -> None:
        """建表（CREATE TABLE IF NOT EXISTS）。

        根据表名选择对应的 DDL。

        Args:
            conn: SQLite 连接
            table_name: 目标表名
        """
        ddl_map: dict[str, str] = {
            "agridata_beef_prices": """
                CREATE TABLE IF NOT EXISTS agridata_beef_prices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_state_code TEXT NOT NULL,
                    member_state_name TEXT,
                    product_category TEXT NOT NULL,
                    product_name TEXT NOT NULL,
                    begin_date TEXT NOT NULL,
                    end_date TEXT,
                    price REAL NOT NULL,
                    price_currency TEXT DEFAULT 'EUR',
                    price_unit TEXT DEFAULT '€/100Kg',
                    created_at TEXT DEFAULT (datetime('now')),
                    UNIQUE(member_state_code, begin_date, product_category, product_name)
                );
                CREATE INDEX IF NOT EXISTS idx_agridata_beef_date
                    ON agridata_beef_prices(member_state_code, begin_date);
                CREATE INDEX IF NOT EXISTS idx_agridata_beef_category
                    ON agridata_beef_prices(product_category, product_name);
            """,
            "agridata_cereal_prices": """
                CREATE TABLE IF NOT EXISTS agridata_cereal_prices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_state_code TEXT NOT NULL,
                    member_state_name TEXT,
                    product_name TEXT NOT NULL,
                    begin_date TEXT NOT NULL,
                    end_date TEXT,
                    price REAL NOT NULL,
                    price_currency TEXT DEFAULT 'EUR',
                    price_unit TEXT DEFAULT '€/tonne',
                    market_name TEXT,
                    stage_name TEXT,
                    week_number INTEGER,
                    created_at TEXT DEFAULT (datetime('now')),
                    UNIQUE(member_state_code, begin_date, product_name, market_name, stage_name)
                );
                CREATE INDEX IF NOT EXISTS idx_agridata_cereal_date
                    ON agridata_cereal_prices(member_state_code, begin_date);
            """,
            "agridata_pigmeat_prices": """
                CREATE TABLE IF NOT EXISTS agridata_pigmeat_prices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_state_code TEXT NOT NULL,
                    member_state_name TEXT,
                    product_category TEXT NOT NULL,
                    product_name TEXT NOT NULL,
                    begin_date TEXT NOT NULL,
                    end_date TEXT,
                    price REAL NOT NULL,
                    price_currency TEXT DEFAULT 'EUR',
                    price_unit TEXT DEFAULT '€/100Kg',
                    created_at TEXT DEFAULT (datetime('now')),
                    UNIQUE(member_state_code, begin_date, product_category, product_name)
                );
            """,
            "agridata_sheep_prices": """
                CREATE TABLE IF NOT EXISTS agridata_sheep_prices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_state_code TEXT NOT NULL,
                    member_state_name TEXT,
                    product_category TEXT NOT NULL,
                    product_name TEXT NOT NULL,
                    begin_date TEXT NOT NULL,
                    end_date TEXT,
                    price REAL NOT NULL,
                    price_currency TEXT DEFAULT 'EUR',
                    price_unit TEXT DEFAULT '€/100Kg',
                    created_at TEXT DEFAULT (datetime('now')),
                    UNIQUE(member_state_code, begin_date, product_category, product_name)
                );
            """,
            "agridata_dairy_prices": """
                CREATE TABLE IF NOT EXISTS agridata_dairy_prices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_state_code TEXT NOT NULL,
                    member_state_name TEXT,
                    product_name TEXT NOT NULL,
                    begin_date TEXT NOT NULL,
                    end_date TEXT,
                    price REAL NOT NULL,
                    price_currency TEXT DEFAULT 'EUR',
                    price_unit TEXT DEFAULT '€/100Kg',
                    created_at TEXT DEFAULT (datetime('now')),
                    UNIQUE(member_state_code, begin_date, product_name)
                );
            """,
            "agridata_raw_milk_prices": """
                CREATE TABLE IF NOT EXISTS agridata_raw_milk_prices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_state_code TEXT NOT NULL,
                    member_state_name TEXT,
                    product_name TEXT NOT NULL,
                    begin_date TEXT NOT NULL,
                    end_date TEXT,
                    price REAL NOT NULL,
                    price_currency TEXT DEFAULT 'EUR',
                    price_unit TEXT DEFAULT '€/100Kg',
                    created_at TEXT DEFAULT (datetime('now')),
                    UNIQUE(member_state_code, begin_date, product_name)
                );
            """,
            "agridata_taxud_import": """
                CREATE TABLE IF NOT EXISTS agridata_taxud_import (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_state_code TEXT NOT NULL,
                    member_state_name TEXT,
                    product_name TEXT NOT NULL,
                    partner_country TEXT,
                    begin_date TEXT NOT NULL,
                    end_date TEXT,
                    price REAL NOT NULL,
                    price_currency TEXT DEFAULT 'EUR',
                    created_at TEXT DEFAULT (datetime('now')),
                    UNIQUE(member_state_code, begin_date, product_name, partner_country)
                );
            """,
        }

        ddl: str | None = ddl_map.get(table_name)
        if ddl is None:
            # 通用建表（fallback）
            logger.warning(
                "Agridata: no DDL for table '%s', using generic schema",
                table_name,
            )
            ddl = f"""
                CREATE TABLE IF NOT EXISTS "{table_name}" (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_state_code TEXT NOT NULL,
                    member_state_name TEXT,
                    begin_date TEXT NOT NULL,
                    end_date TEXT,
                    price REAL NOT NULL,
                    created_at TEXT DEFAULT (datetime('now')),
                    UNIQUE(member_state_code, begin_date)
                );
            """

        conn.executescript(ddl)
        conn.commit()

    @staticmethod
    def _upsert_rows(
        conn: sqlite3.Connection,
        table_name: str,
        rows: list[dict[str, Any]],
    ) -> int:
        """批量 UPSERT 写入（使用 ON CONFLICT 避免 INSERT OR REPLACE 副作用）。

        使用 INSERT ... ON CONFLICT DO UPDATE 替代 INSERT OR REPLACE，
        避免 REPLACE 删除行导致的自增 ID 重置和外键级联问题。

        Args:
            conn: SQLite 连接
            table_name: 目标表名
            rows: 待写入的行列表

        Returns:
            成功写入的行数
        """
        if not rows:
            return 0

        # 动态发现 UNIQUE 约束列（用于 ON CONFLICT 目标）
        conflict_cols = _get_conflict_columns(conn, table_name)

        # 收集所有列名（以第一行的 keys 为准）—— 审计 #21：白名单净化后再拼 SQL
        columns: list[str] = [_safe_identifier(c) for c in rows[0].keys()]
        col_names: str = ", ".join(f'"{c}"' for c in columns)
        placeholders: str = ", ".join("?" for _ in columns)

        if conflict_cols:
            # 使用 ON CONFLICT DO UPDATE，保留未提供的列
            set_cols = [c for c in columns if c not in conflict_cols]
            if set_cols:
                set_clause = ", ".join(f'"{c}" = excluded."{c}"' for c in set_cols)
                conflict_target = ", ".join(f'"{c}"' for c in conflict_cols)
                sql = (
                    f'INSERT INTO "{table_name}" ({col_names}) VALUES ({placeholders}) '
                    f"ON CONFLICT({conflict_target}) DO UPDATE SET {set_clause}"
                )
            else:
                # 所有列都是冲突键，退化为 INSERT OR IGNORE
                sql = f'INSERT OR IGNORE INTO "{table_name}" ({col_names}) VALUES ({placeholders})'
        else:
            # 无唯一约束：使用 INSERT OR REPLACE（保留向后兼容）
            sql = f'INSERT OR REPLACE INTO "{table_name}" ({col_names}) VALUES ({placeholders})'

        inserted: int = 0
        try:
            conn.execute("BEGIN")
            for row in rows:
                values: list[Any] = [row.get(c) for c in columns]
                conn.execute(sql, values)
                inserted += 1
            conn.commit()
        except Exception:
            logger.exception("Unexpected error in agridata_adapter")

            conn.rollback()
            raise

        return inserted

    # ═══════════════════════════════════════════════════════════════════════════
    # Beef 专用参数
    # ═══════════════════════════════════════════════════════════════════════════
    #
    # 注意：2026-08 移除 _beef_extra_params()。EU AgriFood API 的 /api/beef/prices
    # 虽然文档声明支持 categories 数组参数（合法值见 /api/beef/categories，
    # 如 "Bulls"/"Cows"），但传入 "liveAnimals,carcasses" 会触发服务端 500
    # "One or more carcass category has a mismatch."。不带该参数即可返回全部
    # 类别数据，因此不再传 categories。

"""CICFI 适配器 —— 中国进口集装箱运价指数。

从上海航运交易所（SSE）采集 CICFI 运价指数数据并写入 shipping_freight.db。

数据源：
- 主 URL: https://www.sse.net.cn/index/singleIndex?indexType=cicfi
- 备用 URL: https://en.sse.net.cn/indices/cicfinew2.jsp

采集 4 条核心进口航线：南美、澳新、美西、美东 → 中国。
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date as date_type

import httpx
from bs4 import BeautifulSoup

from backend.src.shared.core.ssrf import guarded_async_httpx_client
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据源配置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_CICFI_PRIMARY_URL = "https://www.sse.net.cn/index/singleIndex?indexType=cicfi"
_CICFI_FALLBACK_URL = "https://en.sse.net.cn/indices/cicfinew2.jsp"

_DEFAULT_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "keep-alive",
}

# 航线名称关键词 → route_code 映射（用于 HTML 表格行匹配）
_ROUTE_NAME_PATTERNS: dict[str, str] = {
    "南美": "CICFI_SAM",
    "澳新": "CICFI_AUS",
    "美西": "CICFI_USW",
    "美东": "CICFI_USE",
    "AUSTRALIA": "CICFI_AUS",
    "SOUTH AMERICA": "CICFI_SAM",
    "W/C AMERICA": "CICFI_USW",
    "E/C AMERICA": "CICFI_USE",
}


async def fetch_cicfi(db_path: str) -> dict[str, int]:
    """从 SSE 采集 CICFI 运价指数数据并写入 shipping_freight.db。

    采集策略：
    1. 先尝试主 URL，失败则尝试备用 URL
    2. 解析 HTML 中的运价表格
    3. 按航线名称关键词匹配 4 条核心航线
    4. price_date 取当前日期

    Args:
        db_path: shipping_freight.db 的绝对路径

    Returns:
        {"inserted": N, "skipped": N, "errors": N}
    """
    logger.info("[CICFI] 开始采集运价数据...")

    html = await _http_get(_CICFI_PRIMARY_URL)
    if html is None:
        logger.warning("[CICFI] 主 URL 请求失败，尝试备用 URL...")
        html = await _http_get(_CICFI_FALLBACK_URL)

    if html is None:
        logger.error("[CICFI] 所有 URL 均请求失败")
        return {"inserted": 0, "skipped": 0, "errors": 1}

    try:
        records = _parse_cicfi_html(html)
    except Exception as exc:
        logger.error("[CICFI] HTML 解析失败: %s", exc)
        return {"inserted": 0, "skipped": 0, "errors": 1}

    if not records:
        logger.warning("[CICFI] 未解析到任何数据")
        return {"inserted": 0, "skipped": 0, "errors": 0}

    return _write_to_db(db_path, records)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# HTTP 请求
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

async def _http_get(url: str, max_retries: int = 3, retry_delay: float = 3.0, timeout: float = 30.0) -> str | None:
    """发送 HTTP GET 请求（带重试），返回响应文本。"""
    for attempt in range(1, max_retries + 1):
        try:
            async with guarded_async_httpx_client(
                timeout=timeout,
                follow_redirects=True,
            ) as client:
                response = await client.get(url, headers=_DEFAULT_HEADERS)

                if response.status_code in (403, 503):
                    logger.warning(
                        "[CICFI] HTTP %d 状态码，URL=%s（第 %d/%d 次尝试）",
                        response.status_code, url, attempt, max_retries,
                    )
                    if attempt < max_retries:
                        await asyncio.sleep(retry_delay)
                        continue
                    return None

                response.raise_for_status()
                logger.debug("[CICFI] HTTP GET 成功: %s (status=%d, size=%d)", url, response.status_code, len(response.text))
                return response.text

        except httpx.HTTPStatusError as exc:
            logger.warning("[CICFI] HTTP 错误 %s，URL=%s（第 %d/%d 次尝试）", exc.response.status_code, url, attempt, max_retries)
            if attempt < max_retries:
                await asyncio.sleep(retry_delay)
            else:
                logger.error("[CICFI] 所有重试均失败: %s", exc)
                return None

        except (httpx.RequestError, httpx.TimeoutException) as exc:
            logger.warning("[CICFI] 网络错误: %s（第 %d/%d 次尝试）", exc, attempt, max_retries)
            if attempt < max_retries:
                await asyncio.sleep(retry_delay)
            else:
                logger.error("[CICFI] 所有重试均失败: %s", exc)
                return None

    return None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# HTML 解析
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _parse_html_table(html: str, css_selector: str = "table") -> list[list[str]]:
    """使用 BeautifulSoup4 解析 HTML 中的表格数据。"""
    soup = BeautifulSoup(html, "lxml")
    tables = soup.select(css_selector)

    result: list[list[str]] = []
    for table in tables:
        rows = table.select("tr")
        for row in rows:
            cells = row.select("th, td")
            cell_texts = [cell.get_text(strip=True) for cell in cells]
            if cell_texts:
                result.append(cell_texts)

    return result


def _safe_float(value: str) -> float | None:
    """安全地将字符串转为浮点数。"""
    if not value:
        return None
    try:
        cleaned = value.replace(",", "").replace("%", "").replace(" ", "").strip()
        return float(cleaned)
    except (ValueError, TypeError):
        return None


def _match_route_by_name(name: str) -> str | None:
    """根据航线名称文本匹配 route_code。"""
    for pattern, route_code in _ROUTE_NAME_PATTERNS.items():
        if pattern in name:
            return route_code
    return None


def _parse_cicfi_html(html: str) -> list[dict]:
    """解析 CICFI 网页中的运价表格。

    中文站表结构：航线 | 上期(YYYY-MM-DD) | 本期(YYYY-MM-DD) | 与上期比涨跌(%)
    """
    records: list[dict] = []

    table_data = _parse_html_table(html, css_selector="table")
    if not table_data:
        table_data = _parse_html_table(html, css_selector="table.table, table.data-table, .index-table table")

    if not table_data:
        logger.warning("[CICFI] 未找到 HTML 表格数据，尝试文本解析...")
        return _parse_cicfi_text_fallback(html)

    today_str = date_type.today().isoformat()

    # 识别表头，确定"本期"/"上期"列索引
    current_value_col: int | None = None
    prev_value_col: int | None = None

    for row in table_data:
        row_text = " ".join(row)
        if ("本期" in row_text or "Latest" in row_text) and len(row) >= 3:
            for idx, cell in enumerate(row):
                if "本期" in cell or "Latest" in cell:
                    current_value_col = idx
                elif ("上期" in cell and "涨跌" not in cell) or (
                    "Previous" in cell or "Prev" in cell
                ) and "Change" not in cell:
                    prev_value_col = idx
            break

    # 遍历数据行
    for row in table_data:
        if len(row) < 2:
            continue

        row_text = " ".join(row)
        if row[0].strip() == "航线" or row[0].strip() == "Route":
            continue
        if any(skip in row_text for skip in ("分航线", "Line Service")):
            continue

        route_code = _match_route_by_name(row[0])
        if route_code is None:
            for cell in row:
                route_code = _match_route_by_name(cell)
                if route_code:
                    break

        if route_code is None:
            continue

        index_value: float | None = None
        prev_value: float | None = None
        change_pct: float | None = None

        if current_value_col is not None and current_value_col < len(row):
            index_value = _safe_float(row[current_value_col])
        if prev_value_col is not None and prev_value_col < len(row):
            prev_value = _safe_float(row[prev_value_col])

        if index_value is None:
            index_value = _safe_float(row[1]) if len(row) > 1 else None
            prev_value = _safe_float(row[2]) if len(row) > 2 else None
            change_pct = _safe_float(row[3]) if len(row) > 3 else None

        if index_value is None:
            continue

        records.append({
            "route_code": route_code,
            "price_date": today_str,
            "index_value": index_value,
            "prev_value": prev_value,
            "change_pct": change_pct,
        })

    return records


def _parse_cicfi_text_fallback(html: str) -> list[dict]:
    """文本解析降级方案 —— 当表格解析失败时，尝试从页面文本中提取数据。"""
    records: list[dict] = []
    today_str = date_type.today().isoformat()

    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "meta", "link"]):
        tag.decompose()

    text_lines = [line.strip() for line in soup.get_text(separator="\n").splitlines() if line.strip()]

    for line in text_lines:
        for pattern, route_code in _ROUTE_NAME_PATTERNS.items():
            if pattern in line:
                numbers: list[float] = []
                for word in line.replace(",", " ").split():
                    val = _safe_float(word)
                    if val is not None:
                        numbers.append(val)

                if len(numbers) >= 1:
                    records.append({
                        "route_code": route_code,
                        "price_date": today_str,
                        "index_value": numbers[0],
                        "prev_value": numbers[1] if len(numbers) > 1 else None,
                        "change_pct": numbers[2] if len(numbers) > 2 else None,
                    })
                break

    return records


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DB 写入
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _write_to_db(db_path: str, records: list[dict]) -> dict[str, int]:
    """将解析后的运价记录写入 shipping_freight.db。

    使用 sqlite3 同步写入，与 cattle_global 模式一致。
    """
    conn = connect(db_path)

    inserted = 0
    skipped = 0
    errors = 0

    try:
        for record in records:
            route_code = record["route_code"]
            price_date = record["price_date"]
            index_value = record["index_value"]
            prev_value = record.get("prev_value")
            change_pct = record.get("change_pct")

            # 查找 route_id
            cur = conn.execute(
                "SELECT id FROM shipping_routes WHERE route_code = ?",
                (route_code,),
            )
            route_row = cur.fetchone()
            if route_row is None:
                logger.warning("[CICFI] 未找到航线: %s，跳过", route_code)
                skipped += 1
                continue

            route_id = route_row[0]

            try:
                conn.execute(
                    """INSERT INTO shipping_prices (route_id, price_date, index_value, prev_value, change_pct, created_at)
                       VALUES (?, ?, ?, ?, ?, datetime('now'))
                       ON CONFLICT (route_id, price_date)
                       DO UPDATE SET
                           index_value = excluded.index_value,
                           prev_value = excluded.prev_value,
                           change_pct = excluded.change_pct""",
                    (route_id, price_date, index_value, prev_value, change_pct),
                )
                inserted += 1
            except Exception as exc:
                logger.error("[CICFI] 写入失败: route_code=%s, date=%s — %s", route_code, price_date, exc)
                errors += 1

        conn.commit()
        logger.info("[CICFI] 写入完成: inserted=%d, skipped=%d, errors=%d", inserted, skipped, errors)
    finally:
        conn.close()

    return {"inserted": inserted, "skipped": skipped, "errors": errors}

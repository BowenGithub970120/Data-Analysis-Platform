"""一次性采集 ipcva_precios_liniers 数据（POST 表单提交版）。

Liniers 页面不同于其他 IPCVA 页面：它需要 POST 表单提交才能返回数据表格。
GET 请求只返回空表单，数据表格在 POST 响应中的 Flash chart 对象之后。

用法：
  python scripts/collect_liniers.py
"""

import asyncio
import hashlib
import logging
import re
import sqlite3
import sys
from pathlib import Path

import aiohttp
from bs4 import BeautifulSoup

# 将项目根加入 sys.path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root / "backend"))
sys.path.insert(0, str(project_root))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)

logger = logging.getLogger("collect_liniers")

SOURCE = "argentina_ipcva"
TABLE_NAME = "ipcva_precios_liniers"
IPCVA_BASE = "https://ipcva.agrositio.com"
LINIERS_URL = f"{IPCVA_BASE}/estadisticas/vista_precios_liniers.php"

HTTP_TIMEOUT = 60
HTTP_RETRIES = 3


def _clean_col_name(name: str) -> str:
    """清理列名"""
    name = name.strip()
    name = re.sub(r"[^\w\u4e00-\u9fff]+", "_", name)
    name = name.strip("_")
    return name or "col"


def _try_parse_number_ar(val: str) -> float | None:
    """解析阿根廷数字格式：$ 0,832 → 0.832 或 1.234,56 → 1234.56"""
    if not val or not isinstance(val, str):
        return None
    cleaned = val.strip().replace("$", "").strip()
    if not cleaned:
        return None
    # 阿根廷格式: 1.234,56 (点=千位分隔符, 逗号=小数点)
    if re.match(r"^-?\d{1,3}(\.\d{3})*(,\d+)?$", cleaned):
        cleaned = cleaned.replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def _parse_liniers_html(html_text: str) -> list[dict]:
    """解析 Liniers POST 响应中的表格数据。

    页面结构: Flash <OBJECT> + <table> 数据表格
    表格列: Período | Novillos | Novillitos | Toros | Vacas | Vaquillonas | Terneros
    """
    soup = BeautifulSoup(html_text, "html.parser")
    tables = soup.find_all("table")
    logger.debug("Found %d tables in response", len(tables))

    # Liniers 数据表格特征：包含 "Precio por Categoría" 或 "Período" 表头
    data_table = None
    for table in tables:
        text = table.get_text()
        if "Período" in text and ("Novillos" in text or "Precio por" in text):
            data_table = table
            break

    if data_table is None:
        logger.warning("Could not find Liniers data table in response")
        return []

    rows = data_table.find_all("tr")
    if len(rows) < 2:
        logger.warning("Liniers table has < 2 rows (no data)")
        return []

    # 第一行是标题行 "Precio por Categoría..."
    # 第二行是表头 "Período | Novillos | ..."
    header_row = None
    data_start = 0
    for i, tr in enumerate(rows):
        cells = tr.find_all(["td", "th"])
        cell_texts = [c.get_text(strip=True) for c in cells]
        if "Período" in cell_texts:
            header_row = cell_texts
            data_start = i + 1
            break

    if header_row is None:
        logger.warning("Could not find header row in Liniers table")
        return []

    # 清理表头
    headers = [_clean_col_name(h) for h in header_row]
    logger.info("Liniers headers: %s", headers)

    all_rows = []
    for tr in rows[data_start:]:
        cells = tr.find_all(["td", "th"])
        if not cells:
            continue

        cell_texts = [c.get_text(strip=True) for c in cells]
        # 跳过非数据行（如合计行等）
        if not cell_texts or len(cell_texts) < 2:
            continue

        row = {}
        for idx, val in enumerate(cell_texts):
            if idx >= len(headers):
                col_name = f"col_{idx}"
            else:
                col_name = headers[idx]

            # 第一列是 period (时间)
            if idx == 0:
                row["period"] = val
                continue

            # 尝试解析数值
            num_val = _try_parse_number_ar(val)
            if num_val is not None:
                row[col_name] = num_val
            else:
                row[col_name] = val

        if row and "period" in row:
            all_rows.append(row)

    logger.info("Parsed %d data rows from Liniers table", len(all_rows))
    return all_rows


def _ensure_table(conn: sqlite3.Connection, sample: dict) -> None:
    """基于样本数据动态建表"""
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (TABLE_NAME,),
    )
    if cursor.fetchone():
        return

    col_defs = []
    for key, val in sample.items():
        col_name = _clean_col_name(key)
        if col_name in ("index", "level_0"):
            continue
        if isinstance(val, (int, float)):
            col_defs.append(f'"{col_name}" REAL')
        else:
            col_defs.append(f'"{col_name}" TEXT')

    col_defs.append('"row_hash" TEXT PRIMARY KEY')
    create_sql = f'CREATE TABLE IF NOT EXISTS "{TABLE_NAME}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    logger.info("Created table %s with %d columns", TABLE_NAME, len(col_defs))


def _insert_rows(conn: sqlite3.Connection, rows: list[dict]) -> int:
    """批量插入行（row_hash 去重）"""
    count = 0
    for row in rows:
        stable = str(sorted(row.items()))
        rh = hashlib.md5(stable.encode("utf-8")).hexdigest()
        row["row_hash"] = rh

        cols = [c for c in row.keys() if c not in ("index", "level_0")]
        quoted = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join("?" for _ in cols)
        values = tuple(row.get(c) for c in cols)

        try:
            conn.execute(
                f'INSERT OR IGNORE INTO "{TABLE_NAME}" ({quoted}) VALUES ({placeholders})',
                values,
            )
            count += 1
        except Exception as exc:
            logger.debug("Insert error: %s", exc)

    conn.commit()
    return count


async def fetch_liniers(db_path: str) -> dict:
    """POST 提交 Liniers 表单，解析返回的数据表格，写入数据库。

    与 fetch_argentina_ipcva 不同，Liniers 需要：
    1. POST 请求（而非 GET）
    2. 带表单参数：年份范围、品类、图表类型
    3. 解析 POST 响应中的表格（而非 GET 页面中的表格）
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "es-AR,es;q=0.9,en;q=0.8,zh;q=0.7",
        "Content-Type": "application/x-www-form-urlencoded",
    }

    # 表单参数：2001-2024 全部年份，全部 6 个品类
    form_data = {
        "mes_desde": "01-01",
        "ano_desde": "2001",
        "mes_hasta": "12-01",
        "ano_hasta": "2024",
        "categorias[]": ["1", "2", "3", "4", "5", "6"],
        "tipo_grafico": "column",
        "procesar": "Procesar",
    }

    timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)

    async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
        for attempt in range(HTTP_RETRIES):
            try:
                async with session.post(LINIERS_URL, data=form_data) as resp:
                    if resp.status != 200:
                        raise RuntimeError(f"HTTP {resp.status}")
                    html_text = await resp.text()
                break
            except Exception as exc:
                if attempt == HTTP_RETRIES - 1:
                    raise
                logger.warning("Liniers: retry %d/%d: %s", attempt + 1, HTTP_RETRIES, exc)
                await asyncio.sleep(2)

    logger.info("Liniers: got response, %d chars", len(html_text))

    # 解析表格
    rows = _parse_liniers_html(html_text)
    if not rows:
        logger.warning("Liniers: no data rows parsed")
        return {"inserted": 0, "errors": 1}

    # 写入数据库
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    try:
        _ensure_table(conn, rows[0])
        count = _insert_rows(conn, rows)

        # 更新 fetch_state
        conn.execute(
            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
            (SOURCE, TABLE_NAME, "latest", count),
        )
        conn.commit()

        logger.info("Liniers: inserted %d rows", count)
        return {"inserted": count, "errors": 0}
    finally:
        conn.close()


async def main():
    db_path = str(project_root / "data" / "cattle_global" / "cattle_argentina.db")
    logger.info("Target DB: %s", db_path)

    # ── Step A: Clean ghost fetch_state ──
    from backend.src.apps.crawler.cattle_global.infrastructure.collectors.argentina_collector import (
        _clean_ghost_fetch_state,
    )
    deleted = _clean_ghost_fetch_state(db_path)
    logger.info("Cleaned %d ghost fetch_state records", deleted)

    # ── Step B: Collect Liniers via POST ──
    logger.info("Starting Liniers collection via POST form submission...")
    result = await fetch_liniers(db_path)
    logger.info("Liniers fetch result: %s", result)

    # ── Step C: Verify ──
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='ipcva_precios_liniers'"
    ).fetchall()

    if tables:
        logger.info("✅ ipcva_precios_liniers table exists")

        count = conn.execute(
            "SELECT COUNT(*) as cnt FROM ipcva_precios_liniers"
        ).fetchone()["cnt"]
        logger.info("   Row count: %d", count)

        if count > 0:
            first5 = conn.execute(
                "SELECT period FROM ipcva_precios_liniers ORDER BY period LIMIT 5"
            ).fetchall()
            logger.info("   First 5 periods: %s", [r["period"] for r in first5])

            last5 = conn.execute(
                "SELECT period FROM ipcva_precios_liniers ORDER BY period DESC LIMIT 5"
            ).fetchall()
            logger.info("   Last 5 periods: %s", [r["period"] for r in last5])

            col_info = conn.execute("PRAGMA table_info(ipcva_precios_liniers)").fetchall()
            logger.info("   Columns (%d):", len(col_info))
            for ci in col_info:
                logger.info("     %s (%s)", ci["name"], ci["type"])

            # 显示几条样本数据
            sample = conn.execute(
                "SELECT * FROM ipcva_precios_liniers LIMIT 3"
            ).fetchall()
            logger.info("   Sample data:")
            for s in sample:
                logger.info("     %s", dict(s))
        else:
            logger.warning("   ⚠️ Table exists but is EMPTY")
    else:
        logger.error("❌ ipcva_precios_liniers table does NOT exist")

    # Check fetch_state
    fs = conn.execute(
        "SELECT * FROM fetch_state WHERE source='argentina_ipcva' AND dataset='ipcva_precios_liniers'"
    ).fetchall()
    logger.info("fetch_state for ipcva_precios_liniers: %d records", len(fs))
    for r in fs:
        logger.info(
            "  completed=%s, row_count=%s, updated_at=%s",
            r["completed"],
            r["row_count"],
            r["updated_at"],
        )

    conn.close()
    logger.info("Done.")


if __name__ == "__main__":
    asyncio.run(main())

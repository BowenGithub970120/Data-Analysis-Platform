"""爬虫领域 - 微信小程序价格数据路由 /api/v1/crawler/process/wechat-prices*"""

import asyncio
import hashlib
import json
import logging
import os as _os
import sqlite3
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ._import_utils import (
    HEADER_ALIASES,
    WECHAT_PRICE_COLUMNS,
    coerce_value,
    detect_price_unit,
)

logger = logging.getLogger(__name__)

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(prefix=f"{ROUTER_PREFIX}/crawler", tags=["爬虫管理"], dependencies=[Depends(get_current_user)])


def _ensure_wechat_price_table(conn: sqlite3.Connection) -> None:
    """确保 prices 和 products 表存在（幂等）"""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku_code TEXT NOT NULL UNIQUE,
            data_source TEXT NOT NULL,
            product_category TEXT,
            origin TEXT,
            feeding_mode TEXT,
            product_name TEXT,
            created_at TEXT,
            updated_at TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku_code TEXT NOT NULL,
            factory_code TEXT,
            date TEXT,
            supply_type TEXT,
            price_type TEXT,
            price REAL,
            currency_type TEXT,
            grade TEXT,
            spec TEXT,
            warehouse TEXT,
            quantity TEXT,
            FOREIGN KEY (sku_code) REFERENCES products(sku_code)
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_products_data_source ON products(data_source)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_products_category ON products(product_category)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_products_origin ON products(origin)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_prices_sku_code ON prices(sku_code)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_prices_date ON prices(date)")
    conn.commit()


# ==================== 查询 ====================


@router.get("/process/wechat-prices")
def get_wechat_prices(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = Query(""),
    sources: str = Query(""),
    categories: str = Query(""),
    origins: str = Query(""),
    factories: str = Query(""),
    date_from: str = Query(""),
    date_to: str = Query(""),
    sort_by: str = Query("published_date"),
    sort_order: str = Query("desc"),
    _: dict = Depends(get_current_user),
):
    """查询小程序价格数据"""
    from backend.services.business_crawler_facade import MARKET_PRICES_DB

    try:
        conn = sqlite3.connect(MARKET_PRICES_DB)
        conn.row_factory = sqlite3.Row

        where = ["pr.data_source IN ('酷快', '阿巴圭')"]
        params = []

        if keyword:
            where.append("(pr.product_name LIKE ? OR pr.origin LIKE ? OR p.factory_code LIKE ?)")
            params.extend([f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"])

        if sources:
            src_list = [s.strip() for s in sources.split(",") if s.strip()]
            if src_list:
                mapped_src_list = ["酷快" if s == "cokuai" else "阿巴圭" if s == "abagui" else s for s in src_list]
                placeholders = ",".join(["?" for _ in mapped_src_list])
                where.append(f"pr.data_source IN ({placeholders})")
                params.extend(mapped_src_list)

        if categories:
            cat_list = [c.strip() for c in categories.split(",") if c.strip()]
            if cat_list:
                placeholders = ",".join(["?" for _ in cat_list])
                where.append(f"pr.product_category IN ({placeholders})")
                params.extend(cat_list)

        if origins:
            org_list = [o.strip() for o in origins.split(",") if o.strip()]
            if org_list:
                placeholders = ",".join(["?" for _ in org_list])
                where.append(f"pr.origin IN ({placeholders})")
                params.extend(org_list)

        if factories:
            fac_list = [f.strip() for f in factories.split(",") if f.strip()]
            if fac_list:
                placeholders = ",".join(["?" for _ in fac_list])
                where.append(f"p.factory_code IN ({placeholders})")
                params.extend(fac_list)

        if date_from:
            where.append("p.created_at >= ?")
            params.append(date_from)
        if date_to:
            where.append("p.created_at <= ?")
            date_to_val = date_to
            if len(date_to_val) == 10:
                date_to_val += " 23:59:59"
            params.append(date_to_val)

        where_clause = " AND ".join(where)

        allowed_sort = {
            "source_miniapp": "pr.data_source",
            "product_name": "pr.product_name",
            "product_category": "pr.product_category",
            "origin": "pr.origin",
            "price": "p.price",
            "published_date": "p.date",
        }
        sort_col = allowed_sort.get(sort_by, "p.date")
        sort_dir = "DESC" if sort_order.lower() == "desc" else "ASC"

        count_sql = f"SELECT COUNT(*) FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE {where_clause}"
        total = conn.execute(count_sql, params).fetchone()[0]

        data_sql = (
            f"SELECT p.*, pr.data_source as source_miniapp, pr.product_name, pr.product_category, pr.origin, "
            f"p.factory_code as part, p.date as published_date "
            f"FROM prices p JOIN products pr ON p.sku_code = pr.sku_code "
            f"WHERE {where_clause} ORDER BY {sort_col} {sort_dir} LIMIT ? OFFSET ?"
        )
        offset = (page - 1) * page_size
        rows = conn.execute(data_sql, params + [page_size, offset]).fetchall()

        items = []
        for row in rows:
            item = dict(row)
            if item.get("source_miniapp") == "酷快":
                item["source_miniapp"] = "cokuai"
            elif item.get("source_miniapp") == "阿巴圭":
                item["source_miniapp"] = "abagui"
            items.append(item)

        conn.close()
        return {"data": {"list": items, "total": total}}
    except Exception as e:
        logger.exception(f"查询小程序价格数据失败: {e}")
        return {"data": {"list": [], "total": 0}}


@router.get("/process/wechat-prices/distinct")
def get_wechat_prices_distinct(_: dict = Depends(get_current_user)):
    """获取筛选选项的唯一值"""
    from backend.services.business_crawler_facade import MARKET_PRICES_DB

    try:
        conn = sqlite3.connect(MARKET_PRICES_DB)
        conn.row_factory = sqlite3.Row

        categories = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT product_category FROM products WHERE data_source IN ('酷快', '阿巴圭') AND product_category != '' ORDER BY product_category"
            ).fetchall()
        ]
        origins = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT origin FROM products WHERE data_source IN ('酷快', '阿巴圭') AND origin != '' ORDER BY origin"
            ).fetchall()
        ]
        factories = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT factory_code FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source IN ('酷快', '阿巴圭') AND factory_code != '' ORDER BY factory_code"
            ).fetchall()
        ]

        conn.close()
        return {"data": {"categories": categories, "origins": origins, "factories": factories}}
    except Exception as e:
        logger.exception(f"获取唯一值失败: {e}")
        return {"data": {"categories": [], "origins": [], "factories": []}}


# ==================== 导入 ====================


def _import_wechat_prices_sync(file_bytes: bytes, default_source: str, sheet_name: str | int = 0) -> dict:
    """解析 Excel 并写入 wechat_miniapp_prices（同步函数，放到线程池执行）"""
    import io

    from openpyxl import load_workbook

    from backend.services.business_crawler_facade import MARKET_PRICES_DB

    wb = load_workbook(io.BytesIO(file_bytes), data_only=True, read_only=True)
    ws = wb[sheet_name] if isinstance(sheet_name, str) else wb.worksheets[sheet_name]

    rows_iter = ws.iter_rows(values_only=True)
    try:
        header_row = next(rows_iter)
    except StopIteration:
        return {
            "success": False,
            "message": "Excel 为空",
            "total": 0,
            "inserted": 0,
            "skipped": 0,
            "failed": 0,
            "errors": [],
        }

    raw_headers = [str(h).strip() if h is not None else "" for h in header_row]
    column_map: list[str | None] = [HEADER_ALIASES.get(h) for h in raw_headers]
    mapped_cols = [c for c in column_map if c]
    detected_price_unit = detect_price_unit(raw_headers)

    if not mapped_cols:
        return {
            "success": False,
            "message": f"未识别任何有效列名: {raw_headers}",
            "total": 0,
            "inserted": 0,
            "skipped": 0,
            "failed": 0,
            "errors": [],
        }

    _os.makedirs(_os.path.dirname(MARKET_PRICES_DB), exist_ok=True)

    conn = sqlite3.connect(MARKET_PRICES_DB, timeout=30)
    conn.row_factory = sqlite3.Row
    _ensure_wechat_price_table(conn)

    total = 0
    inserted = 0
    skipped = 0
    failed = 0
    errors: list[dict] = []

    for row_idx, row in enumerate(rows_iter, start=2):
        if row is None:
            continue
        if all(v is None or (isinstance(v, str) and v.strip() == "") for v in row):
            continue
        total += 1

        record: dict[str, Any] = {c: None for c in WECHAT_PRICE_COLUMNS}
        if default_source:
            record["source_miniapp"] = default_source
        for col_idx, db_col in enumerate(column_map):
            if db_col is None or col_idx >= len(row):
                continue
            record[db_col] = coerce_value(db_col, row[col_idx])

        if record.get("price_unit") is None and detected_price_unit:
            record["price_unit"] = detected_price_unit

        if not record.get("raw_data"):
            raw_payload = {
                "row": [str(v) if v is not None else "" for v in row],
                "headers": raw_headers,
            }
            record["raw_data"] = json.dumps(raw_payload, ensure_ascii=False)

        try:
            source_miniapp = record.get("source_miniapp", "")
            data_source = (
                "酷快" if source_miniapp == "cokuai" else "阿巴圭" if source_miniapp == "abagui" else source_miniapp
            )

            date = record.get("published_date", "")

            product_category = ""
            product_name = ""

            if source_miniapp == "abagui":
                article_title = record.get("article_title", "")
                if article_title and " - " in article_title:
                    product_category = article_title.split(" - ")[0]
                else:
                    pos = record.get("product_category", "")
                    if pos and "羊" in pos:
                        product_category = "羊产品"
                    elif pos and "猪" in pos:
                        product_category = "猪产品"
                    else:
                        product_category = "牛产品"
                product_name = record.get("product_category", "")
            else:
                product_category = "牛产品"
                product_name = record.get("product_name", "")

            factory_code = record.get("part", "")
            origin = record.get("origin", "")

            raw_price = record.get("price")
            price = None
            if raw_price is not None:
                if source_miniapp == "cokuai":
                    price = float(raw_price) * 1000
                else:
                    price = float(raw_price)

            feeding_mode = record.get("feeding_mode", "")
            price_type = record.get("price_type", "")
            spec = record.get("spec", "")
            warehouse = record.get("warehouse", "")

            quantity_val = record.get("quantity", "")
            quantity_unit = record.get("quantity_unit", "")
            quantity = f"{quantity_val} {quantity_unit}".strip() if quantity_val else ""

            created_at = datetime.now().isoformat()

            raw_str = f"{data_source}|{origin}|{product_name}|{feeding_mode}"
            sku_code = "WX_" + hashlib.md5(raw_str.encode("utf-8")).hexdigest()[:12].upper()

            conn.execute(
                """
                INSERT OR IGNORE INTO products (
                    sku_code, data_source, product_category, origin, feeding_mode, product_name, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (sku_code, data_source, product_category, origin, feeding_mode, product_name, created_at, created_at),
            )

            cur = conn.execute(
                """
                INSERT INTO prices (
                    sku_code, factory_code, date, supply_type, price_type, price, currency_type, 
                    grade, spec, warehouse, quantity
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (sku_code, factory_code, date, "", price_type, price, "RMB", "", spec, warehouse, quantity),
            )

            if cur.rowcount > 0:
                inserted += 1
            else:
                skipped += 1
        except Exception as exc:  # noqa: BLE001
            failed += 1
            if len(errors) < 20:
                errors.append({"row": row_idx, "error": str(exc)})

    conn.commit()
    conn.close()

    return {
        "success": True,
        "message": f"解析 {total} 行，成功插入 {inserted} 行，跳过重复 {skipped} 行，失败 {failed} 行",
        "total": total,
        "inserted": inserted,
        "skipped": skipped,
        "failed": failed,
        "errors": errors,
        "mapped_columns": sorted(set(mapped_cols)),
        "detected_price_unit": detected_price_unit,
    }


@router.post("/process/wechat-prices/import")
@require_perm_async("crawler:api:import")
async def import_wechat_prices(
    file: UploadFile = File(...),
    source: str = Query("", description="默认数据来源（当 Excel 未指定 source_miniapp 时使用）"),
    sheet_name: str = Query("0", description="Sheet 名称或索引（0 表示第一个）"),
    _: dict = Depends(get_current_user),
):
    """从 Excel 导入小程序价格数据"""
    if not file.filename or "." not in file.filename:
        raise HTTPException(400, "文件名必须包含扩展名")
    ext = file.filename.rsplit(".", 1)[-1].lower()
    if ext not in {"xlsx", "xls"}:
        raise HTTPException(400, f"不支持的文件类型 .{ext}，仅支持 .xlsx / .xls")

    MAX_SIZE = 20 * 1024 * 1024
    content = await file.read()
    if len(content) > MAX_SIZE:
        raise HTTPException(400, "文件大小不能超过 20MB")
    if len(content) == 0:
        raise HTTPException(400, "文件为空")

    if sheet_name.isdigit():
        resolved_sheet: str | int = int(sheet_name)
    else:
        resolved_sheet = sheet_name

    loop = asyncio.get_running_loop()
    try:
        result = await loop.run_in_executor(None, _import_wechat_prices_sync, content, source, resolved_sheet)
    except Exception as exc:  # noqa: BLE001
        logger.exception(f"导入 Excel 失败: {exc}")
        raise HTTPException(500, f"导入失败: {exc}") from exc

    if not result.get("success"):
        raise HTTPException(400, result.get("message", "导入失败"))

    return {"data": result}

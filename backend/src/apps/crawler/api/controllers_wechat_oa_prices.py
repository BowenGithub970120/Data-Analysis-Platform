"""爬虫领域 - 微信公众号价格数据路由 /api/v1/crawler/process/wechat-oa-prices*

独立表 wechat_oa_prices、独立 DB、独立端点，与微信小程序解耦。
"""

import asyncio
import io
import json
import logging
import os as _os
import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ._import_utils import (
    HEADER_ALIASES,
    WECHAT_OA_PRICE_COLUMNS,
    coerce_value,
    detect_price_unit,
)

logger = logging.getLogger(__name__)

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(prefix=f"{ROUTER_PREFIX}/crawler", tags=["爬虫管理"], dependencies=[Depends(get_current_user)])


def _ensure_wechat_oa_price_table(conn: sqlite3.Connection) -> None:
    """确保 wechat_oa_prices 表存在（幂等）"""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS wechat_oa_prices (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            source_miniapp  TEXT DEFAULT '',
            product_name    TEXT DEFAULT '',
            product_category TEXT DEFAULT '',
            origin          TEXT DEFAULT '',
            part            TEXT DEFAULT '',
            price           REAL,
            price_min       REAL,
            price_max       REAL,
            price_unit      TEXT DEFAULT '',
            price_type      TEXT DEFAULT '',
            quantity        TEXT DEFAULT '',
            quantity_unit   TEXT DEFAULT '',
            published_date  TEXT DEFAULT '',
            article_url     TEXT DEFAULT '',
            article_title   TEXT DEFAULT '',
            raw_data        TEXT DEFAULT '',
            feeding_mode    TEXT DEFAULT '',
            spec            TEXT DEFAULT '',
            warehouse       TEXT DEFAULT '',
            brand           TEXT DEFAULT '',
            remark          TEXT DEFAULT '',
            currency        TEXT DEFAULT 'RMB',
            created_at      TEXT DEFAULT (datetime('now','localtime'))
        )
        """
    )
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_wechat_oa_prices_uniq
        ON wechat_oa_prices (
            source_miniapp, product_name, product_category, origin, part,
            price, price_type, published_date
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_wechat_oa_prices_published_date ON wechat_oa_prices(published_date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_wechat_oa_prices_created_at ON wechat_oa_prices(created_at)")
    conn.commit()


# ==================== 查询 ====================


@router.get("/process/wechat-oa-prices")
def get_wechat_oa_prices(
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
    """查询微信公众号价格数据（独立表 wechat_oa_prices）"""
    from backend.services.business_crawler_facade import WECHAT_OA_DB

    try:
        conn = sqlite3.connect(WECHAT_OA_DB)
        conn.row_factory = sqlite3.Row

        where = ["1=1"]
        params = []

        if keyword:
            where.append("(product_name LIKE ? OR origin LIKE ? OR part LIKE ?)")
            params.extend([f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"])

        if sources:
            src_list = [s.strip() for s in sources.split(",") if s.strip()]
            if src_list:
                placeholders = ",".join(["?" for _ in src_list])
                where.append(f"source_miniapp IN ({placeholders})")
                params.extend(src_list)

        if categories:
            cat_list = [c.strip() for c in categories.split(",") if c.strip()]
            if cat_list:
                placeholders = ",".join(["?" for _ in cat_list])
                where.append(f"product_category IN ({placeholders})")
                params.extend(cat_list)

        if origins:
            org_list = [o.strip() for o in origins.split(",") if o.strip()]
            if org_list:
                placeholders = ",".join(["?" for _ in org_list])
                where.append(f"origin IN ({placeholders})")
                params.extend(org_list)

        if factories:
            fac_list = [f.strip() for f in factories.split(",") if f.strip()]
            if fac_list:
                placeholders = ",".join(["?" for _ in fac_list])
                where.append(f"part IN ({placeholders})")
                params.extend(fac_list)

        if date_from:
            where.append("created_at >= ?")
            params.append(date_from)
        if date_to:
            where.append("created_at <= ?")
            date_to_val = date_to
            if len(date_to_val) == 10:
                date_to_val += " 23:59:59"
            params.append(date_to_val)

        where_clause = " AND ".join(where)

        allowed_sort = {"source_miniapp", "product_name", "product_category", "origin", "price", "published_date"}
        sort_col = sort_by if sort_by in allowed_sort else "published_date"
        sort_dir = "DESC" if sort_order.lower() == "desc" else "ASC"

        count_sql = f"SELECT COUNT(*) FROM wechat_oa_prices WHERE {where_clause}"
        total = conn.execute(count_sql, params).fetchone()[0]

        offset = (page - 1) * page_size
        data_sql = (
            f"SELECT * FROM wechat_oa_prices WHERE {where_clause} ORDER BY {sort_col} {sort_dir} LIMIT ? OFFSET ?"
        )
        rows = conn.execute(data_sql, params + [page_size, offset]).fetchall()

        items = [dict(row) for row in rows]
        conn.close()

        return {"data": {"list": items, "total": total}}
    except Exception as e:
        logger.exception(f"查询微信公众号价格数据失败: {e}")
        return {"data": {"list": [], "total": 0}}


@router.get("/process/wechat-oa-prices/distinct")
def get_wechat_oa_prices_distinct(_: dict = Depends(get_current_user)):
    """获取微信公众号价格数据筛选选项的唯一值"""
    from backend.services.business_crawler_facade import WECHAT_OA_DB

    try:
        conn = sqlite3.connect(WECHAT_OA_DB)
        conn.row_factory = sqlite3.Row

        categories = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT product_category FROM wechat_oa_prices WHERE product_category != '' ORDER BY product_category"
            ).fetchall()
        ]
        origins = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT origin FROM wechat_oa_prices WHERE origin != '' ORDER BY origin"
            ).fetchall()
        ]
        factories = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT part FROM wechat_oa_prices WHERE part != '' ORDER BY part"
            ).fetchall()
        ]
        sources = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT source_miniapp FROM wechat_oa_prices WHERE source_miniapp != '' ORDER BY source_miniapp"
            ).fetchall()
        ]

        conn.close()
        return {"data": {"categories": categories, "origins": origins, "factories": factories, "sources": sources}}
    except Exception as e:
        logger.exception(f"获取微信公众号唯一值失败: {e}")
        return {"data": {"categories": [], "origins": [], "factories": []}}


# ==================== 导入 ====================


def _import_wechat_oa_prices_sync(file_bytes: bytes, default_source: str, sheet_name: str | int = 0) -> dict:
    """解析 Excel 并写入 wechat_oa_prices（同步函数，放到线程池执行）"""
    from openpyxl import load_workbook

    from backend.services.business_crawler_facade import WECHAT_OA_DB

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

    _os.makedirs(_os.path.dirname(WECHAT_OA_DB), exist_ok=True)

    conn = sqlite3.connect(WECHAT_OA_DB, timeout=30)
    conn.row_factory = sqlite3.Row
    _ensure_wechat_oa_price_table(conn)

    total = 0
    inserted = 0
    skipped = 0
    failed = 0
    errors: list[dict] = []

    insert_sql = (
        f"INSERT OR IGNORE INTO wechat_oa_prices ({','.join(WECHAT_OA_PRICE_COLUMNS)}) "
        f"VALUES ({','.join(['?'] * len(WECHAT_OA_PRICE_COLUMNS))})"
    )

    for row_idx, row in enumerate(rows_iter, start=2):
        if row is None:
            continue
        if all(v is None or (isinstance(v, str) and v.strip() == "") for v in row):
            continue
        total += 1

        record: dict[str, Any] = {c: None for c in WECHAT_OA_PRICE_COLUMNS}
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

        values = [record.get(c) for c in WECHAT_OA_PRICE_COLUMNS]
        try:
            cur = conn.execute(insert_sql, values)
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


@router.post("/process/wechat-oa-prices/import")
@require_perm_async("crawler:api:import")
async def import_wechat_oa_prices(
    file: UploadFile = File(...),
    source: str = Query("", description="默认数据来源（当 Excel 未指定 source_miniapp 时使用）"),
    sheet_name: str = Query("0", description="Sheet 名称或索引（0 表示第一个）"),
    _: dict = Depends(get_current_user),
):
    """从 Excel 导入微信公众号价格数据（写入独立表 wechat_oa_prices）"""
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
        result = await loop.run_in_executor(None, _import_wechat_oa_prices_sync, content, source, resolved_sheet)
    except Exception as exc:  # noqa: BLE001
        logger.exception(f"导入微信公众号 Excel 失败: {exc}")
        raise HTTPException(500, f"导入失败: {exc}") from exc

    if not result.get("success"):
        raise HTTPException(400, result.get("message", "导入失败"))

    return {"data": result}

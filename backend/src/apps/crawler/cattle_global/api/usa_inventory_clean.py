"""
🇺🇸 美国 USDA NASS 牛存栏数据采集（CP3 修复）

⚠️ 数据源隔离（ADR-021）「单源豁免」声明：
  本文件对 usda_cattle_inventory_clean 表执行「临时表 _new + DELETE→INSERT→
  DROP→RENAME」原子切换重建。该表为**单源豁免**：唯一写入方=refresh 端点、
  唯一消费方=/clean 端点、唯一上游=usda_cattle_all_inventory（USDA NASS），
  且美国牛存栏按国别分表、未来不混源——因此无需 source 列，原子切换本身
  即安全重建（无他源行可误删）。guard 的 MULTI_SOURCE_TABLES 不含此表。
  若未来引入第二数据源，必须拆分独立表并补 source 列 + 复合 UNIQUE。

修复背景：
  cattle_usa.db::usda_cattle_inventory 339 行全是 NASS HTML 文本（table_id/row_type/value 行结构无意义）
  前端 extractInventory('usa') 无法提取真实数据 → EmptyState

数据源：
  USDA NASS 牛存栏分类（按 Class 与 Calf Crop）：https://quickstats.nass.usda.gov/
  抓取目标：usda_cattle_all_inventory 21 行（已存在但前端未用）→ 重新解析为 cattles + calves 序列

采集策略：
  1. 优先读 usda_cattle_all_inventory 21 行
  2. 列：class_desc / year / head_count / unit_desc
  3. 输出到 usda_cattle_inventory_clean（清理版）
  4. 字段：class_desc, year, head_count, unit（千头）

数据格式：
  - Cattle, Cows ........................ 89,800 head (Thousand)
  - Cattle, Heifers .................... 38,200 head
  - Cattle on Feed .................... 13,400 head

API 端点：
  GET  /api/v1/cattle-global/usa/inventory/clean
  POST /api/v1/cattle-global/usa/inventory/refresh  → 重新解析 usda_cattle_all_inventory
"""

from __future__ import annotations

import logging
import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.db.engine import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/usa/inventory", tags=["USA 牛存栏"])


# NASS HTML 表格文本解析
# 真实样本（usda_cattle_all_inventory）：
#   row_type='h'  → header 标记
#   row_type='t'  → table title 标记
#   row_type='d'  → data row（value 字段是 HTML 表格文本）
NASS_INV_PATTERNS = [
    # 形如 "Beef cows, 1929, 11362, Head"
    (r"([A-Z][a-zA-Z\s]+?),\s*(\d{4}),\s*([\d,]+),\s*(Head|Thousand|Million)", "CATEGORY_YEAR"),
    # 形如 "Beef cows: 11362"
    (r"([A-Z][a-zA-Z\s]+?):\s*([\d,]+)", "SIMPLE_KV"),
]


def _parse_nass_inventory_row(value: str) -> dict[str, Any] | None:
    """解析一行 NASS HTML 文本，返回 {category, year, head_count, unit} 或 None。"""
    if not value:
        return None
    # 去 HTML 标签
    txt = re.sub(r"<[^>]+>", " ", str(value))
    txt = re.sub(r"\s+", " ", txt).strip()
    for pat, kind in NASS_INV_PATTERNS:
        m = re.search(pat, txt)
        if m:
            if kind == "CATEGORY_YEAR":
                cat, yr, head, unit = m.groups()
            else:
                cat, head = m.groups()
                yr, unit = "2025", "Head"
            try:
                return {
                    "category": cat.strip(),
                    "year": int(yr),
                    "head_count": int(head.replace(",", "")),
                    "unit": unit,
                }
            except (ValueError, AttributeError):
                continue
    return None


@router.post("/refresh")
async def refresh_inventory(db: Session = Depends(get_db)) -> ApiResponse[dict[str, Any]]:
    """重新解析 usda_cattle_all_inventory，输出清理版到 usda_cattle_inventory_clean。

    数据流：
      usda_cattle_all_inventory (21 行 NASS HTML 表格)
        → 正则解析每行 value 字段
        → usda_cattle_inventory_clean (cat / year / head_count / unit)
    """
    try:
        # 读源表
        rows = db.execute(text("SELECT row_type, value FROM usda_cattle_all_inventory WHERE row_type = 'd'")).fetchall()
        if not rows:
            raise HTTPException(status_code=404, detail="usda_cattle_all_inventory 表无数据")

        # 解析 + 写入
        cleaned: list[dict[str, Any]] = []
        for r in rows:
            parsed = _parse_nass_inventory_row(r[1] or "")
            if parsed:
                cleaned.append(parsed)

        if not cleaned:
            return ApiResponse(success=False, data=None, error="无法解析任何 NASS 行")

        # 使用临时表 + 原子切换模式写入清理表
        db.execute(
            text(
                "CREATE TABLE IF NOT EXISTS usda_cattle_inventory_clean_new ("
                "  id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "  category TEXT NOT NULL,"
                "  year INTEGER NOT NULL,"
                "  head_count INTEGER NOT NULL,"
                "  unit TEXT NOT NULL"
                ")"
            )
        )
        # 清空新表（如果之前存在残留数据）
        db.execute(text("DELETE FROM usda_cattle_inventory_clean_new"))
        for r in cleaned:
            db.execute(
                text(
                    "INSERT INTO usda_cattle_inventory_clean_new (category, year, head_count, unit) "
                    "VALUES (:category, :year, :head_count, :unit)"
                ),
                r,
            )
        # 原子切换：删除旧表，重命名新表
        db.execute(text("DROP TABLE IF EXISTS usda_cattle_inventory_clean"))
        db.execute(text("ALTER TABLE usda_cattle_inventory_clean_new RENAME TO usda_cattle_inventory_clean"))
        db.commit()
        logger.info("Refreshed usda_cattle_inventory_clean with %d rows", len(cleaned))
        return ApiResponse(
            success=True,
            data={
                "rows": len(cleaned),
                "sample": cleaned[:5],
            },
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("refresh_inventory failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/clean")
async def get_clean_inventory(db: Session = Depends(get_db)) -> ApiResponse[dict[str, Any]]:
    """读 usda_cattle_inventory_clean 清理后的牛存栏数据。"""
    try:
        rows = db.execute(
            text(
                "SELECT category, year, head_count, unit FROM usda_cattle_inventory_clean "
                "ORDER BY year DESC, head_count DESC"
            )
        ).fetchall()
        return ApiResponse(
            success=True,
            data={
                "rows": [
                    {
                        "category": r[0],
                        "year": r[1],
                        "head_count": r[2],
                        "unit": r[3],
                    }
                    for r in rows
                ],
                "total": len(rows),
            },
        )
    except Exception as exc:
        logger.exception("get_clean_inventory failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc

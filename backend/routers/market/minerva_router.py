"""
Minerva-南美牛肉现货价格指数 Router

功能：
  - POST /import      上传 Excel 文件导入数据库
  - POST /refresh     从已配置路径一键刷新数据
  - GET  /data        获取全部数据
  - GET  /config      获取数据源配置
  - POST /config      更新数据源配置（Excel 路径）
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, Field

from backend.core.auth import get_current_user
from backend.db.engine import SessionLocal, engine

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["minerva-price"],
    dependencies=[Depends(get_current_user)],
)

# ── row_count 缓存（TTL 60s，写时失效） ───────────────────────────────────────
_COUNT_CACHE_TTL = 60.0
_count_cache: int | None = None
_count_cache_time: float = 0.0


def _invalidate_count_cache() -> None:
    """数据写入后调用，强制下次重新查表"""
    global _count_cache, _count_cache_time
    _count_cache = None
    _count_cache_time = 0.0

# ── 配置文件路径 ──────────────────────────────────────────────────────────────
_CONFIG_PATH = Path(__file__).resolve().parents[3] / "database" / "minerva_config.json"


def _load_config() -> dict:
    if _CONFIG_PATH.exists():
        try:
            return json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception as _exc:
            logger.exception("Suppressed error in minerva_router")
            pass
    return {"source_path": "", "data_version": 0}


def _save_config(cfg: dict) -> None:
    _CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    _CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


# ── 请求/响应模型 ──────────────────────────────────────────────────────────────


class MinervaConfigPayload(BaseModel):
    source_path: str = Field(default="", description="Excel 数据源文件路径")


class MinervaConfigResponse(BaseModel):
    source_path: str
    data_version: int
    row_count: int


class MinervaDataPoint(BaseModel):
    date: str
    index_value: float
    spot_price: float | None


# ── 内部：解析 Excel → DataFrame ──────────────────────────────────────────────


def _parse_excel(file_path_or_bytes) -> pd.DataFrame:
    """解析 Excel 文件，返回包含 date / index_value / spot_price 的 DataFrame"""
    df = pd.read_excel(file_path_or_bytes, engine="openpyxl", header=None)

    # 找到表头行（A列包含"日期"的行）
    header_row_idx = None
    for i, row in df.iterrows():
        val = str(row.iloc[0]) if pd.notna(row.iloc[0]) else ""
        if "日期" in val:
            header_row_idx = i
            break

    if header_row_idx is None:
        raise ValueError("未找到包含'日期'的表头行")

    # 跳过表头之前的内容，取前3列
    df = df.iloc[header_row_idx + 1 :, :3].reset_index(drop=True)
    df.columns = ["date", "index_value", "spot_price_raw"]

    # 日期列
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")

    # 指数值列
    df["index_value"] = pd.to_numeric(df["index_value"], errors="coerce")

    # 现货价格列：若为公式字符串则根据指数值计算，否则直接转换
    sample = str(df["spot_price_raw"].iloc[0]) if len(df) > 0 else ""
    if sample.startswith("="):
        # 公式 =B/100*53.83, 即 index_value / 100 * 53.83
        df["spot_price"] = df["index_value"] / 100 * 53.83
    else:
        df["spot_price"] = pd.to_numeric(df["spot_price_raw"], errors="coerce")

    df = df.dropna(subset=["date", "index_value"])
    return df[["date", "index_value", "spot_price"]]


# ── 内部：写入数据库 ──────────────────────────────────────────────────────────


def _save_to_db(df: pd.DataFrame) -> int:
    """将 DataFrame 写入 minerva_price_index 表（UPSERT），返回写入行数"""
    with SessionLocal() as db:
        try:
            # 确保表存在
            from backend.db.models.minerva_price_index import MinervaPriceIndex
        except ImportError:
            # 如果没有导入，手动创建表
            from backend.db.base import Base

            Base.metadata.create_all(bind=engine)

        count = 0
        for _, row in df.iterrows():
            existing = db.query(MinervaPriceIndex).filter(MinervaPriceIndex.date == row["date"]).first()
            if existing:
                existing.index_value = float(row["index_value"])
                existing.spot_price = float(row["spot_price"]) if pd.notna(row["spot_price"]) else None
            else:
                db.add(
                    MinervaPriceIndex(
                        date=row["date"],
                        index_value=float(row["index_value"]),
                        spot_price=float(row["spot_price"]) if pd.notna(row["spot_price"]) else None,
                    )
                )
            count += 1
        db.commit()
        _invalidate_count_cache()
        return count


# ── 端点 ────────────────────────────────────────────────────────────────────────


@router.post("/import")
async def import_excel(file: UploadFile = File(...)):
    """上传 Excel 文件并导入数据库"""
    try:
        content = await file.read()
        df = _parse_excel(content)
        count = _save_to_db(df)

        cfg = _load_config()
        cfg["data_version"] = cfg.get("data_version", 0) + 1
        _save_config(cfg)

        return {
            "data": {"row_count": count, "data_version": cfg["data_version"], "filename": file.filename},
            "error": None,
        }
    except Exception as e:
        logger.exception("导入 Minerva 数据失败")
        return {"data": None, "error": str(e)}


@router.post("/refresh")
async def refresh_data():
    """从已配置的数据源路径一键刷新数据"""
    try:
        cfg = _load_config()
        source_path = cfg.get("source_path", "")
        if not source_path:
            return {"data": None, "error": "请先配置数据源路径"}

        if not os.path.exists(source_path):
            return {"data": None, "error": f"数据源文件不存在: {source_path}"}

        df = _parse_excel(source_path)
        count = _save_to_db(df)

        cfg["data_version"] = cfg.get("data_version", 0) + 1
        _save_config(cfg)

        return {
            "data": {"row_count": count, "data_version": cfg["data_version"]},
            "error": None,
        }
    except Exception as e:
        logger.exception("刷新 Minerva 数据失败")
        return {"data": None, "error": str(e)}


@router.get("/data")
def get_data():
    """获取全部数据（按日期升序）"""
    try:
        from backend.db.models.minerva_price_index import MinervaPriceIndex

        with SessionLocal() as db:
            rows = (
                db.query(MinervaPriceIndex)
                .order_by(MinervaPriceIndex.date.asc())
                .limit(1000)
                .all()
            )
            data = [{"date": r.date, "index_value": r.index_value, "spot_price": r.spot_price} for r in rows]
            return {"data": data, "error": None}
    except Exception as e:
        logger.exception("获取 Minerva 数据失败")
        return {"data": [], "error": str(e)}


def _get_row_count(db) -> int:
    """带 TTL 缓存的 row_count 查询，写时自动失效"""
    global _count_cache, _count_cache_time
    now = time.monotonic()
    if _count_cache is not None and (now - _count_cache_time) < _COUNT_CACHE_TTL:
        return _count_cache
    from backend.db.models.minerva_price_index import MinervaPriceIndex

    _count_cache = db.query(MinervaPriceIndex).count()
    _count_cache_time = now
    return _count_cache


@router.get("/config")
def get_config():
    """获取数据源配置"""
    try:
        cfg = _load_config()

        with SessionLocal() as db:
            row_count = _get_row_count(db)

        return {
            "data": {
                "source_path": cfg.get("source_path", ""),
                "data_version": cfg.get("data_version", 0),
                "row_count": row_count,
            },
            "error": None,
        }
    except Exception as e:
        return {"data": None, "error": str(e)}


@router.post("/config")
def update_config(payload: MinervaConfigPayload):
    """更新数据源配置"""
    try:
        cfg = _load_config()
        cfg["source_path"] = payload.source_path
        _save_config(cfg)
        return {"data": {"source_path": payload.source_path}, "error": None}
    except Exception as e:
        return {"data": None, "error": str(e)}

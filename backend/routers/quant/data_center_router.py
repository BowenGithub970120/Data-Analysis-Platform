"""数据中心路由 — 数据源配置、数据预览、数据质量"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

router = APIRouter(prefix="/api/v1/datacenter", tags=["datacenter"])


# ── Pydantic models ──
class DataPreviewRequest(BaseModel):
    source_id: str
    table_name: str
    page: int = 1
    page_size: int = 50


# ── Endpoints ──

@router.get("/sources")
async def list_sources():
    """列出所有数据源状态"""
    # TODO: 接入真实的 datacenter 模块获取数据源状态
    sources = [
        {
            "id": "xtquant",
            "name": "XTQuant",
            "type": "xtquant",
            "status": "connected",
            "tableCount": 42,
            "lastSyncAt": "2026-07-06T08:00:00",
            "description": "迅投量化数据源（行情+财务）",
        },
        {
            "id": "akshare",
            "name": "AKShare",
            "type": "akshare",
            "status": "connected",
            "tableCount": 156,
            "lastSyncAt": "2026-07-06T07:30:00",
            "description": "开源金融数据接口（A股/期货/宏观）",
        },
        {
            "id": "tushare",
            "name": "TuShare",
            "type": "tushare",
            "status": "disconnected",
            "tableCount": 0,
            "lastSyncAt": None,
            "description": "TuShare Pro 数据接口（需要配置Token）",
        },
        {
            "id": "csv_local",
            "name": "本地CSV",
            "type": "csv",
            "status": "connected",
            "tableCount": 12,
            "lastSyncAt": "2026-07-05T18:00:00",
            "description": "本地导入的CSV数据文件",
        },
    ]
    return {"code": 0, "data": sources, "message": "ok"}


@router.get("/sources/{source_id}/tables")
async def list_tables(source_id: str):
    """列出数据源下的表"""
    tables_map = {
        "xtquant": ["stock_daily", "stock_minute", "index_daily", "futures_daily"],
        "akshare": [
            "stock_daily",
            "stock_minute",
            "index_daily",
            "futures_daily",
            "macro_data",
            "fund_flow",
        ],
        "csv_local": ["custom_data_1", "custom_data_2"],
    }
    tables = tables_map.get(source_id, [])
    return {"code": 0, "data": tables, "message": "ok"}


@router.post("/preview")
async def preview_data(req: DataPreviewRequest):
    """预览数据表内容"""
    # TODO: 接入真实数据查询
    mock_columns = [
        {"name": "date", "type": "datetime", "nullable": False},
        {"name": "open", "type": "float", "nullable": False},
        {"name": "high", "type": "float", "nullable": False},
        {"name": "low", "type": "float", "nullable": False},
        {"name": "close", "type": "float", "nullable": False},
        {"name": "volume", "type": "int", "nullable": True},
        {"name": "amount", "type": "float", "nullable": True},
    ]
    mock_rows = [
        {
            "date": "2026-07-01",
            "open": 10.5,
            "high": 11.2,
            "low": 10.3,
            "close": 11.0,
            "volume": 1000000,
            "amount": 10800000,
        },
        {
            "date": "2026-07-02",
            "open": 11.1,
            "high": 11.5,
            "low": 10.9,
            "close": 11.3,
            "volume": 1200000,
            "amount": 13200000,
        },
    ]
    return {
        "code": 0,
        "data": {
            "columns": mock_columns,
            "rows": mock_rows,
            "total": 1000,
            "page": req.page,
            "page_size": req.page_size,
        },
        "message": "ok",
    }


@router.get("/quality/{source_id}/{table_name}")
async def get_quality(source_id: str, table_name: str):
    """获取数据质量报告"""
    # TODO: 接入真实质量检查
    return {
        "code": 0,
        "data": {
            "source_id": source_id,
            "table_name": table_name,
            "completeness": 98.5,
            "freshness": {
                "last_update": "2026-07-06T08:00:00",
                "staleness_minutes": 15,
            },
            "null_columns": [
                {"column": "volume", "null_count": 120, "null_ratio": 0.012},
                {"column": "amount", "null_count": 85, "null_ratio": 0.008},
            ],
            "outlier_columns": [
                {"column": "close", "outlier_count": 3},
            ],
            "duplicate_rows": 0,
            "overall_score": 92,
        },
        "message": "ok",
    }


@router.post("/sources/{source_id}/sync")
async def sync_source(source_id: str):
    """触发数据源同步"""
    return {
        "code": 0,
        "data": {
            "task_id": f"sync-{source_id}-{int(datetime.now().timestamp())}"
        },
        "message": "同步任务已提交",
    }

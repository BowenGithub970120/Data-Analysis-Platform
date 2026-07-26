"""
基础数据 API — 仅保留参数校验 → 调用 service → 返回结果

业务逻辑已移至 backend.src.apps.market_data.infrastructure.system.base_data_service
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from backend.core.auth import get_current_user
from backend.src.apps.market_data.infrastructure.system.base_data_service import (
    GENERIC_TABLE_CONFIG,
    build_generic_records,
    get_bank_fee_info,
    get_country_by_name,
    get_customer_penalty_rate,
    get_db_connection,
    get_stats,
    get_table_columns,
    safe_table_name,
    table_exists,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/base-data", tags=["基础数据"], dependencies=[Depends(get_current_user)])


# ── Pydantic 模型 ──────────────────────────────────────────────────────────


class SaveItemRequest(BaseModel):
    """通用保存项请求"""

    table: str
    data: dict


class DeleteItemRequest(BaseModel):
    """通用删除项请求"""

    table: str
    id: int | str


class CreateTabRequest(BaseModel):
    """创建 Tab（基础数据分类）"""

    key: str
    label: str
    table: str
    order_by: str | None = None


class DeleteTabRequest(BaseModel):
    """删除 Tab"""

    key: str


# 静态路由必须放在通用参数路由 /{data_key} 之前！
# ───────────────────────────────────────────────────────────────────────────


@router.get("/stats")
async def get_base_data_stats():
    """返回基础数据各表数量统计。"""
    return {"data": get_stats()}


@router.post("/save-item")
async def save_base_data_item(request: SaveItemRequest):
    """通用基础数据保存（新增/更新）。"""
    config = GENERIC_TABLE_CONFIG.get(request.table)
    if not config:
        raise HTTPException(status_code=400, detail=f"未配置的基础数据类型: {request.table}")
    table_name = config["table"]
    safe_table = safe_table_name(table_name)
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if not table_exists(cursor, table_name):
            raise HTTPException(status_code=404, detail=f"基础数据表不存在: {table_name}")
        data = request.data

        # 列名白名单校验：只允许表中实际存在的列名
        valid_columns = set(get_table_columns(cursor, table_name))
        data_columns = set(data.keys())
        invalid_columns = data_columns - valid_columns
        if invalid_columns:
            raise HTTPException(
                status_code=400,
                detail=f"无效的列名: {', '.join(sorted(invalid_columns))}。"
                       f"允许的列名: {', '.join(sorted(valid_columns))}",
            )

        if "id" in data and data["id"]:
            # 更新
            set_clause = ", ".join([f'"{k}" = ?' for k in data.keys() if k != "id"])
            values = [data[k] for k in data.keys() if k != "id"]
            values.append(data["id"])
            cursor.execute(f"UPDATE {safe_table} SET {set_clause} WHERE id = ?", values)
        else:
            # 新增
            cols = ", ".join([f'"{k}"' for k in data.keys() if k != "id"])
            placeholders = ", ".join(["?"] * len([k for k in data.keys() if k != "id"]))
            values = [data[k] for k in data.keys() if k != "id"]
            cursor.execute(f"INSERT INTO {safe_table} ({cols}) VALUES ({placeholders})", values)
        conn.commit()
        return {"success": True, "message": "保存成功"}
    except Exception as e:
        conn.rollback()
        logger.error(f"保存基础数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"保存失败: {e}")  # noqa: B904
    finally:
        conn.close()


@router.post("/delete")
async def delete_base_data_item(request: DeleteItemRequest):
    """通用基础数据删除。"""
    config = GENERIC_TABLE_CONFIG.get(request.table)
    if not config:
        raise HTTPException(status_code=400, detail=f"未配置的基础数据类型: {request.table}")
    table_name = config["table"]
    safe_table = safe_table_name(table_name)
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if not table_exists(cursor, table_name):
            raise HTTPException(status_code=404, detail=f"基础数据表不存在: {table_name}")
        cursor.execute(f"DELETE FROM {safe_table} WHERE id = ?", (request.id,))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="记录不存在")
        return {"success": True, "message": "删除成功"}
    except HTTPException:
        raise
    except Exception as e:
        conn.rollback()
        logger.error(f"删除基础数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除失败: {e}")  # noqa: B904
    finally:
        conn.close()


@router.post("/create-tab")
async def create_base_data_tab(request: CreateTabRequest):
    """创建基础数据 Tab（注册新分类到 GENERIC_TABLE_CONFIG）。"""
    if request.key in GENERIC_TABLE_CONFIG:
        raise HTTPException(status_code=409, detail=f"Tab '{request.key}' 已存在")
    GENERIC_TABLE_CONFIG[request.key] = {
        "table": request.table,
        "order_by": request.order_by,
    }
    return {"success": True, "message": f"Tab '{request.key}' 创建成功", "config": GENERIC_TABLE_CONFIG[request.key]}


@router.post("/delete-tab")
async def delete_base_data_tab(request: DeleteTabRequest):
    """删除基础数据 Tab（从 GENERIC_TABLE_CONFIG 移除分类）。"""
    if request.key not in GENERIC_TABLE_CONFIG:
        raise HTTPException(status_code=404, detail=f"Tab '{request.key}' 不存在")
    removed = GENERIC_TABLE_CONFIG.pop(request.key)
    return {"success": True, "message": f"Tab '{request.key}' 已删除", "removed_config": removed}


@router.get("/countries/{country_name}")
async def get_country_by_name_endpoint(country_name: str):
    """根据国家名称获取国家信息（含默认付款天数）"""
    try:
        result = get_country_by_name(country_name)
        if not result:
            raise HTTPException(status_code=404, detail="国家不存在")
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取国家信息失败: {e}")
        raise HTTPException(status_code=500, detail="获取国家信息失败")  # noqa: B904


@router.get("/payment-banks/{bank_name}")
async def get_bank_fee_info_endpoint(bank_name: str):
    """根据银行名称获取费率信息"""
    try:
        return get_bank_fee_info(bank_name)
    except Exception as e:
        logger.error(f"[FAIL] 获取银行费率失败: {e}")
        raise HTTPException(status_code=500, detail="获取银行费率失败")  # noqa: B904


@router.get("/customers/{customer_name}")
async def get_customer_penalty_rate_endpoint(customer_name: str):
    """根据客户名称获取违约费率"""
    try:
        return get_customer_penalty_rate(customer_name)
    except Exception as e:
        logger.error(f"[FAIL] 获取客户违约费率失败: {e}")
        raise HTTPException(status_code=500, detail="获取客户违约费率失败")  # noqa: B904


# ───────────────────────────────────────────────────────────────────────────
# 通用参数路由（必须在所有静态路由之后）
# ───────────────────────────────────────────────────────────────────────────


@router.get("/{data_key}")
async def get_base_data_list(
    data_key: str, current: int = Query(1, ge=1), size: int = Query(20, ge=1, le=500), search: str | None = Query(None)
):
    """通用基础数据列表接口，兼容数据中心各 tab。"""
    config = GENERIC_TABLE_CONFIG.get(data_key)
    if not config:
        raise HTTPException(status_code=404, detail=f"未配置的基础数据类型: {data_key}")
    offset = (current - 1) * size
    return build_generic_records(config["table"], config.get("order_by"), search, size, offset)

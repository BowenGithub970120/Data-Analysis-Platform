"""
日志查看路由（与 logs_router.py 互补）
从 main.py 拆出，业务逻辑委托给 backend.src.shared.core.logs (logs_manager)
注：logs_router.py 管理 /api/operation-logs 等管理类端点，
    本文件管理 /api/logs/* 查询类端点
"""

from fastapi import APIRouter, Depends, Query

from backend.src.shared.core.auth import get_current_super_user, get_current_user
from backend.src.shared.core.logs import (
    clean_old_logs,
    get_api_access_logs,
    get_error_logs,
    get_log_statistics,
    get_operation_logs,
    get_system_monitor_logs,
)
from backend.src.shared.core.safe_api import safe_api_call

router = APIRouter(dependencies=[Depends(get_current_user)])


@router.get("/system-monitor")
async def api_get_system_monitor_logs(
    start_time: str | None = Query(None), end_time: str | None = Query(None), limit: int = Query(100)
):
    return safe_api_call(
        lambda: {"data": get_system_monitor_logs(start_time, end_time, limit), "error": None, "message": "success"},
        error_msg="获取系统监控日志失败",
    )


@router.get("/api-access")
async def api_get_api_access_logs(
    start_time: str | None = Query(None),
    end_time: str | None = Query(None),
    user_id: str | None = Query(None),
    method: str | None = Query(None),
    path: str | None = Query(None),
    status_code: int | None = Query(None),
    limit: int = Query(100),
):
    return safe_api_call(
        lambda: {
            "data": get_api_access_logs(start_time, end_time, user_id, method, path, status_code, limit),
            "error": None,
            "message": "success",
        },
        error_msg="获取API访问日志失败",
    )


@router.get("/operations")
async def api_get_operation_logs(
    start_time: str | None = Query(None),
    end_time: str | None = Query(None),
    user_id: str | None = Query(None),
    operation_type: str | None = Query(None),
    operation_module: str | None = Query(None),
    limit: int = Query(100),
):
    return safe_api_call(
        lambda: {
            "data": get_operation_logs(start_time, end_time, user_id, operation_type, operation_module, limit),
            "error": None,
            "message": "success",
        },
        error_msg="获取操作日志失败",
    )


@router.get("/errors")
async def api_get_error_logs(
    start_time: str | None = Query(None),
    end_time: str | None = Query(None),
    level: str | None = Query(None),
    module: str | None = Query(None),
    limit: int = Query(100),
):
    return safe_api_call(
        lambda: {
            "data": get_error_logs(start_time, end_time, level, module, limit),
            "error": None,
            "message": "success",
        },
        error_msg="获取错误日志失败",
    )


@router.get("/statistics")
async def api_get_log_statistics(days: int = Query(7)):
    return safe_api_call(
        lambda: {"data": get_log_statistics(days), "error": None, "message": "success"}, error_msg="获取日志统计失败"
    )


@router.post("/clean")
async def api_clean_old_logs(days: int = Query(30), _user=Depends(get_current_super_user)):
    """清理历史日志 —— 仅超级管理员可操作"""

    def _clean():
        result = clean_old_logs(days)
        return {"data": result, "error": None, "message": f"已清理 {result['total']} 条日志"}

    return safe_api_call(_clean, error_msg="清理历史日志失败")

"""C8：失败作业只读查询端点（人工重放决策用）。

本模块只暴露**只读**的失败作业列表。重放动作走 CLI（scripts/jobs_admin.py，
带 operator 留痕），不在此处提供写接口，避免误触发重放。

鉴权：复用 system 域的 get_current_user（与 dict_router/cache 同标准）。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.jobs import store

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/system/jobs",
    tags=["jobs"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/failed")
def list_failed_jobs(
    limit: int = Query(100, ge=1, le=1000, description="返回条数上限"),
    offset: int = Query(0, ge=0, description="偏移量"),
):
    """只读列出 ``failed`` 状态作业（按最近失败时间倒序）。

    纯 SELECT，不触碰队列、不触发任何副作用。用于运维查看与重放决策；
    实际重放请调用 ``scripts/jobs_admin.py replay``（带操作留痕）。
    """
    rows = store.list_failed(limit=limit, offset=offset)
    return {
        "total": len(rows),
        "items": [
            {
                "id": j.id,
                "job_type": j.job_type,
                "idempotency_key": j.idempotency_key,
                "attempts": j.attempts,
                "max_attempts": j.max_attempts,
                "error": j.error,
                "replay_count": j.replay_count,
                "updated_at": j.updated_at,
            }
            for j in rows
        ],
    }

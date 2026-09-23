"""
回测对比 API 路由。

支持多组回测结果的对比分析，包括指标/资金曲线/交易记录/回撤 4 维度。
数据持久化到 SQLite quant_backtest_comparisons 表。

融合来源：backtrader_web-master/src/backend/app/api/comparison.py (420行, 11端点)
"""

import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.src.apps.backtest.infrastructure.comparison_repository import get_comparison_repository
from backend.src.db import get_db
from backend.src.db.models.comparison import Comparison as ComparisonModel
from backend.src.shared.core.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/comparison",
    tags=["comparison"],
    dependencies=[Depends(get_current_user)],
)

# ── ID 序列号（in-memory 单调递增，用于生成 cmp-XXXXXX 标识）──────────────────
_cmp_id_seq: int = 0


def _next_id() -> str:
    """生成下一个对比任务 ID（cmp-XXXXXX，6 位零填充）"""
    global _cmp_id_seq
    _cmp_id_seq += 1
    return f"cmp-{_cmp_id_seq:06d}"


# ── Pydantic Schemas ──────────────────────────────────────────────────────────


class ComparisonCreate(BaseModel):
    """创建对比请求"""

    name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    backtest_task_ids: list[str] = Field(default_factory=list)
    comparison_type: str = "metrics"  # metrics | full


class ComparisonUpdate(BaseModel):
    """更新对比请求"""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    backtest_task_ids: list[str] | None = None
    is_favorite: bool | None = None


class ComparisonItem(BaseModel):
    """对比记录（前端兼容格式）"""

    id: str
    name: str
    description: str
    backtest_task_ids: list[str]
    comparison_type: str
    is_public: bool
    is_favorite: bool
    user_id: str
    comparison_data: dict
    created_at: str
    updated_at: str


class ComparisonListResponse(BaseModel):
    total: int
    items: list[ComparisonItem]


# ── 辅助函数 ──────────────────────────────────────────────────────────────────


def _orm_to_item(cmp: ComparisonModel) -> ComparisonItem:
    """将 ORM 对象转换为前端响应格式。"""
    return ComparisonItem(
        id=cmp.id,
        name=cmp.name,
        description=cmp.description or "",
        backtest_task_ids=cmp.backtest_task_ids,
        comparison_type=cmp.comparison_type,
        is_public=cmp.is_public,
        is_favorite=cmp.is_favorite,
        user_id=cmp.user_id,
        comparison_data=cmp.comparison_data,
        created_at=cmp.created_at,
        updated_at=cmp.updated_at,
    )


def _get_user_id(user: dict[str, Any]) -> str:
    """从认证 payload 中提取用户 ID。"""
    return user.get("sub", "unknown")


# ── CRUD 端点 ──────────────────────────────────────────────────────────────────


@router.post("/", response_model=ComparisonItem, summary="创建回测对比")
def create_comparison(
    req: ComparisonCreate,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(get_current_user),
):
    """创建新的回测对比任务（持久化到数据库）。

    修复 (2026-07-05 Archi 修复批次 #1)：
      写操作下沉到 ``ComparisonRepository.create``，路由层只做参数
      解析和 ID 生成。
    """
    user_id = _get_user_id(user)
    repo = get_comparison_repository()
    cmp = repo.create(
        db,
        comparison_id=_generate_comparison_id(),
        user_id=user_id,
        name=req.name,
        description=req.description,
        backtest_task_ids=req.backtest_task_ids,
        comparison_type=req.comparison_type,
    )

    logger.info("Comparison created: id=%s user=%s name=%s", cmp.id, user_id, req.name)
    return _orm_to_item(cmp)


@router.get("/", response_model=ComparisonListResponse, summary="列表查询")
def list_comparisons(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(get_current_user),
):
    """分页获取当前用户的对比列表。

    修复 (2026-07-05)：查询逻辑下沉到 ``ComparisonRepository.list_for_user``。
    """
    user_id = _get_user_id(user)
    repo = get_comparison_repository()
    items, total = repo.list_for_user(db, user_id, limit=limit, offset=offset)

    return ComparisonListResponse(
        total=total,
        items=[_orm_to_item(c) for c in items],
    )


@router.get("/{comparison_id}", response_model=ComparisonItem, summary="对比详情")
def get_comparison(
    comparison_id: str,
    db: Session = Depends(get_db),
):
    """获取单个对比详情。

    修复 (2026-07-05)：通过 ``ComparisonRepository.get_by_id`` 查询。
    """
    repo = get_comparison_repository()
    cmp = repo.get_by_id(db, comparison_id)
    if not cmp:
        raise HTTPException(status_code=404, detail="Comparison not found")
    return _orm_to_item(cmp)


@router.put("/{comparison_id}", response_model=ComparisonItem, summary="更新对比")
def update_comparison(
    comparison_id: str,
    req: ComparisonUpdate,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(get_current_user),
):
    """更新对比元信息（仅允许修改自己的对比）。

    修复 (2026-07-05)：写操作下沉到 ``ComparisonRepository.update``。
    """
    repo = get_comparison_repository()
    cmp = repo.get_by_id(db, comparison_id)
    if not cmp:
        raise HTTPException(status_code=404, detail="Comparison not found")

    user_id = _get_user_id(user)
    if cmp.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to update this comparison")

    update_data = req.model_dump(exclude_none=True)
    cmp = repo.update(
        db,
        cmp,
        name=update_data.get("name"),
        description=update_data.get("description"),
        backtest_task_ids=update_data.get("backtest_task_ids"),
        is_favorite=update_data.get("is_favorite"),
    )
    return _orm_to_item(cmp)


@router.delete("/{comparison_id}", summary="删除对比")
def delete_comparison(
    comparison_id: str,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(get_current_user),
):
    """删除对比（仅允许删除自己的对比）。

    修复 (2026-07-05)：删除操作下沉到 ``ComparisonRepository.delete``。
    """
    repo = get_comparison_repository()
    cmp = repo.get_by_id(db, comparison_id)
    if not cmp:
        raise HTTPException(status_code=404, detail="Comparison not found")

    user_id = _get_user_id(user)
    if cmp.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this comparison")

    repo.delete(db, cmp)

    return {"message": "Comparison deleted successfully"}


@router.post("/{comparison_id}/toggle-favorite", summary="切换收藏状态")
def toggle_favorite(
    comparison_id: str,
    db: Session = Depends(get_db),
):
    """切换收藏。

    修复 (2026-07-05)：走 ``ComparisonRepository.toggle_favorite``。
    """
    repo = get_comparison_repository()
    cmp = repo.get_by_id(db, comparison_id)
    if not cmp:
        raise HTTPException(status_code=404, detail="Comparison not found")
    cmp = repo.toggle_favorite(db, cmp)

    return {"comparison_id": comparison_id, "is_favorite": cmp.is_favorite}


# ── 对比数据端点（4 维度）───────────────────────────────────────────────────────


@router.get("/{comparison_id}/metrics", summary="指标对比数据")
def get_metrics_comparison(
    comparison_id: str,
    db: Session = Depends(get_db),
):
    """返回多策略绩效指标对比表格。"""
    repo = get_comparison_repository()
    cmp = repo.get_by_id(db, comparison_id)
    if not cmp:
        raise HTTPException(status_code=404, detail="Comparison not found")

    cd = cmp.comparison_data
    return {
        "comparison_id": comparison_id,
        "metrics_comparison": cd.get("metrics_comparison", {}),
    }


@router.get("/{comparison_id}/equity", summary="资金曲线对比")
def get_equity_comparison(
    comparison_id: str,
    db: Session = Depends(get_db),
):
    """返回多策略资金曲线叠加数据（ECharts 格式）。"""
    repo = get_comparison_repository()
    cmp = repo.get_by_id(db, comparison_id)
    if not cmp:
        raise HTTPException(status_code=404, detail="Comparison not found")

    cd = cmp.comparison_data
    return {
        "comparison_id": comparison_id,
        "equity_comparison": cd.get("equity_comparison", {}),
    }


@router.get("/{comparison_id}/trades", summary="交易记录对比")
def get_trades_comparison(
    comparison_id: str,
    db: Session = Depends(get_db),
):
    """返回多策略交易统计对比。"""
    repo = get_comparison_repository()
    cmp = repo.get_by_id(db, comparison_id)
    if not cmp:
        raise HTTPException(status_code=404, detail="Comparison not found")

    cd = cmp.comparison_data
    return {
        "comparison_id": comparison_id,
        "trades_comparison": cd.get("trades_comparison", {}),
    }


@router.get("/{comparison_id}/drawdown", summary="回撤曲线对比")
def get_drawdown_comparison(
    comparison_id: str,
    db: Session = Depends(get_db),
):
    """返回多策略回撤曲线叠加数据。"""
    repo = get_comparison_repository()
    cmp = repo.get_by_id(db, comparison_id)
    if not cmp:
        raise HTTPException(status_code=404, detail="Comparison not found")

    cd = cmp.comparison_data
    return {
        "comparison_id": comparison_id,
        "drawdown_comparison": cd.get("drawdown_comparison", {}),
    }


@router.put(
    "/{comparison_id}/sync-data",
    summary="同步对比数据（从关联的回测结果拉取）",
)
def sync_comparison_data(
    comparison_id: str,
    body: dict | None = None,
    db: Session = Depends(get_db),
):
    """
    手动触发对比数据同步。
    前端可传入已计算好的 4 维度数据写入 comparison_data。

    修复 (2026-07-05)：走 ``ComparisonRepository.sync_comparison_data``。
    """
    repo = get_comparison_repository()
    cmp = repo.get_by_id(db, comparison_id)
    if not cmp:
        raise HTTPException(status_code=404, detail="Comparison not found")

    repo.sync_comparison_data(db, cmp, body or {})

    return {"message": "Comparison data synced", "comparison_id": comparison_id}


# ── ID 生成 ────────────────────────────────────────────────────────────────────


_id_seq = 0


def _generate_comparison_id() -> str:
    """生成唯一对比 ID（基于时间戳 + 自增序号，避免碰撞）。"""
    global _id_seq
    _id_seq += 1
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"cmp-{ts}-{_id_seq:04d}"

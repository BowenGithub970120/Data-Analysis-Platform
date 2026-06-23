"""
回测对比 API 路由。

支持多组回测结果的对比分析，包括指标/资金曲线/交易记录/回撤 4 维度。
数据持久化到 SQLite quant_backtest_comparisons 表。

融合来源：backtrader_web-master/src/backend/app/api/comparison.py (420行, 11端点)
"""

import json
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.core.auth import get_current_user
from backend.db import get_db
from backend.db.models.comparison import Comparison as ComparisonModel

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
    """创建新的回测对比任务（持久化到数据库）。"""
    user_id = _get_user_id(user)
    now = datetime.now(timezone.utc).isoformat()

    cmp = ComparisonModel(
        id=_generate_comparison_id(),
        user_id=user_id,
        name=req.name,
        description=req.description,
        comparison_type=req.comparison_type,
        is_public=False,
        is_favorite=False,
        created_at=now,
        updated_at=now,
    )
    cmp.backtest_task_ids = req.backtest_task_ids

    db.add(cmp)
    db.commit()
    db.refresh(cmp)

    logger.info("Comparison created: id=%s user=%s name=%s", cmp.id, user_id, req.name)
    return _orm_to_item(cmp)


@router.get("/", response_model=ComparisonListResponse, summary="列表查询")
def list_comparisons(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(get_current_user),
):
    """分页获取当前用户的对比列表。"""
    user_id = _get_user_id(user)

    query = db.query(ComparisonModel).filter(ComparisonModel.user_id == user_id)
    total = query.count()
    items = query.order_by(ComparisonModel.created_at.desc()).offset(offset).limit(limit).all()

    return ComparisonListResponse(
        total=total,
        items=[_orm_to_item(c) for c in items],
    )


@router.get("/{comparison_id}", response_model=ComparisonItem, summary="对比详情")
def get_comparison(
    comparison_id: str,
    db: Session = Depends(get_db),
):
    """获取单个对比详情。"""
    cmp = db.query(ComparisonModel).filter(ComparisonModel.id == comparison_id).first()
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
    """更新对比元信息（仅允许修改自己的对比）。"""
    cmp = db.query(ComparisonModel).filter(ComparisonModel.id == comparison_id).first()
    if not cmp:
        raise HTTPException(status_code=404, detail="Comparison not found")

    user_id = _get_user_id(user)
    if cmp.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to update this comparison")

    update_data = req.model_dump(exclude_none=True)
    if "name" in update_data:
        cmp.name = update_data["name"]
    if "description" in update_data:
        cmp.description = update_data["description"]
    if "backtest_task_ids" in update_data:
        cmp.backtest_task_ids = update_data["backtest_task_ids"]
    if "is_favorite" in update_data:
        cmp.is_favorite = update_data["is_favorite"]

    cmp.updated_at = datetime.now(timezone.utc).isoformat()
    db.commit()
    db.refresh(cmp)

    return _orm_to_item(cmp)


@router.delete("/{comparison_id}", summary="删除对比")
def delete_comparison(
    comparison_id: str,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(get_current_user),
):
    """删除对比（仅允许删除自己的对比）。"""
    cmp = db.query(ComparisonModel).filter(ComparisonModel.id == comparison_id).first()
    if not cmp:
        raise HTTPException(status_code=404, detail="Comparison not found")

    user_id = _get_user_id(user)
    if cmp.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this comparison")

    db.delete(cmp)
    db.commit()

    return {"message": "Comparison deleted successfully"}


@router.post("/{comparison_id}/toggle-favorite", summary="切换收藏状态")
def toggle_favorite(
    comparison_id: str,
    db: Session = Depends(get_db),
):
    """切换收藏。"""
    cmp = db.query(ComparisonModel).filter(ComparisonModel.id == comparison_id).first()
    if not cmp:
        raise HTTPException(status_code=404, detail="Comparison not found")
    cmp.is_favorite = not cmp.is_favorite
    cmp.updated_at = datetime.now(timezone.utc).isoformat()
    db.commit()
    db.refresh(cmp)

    return {"comparison_id": comparison_id, "is_favorite": cmp.is_favorite}


# ── 对比数据端点（4 维度）───────────────────────────────────────────────────────


@router.get("/{comparison_id}/metrics", summary="指标对比数据")
def get_metrics_comparison(
    comparison_id: str,
    db: Session = Depends(get_db),
):
    """返回多策略绩效指标对比表格。"""
    cmp = db.query(ComparisonModel).filter(ComparisonModel.id == comparison_id).first()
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
    cmp = db.query(ComparisonModel).filter(ComparisonModel.id == comparison_id).first()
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
    cmp = db.query(ComparisonModel).filter(ComparisonModel.id == comparison_id).first()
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
    cmp = db.query(ComparisonModel).filter(ComparisonModel.id == comparison_id).first()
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
    """
    cmp = db.query(ComparisonModel).filter(ComparisonModel.id == comparison_id).first()
    if not cmp:
        raise HTTPException(status_code=404, detail="Comparison not found")

    data = body or {}
    if "metrics_comparison" in data:
        cmp.metrics_comparison_json = json.dumps(data["metrics_comparison"], ensure_ascii=False)
    if "equity_comparison" in data:
        cmp.equity_comparison_json = json.dumps(data["equity_comparison"], ensure_ascii=False)
    if "trades_comparison" in data:
        cmp.trades_comparison_json = json.dumps(data["trades_comparison"], ensure_ascii=False)
    if "drawdown_comparison" in data:
        cmp.drawdown_comparison_json = json.dumps(data["drawdown_comparison"], ensure_ascii=False)

    cmp.updated_at = datetime.now(timezone.utc).isoformat()
    db.commit()

    return {"message": "Comparison data synced", "comparison_id": comparison_id}


# ── ID 生成 ────────────────────────────────────────────────────────────────────


_id_seq = 0


def _generate_comparison_id() -> str:
    """生成唯一对比 ID（基于时间戳 + 自增序号，避免碰撞）。"""
    global _id_seq
    _id_seq += 1
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"cmp-{ts}-{_id_seq:04d}"

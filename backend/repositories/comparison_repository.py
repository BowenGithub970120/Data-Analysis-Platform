"""
回测对比 Repository
====================

修复说明 (Archi 修复批次 #1, 2026-07-05)：
  原 ``comparison_router`` 路由层直接调用 ``db.query(ComparisonModel)``
  11 个端点全在路由内做 CRUD，违反 ADR-004 Repository 层规范。本文件
  提供最小可用的 Repository 抽象，把所有 ``quant_backtest_comparisons``
  表的读写操作集中到一处。

设计原则：
  - 最小可用版：只覆盖路由层当前用到的 query / mutation
  - 不引入 UnitOfWork 模式（后续批次再议）
  - ORM 便捷属性（``backtest_task_ids``、``comparison_data`` 等）保留
    在 ORM model，Repository 仅负责数据访问
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.db.models.comparison import Comparison

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    """统一 UTC ISO 时间戳（与 ``backend.core.helpers.utc_now_iso`` 一致）。"""
    return datetime.now(timezone.utc).isoformat()


class ComparisonRepository:
    """Comparison 数据访问层（最小可用版）。"""

    # ── Query ─────────────────────────────────────────────

    def get_by_id(self, db: Session, comparison_id: str) -> Comparison | None:
        """根据 ID 获取单条记录。"""
        return db.query(Comparison).filter(Comparison.id == comparison_id).first()

    def list_for_user(
        self,
        db: Session,
        user_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Comparison], int]:
        """列出用户的对比任务（按 created_at 倒序）。"""
        query = db.query(Comparison).filter(Comparison.user_id == user_id)
        total = query.count()
        items = (
            query.order_by(Comparison.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return items, total

    # ── Mutation ──────────────────────────────────────────

    def create(
        self,
        db: Session,
        *,
        comparison_id: str,
        user_id: str,
        name: str,
        description: str = "",
        backtest_task_ids: list[str] | None = None,
        comparison_type: str = "metrics",
    ) -> Comparison:
        """创建一条对比记录（默认 is_public=False, is_favorite=False）。"""
        now = _utc_now_iso()
        cmp = Comparison(
            id=comparison_id,
            user_id=user_id,
            name=name,
            description=description,
            comparison_type=comparison_type,
            is_public=False,
            is_favorite=False,
            created_at=now,
            updated_at=now,
        )
        # backtest_task_ids 走 ORM setter（自动 JSON 序列化）
        cmp.backtest_task_ids = backtest_task_ids or []
        db.add(cmp)
        db.commit()
        db.refresh(cmp)
        return cmp

    def update(
        self,
        db: Session,
        cmp: Comparison,
        *,
        name: str | None = None,
        description: str | None = None,
        backtest_task_ids: list[str] | None = None,
        is_favorite: bool | None = None,
    ) -> Comparison:
        """局部更新对比元信息（不传则不改）。"""
        if name is not None:
            cmp.name = name
        if description is not None:
            cmp.description = description
        if backtest_task_ids is not None:
            cmp.backtest_task_ids = backtest_task_ids
        if is_favorite is not None:
            cmp.is_favorite = is_favorite
        cmp.updated_at = _utc_now_iso()
        db.commit()
        db.refresh(cmp)
        return cmp

    def delete(self, db: Session, cmp: Comparison) -> None:
        """硬删除。"""
        db.delete(cmp)
        db.commit()

    def toggle_favorite(self, db: Session, cmp: Comparison) -> Comparison:
        """翻转收藏状态。"""
        cmp.is_favorite = not bool(cmp.is_favorite)
        cmp.updated_at = _utc_now_iso()
        db.commit()
        db.refresh(cmp)
        return cmp

    def sync_comparison_data(
        self,
        db: Session,
        cmp: Comparison,
        payload: dict,
    ) -> Comparison:
        """同步 4 维度对比数据（仅更新 payload 中提供的 key）。

        Args:
            payload: 形如 ``{"metrics_comparison": {...}, ...}``，
                key 必须是 metrics_comparison / equity_comparison /
                trades_comparison / drawdown_comparison 之一。
        """
        for key, col in (
            ("metrics_comparison", "metrics_comparison_json"),
            ("equity_comparison", "equity_comparison_json"),
            ("trades_comparison", "trades_comparison_json"),
            ("drawdown_comparison", "drawdown_comparison_json"),
        ):
            if key in payload:
                setattr(cmp, col, json.dumps(payload[key], ensure_ascii=False))
        cmp.updated_at = _utc_now_iso()
        db.commit()
        return cmp


# ── 单例获取 ────────────────────────────────────────────────────


def get_comparison_repository() -> ComparisonRepository:
    """获取 ComparisonRepository 单例（无状态）。"""
    return ComparisonRepository()

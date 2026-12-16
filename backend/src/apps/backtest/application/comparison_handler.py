"""Comparison application handler —— 封装 ComparisonRepository 的所有 CRUD。

API 层只依赖此 handler，不需要知道 sqlalchemy.orm.Session / ORM Model / infrastructure.repository。
"""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..infrastructure.comparison_repository import ComparisonRepository


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# 模块级单调递增序号（与原 router 行为保持一致）
_id_seq: int = 0


def _generate_comparison_id() -> str:
    """生成唯一对比 ID（基于时间戳 + 自增序号，避免碰撞）。"""
    global _id_seq
    _id_seq += 1
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"cmp-{ts}-{_id_seq:04d}"


class ComparisonHandler:
    """回测对比 application handler。"""

    def __init__(self, repository: ComparisonRepository, db: Session):
        self._repository = repository
        self._db = db

    # ── Query ─────────────────────────────────────────────

    def get_by_id(self, comparison_id: str):
        return self._repository.get_by_id(self._db, comparison_id)

    def list_for_user(self, user_id: str, limit: int = 20, offset: int = 0):
        return self._repository.list_for_user(self._db, user_id, limit=limit, offset=offset)

    # ── Mutation ──────────────────────────────────────────

    def create(
        self,
        *,
        user_id: str,
        name: str,
        description: str = "",
        backtest_task_ids: list[str] | None = None,
        comparison_type: str = "metrics",
    ):
        return self._repository.create(
            self._db,
            comparison_id=_generate_comparison_id(),
            user_id=user_id,
            name=name,
            description=description,
            backtest_task_ids=backtest_task_ids,
            comparison_type=comparison_type,
        )

    def update(
        self,
        cmp,
        *,
        name: str | None = None,
        description: str | None = None,
        backtest_task_ids: list[str] | None = None,
        is_favorite: bool | None = None,
    ):
        return self._repository.update(
            self._db,
            cmp,
            name=name,
            description=description,
            backtest_task_ids=backtest_task_ids,
            is_favorite=is_favorite,
        )

    def delete(self, cmp) -> None:
        self._repository.delete(self._db, cmp)

    def toggle_favorite(self, cmp):
        return self._repository.toggle_favorite(self._db, cmp)

    def sync_comparison_data(self, cmp, payload: dict):
        return self._repository.sync_comparison_data(self._db, cmp, payload)

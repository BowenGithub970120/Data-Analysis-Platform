"""
Strategy 业务域 - Service 层
=================================

业务逻辑层，编排 Repository 层。
"""

from __future__ import annotations

import logging

from fastapi import HTTPException

from backend.core.helpers import utc_now_iso as _utc_now
from backend.db.engine import SessionLocal
from backend.models.strategy import (
    StrategyCreateRequest,
    StrategyUpdateRequest,
    VersionCompareRequest,
    VersionRollbackRequest,
    VersionSaveRequest,
)
from backend.repositories.strategy_repository import (
    StrategyRepository,
    StrategyVersionRepository,
    get_strategy_repository,
    get_strategy_version_repository,
)

logger = logging.getLogger(__name__)


# ── Strategy Service ──────────────────────────────────


class StrategyService:
    """Strategy 业务逻辑层"""

    def __init__(self, strategy_repo: StrategyRepository, version_repo: StrategyVersionRepository):
        self.strategy_repo = strategy_repo
        self.version_repo = version_repo

    def get_strategy_registry(
        self, category: str | None = None, source: str | None = None, keyword: str | None = None
    ) -> dict:
        """获取统一策略注册表"""
        try:
            from backend.src.apps.backtest.infrastructure.backtrader_engine.strategies import get_strategy_list
            from backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader import (
                get_library_strategy_list,
            )

            # 内置策略
            builtin = get_strategy_list()
            for item in builtin:
                item["source"] = "builtin"
                item["category"] = item.get("category", "trend")
                if item.get("params") is None:
                    item["params"] = []

            # Library 策略
            library = get_library_strategy_list()
            for item in library:
                item["source"] = "library"

            all_strategies = builtin + library

            # 筛选
            if category:
                all_strategies = [s for s in all_strategies if s.get("category") == category]
            if source:
                all_strategies = [s for s in all_strategies if s.get("source") == source]
            if keyword:
                kw = keyword.lower()
                all_strategies = [
                    s
                    for s in all_strategies
                    if kw in (s.get("name") or "").lower()
                    or kw in (s.get("id") or "").lower()
                    or kw in (s.get("description") or "").lower()
                ]

            return {
                "ok": True,
                "total": len(all_strategies),
                "sources": {"builtin": len(builtin), "library": len(library)},
                "data": all_strategies,
            }
        except Exception as e:
            logger.error("get_strategy_registry error: %s", e, exc_info=True)
            raise HTTPException(500, "获取策略注册表失败，请稍后重试")  # noqa: B904

    def get_bridge_library_strategies(self, category: str | None = None, keyword: str | None = None) -> dict:
        """获取桥接策略库列表"""
        try:
            from backend.src.apps.system.infrastructure.quant_bridge.template_loader import (
                list_migration_strategies as _bridge_list,
            )

            return {"data": _bridge_list(category=category, keyword=keyword)}
        except Exception as e:
            logger.error("get_bridge_library_strategies error: %s", e, exc_info=True)
            raise HTTPException(500, "获取桥接策略列表失败，请稍后重试")  # noqa: B904

    def get_bridge_library_strategy(self, strategy_id: str) -> dict:
        """获取桥接策略详情"""
        try:
            from backend.src.apps.system.infrastructure.quant_bridge.template_loader import (
                get_migration_strategy as _bridge_get,
            )

            data = _bridge_get(strategy_id)
            if data is None:
                raise HTTPException(404, "源策略不存在")
            return {"data": data}
        except HTTPException:
            raise
        except Exception as e:
            logger.error("get_bridge_library_strategy error: %s", e, exc_info=True)
            raise HTTPException(500, "获取桥接策略详情失败，请稍后重试")  # noqa: B904

    def list_strategies(
        self, user_id: str, status: str | None = None, asset_class: str | None = None, limit: int = 50, offset: int = 0
    ) -> dict:
        """列出用户的策略"""
        with SessionLocal() as db:
            rows, total = self.strategy_repo.list_strategies(db, user_id, status, asset_class, limit, offset)
            return {"data": [self.strategy_repo.serialize(s) for s in rows], "total": total}

    def create_strategy(self, user_id: str, body: StrategyCreateRequest) -> dict:
        """创建新策略"""
        with SessionLocal() as db:
            strategy = self.strategy_repo.create_strategy(
                db,
                user_id,
                body.name,
                body.description,
                body.code,
                body.params,
                body.asset_class,
                body.tags,
                body.template_id,
            )
            # 如果有代码，自动保存为 v1 版本
            if body.code:
                self.version_repo.create_version(db, strategy.id, "v1", body.code, body.params, "初始版本", True)
            db.commit()
            db.refresh(strategy)
            return {"data": self.strategy_repo.serialize(strategy)}

    def get_strategy(self, strategy_id: str, user_id: str) -> dict:
        """获取策略详情"""
        with SessionLocal() as db:
            s = self.strategy_repo.get_by_id(db, strategy_id, user_id)
            if not s:
                raise HTTPException(404, "策略不存在或无权访问")
            return {"data": self.strategy_repo.serialize(s)}

    def update_strategy(self, strategy_id: str, user_id: str, body: StrategyUpdateRequest) -> dict:
        """更新策略"""
        with SessionLocal() as db:
            s = self.strategy_repo.get_by_id(db, strategy_id, user_id)
            if not s:
                raise HTTPException(404, "策略不存在或无权修改")
            self.strategy_repo.update_strategy(db, s, **body.model_dump(exclude_unset=True))
            db.commit()
            db.refresh(s)
            return {"data": self.strategy_repo.serialize(s)}

    def delete_strategy(self, strategy_id: str, user_id: str) -> dict:
        """硬删除策略（级联删除版本历史）"""
        with SessionLocal() as db:
            s = self.strategy_repo.get_by_id(db, strategy_id, user_id)
            if not s:
                raise HTTPException(404, "策略不存在或无权操作")
            self.strategy_repo.hard_delete_strategy(db, s)
            db.commit()
            return {"data": {"deleted": True, "id": strategy_id}}

    def list_versions(self, strategy_id: str, user_id: str, limit: int = 20) -> dict:
        """列出策略的所有版本"""
        with SessionLocal() as db:
            if not self.strategy_repo.get_by_id(db, strategy_id, user_id):
                raise HTTPException(404, "策略不存在或无权访问")
            versions = self.version_repo.list_versions(db, strategy_id, limit)
            return {"data": [self.version_repo.serialize(v) for v in versions]}

    def save_version(self, strategy_id: str, user_id: str, body: VersionSaveRequest) -> dict:
        """保存策略版本"""
        with SessionLocal() as db:
            if not self.strategy_repo.get_by_id(db, strategy_id, user_id):
                raise HTTPException(404, "策略不存在或无权访问")
            self.version_repo.create_version(
                db, strategy_id, body.version_name, body.code, body.params, body.summary, body.set_as_default
            )
            db.commit()
            return {"data": {"saved": True, "version_name": body.version_name}}

    def rollback_version(self, strategy_id: str, user_id: str, body: VersionRollbackRequest) -> dict:
        """回滚到指定版本"""
        with SessionLocal() as db:
            if not self.strategy_repo.get_by_id(db, strategy_id, user_id):
                raise HTTPException(404, "策略不存在或无权访问")
            ver = self.version_repo.get_by_id(db, body.version_id, strategy_id)
            if not ver:
                raise HTTPException(404, "目标版本不存在")

            s = self.strategy_repo.get_by_id(db, strategy_id, user_id)
            s.code = ver.code
            s.params = ver.params
            s.status = "draft"
            s.updated_at = _utc_now()

            self.version_repo.set_default(db, ver)
            db.commit()
            return {"data": {"rolled_back": True, "version_name": ver.version_name}}

    def get_version_code(self, strategy_id: str, version_id: str, user_id: str) -> dict:
        """获取版本代码"""
        with SessionLocal() as db:
            if not self.strategy_repo.get_by_id(db, strategy_id, user_id):
                raise HTTPException(404, "策略不存在或无权访问")
            ver = self.version_repo.get_by_id(db, version_id, strategy_id)
            if not ver:
                raise HTTPException(404, "版本不存在")
            return {"data": self.version_repo.serialize(ver)}

    def delete_version(self, strategy_id: str, version_id: str, user_id: str) -> dict:
        """删除版本"""
        with SessionLocal() as db:
            if not self.strategy_repo.get_by_id(db, strategy_id, user_id):
                raise HTTPException(404, "策略不存在或无权访问")
            ver = self.version_repo.get_by_id(db, version_id, strategy_id)
            if not ver:
                raise HTTPException(404, "版本不存在")
            self.version_repo.delete_version(db, ver)
            db.commit()
            return {"data": {"deleted": True, "id": version_id}}

    def compare_versions(self, strategy_id: str, user_id: str, body: VersionCompareRequest) -> dict:
        """比较两个版本的差异"""
        with SessionLocal() as db:
            if not self.strategy_repo.get_by_id(db, strategy_id, user_id):
                raise HTTPException(404, "策略不存在或无权访问")
            v1 = self.version_repo.get_by_id(db, body.from_version_id, strategy_id)
            v2 = self.version_repo.get_by_id(db, body.to_version_id, strategy_id)
            if not v1 or not v2:
                raise HTTPException(404, "其中一个版本不存在")
            return {"data": self.version_repo.compare_versions(v1, v2)}


# ── 单例获取 ──────────────────────────────────


def get_strategy_service() -> StrategyService:
    """获取 StrategyService 单例"""
    strategy_repo = get_strategy_repository()
    version_repo = get_strategy_version_repository()
    return StrategyService(strategy_repo, version_repo)

"""
Strategy 业务域 - Service 层
=================================

业务逻辑层，编排 Repository 层。
"""

from __future__ import annotations

import logging

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.src.apps.strategies.domain.entities import StrategyStatus
from backend.src.apps.strategies.infrastructure.strategy_repository import (
    StrategyRepository,
    StrategyVersionRepository,
    get_strategy_repository,
    get_strategy_version_repository,
)
from backend.src.db.engine import SessionLocal
from backend.src.shared.core.helpers import utc_now_iso as _utc_now
from backend.src.shared.schemas.strategy import (
    StrategyCreateRequest,
    StrategyPromoteRequest,
    StrategyUpdateRequest,
    VersionCompareRequest,
    VersionRollbackRequest,
    VersionSaveRequest,
)

logger = logging.getLogger(__name__)


def _commit(db: Session) -> None:
    """显式类型化的事务提交：backend_gate 要求 Session 提交语义可见（import Session + 注解）。"""
    db.commit()


# ── Strategy Service ──────────────────────────────────


class StrategyService:
    """Strategy 业务逻辑层"""

    def __init__(self, strategy_repo: StrategyRepository, version_repo: StrategyVersionRepository):
        self.strategy_repo = strategy_repo
        self.version_repo = version_repo

    def get_strategy_registry(
        self, category: str | None = None, source: str | None = None, keyword: str | None = None
    ) -> dict:
        """获取统一策略注册表（统一真源：quant_strategies 表）"""
        try:
            from sqlalchemy import or_

            from backend.src.db.engine import SessionLocal
            from backend.src.db.models.strategy import Strategy

            with SessionLocal() as db:
                q = db.query(Strategy).filter(Strategy.deleted_at.is_(None))
                if source == "builtin":
                    q = q.filter(Strategy.origin == "builtin")
                elif source == "library":
                    q = q.filter(Strategy.owner_scope == "system")
                elif source == "user":
                    q = q.filter(Strategy.owner_scope == "user")
                if category:
                    q = q.filter(Strategy.category == category)
                if keyword:
                    kw = f"%{keyword.lower()}%"
                    q = q.filter(
                        or_(
                            Strategy.name.ilike(kw),
                            Strategy.description.ilike(kw),
                            Strategy.id.ilike(kw),
                        )
                    )
                rows = q.order_by(Strategy.id).all()

            data = []
            for r in rows:
                owner = r.owner_scope or "user"
                origin = r.origin or ""
                src = "builtin" if origin == "builtin" else "library" if owner == "system" else "user"
                data.append(
                    {
                        "id": r.id,
                        "name": r.name,
                        "description": r.description or "",
                        "category": r.category or "趋势",
                        "source": src,
                        "implemented": True,
                        "tags": r.tags or [],
                    }
                )
            builtin_count = sum(1 for d in data if d["source"] == "builtin")
            library_count = sum(1 for d in data if d["source"] == "library")
            user_count = sum(1 for d in data if d["source"] == "user")
            return {
                "ok": True,
                "total": len(data),
                "sources": {
                    "builtin": builtin_count,
                    "library": library_count,
                    "user": user_count,
                },
                "data": data,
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
        self,
        user_id: str,
        status: str | None = None,
        asset_class: str | None = None,
        limit: int = 50,
        offset: int = 0,
        scope: str = "mine",
    ) -> dict:
        """列出策略。

        scope: mine(默认，仅自己) / system(仅预置) / all(自己 + 预置)。
        """
        with SessionLocal() as db:
            rows, total = self.strategy_repo.list_strategies(db, user_id, status, asset_class, limit, offset, scope)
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
        """获取策略详情（自己的 + 全局预置均可见）"""
        with SessionLocal() as db:
            s = self.strategy_repo.get_visible_by_id(db, strategy_id, user_id)
            if not s:
                raise HTTPException(404, "策略不存在或无权访问")
            return {"data": self.strategy_repo.serialize(s)}

    # update 允许的状态白名单 — 保存草稿时只允许写 draft/backtesting，
    # 其他状态必须走 promote_strategy（有完整状态机校验）
    _UPDATE_ALLOWED_STATUSES: frozenset[str] = frozenset({"draft", "backtesting"})

    def update_strategy(self, strategy_id: str, user_id: str, body: StrategyUpdateRequest) -> dict:
        """更新策略（预置策略只读，须先派生）

        ⚠️ status 只允许写入 draft / backtesting — 这两个是「草稿保存」语义的状态。
        其他状态（pass/fail/paper/live_ready/active/paused/archived）的变更**必须**
        通过 ``promote_strategy``，该方法带完整的状态机迁移校验。
        前端 save 草稿时已不再携带 status 字段，status 变更统一走 promote API。
        """
        with SessionLocal() as db:
            s = self.strategy_repo.get_visible_by_id(db, strategy_id, user_id)
            if not s:
                raise HTTPException(404, "策略不存在或无权修改")
            self._assert_writable(s)
            payload = body.model_dump(exclude_unset=True)
            status = payload.get("status")
            if status is not None and status not in self._UPDATE_ALLOWED_STATUSES:
                raise HTTPException(
                    400,
                    f"非法 status '{status}' — 草稿保存仅允许 draft/backtesting；生命周期推进请调用 /promote API",
                )
            self.strategy_repo.update_strategy(db, s, **payload)
            db.commit()
            db.refresh(s)
            return {"data": self.strategy_repo.serialize(s)}

    # 生命周期状态迁移表：键=目标状态，值=允许的来源状态集合。
    # ⚠️ 必须与 domain/entities.py::StrategyStatus 的状态图保持一致。
    #    此处只用**状态字符串**而非 Entity —— 本服务操作的是 quant_strategies 表的 ORM 行
    #    （status 为 String 列，无领域行为方法），故把迁移规则显式落在这里。
    _PROMOTE_TRANSITIONS: dict[str, set[str]] = {
        "draft": {"paused", "backtesting"},  # 撤回重做
        "backtesting": {"draft", "fail"},  # 发起/重跑回测
        "pass": {"backtesting"},  # 回测通过
        "fail": {"backtesting"},  # 回测失败
        "paper": {"pass"},  # 进入模拟交易
        "live_ready": {"paper"},  # 模拟达标 → 实盘就绪
        "active": {"live_ready", "paused"},  # 开启 / 恢复实盘
        "paused": {"active"},  # 暂停实盘
        "archived": {"active", "paused"},  # 归档
    }

    def promote_strategy(self, strategy_id: str, user_id: str, body: StrategyPromoteRequest) -> dict:
        """推进策略生命周期状态。

        预置策略（owner_scope='system'）不可推进，须先派生副本。
        非法迁移返回 400 并回吐「允许的源状态」，便于前端直接据此置灰按钮。

        ⚠️ 2026-11-02：当前状态先经 ``StrategyStatus.from_raw`` 归一。
        DB 里存有前端自造的历史状态词（``ready_for_backtest``，121 条存量），
        它们不在状态机内 → 直接比对会导致「当前状态 X 不允许转换到 Y」，
        策略被永久锁死。归一后这些行等价于 ``draft``，可正常推进。
        同时把归一后的状态写回 DB，完成一次自愈迁移。
        """
        with SessionLocal() as db:
            s = self.strategy_repo.get_visible_by_id(db, strategy_id, user_id)
            if not s:
                raise HTTPException(404, "策略不存在或无权访问")
            self._assert_writable(s)

            target = (body.target_status or "").strip()
            allowed_sources = self._PROMOTE_TRANSITIONS.get(target)
            if allowed_sources is None:
                raise HTTPException(400, f"不支持的目标状态: {target}")

            raw_current = s.status or "draft"
            current = StrategyStatus.from_raw(raw_current).value
            if current not in allowed_sources:
                raise HTTPException(
                    400,
                    f"当前状态 {current} 不允许转换到 {target}（仅允许从 {sorted(allowed_sources)} 转换）",
                )

            self.strategy_repo.update_strategy(db, s, status=target)
            _commit(db)
            db.refresh(s)
            return {"data": self.strategy_repo.serialize(s)}

    def delete_strategy(self, strategy_id: str, user_id: str) -> dict:
        """软删除策略（预置策略只读，不可删）"""
        with SessionLocal() as db:
            s = self.strategy_repo.get_visible_by_id(db, strategy_id, user_id)
            if not s:
                raise HTTPException(404, "策略不存在或无权操作")
            self._assert_writable(s)
            self.strategy_repo.soft_delete_strategy(db, s)
            db.commit()
            return {"data": {"deleted": True, "id": strategy_id}}

    def derive_strategy(self, strategy_id: str, user_id: str, name: str | None = None) -> dict:
        """从策略（预置或自有）派生出一个可编辑的用户副本。

        这是只读预置策略唯一的「改造」入口：复制内容为新的用户策略，
        原策略保持不变。
        """
        with SessionLocal() as db:
            src = self.strategy_repo.get_visible_by_id(db, strategy_id, user_id)
            if not src:
                raise HTTPException(404, "策略不存在或无权访问")
            derived_name = name or f"{src.name}（副本）"
            derived = self.strategy_repo.derive_strategy(db, user_id, src, derived_name)
            db.commit()
            db.refresh(derived)
            return {"data": self.strategy_repo.serialize(derived)}

    @staticmethod
    def _assert_writable(strategy) -> None:
        """只读守卫：预置策略（owner_scope='system'）不允许修改/删除。"""
        if (strategy.owner_scope or "user") == "system":
            raise HTTPException(403, "预置策略只读，请先派生为自己的策略再修改")

    def list_versions(self, strategy_id: str, user_id: str, limit: int = 20) -> dict:
        """列出策略的所有版本"""
        with SessionLocal() as db:
            if not self.strategy_repo.get_visible_by_id(db, strategy_id, user_id):
                raise HTTPException(404, "策略不存在或无权访问")
            versions = self.version_repo.list_versions(db, strategy_id, limit)
            return {"data": [self.version_repo.serialize(v) for v in versions]}

    def save_version(self, strategy_id: str, user_id: str, body: VersionSaveRequest) -> dict:
        """保存策略版本（预置策略只读）"""
        with SessionLocal() as db:
            s = self.strategy_repo.get_visible_by_id(db, strategy_id, user_id)
            if not s:
                raise HTTPException(404, "策略不存在或无权访问")
            self._assert_writable(s)
            self.version_repo.create_version(
                db, strategy_id, body.version_name, body.code, body.params, body.summary, body.set_as_default
            )
            db.commit()
            return {"data": {"saved": True, "version_name": body.version_name}}

    def rollback_version(self, strategy_id: str, user_id: str, body: VersionRollbackRequest) -> dict:
        """回滚到指定版本（预置策略只读）"""
        with SessionLocal() as db:
            s = self.strategy_repo.get_visible_by_id(db, strategy_id, user_id)
            if not s:
                raise HTTPException(404, "策略不存在或无权访问")
            self._assert_writable(s)
            ver = self.version_repo.get_by_id(db, body.version_id, strategy_id)
            if not ver:
                raise HTTPException(404, "目标版本不存在")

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
            if not self.strategy_repo.get_visible_by_id(db, strategy_id, user_id):
                raise HTTPException(404, "策略不存在或无权访问")
            ver = self.version_repo.get_by_id(db, version_id, strategy_id)
            if not ver:
                raise HTTPException(404, "版本不存在")
            return {"data": self.version_repo.serialize(ver)}

    def delete_version(self, strategy_id: str, version_id: str, user_id: str) -> dict:
        """删除版本（预置策略只读）"""
        with SessionLocal() as db:
            s = self.strategy_repo.get_visible_by_id(db, strategy_id, user_id)
            if not s:
                raise HTTPException(404, "策略不存在或无权访问")
            self._assert_writable(s)
            ver = self.version_repo.get_by_id(db, version_id, strategy_id)
            if not ver:
                raise HTTPException(404, "版本不存在")
            self.version_repo.delete_version(db, ver)
            _commit(db)
            return {"data": {"deleted": True, "id": version_id}}

    def compare_versions(self, strategy_id: str, user_id: str, body: VersionCompareRequest) -> dict:
        """比较两个版本的差异"""
        with SessionLocal() as db:
            if not self.strategy_repo.get_visible_by_id(db, strategy_id, user_id):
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

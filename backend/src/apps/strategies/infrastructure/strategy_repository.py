"""
Strategy 业务域 - Repository 层
================================

数据访问层，封装所有数据库操作。
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from backend.src.db.models.strategy import Strategy, StrategyVersion
from backend.src.shared.core.helpers import json_dumps as _json_dump
from backend.src.shared.core.helpers import json_loads as _json_load
from backend.src.shared.core.helpers import utc_now_iso as _utc_now

logger = logging.getLogger(__name__)


# ── 辅助函数 ──────────────────────────────


def _normalize_asset_class(value: str | None) -> str:
    """标准化资产类别名称"""
    if value == "future":
        return "futures"
    if value == "option":
        return "options"
    return value or "stock"


def _serialize_strategy(s: Strategy) -> dict:
    """序列化 Strategy ORM 对象为字典"""
    return {
        "id": s.id,
        "user_id": s.user_id,
        "name": s.name,
        "description": s.description or "",
        "code": s.code or "",
        "params": _json_load(s.params, {}),
        "asset_class": _normalize_asset_class(s.asset_class),
        "status": s.status or "draft",
        "tags": _json_load(s.tags, []),
        "template_id": s.template_id,
        "latest_evaluation": s.latest_evaluation,
        "score": s.score,
        "created_at": s.created_at,
        "updated_at": s.updated_at,
    }


def _serialize_version(v: StrategyVersion) -> dict:
    """序列化 StrategyVersion ORM 对象为字典"""
    return {
        "id": v.id,
        "strategy_id": v.strategy_id,
        "version_name": v.version_name,
        "code": v.code or "",
        "params": _json_load(v.params, {}),
        "summary": v.summary or "",
        "is_default": bool(v.is_default),
        "created_at": v.created_at,
    }


# ── Strategy Repository ──────────────────────────────


class StrategyRepository:
    """Strategy 数据访问层"""

    def get_by_id(self, db: Session, strategy_id: str, user_id: str) -> Strategy | None:
        """根据 ID 获取策略（验证用户权限）"""
        return db.query(Strategy).filter(Strategy.id == strategy_id, Strategy.user_id == user_id).first()

    def list_strategies(
        self,
        db: Session,
        user_id: str,
        status: str | None = None,
        asset_class: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Strategy], int]:
        """列出用户的策略（支持筛选和分页）"""
        query = db.query(Strategy).filter(Strategy.user_id == user_id)
        if status:
            query = query.filter(Strategy.status == status)
        if asset_class:
            query = query.filter(Strategy.asset_class == _normalize_asset_class(asset_class))
        total = query.count()
        rows = query.order_by(Strategy.updated_at.desc()).offset(offset).limit(limit).all()
        return rows, total

    def create_strategy(
        self,
        db: Session,
        user_id: str,
        name: str,
        description: str = "",
        code: str = "",
        params: dict | None = None,
        asset_class: str = "stock",
        tags: list | None = None,
        template_id: str | None = None,
    ) -> Strategy:
        """创建新策略"""
        from uuid import uuid4

        now = _utc_now()
        strategy = Strategy(
            id=str(uuid4()),
            user_id=user_id,
            name=name,
            description=description,
            code=code,
            params=_json_dump(params or {}),
            asset_class=_normalize_asset_class(asset_class),
            tags=_json_dump(tags or []),
            template_id=template_id,
            status="draft",
            created_at=now,
            updated_at=now,
        )
        db.add(strategy)
        db.flush()  # 获取 ID
        return strategy

    def update_strategy(self, db: Session, strategy: Strategy, **kwargs) -> Strategy:
        """更新策略字段"""
        if "name" in kwargs and kwargs["name"] is not None:
            strategy.name = kwargs["name"]
        if "description" in kwargs and kwargs["description"] is not None:
            strategy.description = kwargs["description"]
        if "code" in kwargs and kwargs["code"] is not None:
            strategy.code = kwargs["code"]
        if "params" in kwargs and kwargs["params"] is not None:
            strategy.params = _json_dump(kwargs["params"])
        if "asset_class" in kwargs and kwargs["asset_class"] is not None:
            strategy.asset_class = _normalize_asset_class(kwargs["asset_class"])
        if "status" in kwargs and kwargs["status"] is not None:
            strategy.status = kwargs["status"]
        if "tags" in kwargs and kwargs["tags"] is not None:
            strategy.tags = _json_dump(kwargs["tags"])
        if "latest_evaluation" in kwargs and kwargs["latest_evaluation"] is not None:
            strategy.latest_evaluation = kwargs["latest_evaluation"]
        if "score" in kwargs and kwargs["score"] is not None:
            strategy.score = kwargs["score"]
        strategy.updated_at = _utc_now()
        return strategy

    def hard_delete_strategy(self, db: Session, strategy: Strategy) -> None:
        """硬删除策略及其所有版本历史"""
        db.query(StrategyVersion).filter(StrategyVersion.strategy_id == strategy.id).delete()
        db.delete(strategy)

    def serialize(self, strategy: Strategy) -> dict:
        """序列化策略为字典"""
        return _serialize_strategy(strategy)


# ── StrategyVersion Repository ──────────────────────────────


class StrategyVersionRepository:
    """StrategyVersion 数据访问层"""

    def list_versions(self, db: Session, strategy_id: str, limit: int = 20) -> list[StrategyVersion]:
        """列出策略的所有版本"""
        return (
            db.query(StrategyVersion)
            .filter(StrategyVersion.strategy_id == strategy_id)
            .order_by(StrategyVersion.created_at.desc())
            .limit(limit)
            .all()
        )

    def get_by_id(self, db: Session, version_id: str, strategy_id: str) -> StrategyVersion | None:
        """根据 ID 获取版本（验证策略 ID）"""
        return (
            db.query(StrategyVersion)
            .filter(StrategyVersion.id == version_id, StrategyVersion.strategy_id == strategy_id)
            .first()
        )

    def create_version(
        self,
        db: Session,
        strategy_id: str,
        version_name: str,
        code: str,
        params: dict,
        summary: str,
        set_as_default: bool,
    ) -> StrategyVersion:
        """创建新版本"""
        from uuid import uuid4

        if set_as_default:
            db.query(StrategyVersion).filter(StrategyVersion.strategy_id == strategy_id).update(
                {"is_default": 0}, synchronize_session=False
            )

        version = StrategyVersion(
            id=str(uuid4()),
            strategy_id=strategy_id,
            version_name=version_name,
            code=code,
            params=_json_dump(params),
            summary=summary,
            is_default=1 if set_as_default else 0,
            created_at=_utc_now(),
        )
        db.add(version)
        db.flush()
        return version

    def delete_version(self, db: Session, version: StrategyVersion) -> None:
        """删除版本"""
        if bool(version.is_default):
            raise ValueError("默认版本不可删除，请先切换默认版本")
        db.delete(version)

    def set_default(self, db: Session, version: StrategyVersion) -> None:
        """设置版本为默认"""
        db.query(StrategyVersion).filter(StrategyVersion.strategy_id == version.strategy_id).update(
            {"is_default": 0}, synchronize_session=False
        )
        version.is_default = 1

    def serialize(self, version: StrategyVersion) -> dict:
        """序列化版本为字典"""
        return _serialize_version(version)

    def compare_versions(self, v1: StrategyVersion, v2: StrategyVersion) -> dict:
        """比较两个版本的差异"""
        import difflib

        code1_lines = (v1.code or "").splitlines(keepends=True)
        code2_lines = (v2.code or "").splitlines(keepends=True)
        code_diff = list(
            difflib.unified_diff(
                code1_lines, code2_lines, fromfile=v1.version_name, tofile=v2.version_name, lineterm=""
            )
        )

        params1 = _json_load(v1.params, {})
        params2 = _json_load(v2.params, {})
        all_keys = sorted(set(list(params1.keys()) + list(params2.keys())))
        params_diff = []
        for key in all_keys:
            if params1.get(key) != params2.get(key):
                params_diff.append({"key": key, "from": params1.get(key), "to": params2.get(key)})

        return {
            "comparison_id": f"cmp-{v1.id[:8]}_{v2.id[:8]}",
            "from_version": {"id": v1.id, "name": v1.version_name},
            "to_version": {"id": v2.id, "name": v2.version_name},
            "code_diff": "".join(code_diff),
            "params_diff": params_diff,
            "changed_lines": len([line for line in code_diff if line.startswith("+") or line.startswith("-")]),
        }


# ── 单例获取 ──────────────────────────────


def get_strategy_repository() -> StrategyRepository:
    """获取 StrategyRepository 单例"""
    return StrategyRepository()


def get_strategy_version_repository() -> StrategyVersionRepository:
    """获取 StrategyVersionRepository 单例"""
    return StrategyVersionRepository()

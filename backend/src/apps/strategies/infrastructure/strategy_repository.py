"""
Strategy 业务域 - Repository 层
================================

数据访问层，封装所有数据库操作。
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from backend.src.apps.strategies.domain.entities import StrategyStatus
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
    owner_scope = s.owner_scope or "user"
    return {
        "id": s.id,
        "user_id": s.user_id,
        "name": s.name,
        "description": s.description or "",
        "code": s.code or "",
        "params": _json_load(s.params, {}),
        "asset_class": _normalize_asset_class(s.asset_class),
        # ⚠️ 2026-11-02：输出归一后的状态。
        # DB 里存有前端自造的历史状态词（ready_for_backtest，121 条存量），
        # 直接透传给前端会让前端拿到一个不在状态机内的状态。
        "status": StrategyStatus.from_raw(s.status).value,
        "tags": _json_load(s.tags, []),
        "template_id": s.template_id,
        "latest_evaluation": s.latest_evaluation,
        "score": s.score,
        "created_at": s.created_at,
        "updated_at": s.updated_at,
        # ── 策略体系统一（形态 B）：来源与读写权属 ────────────────────────
        # owner_scope=system 的行为预置策略（由 library/ 导入），全局只读；
        # read_only 是给前端的显式信号，避免前端自行推断 owner_scope 语义。
        "owner_scope": owner_scope,
        "origin": s.origin or "user",
        "source_ref": s.source_ref,
        "category": s.category or "",
        "asset_scope": s.asset_scope or "",
        "requires_special_data": bool(s.requires_special_data),
        "data_profile": s.data_profile or "",
        "read_only": owner_scope == "system",
    }


def _serialize_registry(s: Strategy) -> dict:
    """序列化为「注册表条目」字典。

    与 ``_serialize_strategy`` 的区别：注册表是**跨来源的目录视图**，只保留
    展示所需的少数字段，并把 ``origin`` / ``owner_scope`` 两个正交维度归一为
    单一 ``source`` 维度（builtin / library / user），供前端分栏统计。
    """
    owner_scope = s.owner_scope or "user"
    origin = s.origin or ""
    source = "builtin" if origin == "builtin" else "library" if owner_scope == "system" else "user"
    return {
        "id": s.id,
        "name": s.name,
        "description": s.description or "",
        "category": s.category or "趋势",
        "source": source,
        "implemented": True,
        "tags": _json_load(s.tags, []),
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
        """根据 ID 获取**当前用户自己**的策略（不含预置/已软删）。"""
        return (
            db.query(Strategy)
            .filter(
                Strategy.id == strategy_id,
                Strategy.user_id == user_id,
                Strategy.deleted_at.is_(None),
            )
            .first()
        )

    def get_visible_by_id(self, db: Session, strategy_id: str, user_id: str) -> Strategy | None:
        """按 ID 取「当前用户可见」的策略：自己的 + 全局预置（owner_scope='system'）。

        只读预置对所有人可见，但后续写入必须再过 ``owner_scope`` 校验
        （见 StrategyService 的只读守卫），可见 ≠ 可改。
        """
        return (
            db.query(Strategy)
            .filter(
                Strategy.id == strategy_id,
                Strategy.deleted_at.is_(None),
                (Strategy.user_id == user_id) | (Strategy.owner_scope == "system"),
            )
            .first()
        )

    def list_strategies(
        self,
        db: Session,
        user_id: str,
        status: str | None = None,
        asset_class: str | None = None,
        limit: int = 50,
        offset: int = 0,
        scope: str = "mine",
    ) -> tuple[list[Strategy], int]:
        """列出策略（支持筛选与分页）。

        scope 语义：
          - ``mine``（默认）：仅当前用户自建/派生的策略；
          - ``system``：仅预置策略（owner_scope='system'，全局只读）；
          - ``all``：当前用户的策略 + 预置策略。
        """
        query = db.query(Strategy).filter(Strategy.deleted_at.is_(None))
        if scope == "system":
            query = query.filter(Strategy.owner_scope == "system")
        elif scope == "all":
            query = query.filter((Strategy.user_id == user_id) | (Strategy.owner_scope == "system"))
        else:
            query = query.filter(Strategy.user_id == user_id)
        if status:
            query = query.filter(Strategy.status == status)
        if asset_class:
            query = query.filter(Strategy.asset_class == _normalize_asset_class(asset_class))
        total = query.count()
        rows = query.order_by(Strategy.updated_at.desc()).offset(offset).limit(limit).all()
        return rows, total

    def list_system_strategies(self, db: Session) -> list[Strategy]:
        """全部预置策略（owner_scope='system'），供策略库列表/注册表使用。"""
        return (
            db.query(Strategy)
            .filter(Strategy.owner_scope == "system", Strategy.deleted_at.is_(None))
            .order_by(Strategy.id.asc())
            .all()
        )

    def list_registry(
        self,
        db: Session,
        category: str | None = None,
        source: str | None = None,
        keyword: str | None = None,
    ) -> list[Strategy]:
        """统一策略注册表查询（唯一真源：``quant_strategies`` 表）。

        ⚠️ 2026-11-02：本查询原先在 Service 函数体内自开 ``SessionLocal`` 并
        直接构造 ORM 查询，越过了 Repository 边界 —— 单元测试只能靠 mock 全局
        函数拦截，隔离失效时还会直连生产库。现下沉到仓储层，Service 只做编排。

        ``source`` 语义（与写路径的 ``origin`` / ``owner_scope`` 对齐）：

          - ``builtin``：代码内注册表导入（``origin == 'builtin'``）
          - ``library``：预置策略库导入（``owner_scope == 'system'``）
          - ``user``   ：用户自建 / 派生（``owner_scope == 'user'``）
        """
        from sqlalchemy import or_

        query = db.query(Strategy).filter(Strategy.deleted_at.is_(None))
        if source == "builtin":
            query = query.filter(Strategy.origin == "builtin")
        elif source == "library":
            query = query.filter(Strategy.owner_scope == "system")
        elif source == "user":
            query = query.filter(Strategy.owner_scope == "user")
        if category:
            query = query.filter(Strategy.category == category)
        if keyword:
            kw = f"%{keyword.lower()}%"
            query = query.filter(
                or_(
                    Strategy.name.ilike(kw),
                    Strategy.description.ilike(kw),
                    Strategy.id.ilike(kw),
                )
            )
        return query.order_by(Strategy.id).all()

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
        """创建新策略（一律为当前用户所有：owner_scope='user'）"""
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
            # 客户端无法指定 owner_scope：新建即用户策略，预置行只能由导入器写入。
            owner_scope="user",
            origin="user",
        )
        db.add(strategy)
        db.flush()  # 获取 ID
        return strategy

    def derive_strategy(self, db: Session, user_id: str, source: Strategy, name: str) -> Strategy:
        """从（预置或自有的）策略派生出一个可编辑的用户策略副本。

        派生是只读预置策略唯一的「改造」入口：内容（代码/参数/分类元数据）复制一份，
        归属与所有权换成派生者，原预置行保持不变。
        """
        from uuid import uuid4

        now = _utc_now()
        derived = Strategy(
            id=str(uuid4()),
            user_id=user_id,
            name=name,
            description=source.description or "",
            code=source.code or "",
            params=source.params or "{}",
            asset_class=source.asset_class or "stock",
            status="draft",
            tags=source.tags or "[]",
            created_at=now,
            updated_at=now,
            owner_scope="user",
            origin="derived",
            source_ref=source.id,
            category=source.category or "",
            asset_scope=source.asset_scope or "",
            requires_special_data=source.requires_special_data or 0,
            data_profile=source.data_profile or "",
        )
        db.add(derived)
        db.flush()
        return derived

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

    def soft_delete_strategy(self, db: Session, strategy: Strategy) -> None:
        """软删除：只打 ``deleted_at`` 时间戳。

        用户策略一旦被回测/评分引用，硬删会让 ``quant_backtests.strategy_id`` 变成
        悬空引用（历史记录里的策略名与成绩仍在，点进去却 404）。软删除让行继续存在、
        仅对查询不可见，历史引用保持完整。
        """
        strategy.deleted_at = _utc_now()
        strategy.updated_at = strategy.deleted_at

    def serialize(self, strategy: Strategy) -> dict:
        """序列化策略为字典"""
        return _serialize_strategy(strategy)

    def serialize_registry(self, strategy: Strategy) -> dict:
        """序列化策略为注册表条目（来源归一为 source 维度）"""
        return _serialize_registry(strategy)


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

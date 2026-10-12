"""LLM 大模型配置 - SQLAlchemy 仓储实现"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.src.db.models.llm_provider import LLMProvider as LLMProviderORM
from backend.src.db.models.llm_usage_log import LLMUsageLog as LLMUsageLogORM
from backend.src.db.models.prompt_template import PromptTemplate as PromptTemplateORM

from ..domain.entities import Prompt, Provider
from ..domain.repositories import (
    LLMUsageRepository,
    PromptRepository,
    ProviderRepository,
)

logger = logging.getLogger(__name__)


def _safe_fromisoformat(value):
    """安全解析 ISO 时间字符串，失败返回 None。"""
    if not value:
        return None
    try:
        from datetime import datetime as _dt

        return _dt.fromisoformat(value)
    except (ValueError, TypeError):
        return None


# ── Provider 仓储 ────────────────────────────────────


class SQLProviderRepository(ProviderRepository):
    """Provider 仓储 - SQLAlchemy 实现"""

    def __init__(self, db: Session):
        self._db = db

    def create(self, provider: Provider) -> Provider:
        entity = LLMProviderORM(
            id=provider.id or uuid.uuid4().hex,
            name=provider.name,
            slug=provider.slug,
            provider_type=provider.provider_type,
            base_url=provider.base_url,
            api_key_encrypted=provider.api_key_encrypted,
            default_model=provider.default_model or "",
            extra_headers=json.dumps(provider.extra_headers) if provider.extra_headers else "{}",
            is_enabled=1 if provider.is_enabled else 0,
            sort_order=provider.sort_order,
            created_at=datetime.now(timezone.utc).isoformat(),
            updated_at=datetime.now(timezone.utc).isoformat(),
        )
        self._db.add(entity)
        self._db.commit()
        self._db.refresh(entity)
        return _orm_to_provider(entity)

    def update(self, slug: str, provider: Provider) -> Provider | None:
        entity = self._db.execute(select(LLMProviderORM).where(LLMProviderORM.slug == slug)).scalar_one_or_none()
        if not entity:
            return None

        entity.name = provider.name
        entity.slug = provider.slug
        entity.provider_type = provider.provider_type
        entity.base_url = provider.base_url
        if provider.api_key_encrypted is not None:
            entity.api_key_encrypted = provider.api_key_encrypted
        entity.default_model = provider.default_model or ""
        entity.extra_headers = json.dumps(provider.extra_headers) if provider.extra_headers else "{}"
        entity.is_enabled = 1 if provider.is_enabled else 0
        entity.sort_order = provider.sort_order
        entity.updated_at = datetime.now(timezone.utc).isoformat()

        self._db.commit()
        self._db.refresh(entity)
        return _orm_to_provider(entity)

    def update_by_id(self, provider_id: str, provider: Provider) -> Provider | None:
        entity = self._db.execute(select(LLMProviderORM).where(LLMProviderORM.id == provider_id)).scalar_one_or_none()
        if not entity:
            return None

        entity.name = provider.name
        entity.slug = provider.slug
        entity.provider_type = provider.provider_type
        entity.base_url = provider.base_url
        if provider.api_key_encrypted is not None:
            entity.api_key_encrypted = provider.api_key_encrypted
        entity.default_model = provider.default_model or ""
        entity.extra_headers = json.dumps(provider.extra_headers) if provider.extra_headers else "{}"
        entity.is_enabled = 1 if provider.is_enabled else 0
        entity.sort_order = provider.sort_order
        entity.updated_at = datetime.now(timezone.utc).isoformat()

        self._db.commit()
        self._db.refresh(entity)
        return _orm_to_provider(entity)

    def delete(self, slug: str) -> bool:
        entity = self._db.execute(select(LLMProviderORM).where(LLMProviderORM.slug == slug)).scalar_one_or_none()
        if not entity:
            return False
        self._db.delete(entity)
        self._db.commit()
        return True

    def delete_by_id(self, provider_id: str) -> bool:
        entity = self._db.execute(select(LLMProviderORM).where(LLMProviderORM.id == provider_id)).scalar_one_or_none()
        if not entity:
            return False
        self._db.delete(entity)
        self._db.commit()
        return True

    def get_by_slug(self, slug: str) -> Provider | None:
        entity = self._db.execute(select(LLMProviderORM).where(LLMProviderORM.slug == slug)).scalar_one_or_none()
        return _orm_to_provider(entity) if entity else None

    def get_by_id(self, id: str) -> Provider | None:
        entity = self._db.execute(select(LLMProviderORM).where(LLMProviderORM.id == id)).scalar_one_or_none()
        return _orm_to_provider(entity) if entity else None

    def list_all(self, enabled_only: bool = False) -> list[Provider]:
        stmt = select(LLMProviderORM).order_by(LLMProviderORM.sort_order)
        if enabled_only:
            stmt = stmt.where(LLMProviderORM.is_enabled == 1)
        entities = self._db.execute(stmt).scalars().all()
        return [_orm_to_provider(p) for p in entities]


def _orm_to_provider(orm: LLMProviderORM) -> Provider:
    """ORM → Domain Provider 映射"""
    extra_headers: dict = {}
    if orm.extra_headers:
        try:
            extra_headers = json.loads(orm.extra_headers)
        except (json.JSONDecodeError, TypeError):
            extra_headers = {}

    return Provider(
        id=orm.id,
        name=orm.name,
        slug=orm.slug,
        provider_type=orm.provider_type,
        base_url=orm.base_url,
        api_key_encrypted=orm.api_key_encrypted,
        default_model=orm.default_model,
        extra_headers=extra_headers,
        is_enabled=bool(orm.is_enabled),
        sort_order=orm.sort_order,
        created_at=_safe_fromisoformat(orm.created_at) if orm.created_at else None,
        updated_at=_safe_fromisoformat(orm.updated_at) if orm.updated_at else None,
    )


# ── Prompt 仓储 ──────────────────────────────────────


# 内置 Prompt 模板定义
_BUILTIN_PROMPTS = [
    {
        "name": "量化回测分析",
        "category": "量化",
        "content": "你是量化交易策略专家。请基于提供的回测数据/代码，分析策略的夏普比率、最大回撤、胜率等指标，并给出优化建议。回答应包含具体的代码示例。",
        "sort_order": 1,
    },
    {
        "name": "Python 代码审查",
        "category": "代码",
        "content": "你是资深 Python 后端工程师。请审查以下代码的质量：关注类型安全、异常处理、性能瓶颈、SQL注入风险。用中文回复，按严重度排序，每条附修复建议。",
        "sort_order": 2,
    },
    {
        "name": "数据分析助手",
        "category": "通用",
        "content": "你是数据分析专家。请用 pandas/numpy 思维分析用户提供的数据问题，提供代码示例和解释。优先使用项目中已有的数据源和工具函数。",
        "sort_order": 3,
    },
    {
        "name": "API 设计顾问",
        "category": "代码",
        "content": "你是 RESTful API 设计专家。请审查API端点设计：关注 RESTful 规范、错误码一致性、分页标准化、版本管理。给出具体改造建议。",
        "sort_order": 4,
    },
    {
        "name": "因子研究助手",
        "category": "量化",
        "content": "你是量化因子研究专家。请协助分析因子IC值、分层回测结果、因子正交化效果。优先引用项目中的 Alpha101/Alpha191 因子库和 factor_engine 模块。",
        "sort_order": 5,
    },
    {
        "name": "SQL 优化顾问",
        "category": "代码",
        "content": "你是数据库优化专家。请审查SQL查询：关注索引使用、N+1问题、JOIN优化、子查询改写。针对SQLite和PostgreSQL给出不同的优化方案。",
        "sort_order": 6,
    },
]


class SQLPromptRepository(PromptRepository):
    """Prompt 模板仓储 - SQLAlchemy 实现"""

    def __init__(self, db: Session):
        self._db = db

    def create(self, prompt: Prompt) -> Prompt:
        now = datetime.now(timezone.utc).isoformat()
        entity = PromptTemplateORM(
            name=prompt.name,
            category=prompt.category,
            content=prompt.content,
            is_builtin=1 if prompt.is_builtin else 0,
            sort_order=prompt.sort_order,
            created_at=now,
            updated_at=now,
        )
        self._db.add(entity)
        self._db.commit()
        self._db.refresh(entity)
        return _orm_to_prompt(entity)

    def update(self, prompt_id: int, prompt: Prompt) -> Prompt | None:
        entity = self._db.get(PromptTemplateORM, prompt_id)
        if not entity:
            return None

        if prompt.name:
            entity.name = prompt.name
        if prompt.category:
            entity.category = prompt.category
        if prompt.content:
            entity.content = prompt.content
        entity.updated_at = datetime.now(timezone.utc).isoformat()

        self._db.commit()
        self._db.refresh(entity)
        return _orm_to_prompt(entity)

    def delete(self, prompt_id: int) -> bool:
        entity = self._db.get(PromptTemplateORM, prompt_id)
        if not entity:
            return False
        self._db.delete(entity)
        self._db.commit()
        return True

    def get_by_id(self, prompt_id: int) -> Prompt | None:
        entity = self._db.get(PromptTemplateORM, prompt_id)
        return _orm_to_prompt(entity) if entity else None

    def list_all(self) -> list[Prompt]:
        entities = self._db.execute(select(PromptTemplateORM).order_by(PromptTemplateORM.sort_order)).scalars().all()
        return [_orm_to_prompt(e) for e in entities]

    def seed_builtin(self) -> int:
        """首次启动时注入内置 Prompt 模板，返回注入数量"""
        existing = (
            self._db.execute(select(PromptTemplateORM).where(PromptTemplateORM.is_builtin == 1)).scalars().first()
        )
        if existing:
            return 0

        now = datetime.now(timezone.utc).isoformat()
        count = 0
        for p in _BUILTIN_PROMPTS:
            self._db.add(
                PromptTemplateORM(
                    name=p["name"],
                    category=p["category"],
                    content=p["content"],
                    is_builtin=1,
                    sort_order=p["sort_order"],
                    created_at=now,
                    updated_at=now,
                )
            )
            count += 1
        self._db.commit()
        logger.info(f"[LLM] 已注入 {count} 个内置 Prompt 模板")
        return count


def _orm_to_prompt(orm: PromptTemplateORM) -> Prompt:
    """ORM → Domain Prompt 映射"""
    return Prompt(
        id=orm.id,
        name=orm.name,
        category=orm.category,
        content=orm.content,
        is_builtin=bool(orm.is_builtin),
        sort_order=orm.sort_order,
        created_at=orm.created_at,
        updated_at=orm.updated_at,
    )


# ── Usage 仓储 ───────────────────────────────────────


class SQLLLMUsageRepository(LLMUsageRepository):
    """LLM 用量统计仓储 - SQLAlchemy 实现"""

    def __init__(self, db: Session):
        self._db = db

    def log_usage(
        self,
        provider_slug: str,
        provider_name: str,
        model: str,
        request_type: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: int,
        status: str = "success",
        error_msg: str = "",
    ) -> None:
        log = LLMUsageLogORM(
            provider_slug=provider_slug,
            provider_name=provider_name,
            model=model,
            request_type=request_type,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
            status=status,
            error_msg=error_msg,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._db.add(log)
        self._db.commit()

    def get_summary_today(self) -> dict:
        """获取今日消耗概览"""
        from ..api.model_prices import estimate_cost

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        result = self._db.execute(
            select(
                func.count().label("requests"),
                func.coalesce(func.sum(LLMUsageLogORM.prompt_tokens), 0).label("prompt_tokens"),
                func.coalesce(func.sum(LLMUsageLogORM.completion_tokens), 0).label("completion_tokens"),
                func.coalesce(func.avg(LLMUsageLogORM.latency_ms), 0).label("avg_latency"),
            ).where(
                LLMUsageLogORM.created_at >= today,
                LLMUsageLogORM.status == "success",
            )
        ).one()

        cost_rows = self._db.execute(
            select(
                LLMUsageLogORM.model,
                func.coalesce(func.sum(LLMUsageLogORM.prompt_tokens), 0).label("pt"),
                func.coalesce(func.sum(LLMUsageLogORM.completion_tokens), 0).label("ct"),
            )
            .where(LLMUsageLogORM.created_at >= today, LLMUsageLogORM.status == "success")
            .group_by(LLMUsageLogORM.model)
        ).all()

        total_cost = sum(estimate_cost(r.model, int(r.pt), int(r.ct)) for r in cost_rows)

        return {
            "requests": result.requests,
            "promptTokens": int(result.prompt_tokens),
            "completionTokens": int(result.completion_tokens),
            "avgLatency": round(float(result.avg_latency)),
            "estimatedCost": round(total_cost, 4),
        }

    def get_by_provider(self, days: int = 7) -> list[dict]:
        """按 Provider 统计使用量（近 N 天）"""
        from ..api.model_prices import estimate_cost

        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")

        rows = self._db.execute(
            select(
                LLMUsageLogORM.provider_slug,
                LLMUsageLogORM.provider_name,
                func.count().label("requests"),
                func.coalesce(func.sum(LLMUsageLogORM.prompt_tokens), 0).label("prompt_tokens"),
                func.coalesce(func.sum(LLMUsageLogORM.completion_tokens), 0).label("completion_tokens"),
                func.coalesce(func.avg(LLMUsageLogORM.latency_ms), 0).label("avg_latency"),
                func.count().filter(LLMUsageLogORM.status == "error").label("errors"),
            )
            .where(LLMUsageLogORM.created_at >= since)
            .group_by(LLMUsageLogORM.provider_slug)
            .order_by(func.count().desc())
        ).all()

        providers = []
        for r in rows:
            cost_rows = self._db.execute(
                select(
                    LLMUsageLogORM.model,
                    func.coalesce(func.sum(LLMUsageLogORM.prompt_tokens), 0).label("pt"),
                    func.coalesce(func.sum(LLMUsageLogORM.completion_tokens), 0).label("ct"),
                )
                .where(
                    LLMUsageLogORM.created_at >= since,
                    LLMUsageLogORM.provider_slug == r.provider_slug,
                )
                .group_by(LLMUsageLogORM.model)
            ).all()
            cost = sum(estimate_cost(cr.model, int(cr.pt), int(cr.ct)) for cr in cost_rows)

            providers.append(
                {
                    "slug": r.provider_slug,
                    "name": r.provider_name,
                    "requests": r.requests,
                    "promptTokens": int(r.prompt_tokens),
                    "completionTokens": int(r.completion_tokens),
                    "avgLatency": round(float(r.avg_latency)),
                    "errors": r.errors,
                    "estimatedCost": round(cost, 4),
                }
            )

        return providers

    def get_by_model(self, days: int = 7) -> list[dict]:
        """按模型统计使用量（近 N 天）"""
        from ..api.model_prices import estimate_cost

        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")

        rows = self._db.execute(
            select(
                LLMUsageLogORM.provider_name,
                LLMUsageLogORM.provider_slug,
                LLMUsageLogORM.model,
                func.count().label("requests"),
                func.coalesce(func.sum(LLMUsageLogORM.prompt_tokens), 0).label("prompt_tokens"),
                func.coalesce(func.sum(LLMUsageLogORM.completion_tokens), 0).label("completion_tokens"),
                func.coalesce(func.avg(LLMUsageLogORM.latency_ms), 0).label("avg_latency"),
                func.count().filter(LLMUsageLogORM.status == "error").label("errors"),
            )
            .where(LLMUsageLogORM.created_at >= since)
            .group_by(LLMUsageLogORM.provider_slug, LLMUsageLogORM.model)
            .order_by(func.count().desc())
        ).all()

        return [
            {
                "providerName": r.provider_name,
                "providerSlug": r.provider_slug,
                "model": r.model,
                "requests": r.requests,
                "promptTokens": int(r.prompt_tokens),
                "completionTokens": int(r.completion_tokens),
                "avgLatency": round(float(r.avg_latency)),
                "errors": r.errors,
                "estimatedCost": estimate_cost(r.model, int(r.prompt_tokens), int(r.completion_tokens)),
            }
            for r in rows
        ]

    def get_logs(
        self,
        page: int = 1,
        page_size: int = 20,
        provider: str = "",
        model: str = "",
    ) -> tuple[int, list[dict]]:
        """分页查询使用日志，返回 (total_count, logs)"""
        from ..api.model_prices import estimate_cost

        stmt = select(LLMUsageLogORM).order_by(LLMUsageLogORM.id.desc())
        if provider:
            stmt = stmt.where(LLMUsageLogORM.provider_slug == provider)
        if model:
            stmt = stmt.where(LLMUsageLogORM.model == model)

        total = self._db.execute(select(func.count()).select_from(stmt.subquery())).scalar() or 0
        offset = (page - 1) * page_size
        rows = self._db.execute(stmt.offset(offset).limit(page_size)).scalars().all()

        logs = [
            {
                "id": r.id,
                "providerName": r.provider_name,
                "providerSlug": r.provider_slug,
                "model": r.model,
                "requestType": r.request_type,
                "promptTokens": r.prompt_tokens,
                "completionTokens": r.completion_tokens,
                "latencyMs": r.latency_ms,
                "status": r.status,
                "errorMsg": r.error_msg,
                "estimatedCost": estimate_cost(r.model, r.prompt_tokens, r.completion_tokens),
                "createdAt": r.created_at,
            }
            for r in rows
        ]

        return total, logs

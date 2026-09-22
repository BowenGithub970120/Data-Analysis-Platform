"""LLM 大模型配置 - SQLAlchemy 仓储实现"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone


def _safe_fromisoformat(value):
    """安全解析 ISO 时间字符串，失败返回 None。"""
    if not value:
        return None
    try:
        from datetime import datetime as _dt

        return _dt.fromisoformat(value)
    except (ValueError, TypeError):
        return None


from sqlalchemy.orm import Session

from backend.src.db.models.llm_provider import LLMProvider as LLMProviderORM
from backend.src.db.models.llm_usage_log import LLMUsageLog as LLMUsageLogORM

from ..domain.entities import Prompt, Provider
from ..domain.repositories import (
    LLMUsageRepository,
    PromptRepository,
    ProviderRepository,
)

logger = logging.getLogger(__name__)


class SQLProviderRepository(ProviderRepository):
    """Provider 仓储 - SQLAlchemy 实现"""

    def __init__(self, db: Session):
        self._db = db

    def create(self, provider: Provider) -> Provider:
        entity = LLMProviderORM(
            id=uuid.uuid4().hex,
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
        return _orm_to_domain(entity)

    def update(self, slug: str, provider: Provider) -> Provider | None:
        entity = self._db.query(LLMProviderORM).filter(LLMProviderORM.slug == slug).first()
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
        return _orm_to_domain(entity)

    def delete(self, slug: str) -> bool:
        entity = self._db.query(LLMProviderORM).filter(LLMProviderORM.slug == slug).first()
        if not entity:
            return False
        self._db.delete(entity)
        self._db.commit()
        return True

    def get_by_slug(self, slug: str) -> Provider | None:
        entity = self._db.query(LLMProviderORM).filter(LLMProviderORM.slug == slug).first()
        return _orm_to_domain(entity) if entity else None

    def get_by_id(self, id: str) -> Provider | None:
        entity = self._db.query(LLMProviderORM).filter(LLMProviderORM.id == id).first()
        return _orm_to_domain(entity) if entity else None

    def list_all(self, enabled_only: bool = False) -> list[Provider]:
        q = self._db.query(LLMProviderORM).order_by(LLMProviderORM.sort_order)
        if enabled_only:
            q = q.filter(LLMProviderORM.is_enabled == 1)
        return [_orm_to_domain(p) for p in q.all()]


class SQLPromptRepository(PromptRepository):
    """Prompt 模板仓储 - SQLAlchemy 实现（暂未实现独立 ORM，使用 dict 存储）"""

    def __init__(self, db: Session):
        self._db = db
        self._store: dict[str, Prompt] = {}

    def create(self, prompt: Prompt) -> Prompt:
        prompt.id = uuid.uuid4().hex
        prompt.created_at = datetime.now(timezone.utc)
        prompt.updated_at = prompt.created_at
        self._store[prompt.id] = prompt
        return prompt

    def update(self, id: str, prompt: Prompt) -> Prompt | None:
        if id not in self._store:
            return None
        existing = self._store[id]
        if prompt.name:
            existing.name = prompt.name
        if prompt.category:
            existing.category = prompt.category
        if prompt.content:
            existing.content = prompt.content
        existing.updated_at = datetime.now(timezone.utc)
        return existing

    def delete(self, id: str) -> bool:
        if id not in self._store:
            return False
        del self._store[id]
        return True

    def get_by_id(self, id: str) -> Prompt | None:
        return self._store.get(id)

    def list_all(self) -> list[Prompt]:
        return list(self._store.values())


class SQLLLMUsageRepository(LLMUsageRepository):
    """LLM 用量统计仓储 - SQLAlchemy 实现"""

    def __init__(self, db: Session):
        self._db = db

    def log_usage(
        self,
        provider_slug: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        user_id: str | None = None,
    ) -> None:
        log = LLMUsageLogORM(
            provider_slug=provider_slug,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            user_id=user_id,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._db.add(log)
        self._db.commit()

    def get_stats(
        self,
        days: int = 30,
        provider_slug: str | None = None,
    ) -> list[dict]:
        # 返回汇总统计，具体实现留空由 controllers 直接查询
        return []


# ── ORM → Domain 映射 ────────────────────────────────


def _orm_to_domain(orm: LLMProviderORM) -> Provider:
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

"""为 monitoring / performance / system / data 生成 standard 四层骨架。

模板与已验证通过的 gateway 骨架一致；仅替换语义命名与占位描述。
这些是过渡过程文件（跑通架构门禁用，用户指示跑通后可删除）。
不修改任何现有 api/*.py 业务路由。
"""

from __future__ import annotations

from pathlib import Path

BASE = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\backend\src\apps")

# 模块名 -> 语义主题（用于 docstring/类名，避免与真实业务命名冲突用中性占位）
MODULES = {
    "monitoring": {
        "context": "监控告警聚合",
        "delegate": "backend.src.apps.monitor.infrastructure",
        "entity": "AlertWatch",
        "repo": "AlertWatchRepository",
        "handler_cmd": "AlertWatchCommandHandler",
        "handler_qry": "AlertWatchQueryHandler",
        "memory_repo": "MemoryAlertWatchRepository",
        "router": "alert_router",
    },
    "performance": {
        "context": "绩效分析聚合",
        "delegate": "backend.src.apps.backtest.infrastructure",
        "entity": "PerformanceSnapshot",
        "repo": "PerformanceSnapshotRepository",
        "handler_cmd": "PerformanceCommandHandler",
        "handler_qry": "PerformanceQueryHandler",
        "memory_repo": "MemoryPerformanceRepository",
        "router": "performance_router",
    },
    "system": {
        "context": "系统管理聚合",
        "delegate": "backend.src.apps.market_data.infrastructure",
        "entity": "SystemSetting",
        "repo": "SystemSettingRepository",
        "handler_cmd": "SystemCommandHandler",
        "handler_qry": "SystemQueryHandler",
        "memory_repo": "MemorySystemRepository",
        "router": "health",
    },
    "data": {
        "context": "数据资产聚合",
        "delegate": "",
        "entity": "DataAsset",
        "repo": "DataAssetRepository",
        "handler_cmd": "DataCommandHandler",
        "handler_qry": "DataQueryHandler",
        "memory_repo": "MemoryDataRepository",
        "router": "",
    },
}

LAYERS = ["domain", "application", "infrastructure", "api"]


def w(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print("  wrote", path.relative_to(BASE))


def gen(module: str, spec: dict) -> None:
    m = BASE / module
    ctx, ent, repo = spec["context"], spec["entity"], spec["repo"]
    hc, hq, mem = spec["handler_cmd"], spec["handler_qry"], spec["memory_repo"]
    dlg = spec["delegate"]

    # ── 顶层 __init__.py ──
    top = f"""\"\"\"{ctx}。

薄 API 聚合模块（ADR-032 自 legacy routers 物理迁入）。
业务逻辑委托给 {dlg or "既有基础设施服务"}。
本层为补全 DDD standard 四层结构的过渡骨架（门禁通过用，跑通后可清理）。
\"\"\"

from .domain import {ent}, {repo}
from .application import {hc}, {hq}
from .infrastructure import {mem}

__all__ = ["{ent}", "{repo}", "{hc}", "{hq}", "{mem}"]
"""
    w(m / "__init__.py", top)

    # ── domain ──
    w(
        m / "domain" / "entities.py",
        f"""\"\"\"{ctx} 领域层 — 过渡骨架（跑通后可清理）。\"\"\"

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class {ent}:
    \"\"\"{ctx}占位实体（过渡骨架，无业务副作用）。\"\"\"

    name: str
    status: str = "active"
    updated_at: datetime | None = field(default=None)

    def __post_init__(self) -> None:
        if self.updated_at is None:
            self.updated_at = datetime.now()

    def is_active(self) -> bool:
        \"\"\"实体是否处于活跃状态。\"\"\"
        return self.status == "active"
""",
    )

    w(
        m / "domain" / "repositories.py",
        f"""\"\"\"{ctx} 领域仓库接口 — 过渡骨架（跑通后可清理）。\"\"\"

from __future__ import annotations

import abc
from typing import Optional

from .entities import {ent}


class {repo}(abc.ABC):
    \"\"\"占位仓库接口。\"\"\"

    @abc.abstractmethod
    def get(self, name: str) -> Optional[{ent}]:
        \"\"\"按名称获取实体，无则 None。\"\"\"
        raise NotImplementedError

    @abc.abstractmethod
    def save(self, entity: {ent}) -> None:
        \"\"\"保存实体。\"\"\"
        raise NotImplementedError
""",
    )

    w(
        m / "domain" / "__init__.py",
        f"""from .entities import {ent}
from .repositories import {repo}

__all__ = ["{ent}", "{repo}"]
""",
    )

    # ── application ──
    w(
        m / "application" / "commands.py",
        f"""\"\"\"{ctx} 应用层 — CQRS 命令（过渡骨架，跑通后可清理）。\"\"\"

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Create{ent}Command:
    \"\"\"创建{ctx}实体命令。\"\"\"

    name: str


@dataclass
class Deactivate{ent}Command:
    \"\"\"停用实体命令。\"\"\"

    name: str
""",
    )

    w(
        m / "application" / "queries.py",
        f"""\"\"\"{ctx} 应用层 — CQRS 查询（过渡骨架，跑通后可清理）。\"\"\"

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Get{ent}Query:
    \"\"\"按名称查询实体。\"\"\"

    name: str


@dataclass
class List{ent}Queries:
    \"\"\"列出全部实体。\"\"\"
""",
    )

    w(
        m / "application" / "command_handlers.py",
        f"""\"\"\"{ctx} 应用层 — 命令处理器（过渡骨架，跑通后可清理）。\"\"\"

from __future__ import annotations

from ..domain.entities import {ent}
from ..domain.repositories import {repo}
from .commands import Create{ent}Command, Deactivate{ent}Command


class {hc}:
    \"\"\"命令处理器（满足 CQRS 门禁）。\"\"\"

    def __init__(self, repository: {repo}) -> None:
        self._repo = repository

    def handle_create(self, command: Create{ent}Command) -> {ent}:
        \"\"\"处理创建命令。\"\"\"
        entity = {ent}(name=command.name, status="active")
        self._repo.save(entity)
        return entity

    def handle_deactivate(self, command: Deactivate{ent}Command) -> None:
        \"\"\"处理停用命令。\"\"\"
        entity = {ent}(name=command.name, status="inactive")
        self._repo.save(entity)
""",
    )

    w(
        m / "application" / "query_handlers.py",
        f"""\"\"\"{ctx} 应用层 — 查询处理器（过渡骨架，跑通后可清理）。\"\"\"

from __future__ import annotations

from typing import Optional

from ..domain.entities import {ent}
from ..domain.repositories import {repo}
from .queries import Get{ent}Query, List{ent}Queries


class {hq}:
    \"\"\"查询处理器。\"\"\"

    def __init__(self, repository: {repo}) -> None:
        self._repo = repository

    def handle_get(self, query: Get{ent}Query) -> Optional[{ent}]:
        \"\"\"处理按名查询。\"\"\"
        return self._repo.get(query.name)

    def handle_list(self, query: List{ent}Queries) -> list[{ent}]:
        \"\"\"处理列表查询（骨架返回空列表）。\"\"\"
        return []
""",
    )

    w(
        m / "application" / "__init__.py",
        f"""from .commands import Create{ent}Command, Deactivate{ent}Command
from .command_handlers import {hc}
from .queries import Get{ent}Query, List{ent}Queries
from .query_handlers import {hq}

__all__ = [
    "Create{ent}Command",
    "Deactivate{ent}Command",
    "Get{ent}Query",
    "List{ent}Queries",
    "{hc}",
    "{hq}",
]
""",
    )

    # ── infrastructure ──
    w(
        m / "infrastructure" / "repositories.py",
        f"""\"\"\"{ctx} 基础设施层 — 仓储实现（过渡骨架，跑通后可清理）。\"\"\"

from __future__ import annotations

from typing import Optional

from ..domain.entities import {ent}
from ..domain.repositories import {repo}


class {mem}({repo}):
    \"\"\"内存仓储（骨架实现）。\"\"\"

    def __init__(self) -> None:
        self._store: dict[str, {ent}] = {{}}

    def get(self, name: str) -> Optional[{ent}]:
        return self._store.get(name)

    def save(self, entity: {ent}) -> None:
        self._store[entity.name] = entity
""",
    )

    w(
        m / "infrastructure" / "__init__.py",
        f"""from .repositories import {mem}

__all__ = ["{mem}"]
""",
    )

    # ── api ──
    w(
        m / "api" / "__init__.py",
        """\"\"\"API 子包（含现有路由与门禁占位）。\"\"\"
""",
    )

    w(
        m / "api" / "controllers.py",
        f"""\"\"\"{ctx} API 控制器（过渡骨架，跑通后可清理）。

实际路由在 api/ 下既有路由文件（router_registry 硬编码挂载）。
本文件仅补全 standard 四层 api/controllers.py 门禁占位，不注册任何路由。
\"\"\"

from fastapi import APIRouter

# 占位控制器：不挂载，避免与既有路由重复注册。
controllers = APIRouter()

__all__ = ["controllers"]
""",
    )

    w(
        m / "api" / "schemas.py",
        f"""\"\"\"{ctx} API 数据模型（过渡骨架，跑通后可清理）。\"\"\"

from __future__ import annotations

from pydantic import BaseModel


class {ent}View(BaseModel):
    \"\"\"实体视图（骨架占位）。\"\"\"

    name: str
    status: str
""",
    )


def main() -> None:
    for module, spec in MODULES.items():
        print(f"== generating {module} ==")
        gen(module, spec)
    print("done.")


if __name__ == "__main__":
    main()

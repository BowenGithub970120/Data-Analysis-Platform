# Art Data Platform - 项目架构规则文档

> **版本**: v2.3.0  
> **日期**: 2026-07-25  
> **目的**: 为 ART 量化分析系统项目提供统一的架构规范，确保代码质量、可维护性和团队协作效率。 **状态**: Phase 0-5 已完成，DDD 模块扩展至 19 个

---

## 目录

1. [架构概览](#1-架构概览)
2. [DDD 分层架构规范](#2-ddd-分层架构规范)
3. [CQRS 模式规范](#3-cqrs-模式规范)
4. [测试规范](#4-测试规范)
5. [代码规范](#5-代码规范)
6. [目录结构规范](#6-目录结构规范)
7. [命名规范](#7-命名规范)
8. [错误处理规范](#8-错误处理规范)
9. [日志规范](#9-日志规范)
10. [安全规范](#10-安全规范)
11. [性能优化规范](#11-性能优化规范)
12. [文档规范](#12-文档规范)
13. [代码审查规范](#13-代码审查规范)
14. [持续集成规范](#14-持续集成规范)
15. [总结](#15-总结)
16. [双轨制路由架构规则](#16-双轨制路由架构规则)
17. [独立部署服务架构规则](#17-独立部署服务架构规则)
18. [前端架构规则](#18-前端架构规则)

---

## 1. 架构概览

### 1.1 技术栈

**后端**:

- Python 3.10+
- FastAPI (Web框架)
- SQLAlchemy (ORM)
- Pydantic (数据验证)
- Pandas (数据处理)
- Backtrader (回测引擎)
- sktime (时间序列预测)
- akshare (数据源)
- APScheduler (任务调度)
- Redis/Valkey (L2 缓存)

**前端**:

- Vue 3 ^3.5.21 (框架)
- TypeScript ~5.6.3 (类型安全)
- Element Plus 2.11.2 (UI组件库)
- Pinia ^3.0.3 (状态管理)
- Tailwind CSS ^4.1.14 (原子化样式)
- ECharts ^6.0.0 (数据可视化)
- Supabase (认证)

**数据库**:

- SQLite (开发环境)
- PostgreSQL (生产环境，通过 Supabase)
- Redis 7 (缓存)

**测试**:

- pytest 593 passed / 0 failed / 1 skipped (后端测试)
- vitest 122 passed (前端测试)
- vue-tsc 0 errors (类型检查)

**部署**:

- Docker + Docker Compose (单体/独立部署服务双模式)
- GitHub Actions (CI/CD)

### 1.2 架构图

```
┌─────────────────────────────────────────────────────────────┐
│                    前端 (Vue 3 + TypeScript)               │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐              │
│  │  Pages   │  │Components│  │  Stores  │              │
│  └──────────┘  └──────────┘  └──────────┘              │
└─────────────────────────────────────────────────────────────┘
                            ↓ HTTP/REST
┌─────────────────────────────────────────────────────────────┐
│                   API 层 (FastAPI Routers)                 │
│  - 请求验证 (Pydantic Models)                             │
│  - 依赖注入 (Depends)                                     │
│  - 权限校验 (Auth Middleware)                              │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│               应用层 (Application Layer)                     │
│  ┌──────────────────┐  ┌──────────────────┐              │
│  │ Command Handlers │  │  Query Handlers  │              │
│  └──────────────────┘  └──────────────────┘              │
│  - 应用服务 (Application Services)                         │
│  - 工作流编排            │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│               领域层 (Domain Layer)                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐              │
│  │ Entities │  │ Value Obj│  │Services  │              │
│  └──────────┘  └──────────┘  └──────────┘              │
│  - 核心业务逻辑            │
│  - 业务规则验证            │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│            基础设施层 (Infrastructure Layer)                  │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐         │
│  │Repositories│  │  Database  │  │ External   │         │
│  └────────────┘  └────────────┘  └────────────┘         │
│  - ORM Models (SQLAlchemy)                                 │
│  - 第三方服务适配器                                         │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. DDD 分层架构规范

### 2.1 分层原则

**严格分层**，上层依赖下层，下层不能依赖上层：

```
API Layer (接口层)
    ↓
Application Layer (应用层)
    ↓
Domain Layer (领域层)
    ↓
Infrastructure Layer (基础设施层)
```

### 2.2 各层职责

#### 2.2.1 领域层 (Domain Layer)

**位置**: `src/apps/{module}/domain/`

**职责**:

- 包含核心业务逻辑和业务规则
- 定义实体 (Entities)、值对象 (Value Objects)、领域服务 (Domain Services)
- 不依赖任何外部框架或库

**文件结构**:

```
domain/
├── entities.py           # 实体类
├── value_objects.py     # 值对象
├── domain_services.py   # 领域服务
├── repositories.py      # 仓储接口（抽象）
└── events.py           # 领域事件
```

**示例 - entities.py**:

```python
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

@dataclass
class Backtest:
    """回测实体"""
    id: Optional[int]
    strategy_id: str
    name: str
    status: BacktestStatus
    created_at: datetime

    def cancel(self) -> None:
        """取消回测 - 领域逻辑"""
        if self.status != BacktestStatus.PENDING:
            raise ValueError(f"无法取消状态为 {self.status} 的回测")
        self.status = BacktestStatus.CANCELLED

    def calculate_total_return(self) -> float:
        """计算总回报率 - 领域逻辑"""
        if self.initial_capital == 0:
            return 0.0
        return (self.final_value - self.initial_capital) / self.initial_capital
```

#### 2.2.2 应用层 (Application Layer)

**位置**: `src/apps/{module}/application/`

**职责**:

- 编排领域对象完成用例
- 处理命令 (Commands) 和查询 (Queries)
- 不包含核心业务逻辑，只做编排

**文件结构**:

```
application/
├── commands.py          # 命令定义
├── queries.py          # 查询定义
├── command_handlers.py # 命令处理器
└── query_handlers.py   # 查询处理器
```

**示例 - commands.py**:

```python
from dataclasses import dataclass

@dataclass
class CreateBacktestCommand:
    """创建回测命令"""
    strategy_id: str
    name: str
    start_date: str
    end_date: str
    initial_capital: float
    commission: float
```

**示例 - command_handlers.py**:

```python
class BacktestCommandHandler:
    """回测命令处理器"""

    def __init__(self, repository: BacktestRepository, service: BacktestService):
        self._repository = repository
        self._service = service

    def handle_create_backtest(self, command: CreateBacktestCommand) -> Backtest:
        """处理创建回测命令"""
        # 1. 调用领域服务创建实体
        backtest = self._service.create_backtest(
            strategy_id=command.strategy_id,
            name=command.name,
            # ...
        )

        # 2. 持久化
        return self._repository.save(backtest)
```

#### 2.2.3 基础设施层 (Infrastructure Layer)

**位置**: `src/apps/{module}/infrastructure/`

**职责**:

- 实现领域层定义的仓储接口
- 提供技术服务（数据库访问、外部API调用等）
- 适配第三方库

**文件结构**:

```
infrastructure/
├── repositories.py      # 仓储实现 (SQLAlchemy)
├── data_feed.py        # 数据馈送适配器
├── engine_adapter.py   # 回测引擎适配器
└── strategy_registry.py # 策略注册器
```

**示例 - repositories.py**:

```python
from sqlalchemy.orm import Session
from backend.src.apps.backtest.domain.repositories import BacktestRepository
from backend.src.apps.backtest.domain.entities import Backtest
from backend.db.models.backtest_ddd import BacktestModel

class SQLAlchemyBacktestRepository(BacktestRepository):
    """Backtest 仓储的 SQLAlchemy 实现"""

    def __init__(self, session: Session):
        self._session = session

    def save(self, backtest: Backtest) -> Backtest:
        """保存回测"""
        # 转换领域实体 → ORM 模型
        model = self._to_model(backtest)
        self._session.add(model)
        self._session.commit()
        return self._to_entity(model)

    def get_by_id(self, backtest_id: int) -> Optional[Backtest]:
        """根据ID获取回测"""
        model = self._session.query(BacktestModel).filter_by(id=backtest_id).first()
        if model is None:
            return None
        return self._to_entity(model)
```

#### 2.2.4 API 层 (API Layer)

**位置**: `src/apps/{module}/api/`

**职责**:

- 处理 HTTP 请求
- 请求参数验证
- 调用应用层
- 返回 HTTP 响应

**文件结构**:

```
api/
├── router.py           # FastAPI 路由定义
├── schemas.py         # Pydantic 请求/响应模型
└── dependencies.py    # 依赖注入
```

**示例 - router.py**:

```python
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.db.engine import get_db

router = APIRouter(prefix="/api/backtest", tags=["backtest"])

@router.post("")
async def create_backtest(
    request: BacktestCreateRequest,
    db: Session = Depends(get_db),
    handler: BacktestCommandHandler = Depends(get_backtest_command_handler),
):
    """创建回测"""
    command = CreateBacktestCommand(
        strategy_id=request.strategy_id,
        name=request.name,
        # ...
    )
    backtest = handler.handle_create_backtest(command)
    return BacktestResponse.from_entity(backtest)
```

### 2.3 依赖注入规范

**使用 FastAPI 的 Depends 实现依赖注入**:

```python
# application/dependencies.py
from sqlalchemy.orm import Session
from fastapi import Depends
from backend.db.engine import get_db

def get_backtest_repository(db: Session = Depends(get_db)):
    return SQLAlchemyBacktestRepository(db)

def get_backtest_service():
    return BacktestService()

def get_backtest_command_handler(
    repository = Depends(get_backtest_repository),
    service = Depends(get_backtest_service),
):
    return BacktestCommandHandler(repository, service)
```

---

### 2.5 架构模式声明

部分模块因业务特性不需要标准 CQRS 模式，可在 `__init__.py` 中声明 `service-only` 模式，跳过 CQRS 相关检查。

**声明方式**：

```python
# backend/src/apps/scheduler/__init__.py
__architecture_pattern__ = "service-only"
```

**支持的模式**：

| 模式               | 说明                     | CQRS 检查 |
| ------------------ | ------------------------ | --------- |
| `standard`（默认） | 标准 DDD + CQRS          | ✅ 执行   |
| `service-only`     | 使用 service 类，无 CQRS | ❌ 跳过   |

**`service-only` 模式各层必需文件**：`domain/entities.py` · `application/services.py` · `infrastructure/repositories.py` · `api/controllers.py`

> 参考实现：`scripts/architecture_check.py` 读取 `__architecture_pattern__` 后自动调整检查清单。

---

## 3. CQRS 模式规范

### 3.1 CQRS 原则

**命令查询分离 (Command Query Responsibility Segregation)**:

- **命令 (Command)**: 修改状态的操作用于写入
- **查询 (Query)**: 读取数据的操作用于查询
- 命令和查询使用不同的模型和处理器

### 3.2 命令规范

**命名**: `{Action}{Entity}Command`

**示例**:

```python
# 命令定义
@dataclass
class CreateBacktestCommand:
    strategy_id: str
    name: str
    # ...

@dataclass
class RunBacktestCommand:
    backtest_id: int

@dataclass
class CancelBacktestCommand:
    backtest_id: int
```

**命令处理器**:

```python
class BacktestCommandHandler:
    def handle_create_backtest(self, command: CreateBacktestCommand) -> Backtest:
        # 处理创建逻辑
        pass

    def handle_run_backtest(self, command: RunBacktestCommand) -> Backtest:
        # 处理运行逻辑
        pass
```

### 3.3 查询规范

**命名**: `{Action}{Entity}Query`

**示例**:

```python
# 查询定义
@dataclass
class GetBacktestQuery:
    backtest_id: int

@dataclass
class ListBacktestsQuery:
    page: int = 1
    page_size: int = 10
    status: Optional[str] = None

@dataclass
class GetBacktestTradesQuery:
    backtest_id: int
    page: int = 1
    page_size: int = 10
```

**查询处理器**:

```python
class BacktestQueryHandler:
    def handle_get_backtest(self, query: GetBacktestQuery) -> Optional[Backtest]:
        # 处理查询逻辑
        pass

    def handle_list_backtests(self, query: ListBacktestsQuery) -> tuple[list[Backtest], int]:
        # 处理列表查询
        pass
```

---

## 4. 测试规范

### 4.1 测试金字塔

```
        /\
       /E2E\     (端到端测试 - 少量)
      /______\
     /\      /\
    /  \    /  \  (集成测试 - 适量)
   /    \__/    \
  /\    /\    /\
 /  \  /  \  /  \ (单元测试 - 大量)
/____\/____\/____\
```

### 4.2 测试类型

#### 4.2.1 单元测试

**位置**: `tests/test_{module}_{unit}.py`

**命名**: `test_{module}_{unit}.py`

**示例**: `tests/test_backtest_engine_adapter.py`

**规范**:

- 测试文件必须与生产代码一一对应
- 使用 Mock 隔离外部依赖
- 每个测试方法只测试一个功能点
- 覆盖率要求: **≥ 80%**（核心模块 ≥ 90%）

**示例**:

```python
import unittest
from unittest.mock import MagicMock, patch

class TestBacktraderAdapter(unittest.TestCase):
    """测试 BacktraderAdapter"""

    def setUp(self):
        """设置测试"""
        self.mock_bt = MagicMock()
        # ...

    def test_init_success(self):
        """测试成功初始化"""
        adapter = BacktraderAdapter(
            initial_capital=1000000.0,
            commission=0.0003,
        )
        assert adapter.initial_capital == 1000000.0

    def test_run_success(self):
        """测试成功执行回测"""
        # 使用 Mock 隔离 backtrader
        with patch('src.apps.backtest.infrastructure.engine_adapter._BACKTRADER_AVAILABLE', True):
            adapter = BacktraderAdapter()
            # ...
```

#### 4.2.2 集成测试

**位置**: `tests/integration/test_{module}.py`

**规范**:

- 测试多个组件的集成
- 可以使用真实数据库（测试数据库）
- 避免使用 Mock

#### 4.2.3 端到端测试

**位置**: `tests/e2e/test_{feature}.py`

**规范**:

- 测试完整用户流程
- 使用 TestClient 模拟 HTTP 请求

**示例**:

```python
from fastapi.testclient import TestClient

def test_create_and_run_backtest():
    client = TestClient(app)

    # 1. 创建回测
    response = client.post("/api/backtest", json={
        "strategy_id": "strategy_001",
        "name": "测试回测",
        # ...
    })
    assert response.status_code == 200
    backtest_id = response.json()["id"]

    # 2. 运行回测
    response = client.post(f"/api/backtest/{backtest_id}/run")
    assert response.status_code == 200
```

### 4.3 测试命名规范

**测试方法命名**: `test_{method_name}_{scenario}`

**示例**:

- `test_init_success`
- `test_init_default_values`
- `test_run_success`
- `test_run_no_strategy_raises`
- `test_run_no_data_raises`

### 4.4 测试覆盖率要求

| 模块类型                    | 覆盖率要求 | 说明                             |
| --------------------------- | ---------- | -------------------------------- |
| 领域层 (Domain)             | ≥ 90%      | 核心业务逻辑，必须充分测试       |
| 应用层 (Application)        | ≥ 80%      | 编排逻辑，需要测试主要流程       |
| 基础设施层 (Infrastructure) | ≥ 70%      | 适配器和仓储，可以适量减少       |
| API 层 (API)                | ≥ 60%      | 主要是路由测试，可以依赖集成测试 |

**测量覆盖率**:

```bash
# 后端
python -m pytest --cov=src --cov-report=term-missing --cov-report=html

# 前端
pnpm run test:coverage
```

### 4.5 测试最佳实践

1. **AAA 模式**: Arrange (准备) → Act (执行) → Assert (断言)
2. **单一断言**: 每个测试方法只测试一个功能点
3. **Mock 外部依赖**: 使用 unittest.mock 隔离数据库、网络等
4. **测试独立**: 测试之间不能相互依赖
5. **测试快速**: 单元测试应该在毫秒级完成

---

## 5. 代码规范

### 5.1 Python 代码规范

**遵循**: PEP 8 + 项目定制规则

**工具**:

- `ruff` (代码检查 + 格式化)
- `mypy` (类型检查)

**配置文件**: `pyproject.toml`

```toml
[tool.ruff]
target-version = "py310"
line-length = 120
select = ["E", "F", "I", "N", "W", "UP", "B", "SIM"]

[tool.ruff.isort]
known-first-party = ["backend", "src"]
```

### 5.2 TypeScript/Vue 代码规范

**遵循**: ESLint + Prettier

**工具**:

- `eslint` (代码检查)
- `prettier` (代码格式化)

**配置文件**: `.eslintrc.js`, `.prettierrc`

### 5.3 注释规范

**文档字符串 (Docstring)**:

- 使用 Google 风格
- 所有公共方法必须有 docstring

**示例**:

```python
def add_strategy(self, strategy_class: type, **params) -> "BacktraderAdapter":
    """
    添加策略

    Args:
        strategy_class: Backtrader 策略类
        **params: 策略参数

    Returns:
        self (支持链式调用)

    Raises:
        ValueError: 策略类无效
    """
    pass
```

**行内注释**:

- 使用英文或中文，保持一致性
- 注释应该说明"为什么"，而不是"是什么"

### 5.4 类型注解规范

**所有函数必须有类型注解**:

```python
from typing import Optional, List, Dict

def get_backtest(
    backtest_id: int,
    include_trades: bool = False,
) -> Optional[Backtest]:
    """获取回测详情"""
    pass
```

---

## 6. 目录结构规范

### 6.1 后端目录结构

```
backend/
├── src/
│   └── apps/
│       └── {module}/
│           ├── __init__.py
│           ├── api/              # API 层
│           │   ├── __init__.py
│           │   ├── router.py
│           │   ├── schemas.py
│           │   └── dependencies.py
│           ├── application/      # 应用层
│           │   ├── __init__.py
│           │   ├── commands.py
│           │   ├── queries.py
│           │   ├── command_handlers.py
│           │   └── query_handlers.py
│           ├── domain/           # 领域层
│           │   ├── __init__.py
│           │   ├── entities.py
│           │   ├── value_objects.py
│           │   ├── services.py
│           │   ├── repositories.py  # 抽象接口
│           │   └── events.py
│           └── infrastructure/   # 基础设施层
│               ├── __init__.py
│               ├── repositories.py  # 接口实现
│               ├── adapters/       # 外部服务适配器
│               └── migrations/     # 数据库迁移脚本
├── tests/
│   ├── test_{module}_api.py
│   ├── test_{module}_application.py
│   ├── test_{module}_domain.py
│   ├── test_{module}_infrastructure.py
│   └── fixtures/           # 测试固件
├── db/
│   ├── models/            # SQLAlchemy ORM 模型
│   ├── engine.py          # 数据库连接
│   └── migrations/        # Alembic 迁移
├── services/              # 业务服务
└── utils/                # 工具函数
```

### 6.2 前端目录结构

```
frontend/src/
├── api/                  # API 请求封装
├── assets/              # 静态资源
├── components/          # 通用组件
├── composables/         # 组合式函数
├── layouts/             # 布局组件
├── pages/               # 页面组件
├── router/              # 路由配置
├── stores/              # Pinia 状态管理
├── styles/              # 全局样式
├── types/               # TypeScript 类型定义
└── utils/               # 工具函数
```

---

## 7. 命名规范

### 7.1 Python 命名

| 元素     | 规范               | 示例                 |
| -------- | ------------------ | -------------------- |
| 模块名   | 小写，下划线分隔   | `engine_adapter.py`  |
| 类名     | 首字母大写，驼峰   | `BacktraderAdapter`  |
| 方法名   | 小写，下划线分隔   | `add_strategy()`     |
| 常量     | 全大写，下划线分隔 | `MAX_RETRY_COUNT`    |
| 私有方法 | 前缀下划线         | `_extract_results()` |
| 保护方法 | 前缀单下划线       | `_validate()`        |

### 7.2 TypeScript/Vue 命名

| 元素     | 规范               | 示例               |
| -------- | ------------------ | ------------------ |
| 文件名   | 小写，连字符分隔   | `backtest-hub.vue` |
| 组件名   | 首字母大写，驼峰   | `BacktestHub`      |
| 变量名   | 驼峰               | `backtestId`       |
| 常量     | 全大写，下划线分隔 | `MAX_RETRY_COUNT`  |
| 私有方法 | 前缀下划线         | `_validate()`      |

### 7.3 数据库命名

| 元素   | 规范                     | 示例                         |
| ------ | ------------------------ | ---------------------------- |
| 表名   | 小写，下划线分隔         | `quant_backtests`            |
| 字段名 | 小写，下划线分隔         | `created_at`                 |
| 索引名 | `idx_{table}_{columns}`  | `idx_quant_backtests_status` |
| 外键名 | `fk_{table}_{ref_table}` | `fk_orders_backtests`        |

---

## 8. 错误处理规范

### 8.1 异常类型

**领域异常**:

```python
class BacktestNotFoundError(Exception):
    """回测不存在"""
    pass

class InvalidBacktestStatusError(Exception):
    """回测状态无效"""
    pass
```

**应用异常**:

```python
class ApplicationError(Exception):
    """应用层异常"""
    pass
```

### 8.2 错误处理模式

**层级化错误处理**:

```python
# API 层 - 捕获所有异常，返回 HTTP 响应
@router.post("/api/backtest")
async def create_backtest(request: BacktestCreateRequest):
    try:
        handler.handle_create_backtest(command)
    except BacktestNotFoundError:
        raise HTTPException(status_code=404, detail="回测不存在")
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="内部服务器错误")

# 应用层 - 转换领域异常为应用异常
def handle_create_backtest(self, command: CreateBacktestCommand):
    try:
        return self._service.create_backtest(...)
    except InvalidBacktestStatusError as e:
        raise ApplicationError(f"无法创建回测: {e}")

# 领域层 - 抛出领域异常
def cancel(self):
    if self.status != BacktestStatus.PENDING:
        raise InvalidBacktestStatusError(f"无法取消状态为 {self.status} 的回测")
```

### 8.3 错误日志规范

**记录足够的上下文信息**:

```python
logger.error(
    f"Failed to run backtest: backtest_id={backtest_id}, "
    f"strategy_id={strategy_id}, error={e}",
    exc_info=True,  # 记录堆栈跟踪
)
```

---

## 9. 日志规范

### 9.1 日志级别

| 级别     | 使用场景       | 示例                                              |
| -------- | -------------- | ------------------------------------------------- |
| DEBUG    | 详细的调试信息 | `logger.debug(f"Strategy parameters: {params}")`  |
| INFO     | 重要的业务流程 | `logger.info(f"Backtest started: {backtest_id}")` |
| WARNING  | 潜在的问题     | `logger.warning(f"Cache miss: key={key}")`        |
| ERROR    | 错误信息       | `logger.error(f"Failed to run backtest: {e}")`    |
| CRITICAL | 严重错误       | `logger.critical("Database connection lost")`     |

### 9.2 日志格式

**使用结构化日志**:

```python
# 好的日志
logger.info(
    "Backtest completed",
    extra={
        "backtest_id": backtest.id,
        "total_return": backtest.total_return,
        "sharpe_ratio": backtest.sharpe_ratio,
    }
)

# 避免的日志
logger.info(f"Backtest {backtest.id} completed with return {backtest.total_return}")
```

### 9.3 敏感信息处理

**不要记录敏感信息**:

```python
# 好的做法
logger.info(f"User logged in: user_id={user.id}")

# 坏的做法
logger.info(f"User logged in: password={user.password}")  # 禁止！
```

---

## 10. 安全规范

### 10.1 输入验证

**所有用户输入必须验证**:

```python
from pydantic import BaseModel, validator

class BacktestCreateRequest(BaseModel):
    strategy_id: str
    name: str
    initial_capital: float

    @validator("initial_capital")
    def initial_capital_must_be_positive(cls, v):
        if v <= 0:
            raise ValueError("initial_capital must be positive")
        return v
```

### 10.2 SQL 注入防护

**使用参数化查询**:

```python
# 好的做法
result = db.execute(
    "SELECT * FROM backtests WHERE id = ?",
    (backtest_id,)
)

# 坏的做法（禁止！）
result = db.execute(
    f"SELECT * FROM backtests WHERE id = {backtest_id}"
)
```

### 10.3 身份验证和授权

**所有 API 必须验证身份**:

```python
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer

security = HTTPBearer()

@router.get("/api/backtest/{backtest_id}")
async def get_backtest(
    backtest_id: int,
    token: str = Depends(security),
):
    # 验证 token
    user = auth.verify_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    # ...
```

---

## 11. 性能优化规范

### 11.1 数据库查询优化

**使用索引**:

```python
__table_args__ = (
    Index("idx_backtests_status", "status"),
    Index("idx_backtests_created_at", "created_at"),
)
```

**避免 N+1 查询**:

```python
# 好的做法 - 使用 joinload
backtests = db.query(Backtest).options(
    joinedload(Backtest.orders)
).all()

# 坏的做法 - N+1 查询
backtests = db.query(Backtest).all()
for backtest in backtests:
    orders = db.query(Order).filter_by(backtest_id=backtest.id).all()
```

### 11.2 缓存策略

**使用 Redis 缓存热点数据**:

```python
from backend.core.cache import CacheManager

cache = CacheManager()

async def get_strategy(strategy_id: str):
    # 1. 先查缓存
    cache_key = f"strategy:{strategy_id}"
    cached = await cache.get(cache_key)
    if cached:
        return cached

    # 2. 查数据库
    strategy = db.query(Strategy).filter_by(id=strategy_id).first()

    # 3. 写入缓存
    await cache.set(cache_key, strategy, ttl=3600)

    return strategy
```

### 11.3 异步处理

**耗时操作使用异步任务**:

```python
from celery import Celery

celery = Celery("tasks")

@celery.task
def run_backtest_task(backtest_id: int):
    """异步运行回测"""
    # 耗时操作
    pass

# API 层 - 立即返回，后台执行
@router.post("/api/backtest/{backtest_id}/run")
async def run_backtest(backtest_id: int):
    task = run_backtest_task.delay(backtest_id)
    return {"task_id": task.id, "status": "pending"}
```

---

## 12. 文档规范

### 12.1 代码文档

**所有公共 API 必须有文档字符串**:

```python
def calculate_sharpe_ratio(
    returns: list[float],
    risk_free_rate: float = 0.0,
) -> float:
    """
    计算夏普比率

    Args:
        returns: 收益率列表
        risk_free_rate: 无风险利率（默认 0.0）

    Returns:
        夏普比率

    Example:
        >>> calculate_sharpe_ratio([0.01, 0.02, -0.01])
        1.5
    """
    pass
```

### 12.2 API 文档

**使用 FastAPI 的自动文档生成**:

```python
@router.post(
    "/api/backtest",
    tags=["backtest"],
    summary="创建回测",
    description="创建一个新的回测任务",
    response_description="创建的回测详情",
)
async def create_backtest(request: BacktestCreateRequest):
    """创建回测

    - **strategy_id**: 策略ID
    - **name**: 回测名称
    - **start_date**: 开始日期
    - **end_date**: 结束日期
    """
    pass
```

### 12.3 README 规范

**每个模块必须有 README.md**:

````markdown
# Backtest Module

## 概述

回测模块负责...

## 目录结构

- `api/`: API 路由
- `application/`: 应用层
- ...

## 使用示例

```python
from src.apps.backtest import ...

# 创建回测
backtest = create_backtest(...)
```
````

## 测试

```bash
python -m pytest tests/test_backtest_*.py -v
```

````

---

## 13. 代码审查规范

### 13.1 Pull Request 规范

**PR 标题格式**: `{type}: {description}`

**类型**:
- `feat`: 新功能
- `fix`: Bug 修复
- `refactor`: 重构
- `test`: 测试
- `docs`: 文档
- `chore`: 构建/工具

**示例**:
- `feat: 添加回测策略优化功能`
- `fix: 修复回测结果计算错误`
- `refactor: 重构回测模块为 DDD 架构`

### 13.2 代码审查清单

**审查者必须检查**:
- [ ] 代码是否符合架构规范？
- [ ] 是否有足够的测试覆盖？
- [ ] 是否有必要的文档？
- [ ] 是否有潜在的性能问题？
- [ ] 是否有安全问题？
- [ ] 代码是否易于理解？

---

## 14. 持续集成规范

### 14.1 CI 流程

```yaml
# .github/workflows/ci.yml
name: CI

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: "3.10"
      - run: pip install -r requirements.txt
      - run: pip install -r requirements-dev.txt
      - run: python -m pytest --cov=src --cov-fail-under=80
      - run: python -m ruff check src/
      - run: python -m mypy src/
````

### 14.2 质量门禁

**必须通过的检查**:

- ✅ 所有测试通过
- ✅ 测试覆盖率 ≥ 80%
- ✅ ruff 检查无错误
- ✅ mypy 类型检查无错误
- ✅ 所有 PR 至少 1 人审查通过

---

## 15. 总结

本架构规则文档为 ART 量化分析系统项目提供了全面的开发规范，包括：

1. **DDD 分层架构** - 确保代码组织清晰
2. **CQRS 模式** - 分离命令和查询
3. **测试规范** - 确保代码质量
4. **代码规范** - 保持代码一致性
5. **安全规范** - 保护用户数据
6. **性能优化** - 提供最佳实践
7. **双轨制路由** - Legacy + DDD 共存架构
8. **独立部署规范** - 可选独立部署服务模式（模块化单体 + Docker Compose）

**所有开发人员必须遵循本规范**。如有疑问或建议，请在团队会议上讨论并更新本文档。

---

## 16. 双轨制路由架构规则

### 16.1 核心原则

本系统采用 **Legacy + DDD 双轨制**路由架构，所有路由通过 `router_registry.py` 统一注册。

**规则**：

- 所有新路由必须在 `_ROUTER_GROUPS` 中注册
- 所有 router 的 prefix 必须在 `_EXPECTED_PREFIXES` 中声明
- 启动时自动验证 prefix 配置，不匹配时记录 WARNING

### 16.2 Legacy 路由规则

- **永久保留**的 Legacy 模块：Beef（59 端点）、Sktime（21 端点）
- 薄路由 + Service 层，架构健康，**禁止**迁移至 DDD
- Backtrader/Performance 等域保持 Legacy 薄路由模式

### 16.3 DDD 路由规则

- 19 个 DDD 模块全部激活：article, backtest, business, **code_generator**, crawler (含 **cattle_global** 子模块), crm, **dashboard**, datacenter, **futures_discount**, iam, **llm_settings**, **macro_analysis**, market_data, monitor, **ollama**, **scheduler**（service-only）, strategies, trading
- 每个模块必须遵循四层架构：api → application → domain → infrastructure
- CQRS 模式：18 个 standard 模块使用命令（commands + command_handlers）和查询（queries + query_handlers）分离；scheduler 模块使用 service-only 模式（详见 §2.5）
- 领域事件（domain/events.py）用于解耦模块间通信
- **Legacy 域**：shipping_freight（运价模块）作为 Legacy 域保留，不迁移 DDD

### 16.4 路由前缀约定

```
/api/v1/{domain}              标准 DDD 路由
/api/v1/{domain}/{sub}        子域路由（如 /api/v1/iam/auth）
/api/{domain}                 非 v1 前缀（历史原因，不再新增）
/metrics                      系统指标
/ws/{domain}                  WebSocket
/health                       健康检查
```

---

## 17. 独立部署服务架构规则

> **架构说明**：各服务通过 `router_registry` 共享代码库，属于 **模块化单体 + 独立部署** 模式，非进程隔离微服务（无独立 DB 连接池/故障域隔离）。

### 17.1 部署模式

- **单体模式**（默认）：所有路由注册在一个 FastAPI 实例中，运行在端口 8002
- **独立部署模式**（可选）：4 个独立服务，通过 API Gateway 统一入口

### 17.2 服务边界

| 服务           | 端口 | 职责                                   |
| -------------- | ---- | -------------------------------------- |
| API Gateway    | 8002 | 统一入口、路由转发、认证               |
| Quant Service  | 8003 | 量化交易（回测、策略、因子、模拟交易） |
| Market Service | 8004 | 市场数据（行情、洞察、时序预测）       |
| System Service | 8005 | 系统管理（认证、文章、爬虫、库存等）   |

### 17.3 服务间通信规则

1. 服务间通过 HTTP 通信，禁止直接数据库共享
2. API Gateway 负责路由转发和认证，业务逻辑在各服务内部
3. Redis 缓存可跨服务共享（通过同一个 Redis 实例）
4. 每个服务必须实现 `/health` 健康检查端点
5. Docker 部署时所有服务在同一 `art-network` 网络中

---

## 18. 前端架构规则

### 18.1 Pinia Store 规则

- **禁止**从 `pinia` 直接导入 `storeToRefs`，必须从 `@/store` 导入安全版本
- 所有 Store 使用 Composition API（`defineStore` + `setup` 函数风格）
- 复杂 Store（>500 行）必须使用 Facade 模式拆分
- 持久化使用 `pinia-plugin-persistedstate` + `StorageKeyManager` 版本化键

### 18.2 TypeScript 规则

- `noImplicitAny: true` + `strictNullChecks: true` 已启用（Phase 1 完成）
- 禁止使用 `any` 类型（除外部库兼容场景）
- API 类型必须在 `src/types/` 中定义，禁止在组件中 inline 定义

### 18.3 API 层规则

- 使用 `createApi` 工厂创建 API 客户端，禁止直接 `fetch`（SSE/文件上传除外）
- API 文件按业务域组织在 `src/api/` 下
- SSE 流使用 `createSSEStream` 或 `authFetch`

### 18.5 CSS 变量命名规范

**强制前缀规则**：

| 前缀        | 范围                         | 状态       |
| ----------- | ---------------------------- | ---------- |
| `--qa-*`    | 量化分析模块全局变量         | **强制**   |
| `--quant-*` | 量化语义变量（色/字体/间距） | **强制**   |
| `--art-*`   | 全局设计系统变量             | **强制**   |
| `--el-*`    | Element Plus 变量            | 可继续使用 |
| `--pt-*`    | paper-trade 私有变量         | **已废弃** |
| `--mon-*`   | monitor 私有变量             | **已废弃** |
| `--bh-*`    | backtest-hub 私有变量        | **已废弃** |
| `--fa-*`    | factor 私有变量              | **已废弃** |

**`--qa-*` 标准变量集**（内联样式声明）：

```scss
// 面板基础变量（所有 quant-analysis 子模块必须使用）
--qa-bg          // 页面背景色
--qa-panel       // 面板/卡片背景
--qa-border      // 边框色
--qa-text        // 主文本色
--qa-text-sub    // 次级文本色
--qa-shadow      // 阴影值

// 语义色（引用 --quant-* 而非重复定义）
--qa-accent      // 强调色（= --quant-accent）
```

**涨跌色规范**（A股惯例：红涨绿跌）：

```scss
.up {
  color: var(--el-color-danger, #f56c6c);
} // 红涨 ✅
.down {
  color: var(--el-color-success, #67c23a);
} // 绿跌 ✅
```

**规则**：

1. 所有 CSS 自定义属性必须使用表中规定的标准前缀
2. 主题色统一引用 `--quant-accent`，禁止使用 `--theme-color`
3. 新增组件时，**必须**使用 `--qa-*` 前缀，禁止使用 `--pt-` / `--mon-` / `--bh-` / `--fa-`
4. 回测结果展示类（如 `--bh-overview`, `--bh-tab-accent`）作为 BEM 类修饰符可保留，但核心 CSS 变量必须迁移

**迁移状态**（2026-05-18）：

| 文件 | 状态 | 说明 |
| --- | --- | --- |
| `paper-trade/index.vue` | ✅ 已迁移 | `--pt-*` → `--qa-*` |
| `monitor/index.vue` | ✅ 已迁移 | `--mon-*` → `--qa-*` |
| `backtest-hub/index.vue` | ✅ 已迁移 | `--bh-shell-*` → `--qa-*` + `--theme-color` → `--quant-accent` |
| `factor/index.vue` | ✅ 已迁移 | `--fa-surface-*` → `--qa-*` |
| `quant-common.scss` | ✅ 已迁移 | `--default-border` / `--default-box-color` → `--quant-*` |

---

## §19 数据源隔离规范（Single-Source-Per-Table）

### 约束定义

单表只由单一数据源写入。库级（国家 = `.db`）可聚合多源表，但每表必须单源。每张数据表须含不可变 `source TEXT NOT NULL`：写入方固定、运行时不可改源；跨源数据须落各自归属表。

### 适用边界

适用所有 `.db` 数据业务表（含 crawler 写入表）。豁免：运维元数据表（`fetch_state`、`_meta`、`*_reports_index`）。

### 合规自查清单

- [ ] 每张数据表含不可变 `source` 列？
- [ ] 写入用 `DELETE WHERE source='X'`，非整表 `DELETE`？
- [ ] `UNIQUE` 含 `source`（如 `(date, source, …)`）？
- [ ] 新源数据未并入他源表？

### 违规处理流程

1. PR 审查拦截（对照自查清单）。
2. 已合入则回滚覆盖写、补 `source` 列与复合 `UNIQUE`。
3. 报障工程保障团队并记入技术债审计。
4. 复盘更新本文档。

### 铁律口诀

一表一源，source 到底；跨源必另表，整表删写是大忌。

### 常见误区警示

同库 ≠ 同源；整表 `DELETE+INSERT` 会清他源；漏 `source` 致无法溯源。

**文档维护**:

- 本文档由架构团队维护
- 重大变更需经过团队讨论
- 每季度审查一次，确保规范时效性

**版本历史**:

- v2.3.0 (2026-07-25): DDD 模块扩展至 19 个（新增 dashboard, futures_discount, llm_settings, macro_analysis, ollama）；加入 crawler/cattle_global 子模块说明；加入 shipping_freight Legacy 域；更新双轨制模块列表
- v2.2.0 (2026-05-21): 修复 pytest 数值（593/0/1）；新增架构模式声明机制（**architecture_pattern**）；scheduler 标注为 service-only 模式
- v2.1.0 (2026-05-18): 新增 CSS 变量命名规范（--qa-\* 前缀强制）；更新迁移状态表；文档体系完成
- v2.0.0 (2026-05-18): 更新至 Phase 0-3 完成状态；新增微服务架构规则；新增双轨制路由规则；更新覆盖率至 48%+；新增 DDD 模块规则
- v1.0.0 (2025-01-01): 初始版本

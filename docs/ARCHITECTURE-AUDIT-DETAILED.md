# 后端架构设计审计报告

**审计范围**: `backend/` 目录 **审计日期**: 2026-10-03 **审计维度**: 目录结构 / 模块划分 / 双轨边界 / 依赖方向 / CQRS / 事件总线 / 配置管理

---

## 问题总览

| 严重程度        | 数量   |
| --------------- | ------ |
| 严重 (Critical) | 5      |
| 高 (High)       | 10     |
| 中 (Medium)     | 8      |
| 低 (Low)        | 6      |
| **合计**        | **29** |

---

## 一、目录结构与分层问题

### 问题 1：Domain 层反向依赖基础设施层（严重）

**位置**:

- `backend/src/apps/crawler/cattle_global/domain/services.py:32`
- `backend/src/apps/market_insight/domain/config.py:128-129,186-187,254-255,327-328,404-405`

**问题描述**: DDD 分层架构的核心原则是依赖方向由外向内：`interfaces → application → domain ← infrastructure`。Domain 层作为最内层，不应依赖任何外部技术框架或具体实现。

但实际发现：

- `crawler/cattle_global/domain/services.py` 第 32 行直接 `from backend.src.db.models.crawl_log import CrawlStatus`，将 DB 层的枚举类型直接引入 domain 层。
- `market_insight/domain/config.py` 中 5 处直接 `from backend.src.db.engine import get_sync_session` 和 `from backend.src.db.models.market_insight import MarketInsightForecastVersion`，在 domain 层文件中直接操作数据库会话和 ORM 模型。

这导致 domain 层与 SQLAlchemy / 具体数据库模型强耦合，违反了"领域层独立于基础设施"的核心原则。

**严重程度**: 严重 (Critical)

**改进建议**:

1. 将 `CrawlStatus` 等领域枚举定义移到 domain 层（如 `domain/value_objects.py` 或 `domain/entities.py`），infrastructure 层做映射转换。
2. 将 `market_insight/domain/config.py` 中的数据库操作全部迁移到 `infrastructure/` 层。domain 层只保留纯业务逻辑和接口定义（ABC）。
3. 在 CI 中增加架构门禁规则：禁止 `**/domain/*.py` 中出现 `from backend.src.db` 或 `from sqlalchemy` 的 import。

---

### 问题 2：API 层直接依赖 Infrastructure 层，绕过 Application 层（严重）

**位置**: 涉及至少 15+ 个模块，典型文件包括：

- `backend/src/apps/backtest/api/controllers.py:17-19`
- `backend/src/apps/backtest/api/backtrader_router.py:27`
- `backend/src/apps/backtest/api/comparison_router.py:18`
- `backend/src/apps/backtest/api/regime_router.py:13`
- `backend/src/apps/backtest/api/experiment_router.py:16`
- `backend/src/apps/strategies/api/strategy_router.py:15`
- `backend/src/apps/strategies/api/factor_router*.py` (多处)
- `backend/src/apps/trading/api/paper_trade_router.py:15`
- `backend/src/apps/trading/api/exchange_router.py:13`
- `backend/src/apps/workflow/api/workflow_router.py:31`
- `backend/src/apps/monitor/api/controllers.py:17`
- `backend/src/apps/business/api/controllers.py:29`
- `backend/src/apps/crawler/api/controllers.py:36`
- `backend/src/apps/crm/api/controllers.py:44`

**问题描述**: 在规范的 DDD 四层架构中，API 层（interfaces）应该只依赖 Application 层（通过 Command/Query Handler 调用用例），而不应该直接依赖 Infrastructure 层。

但实际情况是，绝大多数模块的 API 层直接 import infrastructure 层的 service、repository、engine 等具体实现。例如 `backtest/api/controllers.py` 直接导入：

```python
from ..infrastructure.data_feed import get_available_data_source, get_data_feed
from ..infrastructure.engine_adapter import BacktraderAdapter
from ..infrastructure.repositories import SQLAlchemyBacktestRepository
```

这使得 Application 层的 CQRS 骨架（commands/queries/handlers）形同虚设，起不到用例编排和隔离基础设施的作用。

**严重程度**: 严重 (Critical)

**改进建议**:

1. 短期：所有 API 层调用必须通过 `application/command_handlers.py` 和 `application/query_handlers.py` 中转，API 层不得直接 import infrastructure 模块。
2. 中期：在 application 层中定义用例接口，handler 依赖 repository 抽象（domain 层定义的 ABC），而非具体实现类。
3. 长期：引入依赖注入容器，在 API 层通过 DI 获取 handler 实例，进一步解耦。

---

### 问题 3：backtrader_engine 模块完全不符合 DDD 分层（高）

**位置**: `backend/src/apps/backtrader_engine/`

**问题描述**: `backtrader_engine` 是 apps/ 下的一个顶级模块，但它完全没有 DDD 四层结构（api/application/domain/infrastructure）。其目录结构为：

```
backtrader_engine/
├── advanced/           # 高级功能（直接平铺）
├── strategies/         # 策略库（80+ 个策略文件直接放这里）
│   └── library/        # 策略库子目录
├── analyzers.py
├── data_feeds.py
├── data_profile_providers.py
├── data_profiles.py
├── engine.py
├── optimization_constraints.py
├── optimization_metrics.py
├── optimization_runner.py
├── user_strategy_loader.py
└── app.yaml           # 声明为 ddd 类型
```

该模块的 `app.yaml` 声明 `kind: ddd`，但实际上没有任何 DDD 分层结构。所有业务逻辑、策略实现、优化算法都平铺在模块根目录下。

**严重程度**: 高 (High)

**改进建议**:

1. 如果该模块是独立的引擎库（非业务域），应将其移出 `apps/` 目录，放到 `src/shared/` 或 `src/libs/` 下。
2. 如果它确实是一个业务域，则需要按 DDD 四层重构：domain 定义策略实体和回测引擎接口，infrastructure 放 backtrader 具体实现，application 编排用例。
3. 修正 `app.yaml` 中的 `kind` 字段，避免误导。

---

### 问题 4：industry_news_crawler 模块分层命名不一致（中）

**位置**: `backend/src/apps/industry_news_crawler/`

**问题描述**: 该模块使用 `interfaces/` 作为接入层目录名，而其他所有 DDD 模块统一使用 `api/`。同时该模块的 domain 层只有一个 `_beef_utils.py` 工具文件，没有实体、仓储接口等领域对象。

```
industry_news_crawler/
├── api/               # 存在但是空的
├── interfaces/        # CLI 入口放在这里（命名不统一）
├── application/
├── domain/
│   └── _beef_utils.py # 只有工具函数，不是真正的领域层
└── infrastructure/
```

**严重程度**: 中 (Medium)

**改进建议**:

1. 统一使用 `api/` 作为接入层目录名，将 `interfaces/` 中的内容迁移到 `api/`。
2. 如果 domain 层确实只有工具函数，考虑将其移入 `shared/common/` 或合并到 infrastructure 层。
3. 补充领域模型（实体、值对象、仓储接口）到 domain 层。

---

### 问题 5：Domain 层混入非领域对象（高）

**位置**:

- `backend/src/apps/market_insight/domain/config.py` — 配置读写逻辑
- `backend/src/apps/market_insight/domain/constants.py` — 常量定义
- `backend/src/apps/market_insight/domain/stats.py` — 统计计算
- `backend/src/apps/market_insight/domain/registry.py` — 注册表模式
- `backend/src/apps/market_insight/domain/models.py` — 数据模型

**问题描述**: DDD 的 domain 层应该只包含领域实体、值对象、聚合根、仓储接口、领域服务和领域事件等核心业务概念。但 `market_insight/domain/` 下混杂了：

- `config.py`: 运行时配置文件的 JSON 读写（基础设施关注点）
- `constants.py`: 常量定义（可放在 shared 或 domain 内的 value_objects）
- `stats.py`: 统计计算逻辑（可能是领域服务，也可能是基础设施）
- `registry.py`: 注册表模式（应用层或基础设施层关注点）
- `models.py`: 数据模型（如果是 ORM 模型则属于基础设施层）

尤其是 `config.py` 包含了大量文件 I/O 和数据库操作，明显不属于 domain 层。

**严重程度**: 高 (High)

**改进建议**:

1. 将 `config.py` 中的数据库操作和文件 I/O 迁移到 `infrastructure/` 层。
2. 将纯业务规则的部分保留在 domain 层（如配置的默认值、验证规则）。
3. 审计所有模块的 domain 目录，确保只包含真正的领域对象。

---

### 问题 6：数据库模型全局集中存放，与领域模块脱节（中）

**位置**: `backend/src/db/models/`

**问题描述**: 所有 SQLAlchemy ORM 模型集中放在 `src/db/models/` 目录下（20+ 个模型文件），而不是按领域归属放在各模块的 `infrastructure/` 层中。

这导致：

- 领域模块的 infrastructure 层需要跨目录引用 `backend.src.db.models.*`
- 修改一个领域的数据库表结构需要到全局 db/models 目录寻找
- 不利于模块自治和独立部署

**严重程度**: 中 (Medium)

**改进建议**:

1. 逐步将 ORM 模型迁移到对应领域模块的 `infrastructure/` 目录下（如 `backtest/infrastructure/models/backtest.py`）。
2. 保持 `src/db/` 作为数据库引擎、连接池、迁移管理的公共基础设施。
3. 共享的基础模型（如通用的审计字段）可以保留在 `src/db/models/base.py` 中作为基类。

---

## 二、模块划分问题

### 问题 7：跨模块 Infrastructure 直接依赖，形成强耦合（严重）

**位置**:

- `backend/src/apps/strategies/infrastructure/factor/service.py:87,102,138`
- `backend/src/apps/strategies/infrastructure/factor/analysis.py:105,338`
- `backend/src/apps/strategies/infrastructure/factor/engine_adapter.py:98,123`
- `backend/src/apps/strategies/infrastructure/factors/registry.py:327`
- `backend/src/apps/strategies/api/scoring_router.py:13`

**问题描述**: `strategies` 模块的 infrastructure 层至少有 9 处直接 import `backtest.infrastructure.alphalens_engine` 中的具体实现类和函数。这造成了 `strategies → backtest` 的跨模块强依赖。

类似的问题还存在于：

- `system/api/logs_router.py` 直接引用 `monitor.infrastructure.logs_service`
- `system/api/health.py` 直接引用 `monitor.infrastructure.health_service`
- `system/api/dict_router.py` 直接引用 `market_data.infrastructure.dict_service`
- `gateway/api/gateway_router.py` 直接引用 `trading.infrastructure.gateway_service`
- `dashboard` 聚合层直接引用多个模块的 infrastructure service

虽然 ADR-016 为 dashboard 聚合层提供了豁免，但其他跨模块直接引用 infrastructure 的情况不在豁免范围内。

**严重程度**: 严重 (Critical)

**改进建议**:

1. 跨模块调用必须通过对方的 application 层（Command/Query Handler）或领域服务接口进行，不得直接 import 对方的 infrastructure。
2. 将 `alphalens_engine` 从 backtest 的 infrastructure 提升为共享库（`src/shared/` 或独立的 `libs/`），因为它被多个模块使用，不是 backtest 域的私有实现。
3. 在 CI 中增加架构门禁：禁止 `apps/A/infrastructure/**` import `apps/B/infrastructure/**`（A ≠ B）。

---

### 问题 8：monitor 与 monitoring 两个模块职责重叠（中）

**位置**:

- `backend/src/apps/monitor/`
- `backend/src/apps/monitoring/`

**问题描述**: 存在两个名称高度相似的模块：`monitor` 和 `monitoring`。从代码内容看：

- `monitor/` 包含 domain 层（entities, repositories, services）和 alert/notification 基础设施
- `monitoring/` 也包含 domain 层和 alert_router 路由
- 两者都涉及告警、监控相关功能

职责边界模糊，容易造成功能重复和维护混乱。

**严重程度**: 中 (Medium)

**改进建议**:

1. 明确两个模块的职责划分，或合并为一个模块。
2. 如果 `monitoring` 是 Legacy 遗留模块，应明确标注并制定迁移计划。
3. 在模块 README 中清晰说明各自的职责范围。

---

### 问题 9：market_data 模块过于庞大，承载了过多子域（高）

**位置**: `backend/src/apps/market_data/`

**问题描述**: `market_data` 模块承载了过多的子域功能，包括：

- 基础行情数据（market_price_controller）
- 宏观数据（macro_data_controller）
- 产品目录（product_catalog_controller）
- Minerva 价格指数（minerva_index_controller）
- Sktime 时序预测（sktime_controller）
- Beef 牛肉爬虫/分析（beef/ 子目录，含 7 个路由）
- 字典服务（dict_service）
- 基础数据服务（base_data_service）

这些子域业务差异很大（从行情数据到牛肉爬虫到时序预测），却被塞在同一个 market_data 模块下，导致模块边界模糊、职责过重。

**严重程度**: 高 (High)

**改进建议**:

1. 将 beef 相关功能独立为 `beef` 域模块（已有 `industry_news_crawler` 模块，可合并或重新划分）。
2. 将 sktime 时序预测独立为 `time_series` 或 `forecasting` 域模块。
3. 将宏观分析相关功能与 `macro_analysis` 模块合并。
4. 明确 market_data 的核心职责：仅管理基础行情数据和数据目录。

---

### 问题 10：大量空壳/骨架模块，架构一致性差（中）

**位置**: `backend/src/apps/` 下多个模块

**问题描述**: 27 个 app 模块中，部分模块只有目录骨架，实际业务逻辑很少或不在 DDD 分层内：

- `futures_discount/` — 只有基础四层骨架，功能简单
- `gateway/` — 有 domain 层（entities, repositories），但 API 路由和主要逻辑在其他模块
- `ollama/` — 结构不完整
- `llm_settings/` — 有一定功能，但 API 层直接引用 db models
- `performance/` — 路由在 api 层，但 domain/infrastructure 较薄
- `data/` — 只有骨架，tests 中只有一个 skeleton 测试文件
- `dashboard/` — 按 ADR-016 是聚合层，无自有 domain/infra

这些模块虽然都声明了 `kind: ddd`，但实际 DDD 落地程度差异很大，造成架构一致性差。

**严重程度**: 中 (Medium)

**改进建议**:

1. 对每个模块进行 DDD 成熟度评估，分为"完整 DDD"、"迁移中"、"骨架"三个等级。
2. 对于骨架模块，要么补充完整的 DDD 实现，要么降级为普通工具模块。
3. 在 `app.yaml` 中增加 `ddd_maturity` 字段，明确标注成熟度。

---

## 三、Legacy 与 DDD 双轨边界问题

### 问题 11：Legacy 路由已迁移但遗留命名风格不统一（低）

**位置**:

- `backend/src/apps/market_insight/api/routers/`
- `backend/src/apps/industry_news_crawler/api/routers/`

**问题描述**: 根据 `router_registry.py` 的注释，Legacy 路由（`backend/routers/`）已全部迁移到 DDD apps 中。但迁移过来的路由仍沿用旧的 `routers/` 目录名，而新模块统一使用 `api/` 目录名。

`market_insight/api/routers/` 和 `industry_news_crawler/api/routers/` 这种目录结构（api 下还有 routers）与其他模块的 `api/controllers.py` 风格不统一。

**严重程度**: 低 (Low)

**改进建议**:

1. 将 `api/routers/` 重命名为 `api/` 下的平级路由文件，与其他模块保持一致。
2. 或在 `api/__init__.py` 中统一 re-export，对外暴露一致的接口。

---

### 问题 12：backend/services/ 聚合层定位模糊，与 DDD 边界不清（中）

**位置**: `backend/services/`

**问题描述**: `backend/services/` 目录包含：

- `industry_news_facade.py`
- `business_crawler_facade.py`
- `dashboard_aggregate.py`
- `static_config.json`

其中 `dashboard_aggregate.py` 按 ADR-016 豁免，作为跨域读聚合层。但另外两个 facade 文件的定位不清晰——它们是 Legacy 时代的遗留物还是 DDD 架构的一部分？

这个目录位于 `backend/` 根目录（`src/` 之外），游离于 DDD 架构之外。

**严重程度**: 中 (Medium)

**改进建议**:

1. 明确 `backend/services/` 的定位：是 Legacy 遗留还是正式架构的一部分？
2. 如果是跨域聚合层，应统一放到 `src/apps/dashboard/` 或专门的 `src/apps/aggregation/` 模块。
3. 如果是 Legacy 遗留，应制定迁移计划，逐步迁入对应 DDD 模块的 application 层。

---

### 问题 13：API 层直接使用全局 DB 模型和 Engine（高）

**位置**:

- `backend/src/apps/backtest/api/controllers.py:10-11` — 直接 import get_db 和 StrategyModel
- `backend/src/apps/backtest/api/comparison_router.py:20` — 直接 import ComparisonModel
- `backend/src/apps/llm_settings/api/usage_prompt_routes.py:13-15` — 直接 import 3 个 DB 模型
- `backend/src/apps/llm_settings/api/provider_routes.py:14`
- `backend/src/apps/llm_settings/api/chat_routes.py:14`
- `backend/src/apps/ollama/api/openai_proxy.py:29`
- `backend/src/apps/ollama/api/controllers.py:40`

**问题描述**: API 层（interfaces）直接 import `backend.src.db.models.*` 和 `backend.src.db.engine.get_db`，绕过了所有中间层。这是典型的"三层架构"（Controller → Service → DB）风格，而非 DDD 分层。

例如 `backtest/api/controllers.py`：

```python
from backend.src.db.engine import get_db
from backend.src.db.models.strategy import Strategy as StrategyModel
```

API 层直接操作具体的 ORM 模型和数据库会话，导致：

- 领域层完全被绕过
- 业务逻辑泄漏到接口层
- 难以进行单元测试（需要真实数据库）
- 替换数据库实现会影响所有 API 层代码

**严重程度**: 高 (High)

**改进建议**:

1. API 层只能依赖 application 层的 Command/Query Handler。
2. 数据库模型和引擎只能在 infrastructure 层使用。
3. 通过依赖注入将 repository 注入 handler，再由 API 层调用 handler。
4. 增加架构门禁：禁止 `**/api/*.py` 中出现 `from backend.src.db` 的 import。

---

## 四、依赖方向问题

### 问题 14：Application 层直接依赖具体实现类，而非抽象接口（高）

**位置**:

- `backend/src/apps/backtest/application/command_handlers.py:5`
- `backend/src/apps/backtest/application/query_handlers.py:4`
- （多数模块存在此问题）

**问题描述**: DDD 中，Application 层应该依赖 Domain 层定义的仓储接口（ABC 抽象类），由 Infrastructure 层提供具体实现，通过依赖注入在运行时绑定。

但实际情况是，`command_handlers.py` 和 `query_handlers.py` 直接依赖具体的 infrastructure 实现类：

```python
# backtest/application/command_handlers.py
from backend.src.apps.backtest.infrastructure.repositories import SQLAlchemyBacktestRepository
```

这导致 Application 层与 Infrastructure 层耦合，违反了依赖倒置原则（DIP）。

**严重程度**: 高 (High)

**改进建议**:

1. Application 层只 import domain 层定义的仓储接口（如 `BacktestRepository` ABC）。
2. 通过构造函数注入具体实现，由上层（API 层或 DI 容器）负责实例化。
3. 示例：

```python
# application/command_handlers.py
from ..domain.repositories import BacktestRepository  # 抽象接口

class BacktestCommandHandler:
    def __init__(self, repository: BacktestRepository, backtest_service: BacktestService):
        self._repository = repository  # 依赖抽象，而非具体实现
```

---

### 问题 15：Domain 层的 InMemory 仓储实现放错位置（低）

**位置**:

- `backend/src/apps/backtest/domain/repositories.py:73-150` — InMemoryBacktestRepository
- （多个模块存在此问题）

**问题描述**: `domain/repositories.py` 中不仅定义了仓储抽象接口（ABC），还包含了 `InMemoryBacktestRepository` 和 `InMemoryOrderRepository` 等内存实现。

内存仓储实现虽然不依赖外部基础设施，但它仍然是"实现"而非"接口定义"，放在 domain 层会导致 domain 层包含具体实现代码。按照 DDD 原则，domain 层应该只有接口定义，所有实现都在 infrastructure 层。

**严重程度**: 低 (Low)

**改进建议**:

1. 将 InMemory 仓储实现移到 `infrastructure/` 层，如 `infrastructure/in_memory_repositories.py`。
2. domain 层的 `repositories.py` 只保留 ABC 接口定义。
3. 测试代码从 infrastructure 层导入 InMemory 实现。

---

### 问题 16：shared/core 模块职责膨胀，包含过多横切关注点（中）

**位置**: `backend/src/shared/core/`

**问题描述**: `shared/core/` 目录包含了 40+ 个文件，涵盖了：

- 配置管理（config.py, config_validation.py, cache_config.py）
- 认证授权（auth.py, permissions.py）
- 缓存（cache.py）
- 数据库相关（db_conn_mode.py, sqlite_pragmas.py, sqlite_instrumentation.py）
- 日志（structured_logging.py, logging_middleware.py, logs.py）
- 指标监控（metrics.py, prometheus_metrics.py, monitor.py）
- 断路器（circuit_breaker.py, circuit_breaker_manager.py）
- 中间件（middleware/ 子目录）
- 事件总线（events/ 子目录）
- 任务队列（tasks/ 子目录, jobs/ 子目录）
- 错误处理（errors/ 子目录）
- 安全（ssrf.py, masking.py, safe_api.py, safe_http.py, safe_json.py, audit.py）
- 工具函数（helpers.py, enum_compat.py, responses.py, app_state.py）
- 工作单元（uow.py）
- 依赖注入（dependencies.py）
- 网关（gateway_maturity.py, connection_router.py）
- 调度器相关（alert_scheduler_utils.py, executors.py, process_role.py）
- 路径（paths.py）

虽然这些都是横切关注点，但全部塞在一个 `core/` 目录下导致模块职责过于宽泛，难以维护和理解。

**严重程度**: 中 (Medium)

**改进建议**:

1. 将 `shared/core/` 拆分为更清晰的子模块：
   - `shared/infrastructure/` — 数据库、缓存、消息队列等技术基础设施
   - `shared/application/` — 中间件、过滤器、通用 handler
   - `shared/domain/` — 领域基类、通用值对象、领域事件基类
2. 保持 `core/` 作为最核心、最稳定的少量基础组件（如异常基类、配置入口）。

---

## 五、CQRS 实现问题

### 问题 17：CQRS 骨架齐全但大量模块未实际使用（严重）

**位置**: `backend/src/apps/*/application/`

**问题描述**: 项目中 19 个模块都有 `application/command_handlers.py` 和 `application/query_handlers.py` 文件，CQRS 的骨架很完整。但实际上：

1. **API 层绕过 handler 直接调用 infrastructure**（见问题 2、问题 13）—— 大多数路由直接 import infrastructure 层，CQRS handler 根本没被使用。
2. **只有少数模块的 API 层使用了 handler**：
   - `business/api/controllers.py` — 使用了 BusinessCommandHandler
   - `iam/api/controllers.py` — 使用了 UserCommandHandler 等
   - `trading/api/controllers.py` — 使用了 TradingCommandHandler / QueryHandler
   - `monitor/api/controllers.py` — 使用了 MonitorQueryHandler
   - `macro_analysis/api/controllers.py` — 使用了 query handler
3. **大部分模块的 handler 只是 repository 的薄包装**，没有真正的用例编排逻辑。

这意味着 CQRS 模式在大多数模块中只是"摆设"，没有起到隔离业务逻辑和技术细节的作用。

**严重程度**: 严重 (Critical)

**改进建议**:

1. 制定迁移计划，分批将各模块的 API 层调用方式从直接调用 infrastructure 改为通过 application handler。
2. 优先迁移核心业务域（backtest、strategies、trading、market_data）。
3. 在 CI 中增加架构门禁，禁止新代码在 API 层直接 import infrastructure。
4. 对于确实不需要复杂用例编排的简单 CRUD 场景，可以考虑简化为直接的 Service 模式，不必为了 CQRS 而 CQRS。

---

### 问题 18：Command Handler 中包含模拟/假实现逻辑（中）

**位置**: `backend/src/apps/backtest/application/command_handlers.py:49-66`

**问题描述**: `handle_run_backtest` 方法中包含了模拟回测执行的假代码：

```python
# 执行回测逻辑（调用 engine_adapter）
# 这里需要导入数据源和策略，然后运行回测
# 为了简洁，这里只模拟回测执行
try:
    # 模拟回测执行
    result = {
        "summary": {
            "final_value": backtest.initial_capital * 1.1,  # 模拟10%收益
            ...
        }
    }
    self._backtest_service.complete_backtest(backtest, result)
```

Application 层的 Command Handler 应该编排真实的用例流程，而不是包含模拟/假数据逻辑。这种假实现容易在生产环境中造成混淆。

**严重程度**: 中 (Medium)

**改进建议**:

1. 将假实现移除，替换为真实的回测执行调用（通过 infrastructure 层的 backtest engine 接口）。
2. 如果需要测试假数据，应放在测试代码中，通过 mock infrastructure 实现。
3. 确保 application 层只编排业务流程，不包含任何模拟数据。

---

### 问题 19：Query Handler 中包含领域对象转换逻辑（低）

**位置**: `backend/src/apps/backtest/application/query_handlers.py:27-35`

**问题描述**: `handle_list_backtests` 方法中包含了将查询参数中的 `status` 字符串转换为 `BacktestStatus` 枚举的逻辑。这种参数解析和转换工作更适合放在 API 层（由 Pydantic schema 自动处理）或 domain 层。

同时，Query Handler 返回的是 domain entity（`Backtest`），而 CQRS 的查询侧通常建议返回专门的 DTO / Read Model，以优化查询性能并避免领域对象的泄漏。

**严重程度**: 低 (Low)

**改进建议**:

1. 查询参数的类型转换由 API 层的 Pydantic schema 处理。
2. 对于复杂查询场景，考虑引入专门的 Read Model / DTO，不直接返回 domain entity。
3. 简单场景下可以保持现状，但需要明确这是简化而非规范做法。

---

## 六、事件总线设计问题

### 问题 20：事件总线设计完善但实际使用率极低（高）

**位置**: `backend/src/shared/core/events/`

**问题描述**: 事件总线（`EventBus`）的设计本身质量较高：

- 支持同步/异步发布
- 线程安全 + 异步安全
- 自动注入 request_id
- Prometheus 指标集成
- 错误隔离（单个 handler 失败不影响其他）
- 有明确的事件类型枚举（EventType），按域分组

但实际业务代码中几乎没有使用事件总线。全局搜索 `event_bus.publish` 和 `event_bus.subscribe`，只在：

- `event_bus.py` 的文档注释示例中
- `events/__init__.py` 的示例代码中

没有任何业务模块实际使用事件总线进行模块间通信。这意味着：

1. 投入了开发成本但未产生价值
2. 模块间仍然通过直接 import 进行强耦合（见问题 7）
3. 事件驱动架构的好处（解耦、异步、可追溯）完全没有体现

**严重程度**: 高 (High)

**改进建议**:

1. 选择 1-2 个适合的业务场景试点使用事件总线，例如：
   - 回测完成 → 触发指标计算 → 触发通知
   - 爬虫数据更新 → 触发分析模型刷新
2. 将试点经验总结为规范，逐步推广到其他模块。
3. 如果确定不采用事件驱动架构，应删除事件总线代码，避免维护死代码。

---

### 问题 21：事件类型枚举集中定义，扩展性差（中）

**位置**: `backend/src/shared/core/events/models.py:26-59`

**问题描述**: 所有事件类型（`EventType` 枚举）集中定义在 `shared/core/events/models.py` 中。这意味着每新增一个领域事件，都需要修改这个共享文件。

问题在于：

- 违反开闭原则：新增事件类型需要修改核心文件
- 领域事件的定义权不在领域模块手中
- 容易造成合并冲突
- 事件类型与领域模块脱节

**严重程度**: 中 (Medium)

**改进建议**:

1. 采用"基础事件类型 + 各领域扩展"的模式：
   - `shared/core/events/` 定义基类和核心事件类型
   - 各领域模块在自己的 `domain/events.py` 中定义本域的事件类型
2. 或者使用字符串约定（如 `{domain}.{action}`）配合运行时注册机制，不需要集中枚举。
3. 如果事件类型数量不多（当前只有 16 种），集中管理也可接受，但需要明确这是有意识的架构决策而非权宜之计。

---

### 问题 22：事件总线为进程内单例，多进程/多 worker 场景下失效（中）

**位置**: `backend/src/shared/core/events/event_bus.py:233`

**问题描述**: `event_bus = EventBus()` 是一个进程内全局单例。在以下场景中会失效：

- 多 worker 部署（如 gunicorn + uvicorn 多 worker）：不同 worker 的订阅互不可见
- 调度器/worker 进程与 API 进程分离：事件无法跨进程传递
- 未来微服务拆分：进程内总线无法跨服务

代码注释中提到"接口兼容未来消息队列迁移"，但目前没有明确的迁移路径和抽象层。

**严重程度**: 中 (Medium)

**改进建议**:

1. 明确当前部署模型：如果是单进程/单 worker，进程内总线足够。
2. 如果有多进程需求，应尽快引入消息队列（RabbitMQ/Redis Stream/Kafka）作为事件总线的后端。
3. 在 EventBus 接口与具体实现之间增加抽象层，便于后续切换后端。

---

## 七、配置管理问题

### 问题 23：大量直接使用 os.getenv / os.environ.get 绕过统一配置管理（高）

**位置**: 至少 30+ 处，典型文件：

- `backend/src/apps/monitor/infrastructure/signal_notifier/notifier.py` — SMTP / Twilio / Webhook 配置（10+ 处）
- `backend/src/apps/backtrader_engine/strategies/library_loader.py` — CTP 配置（10+ 处）
- `backend/src/apps/business_crawler/infrastructure/crawlers/niuxiaohao/crawler.py` — 牛小号账号
- `backend/src/apps/business_crawler/infrastructure/crawlers/miniapp/abagui_crawler.py` — SSL 配置
- `backend/src/apps/iam/domain/services.py:20` — APP_ENV 判断
- `backend/src/apps/backtest/infrastructure/alphalens_engine.py:345` — ALPHALENS_DIR
- `backend/src/apps/backtrader_engine/data_profile_providers.py:34` — BACKTRADER_BOND_PREMIUM_DIR

**问题描述**: 项目有统一的配置管理模块 `shared/core/config.py`（基于 Pydantic Settings v2），并明确规定"所有运行时配置从此模块读取，禁止在 Router/Service 中直接 os.environ.get() 或硬编码"。

但实际上仍有大量代码直接使用 `os.getenv()` 或 `os.environ.get()` 读取环境变量，绕过了统一配置管理。特别是：

- SMTP 邮件配置（10 个变量）
- Twilio 短信配置（3 个变量）
- CTP 期货接口配置（10+ 个变量）
- 各种目录路径配置
- 甚至出现在 domain 层（`iam/domain/services.py`）

这导致：

- 配置来源分散，难以审计和管理
- 缺少类型安全和验证
- 配置变更可能遗漏某些地方
- 与"配置集中管理"的架构原则相悖

**严重程度**: 高 (High)

**改进建议**:

1. 将所有散落在各处的 `os.getenv()` 调用统一迁移到 `shared/core/config.py` 的 `_Settings` 类中。
2. 按功能分组配置，例如：
   - `settings.smtp.host`, `settings.smtp.port` 等
   - `settings.ctp.broker_id`, `settings.ctp.investor_id` 等
3. 在 CI 中增加检查：禁止业务代码中出现 `os.getenv` / `os.environ.get`。
4. 对于第三方服务的敏感配置（密码、密钥等），考虑引入密钥管理服务（如 Vault）。

---

### 问题 24：配置文件硬编码局域网 IP（低）

**位置**: `backend/src/shared/core/config.py:46-56`

**问题描述**: CORS 默认值中硬编码了多个局域网 IP 地址：

```python
_CORS_DEFAULTS = [
    "http://localhost:5173",
    "http://localhost:8200",
    ...
    "http://192.168.5.35:8200",
    "http://192.168.5.35:5173",
    "http://172.20.80.1:8200",
    "http://172.20.80.1:5173",
]
```

这些 IP 地址是特定开发环境的，硬编码在代码中会导致：

- 不同开发者的局域网环境不同，需要修改代码
- 生产环境不会使用这些值，但它们仍然存在于代码中
- 安全隐患：暴露了内部网络结构

**严重程度**: 低 (Low)

**改进建议**:

1. 将 CORS 来源全部移到环境变量 / `.env` 文件中配置。
2. 默认值只保留 `localhost`，其他通过环境变量追加。
3. 提供 `CORS_ORIGINS` 环境变量支持逗号分隔的多值配置。

---

### 问题 25：配置加载逻辑在入口文件中重复实现（中）

**位置**: `backend/main.py:36-46` 和 `backend/api_main.py`（如果有）等入口文件

**问题描述**: 配置加载逻辑（dotenv 加载 `.env` 文件）直接写在 `main.py` 入口文件中，并且有多层加载逻辑（`.env.local` → `.env` → 根目录 `.env.local` → 根目录 `.env`）。

问题在于：

- 如果有多个入口文件（`main.py`, `api_main.py`, `worker_main.py`, `scheduler_main.py`），每个都需要重复这段加载逻辑
- 加载顺序和优先级散落在入口文件中，不在 `config.py` 统一管理
- `config.py` 的 `SettingsConfigDict` 中明确说"不设置 env_file，因为 main.py 已通过 dotenv 加载"，这种分工容易造成混乱

**严重程度**: 中 (Medium)

**改进建议**:

1. 将 `.env` 文件加载逻辑收归 `config.py` 统一管理，利用 Pydantic Settings 原生的 `env_file` 配置。
2. 入口文件只负责调用 `from config import settings`，不关心配置从哪里来。
3. 多环境配置优先级通过 Pydantic Settings 的 `env_file` 列表或分层配置实现。

---

## 八、其他设计问题

### 问题 26：数据库目录结构与代码结构不一致（低）

**位置**:

- `backend/src/db/` — 主要的数据库代码
- `backend/src/database/` — 另一个数据库目录（只有一个 data 子目录）
- `backend/database/` — 根目录下还有一个 database 目录

**问题描述**: 项目中有三处 `database` / `db` 相关的目录：

1. `backend/src/db/` — 主要的数据库引擎、模型、迁移
2. `backend/src/database/data/` — 只包含一个 `market_insight_config.json`
3. `backend/database/` — 包含 `init_profit_db.py` 和 `minerva_config.json`

目录职责划分不清晰，容易让人困惑。

**严重程度**: 低 (Low)

**改进建议**:

1. 统一数据库相关代码到 `backend/src/db/` 目录下。
2. `src/database/` 和根目录 `database/` 中的内容按职责迁移：
   - 代码文件移到 `src/db/` 或对应模块的 infrastructure
   - 配置文件移到 `data/` 或 `config/` 目录
3. 删除冗余目录。

---

### 问题 27：应用入口文件过多，职责不清（中）

**位置**: `backend/` 根目录下的入口文件

**问题描述**: `backend/` 根目录下有多个入口文件：

- `main.py` — 主入口（文档注释说"统一后端 API 入口"）
- `api_main.py` — API 入口
- `worker_main.py` — Worker 入口
- `scheduler_main.py` — 调度器入口
- `start_simple.py` — 简易启动脚本

多个入口文件意味着：

- 配置加载、日志初始化等启动逻辑可能重复
- 每个入口可能有不同的初始化路径，难以保证一致性
- 新开发者不清楚该用哪个入口

**严重程度**: 中 (Medium)

**改进建议**:

1. 统一为一个主入口（`main.py`），通过命令行参数或环境变量区分运行模式（api/scheduler/worker）。
2. 共享的启动逻辑（配置加载、日志、数据库初始化）抽取到 `bootstrap/` 层。
3. `start_simple.py` 等开发辅助脚本移到 `scripts/` 目录。

---

### 问题 28：infrastructure 层文件数量过多、组织扁平（中）

**位置**: `backend/src/apps/*/infrastructure/`

**问题描述**: 很多模块的 `infrastructure/` 层是扁平结构，文件数量过多且没有分类。例如：

- `backtest/infrastructure/` 有 15 个文件（repositories, services, engines, adapters 混在一起）
- `strategies/infrastructure/` 有更多文件，虽然有 `factor/` 子目录，但整体仍然较乱

随着功能增加，infrastructure 层容易变成"杂物抽屉"，什么都往里放。

**严重程度**: 中 (Medium)

**改进建议**:

1. 在 infrastructure 层内按技术关注点分子目录：
   - `infrastructure/persistence/` — 仓储实现、ORM 模型
   - `infrastructure/services/` — 外部服务适配器
   - `infrastructure/engines/` — 计算引擎
   - `infrastructure/http/` — HTTP 客户端
2. 保持 domain 和 application 层的扁平（文件少），infrastructure 层可以有更丰富的内部结构。

---

### 问题 29：\_SKIP_MODULES 和 \_SKIP_ROUTERS 硬编码列表维护成本高（低）

**位置**: `backend/src/bootstrap/router_registry.py:91-305`

**问题描述**: 路由注册模块中有大量硬编码的排除列表：

- `_SKIP_MODULES`: 约 20 个不扫描的模块
- `_SKIP_ROUTERS`: 约 30 个不注册的路由变量
- `_ROUTER_OVERRIDES`: 约 15 个路由覆盖配置

这些列表需要人工维护，新增/删除/重命名路由时容易遗漏，导致路由注册异常。

虽然 I04 版本引入了 manifest（app.yaml）驱动装配，但这些硬编码列表作为 fallback 仍然存在，且部分逻辑（如 \_SKIP_ROUTERS 子路由去重）不在 manifest 中。

**严重程度**: 低 (Low)

**改进建议**:

1. 逐步将所有配置迁移到 `app.yaml` manifest 中，消除硬编码列表。
2. `_SKIP_ROUTERS` 类型的子路由去重，可以通过路由文件中的 `__router_meta__` 声明式配置实现。
3. 定期审计排除列表，清理已失效的条目。

---

## 总结与优先级建议

### 需要立即处理（P0，严重问题）

1. **Domain 层反向依赖 DB**（问题 1）— 违反 DDD 核心原则
2. **API 层直接依赖 Infrastructure**（问题 2、13）— CQRS 分层失效
3. **CQRS 骨架未实际使用**（问题 17）— 架构投入未产生价值
4. **跨模块 Infrastructure 强耦合**（问题 7）— 模块边界失效

### 短期改进（P1，高优先级）

5. **backtrader_engine 无 DDD 分层**（问题 3）
6. **market_insight domain 层混入基础设施代码**（问题 5）
7. **market_data 模块过于庞大**（问题 9）
8. **事件总线未被实际使用**（问题 20）
9. **配置绕过统一管理**（问题 23）
10. **Application 层依赖具体实现**（问题 14）

### 中期优化（P2，中优先级）

11-19. 其余中等严重程度问题

### 长期治理（P3，低优先级）

20-29. 其余低严重程度问题

---

_报告生成时间: 2026-10-03_

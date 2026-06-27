# ART Supabase Pro 项目代码 Wiki

## 一、项目概述

### 1.1 项目简介

**项目名称**：art-supabase-pro-master  
**项目定位**：现代化数据分析平台，集成量化分析、市场数据爬取、牛肉信息系统等功能。

**后端架构**：**混合架构模式**

- **Python/FastAPI**：核心业务逻辑、量化引擎、爬虫服务
- **Supabase BaaS**：认证服务、用户管理、实时数据库

**技术栈**：

| 层级      | 技术                | 版本    |
| --------- | ------------------- | ------- |
| 前端框架  | Vue 3               | ^3.5.21 |
| 前端语言  | TypeScript          | ~5.6.3  |
| UI 组件库 | Element Plus        | 2.11.2  |
| 后端框架  | FastAPI             | -       |
| 后端语言  | Python              | 3.10+   |
| 数据库    | SQLite / PostgreSQL | -       |
| 认证服务  | Supabase Auth       | ^2.88.0 |
| 构建工具  | Vite                | ^7.1.5  |
| 任务队列  | RQ / Celery（预留） | -       |
| 实时推送  | Server-Sent Events  | -       |

### 1.2 核心功能

- **量化分析**：因子分析、策略回测、模拟交易、Alphalens 集成
- **市场数据**：实时行情、历史数据、因子指标计算
- **牛肉信息系统**：文章管理、数据爬取、翻译服务
- **系统管理**：认证鉴权、缓存管理、日志监控

---

## 二、项目架构

### 2.1 整体架构图

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         前端层 (Vue 3)                                 │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────────┐         │
│  │  Dashboard │  Quant    │  Market   │  System Management │         │
│  └────┬─────┘ └────┬─────┘ └────┬─────┘ └────────┬─────────┘         │
└───────┼────────────┼────────────┼─────────────────┼───────────────────┘
        │            │            │                 │
        ▼            ▼            ▼                 ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                      API Gateway Layer                                │
│  ┌─────────────────────────────┐  ┌─────────────────────────────┐     │
│  │     FastAPI (Python)        │  │      Supabase API           │     │
│  │  /api/v1/quant              │  │  Auth / Realtime / Storage  │     │
│  │  /api/v1/market             │  │                             │     │
│  │  /api/v1/system             │  └─────────────────────────────┘     │
│  │  /api/v1/beef               │                                      │
│  └─────────────────────────────┘                                      │
└─────────────────────────────────────────────────────────────────────────┘
        │                                     │
        ▼                                     ▼
┌───────────────────────────────────────────┐ ┌─────────────────────┐
│          FastAPI Backend Services         │ │   Supabase BaaS     │
│  ┌─────────────┐ ┌─────────────┐         │ │  Auth Service      │
│  │  Core       │ │  Services   │         │ │  User Management   │
│  │ (配置/鉴权)   │ │ (业务逻辑)   │         │ │  Real-time DB     │
│  ├─────────────┤ ├─────────────┤         │ │  Edge Functions    │
│  │  Routers    │ │  Modules    │         │ └─────────────────────┘
│  │ (API路由)   │ │ (量化引擎)   │         │
│  ├─────────────┤ ├─────────────┤         │
│  │  Crawlers   │ │  EasyXT     │         │
│  │ (爬虫服务)   │ │ (行情接口)   │         │
│  └─────────────┘ └─────────────┘         │
└───────────────────────────────────────────┘
        │
        ▼
┌───────────────────────────────────────────┐
│              数据存储层                    │
│  ┌─────────────────┐ ┌─────────────────┐ │
│  │   SQLite        │ │   PostgreSQL    │ │
│  │ (开发/轻量)      │ │ (生产/高性能)   │ │
│  └─────────────────┘ └─────────────────┘ │
└───────────────────────────────────────────┘
```

### 2.2 架构说明

**后端采用混合架构模式**：

| 服务         | 技术         | 职责                                       |
| ------------ | ------------ | ------------------------------------------ |
| **FastAPI**  | Python 3.10+ | 核心业务逻辑、量化引擎、爬虫服务、REST API |
| **Supabase** | BaaS         | 认证服务、用户管理、实时数据库、文件存储   |

**核心优势**：

1. **FastAPI** 负责高性能计算和复杂业务逻辑（量化分析、因子计算、回测引擎）
2. **Supabase** 提供开箱即用的认证、用户管理和实时功能
3. **SQLite** 作为开发环境的轻量数据库，**PostgreSQL** 用于生产环境

**数据流**：

1. 前端请求 → FastAPI API Gateway → 业务服务 → SQLite/PostgreSQL
2. 认证请求 → FastAPI → Supabase Auth 验证 → 返回 JWT
3. 实时数据 → Supabase Realtime → 前端订阅

### 2.2 目录结构

```
art-supabase-pro-master/
├── backend/                    # Python 后端
│   ├── core/                  # 核心模块（配置、鉴权、中间件）
│   ├── db/                    # 数据库模型与引擎
│   ├── routers/               # API 路由定义
│   ├── services/              # 业务服务层
│   ├── modules/               # 量化模块（Backtrader、Alphalens）
│   ├── easyxt_core/           # 行情数据接口
│   ├── crawlers/              # 爬虫服务
│   ├── tests/                 # 单元测试
│   └── main.py                # 应用入口
├── src/                       # Vue 前端
│   ├── api/                   # API 调用封装
│   ├── components/            # 组件库
│   ├── router/                # 路由配置
│   ├── store/                 # Pinia 状态管理
│   ├── hooks/                 # 组合式函数
│   └── main.ts                # 应用入口
├── database/                  # 数据库文件
├── scripts/                   # 辅助脚本
└── package.json               # 前端依赖配置
```

---

## 三、后端核心模块

### 3.1 Core 模块

#### 3.1.1 配置管理 (`backend/core/config.py`)

统一配置管理模块，基于 Pydantic Settings v2 实现类型安全的配置管理。

**核心功能**：

- 环境变量自动绑定
- `.env.local` > `.env` > 系统环境变量 优先级
- 数据库路径管理
- 缓存配置生成

**关键属性**：

| 属性           | 类型 | 说明                              |
| -------------- | ---- | --------------------------------- |
| `APP_ENV`      | str  | 运行环境 (development/production) |
| `SUPABASE_URL` | str  | Supabase 项目 URL                 |
| `SUPABASE_KEY` | str  | Supabase 匿名公钥                 |
| `DATABASE_URL` | str  | 数据库连接 URL                    |
| `REDIS_URL`    | str  | Redis 连接 URL                    |
| `CORS_ORIGINS` | list | CORS 允许来源                     |

**使用方式**：

```python
from backend.core.config import settings

print(settings.SUPABASE_URL)
print(settings.DATABASE_URL)
```

#### 3.1.2 应用工厂 (`backend/core/app_factory.py`)

FastAPI 应用工厂，负责创建和配置应用实例。

**核心流程**：

1. 创建 FastAPI 实例
2. 注册异常处理器
3. 配置中间件（CORS、鉴权、日志、计时）
4. 注册所有路由

**中间件顺序**（后注册先执行）：

1. CORS（最外层）
2. 全局鉴权中间件
3. 请求追踪中间件
4. 请求计时中间件
5. 日志中间件（最内层）

#### 3.1.3 认证模块 (`backend/core/auth.py`)

基于 Supabase JWT 的统一鉴权中间件。

**能力**：

- 依赖注入鉴权：`get_current_user` / `get_current_super_user`
- 全局中间件鉴权：`AuthMiddleware`
- 三层降级验证策略：HS256 → ES256 → Supabase Admin API

**白名单路径**（无需鉴权）：

- `/health`
- `/docs`, `/redoc`, `/openapi.json`
- `/metrics`
- `/api/market-insight/*`（部分端点）
- `/api/dict*`（字典查询）

**开发模式配置**：

- `AUTH_SKIP_AUTH_IN_DEV=1`：完全跳过鉴权（仅开发环境）
- `AUTH_SKIP_JWKS_VERIFY_IN_DEV=1`：跳过签名验证（仅校验 exp）

#### 3.1.4 路由注册 (`backend/core/router_registry.py`)

统一路由注册模块，支持 API 版本控制。

**路由域分组**：

| 域      | 前缀                  | 说明         |
| ------- | --------------------- | ------------ |
| Health  | `/health`             | 健康检查     |
| System  | `/api/v1/cache`       | 系统管理     |
| Market  | `/api/v1/market-data` | 市场数据     |
| Quant   | `/api/v1/backtrader`  | 量化分析     |
| Beef    | `/api/v1/articles`    | 牛肉信息系统 |
| IAM     | `/api/v1/iam`         | 身份认证     |
| Crawler | `/api/crawler`        | 爬虫管理     |

**架构说明**：

- Legacy 路由：`backend/routers/`（薄路由 + Service 层）
- DDD 路由：`backend/src/apps/`（四层架构 + CQRS 模式）

#### 3.1.5 错误处理 (`backend/core/errors/`)

统一异常处理模块，支持结构化错误响应。

**核心组件**：

| 文件            | 说明           |
| --------------- | -------------- |
| `exceptions.py` | 业务异常定义   |
| `handlers.py`   | 全局异常处理器 |
| `codes.py`      | 错误码定义     |

**异常处理策略**：

| 异常类型                 | 处理方式                              |
| ------------------------ | ------------------------------------- |
| `BizError`               | 返回结构化 ErrorResponse              |
| `RequestValidationError` | 返回 VALIDATION_ERROR                 |
| `CircuitOpenError`       | 返回 SERVICE_UNAVAILABLE              |
| `Exception`              | 返回 INTERNAL_ERROR（不泄露内部信息） |

**错误响应结构**：

```python
ErrorResponse(
    code="ERROR_CODE",
    message="错误描述",
    detail=None,
    request_id="xxx"
)
```

#### 3.1.6 中间件 (`backend/core/middleware/`)

**核心中间件**：

| 中间件                    | 文件            | 说明                       |
| ------------------------- | --------------- | -------------------------- |
| `RequestTimingMiddleware` | `timing.py`     | 请求计时 + Prometheus 指标 |
| `LoggingMiddleware`       | `logging.py`    | 访问日志 + 审计日志        |
| `RequestIdMiddleware`     | `request_id.py` | 请求追踪 ID                |
| `AuthMiddleware`          | `auth.py`       | 统一鉴权                   |

**请求计时中间件特性**：

- 自动统计请求耗时到 Prometheus
- 慢请求告警：>1s (warn) / >5s (error) / >10s (critical)
- 路径归一化：将动态 ID 替换为 `{id}`
- 跳过健康检查和静态资源路径

### 3.2 数据库模块

#### 3.2.1 引擎管理 (`backend/db/engine.py`)

SQLAlchemy 同步引擎与会话管理，支持 SQLite 和 PostgreSQL 双轨模式。

**连接池配置**（PostgreSQL）：

- `pool_size`: 10（默认）
- `max_overflow`: 20（默认）
- `pool_timeout`: 30 秒
- `pool_recycle`: 3600 秒

**SQLite 优化**：

- WAL 模式
- 30 秒忙等待超时
- 64MB 缓存

**核心函数**：

- `get_db()`: FastAPI Depends 依赖注入
- `get_sync_session()`: 非请求上下文使用
- `init_db()`: 创建所有表（幂等）
- `get_pool_stats()`: 获取连接池状态

#### 3.2.2 核心模型

| 模型              | 表名                      | 说明     |
| ----------------- | ------------------------- | -------- |
| `Strategy`        | `quant_strategies`        | 量化策略 |
| `StrategyVersion` | `quant_strategy_versions` | 策略版本 |
| `Backtest`        | `quant_backtests`         | 回测记录 |
| `Alert`           | `quant_alerts`            | 告警规则 |
| `PaperTrade`      | `paper_trade`             | 模拟交易 |
| `MarketInsight`   | `market_insight`          | 市场洞察 |

**Strategy 模型字段**：

| 字段          | 类型        | 说明      |
| ------------- | ----------- | --------- |
| `id`          | String      | 主键      |
| `user_id`     | String      | 用户 ID   |
| `name`        | String(100) | 策略名称  |
| `code`        | Text        | 策略代码  |
| `params`      | Text        | 参数 JSON |
| `asset_class` | String(20)  | 资产类别  |
| `status`      | String(20)  | 状态      |
| `score`       | Float       | 评分      |

### 3.3 服务层

#### 3.3.1 AlertService (`backend/services/alert_service.py`)

告警服务层，封装告警规则管理逻辑。

**核心方法**：

| 方法                                   | 说明                 |
| -------------------------------------- | -------------------- |
| `list_rules(user_id)`                  | 获取用户所有告警规则 |
| `create_rule(user_id, data)`           | 创建新告警规则       |
| `update_rule(user_id, rule_id, data)`  | 更新告警规则         |
| `delete_rule(user_id, rule_id)`        | 删除告警规则         |
| `toggle_rule(user_id, rule_id)`        | 启用/禁用告警规则    |
| `get_history(user_id)`                 | 获取告警触发历史     |
| `test_rule(user_id, rule_id, payload)` | 测试告警规则         |
| `get_supported_metrics()`              | 获取支持的告警指标   |

**支持的运算符**：`<`, `<=`, `>`, `>=`, `==`, `!=`

**通知渠道**：

- 邮件（SMTP）
- 企业微信（Webhook）
- SMS（预留接口）

#### 3.3.2 FactorService (`backend/services/factor_service.py`)

因子分析服务层，封装 Alphalens 分析逻辑。

**核心方法**：

| 方法                          | 说明                        |
| ----------------------------- | --------------------------- |
| `run_real_factor_series()`    | 批量拉取 K 线并计算因子序列 |
| `run_single_tear_sheet()`     | 单标的完整 Alphalens 分析   |
| `run_multi_factor_analysis()` | 多因子组合 IC/收益分析      |
| `run_correlation_analysis()`  | 因子截面相关性矩阵          |
| `run_tear_sheet()`            | 多标的截面 Tear Sheet       |
| `export_factor_pdf()`         | ReportLab PDF 导出          |

**因子分析流程**：

1. 获取 K 线数据
2. 计算因子序列
3. 构建截面数据
4. Alphalens 分析（IC 统计 + 分层收益 + 换手率）

### 3.4 量化模块

#### 3.4.1 Backtrader 引擎 (`backend/backtrader_engine/engine.py`)

策略回测引擎，基于 Backtrader 框架。

**功能**：

- 策略回测
- 指标计算
- 收益分析

#### 3.4.2 Alphalens 引擎 (`backend/modules/alphalens_engine.py`)

因子分析引擎，集成 Alphalens 库。

**功能**：

- IC 分析
- 分层收益分析
- Tear Sheet 生成

### 3.5 EasyXT 行情接口 (`backend/easyxt_core/`)

统一量化交易接口，整合数据获取、交易下单、高级交易功能。

#### 3.5.1 EasyXT 主类 (`backend/easyxt_core/api.py`)

**核心属性**：

- `data`: 数据接口（DataAPI）
- `trade`: 基础交易接口（TradeAPI）
- `advanced`: 高级交易接口（AdvancedTradeAPI）

**数据接口方法**：

| 方法                   | 说明               |
| ---------------------- | ------------------ |
| `get_kline()`          | 获取 K 线数据      |
| `get_quote()`          | 获取实时行情       |
| `get_quotes()`         | 批量获取实时行情   |
| `download_data()`      | 下载历史数据到本地 |
| `get_futures_list()`   | 获取期货合约列表   |
| `get_option_list()`    | 获取期权合约列表   |
| `get_financial_data()` | 获取财务数据       |

**交易接口方法**：

| 方法              | 说明                       |
| ----------------- | -------------------------- |
| `init_trade()`    | 初始化交易接口（连接 QMT） |
| `buy()`           | 买入委托                   |
| `sell()`          | 卖出委托                   |
| `quick_buy()`     | 按金额快速买入             |
| `quick_sell()`    | 快速卖出                   |
| `cancel_order()`  | 撤单                       |
| `get_positions()` | 查询持仓                   |
| `get_account()`   | 查询账户资金               |

**高级交易接口**：

| 方法                     | 说明           |
| ------------------------ | -------------- |
| `set_stop_loss()`        | 设置止损单     |
| `set_stop_profit()`      | 设置止盈单     |
| `set_trailing_stop()`    | 设置追踪止损单 |
| `batch_order()`          | 批量下单       |
| `get_condition_orders()` | 获取条件单列表 |

**数据源支持**：

- `xtquant`: QMT 本地数据源
- `akshare`: 免费行情数据源
- `tushare`: 付费行情数据源

### 3.6 爬虫服务 (`backend/beef_crawler/`)

牛肉信息系统爬虫服务，负责数据采集和处理。

#### 3.6.1 CLI 工具 (`backend/beef_crawler/cli.py`)

**命令行功能**：

- `--stop`: 停止服务
- `--status`: 查看服务状态
- `--add-sample`: 添加示例数据
- `--build-frontend`: 构建前端

**核心函数**：

- `write_pid()`: 写入 PID 文件
- `read_pid()`: 读取 PID 文件
- `stop_server()`: 停止服务进程
- `show_status()`: 显示服务状态

### 3.7 DDD 架构模块 (`backend/src/apps/`)

采用领域驱动设计的应用模块，共 12 个域：

| 域               | 说明                 |
| ---------------- | -------------------- |
| `article`        | 文章管理             |
| `backtest`       | 回测管理             |
| `business`       | 业务分析（利润分析） |
| `code_generator` | 代码生成器           |
| `crawler`        | 爬虫管理             |
| `crm`            | 客户关系管理         |
| `datacenter`     | 数据中心             |
| `iam`            | 身份与权限管理       |
| `inventory`      | 库存管理             |
| `market_data`    | 市场数据             |
| `monitor`        | 监控管理             |
| `scheduler`      | 任务调度             |
| `strategies`     | 策略管理             |
| `trading`        | 交易管理             |

**DDD 四层架构**：

```
┌─────────────────────────────────────┐
│           api (控制器层)            │
│  controllers.py, schemas.py        │
├─────────────────────────────────────┤
│        application (应用层)         │
│  commands.py, queries.py           │
│  command_handlers.py               │
│  query_handlers.py                 │
├─────────────────────────────────────┤
│           domain (领域层)           │
│  entities.py, value_objects.py     │
│  repositories.py, services.py      │
│  events.py                         │
├─────────────────────────────────────┤
│       infrastructure (基础设施层)    │
│  repositories.py                   │
└─────────────────────────────────────┘
```

**CQRS 模式**：

- **Commands**: 写操作（创建、更新、删除）
- **Queries**: 读操作（查询、列表）

---

## 四、前端核心模块

### 4.1 入口文件 (`src/main.ts`)

Vue 应用入口，初始化核心服务。

**初始化流程**：

1. 初始化本地日志服务
2. 创建 Vue 应用
3. 初始化 Pinia Store
4. 初始化路由
5. 注册全局指令
6. 设置错误处理
7. 注册国际化
8. 挂载应用

### 4.2 路由配置 (`src/router/index.ts`)

Vue Router 配置，支持静态路由和动态路由。

**静态路由**（无需登录）：

- `/auth/login` - 登录页
- `/auth/register` - 注册页
- `/auth/forget-password` - 忘记密码
- `/403`, `/404`, `/500` - 异常页面

**路由守卫**：

- `setupBeforeEachGuard()`: 前置守卫（权限检查、登录验证）
- `setupAfterEachGuard()`: 后置守卫（页面标题设置）

### 4.3 API 配置 (`src/config/api.config.ts`)

统一管理 API 路径前缀和同源代理配置。

**API 版本**：`v1`

**代理路径**：所有 `/api/*` 请求走 Vite 同源代理到 Python 后端。

**核心方法**：

- `shouldUseProxy(url)`: 判断是否使用同源代理
- `buildUrl(path)`: 构建完整 API URL

### 4.4 核心 Hooks

| Hook           | 路径                             | 说明         |
| -------------- | -------------------------------- | ------------ |
| `useAuth`      | `src/hooks/core/useAuth.ts`      | 认证状态管理 |
| `useTable`     | `src/hooks/core/useTable.ts`     | 表格数据管理 |
| `useChart`     | `src/hooks/core/useChart.ts`     | 图表管理     |
| `useTheme`     | `src/hooks/core/useTheme.ts`     | 主题管理     |
| `useFieldPerm` | `src/hooks/core/useFieldPerm.ts` | 字段权限     |

#### 4.4.1 useAuth (`src/hooks/core/useAuth.ts`)

权限验证管理 Hook，支持前端和后端两种权限模式。

**核心方法**：

| 方法            | 说明                     |
| --------------- | ------------------------ |
| `hasAuth(auth)` | 检查是否拥有指定权限标识 |
| `isAdmin()`     | 检查是否为管理员角色     |

**权限检查优先级**：

1. 超级管理员自动拥有所有权限
2. 优先使用新的按钮权限系统
3. 前端模式降级到旧系统
4. 后端模式降级到旧系统

**使用示例**：

```typescript
const { hasAuth } = useAuth()

if (hasAuth('article:add')) {
  // 显示新增按钮
}
```

### 4.5 API 模块 (`src/api/`)

前端 API 调用封装，按业务域分组：

| 域         | 路径                | 说明             |
| ---------- | ------------------- | ---------------- |
| `auth`     | `src/api/auth/`     | 认证相关接口     |
| `beef`     | `src/api/beef/`     | 牛肉信息系统接口 |
| `business` | `src/api/business/` | 业务分析接口     |
| `iam`      | `src/api/iam/`      | 身份与权限接口   |
| `market`   | `src/api/market/`   | 市场数据接口     |
| `quant`    | `src/api/quant/`    | 量化分析接口     |
| `system`   | `src/api/system/`   | 系统管理接口     |

#### 4.5.1 Auth API (`src/api/auth/`)

| 文件          | 说明                       |
| ------------- | -------------------------- |
| `auth.ts`     | 登录、注册、登出等认证接口 |
| `security.ts` | 安全相关接口               |

#### 4.5.2 Quant API (`src/api/quant/`)

| 文件             | 说明         |
| ---------------- | ------------ |
| `backtrader.ts`  | 策略回测接口 |
| `factor.ts`      | 因子分析接口 |
| `strategy.ts`    | 策略管理接口 |
| `paper-trade.ts` | 模拟交易接口 |
| `performance.ts` | 性能分析接口 |
| `workflow.ts`    | 工作流接口   |

#### 4.5.3 Market API (`src/api/market/`)

| 文件                | 说明             |
| ------------------- | ---------------- |
| `market-data.ts`    | 行情数据接口     |
| `market-insight.ts` | 市场洞察接口     |
| `market-sktime.ts`  | 时间序列分析接口 |
| `baseData.ts`       | 基础数据接口     |

### 4.6 Store 状态管理 (`src/store/`)

基于 Pinia 的状态管理，支持持久化。

**核心 Store**：

| Store           | 路径                                 | 说明     |
| --------------- | ------------------------------------ | -------- |
| `user`          | `src/store/modules/user.ts`          | 用户信息 |
| `menu`          | `src/store/modules/menu.ts`          | 菜单权限 |
| `business`      | `src/store/modules/business.ts`      | 业务数据 |
| `beef-articles` | `src/store/modules/beef-articles.ts` | 牛肉文章 |
| `beef-crawler`  | `src/store/modules/beef-crawler.ts`  | 爬虫管理 |

---

## 五、测试模块

### 5.1 后端测试 (`backend/tests/`)

测试覆盖多个层次，采用 pytest 框架。

**测试分类**：

| 类别        | 说明             |
| ----------- | ---------------- |
| `apps/`     | DDD 应用模块测试 |
| `test_*.py` | 核心模块测试     |

**DDD 应用测试**：

| 域         | 测试文件                               |
| ---------- | -------------------------------------- |
| `article`  | `test_entities.py`, `test_services.py` |
| `business` | `test_domain.py`, `test_services.py`   |
| `crawler`  | `test_entities.py`, `test_services.py` |
| `crm`      | `test_entities.py`, `test_services.py` |
| `iam`      | `test_entities.py`, `test_services.py` |

**核心模块测试**：

| 测试文件                    | 说明               |
| --------------------------- | ------------------ |
| `test_auth.py`              | 认证模块测试       |
| `test_cache.py`             | 缓存模块测试       |
| `test_config.py`            | 配置模块测试       |
| `test_backtrader_engine.py` | 回测引擎测试       |
| `test_alphalens_engine.py`  | Alphalens 引擎测试 |
| `test_factor_layers.py`     | 因子分析测试       |
| `test_alert_engine.py`      | 告警引擎测试       |

**测试运行**：

```bash
# 运行所有测试
python -m pytest backend/tests --tb=short

# 运行特定模块测试
python -m pytest backend/tests/test_auth.py -v

# 生成覆盖率报告
python -m pytest backend/tests --cov=backend --cov-report=html
```

### 5.2 前端测试 (`src/__tests__/`)

基于 Vitest 的前端单元测试。

**测试文件**：

| 文件                   | 说明              |
| ---------------------- | ----------------- |
| `auth.test.ts`         | 认证相关测试      |
| `logger.test.ts`       | 日志工具测试      |
| `fieldMapping.test.ts` | 字段映射测试      |
| `time-format.test.ts`  | 时间格式化测试    |
| `http-error.test.ts`   | HTTP 错误处理测试 |

**测试运行**：

```bash
# 运行所有测试
pnpm test

# 生成覆盖率报告
pnpm test:coverage

# 监听模式
pnpm test:watch
```

---

## 六、工具模块 (`backend/utils/`)

### 6.1 核心工具

| 文件                   | 说明                    |
| ---------------------- | ----------------------- |
| `backtest_helpers.py`  | 回测辅助函数            |
| `computation_cache.py` | 计算缓存工具            |
| `db_path.py`           | 数据库路径管理          |
| `quant_source.py`      | 量化数据源管理          |
| `sse.py`               | Server-Sent Events 支持 |
| `storage.py`           | 存储工具                |

#### 6.1.1 computation_cache (`backend/utils/computation_cache.py`)

计算结果缓存工具，支持内存缓存和 Redis 缓存。

**功能**：

- 缓存量化计算结果
- 支持缓存过期策略
- 自动清理过期缓存

#### 6.1.2 sse (`backend/utils/sse.py`)

Server-Sent Events 工具，用于实时数据推送。

**功能**：

- 实时行情推送
- 回测进度推送
- 告警通知推送

---

## 七、运行方式

### 7.1 开发环境

**方式一：使用 pnpm（推荐）**

```bash
# 安装依赖
pnpm install

# 启动开发服务器（前端 + 后端）
pnpm dev:portable
```

**方式二：单独启动**

```bash
# 前端
pnpm dev:frontend

# 后端（项目根目录）
python -m uvicorn backend.main:app --reload --port 8002
```

**访问地址**：

- 前端：http://localhost:5173
- 后端 API：http://localhost:8002
- 后端文档：http://localhost:8002/docs

### 5.2 生产环境

**构建**：

```bash
pnpm build
```

**环境变量**（必须配置）：

```bash
APP_ENV=production
SUPABASE_URL=https://<project>.supabase.co
SUPABASE_ANON_KEY=<your-anon-key>
SUPABASE_SERVICE_ROLE_KEY=<your-service-key>
CORS_ORIGINS=https://your-domain.com
```

### 7.3 测试

**前端测试**：

```bash
pnpm test
pnpm test:coverage
```

**后端测试**：

```bash
python -m pytest backend/tests --tb=short
```

---

## 八、依赖关系

### 8.1 前端依赖

| 依赖                  | 版本    | 用途            |
| --------------------- | ------- | --------------- |
| vue                   | ^3.5.21 | 框架核心        |
| typescript            | ~5.6.3  | 类型安全        |
| element-plus          | 2.11.2  | UI 组件库       |
| pinia                 | ^3.0.3  | 状态管理        |
| vue-router            | ^4.5.1  | 路由管理        |
| echarts               | ^6.0.0  | 图表库          |
| @supabase/supabase-js | ^2.88.0 | Supabase 客户端 |

### 8.2 后端依赖

| 依赖              | 用途         |
| ----------------- | ------------ |
| fastapi           | Web 框架     |
| sqlalchemy        | ORM          |
| pydantic-settings | 配置管理     |
| python-dotenv     | 环境变量加载 |
| pyjwt             | JWT 验证     |
| cryptography      | 加密         |
| pandas            | 数据分析     |
| numpy             | 数值计算     |

### 8.3 量化依赖

| 依赖       | 用途         |
| ---------- | ------------ |
| backtrader | 策略回测     |
| alphalens  | 因子分析     |
| akshare    | 行情数据     |
| sktime     | 时间序列分析 |

---

## 九、关键设计决策

### 9.1 双轨制路由架构

**Legacy 路由**（保留）：

- `backend/routers/beef/*` - 牛肉信息系统（59 端点）
- `backend/routers/sktime/*` - 时间序列分析（21 端点）

**DDD 路由**（迁移中）：

- `backend/src/apps/*` - 12 个域已激活

**设计理由**：

- Legacy 路由架构健康，无需强制 DDD 化
- DDD 路由采用四层架构 + CQRS 模式
- 逐步迁移，降低风险

### 9.2 认证降级策略

**三层验证策略**：

1. **HS256**：本地验证（需要有效的 SUPABASE_JWT_SECRET）
2. **ES256**：JWKS 公钥验证（需要 SUPABASE_URL）
3. **Admin API**：Supabase 服务端验证（兜底方案）

**开发环境优化**：

- 可跳过签名验证，仅校验 exp
- 可完全跳过鉴权，注入模拟用户

### 9.3 数据库双轨支持

**SQLite**（开发/轻量部署）：

- 无需额外服务
- 文件存储
- NullPool（无连接池）

**PostgreSQL**（生产环境）：

- 支持连接池
- 更好的并发性能
- pool_pre_ping 连接验证

---

## 十、代码规范

### 10.1 Python 规范

- 使用 `black` 格式化
- 使用 `flake8` 检查
- 类型提示强制
- 模块级 docstring 说明

### 10.2 TypeScript 规范

- 使用 ESLint + Prettier
- Vue 3 Composition API
- 接口定义使用 `interface`
- 类型导出使用 `export type`

### 10.3 提交规范

使用 Commitizen 规范提交信息：

```bash
pnpm commit
```

---

## 十一、扩展指南

### 11.1 添加新路由

1. 在 `backend/routers/` 创建新路由文件
2. 在 `backend/core/router_registry.py` 注册路由
3. 添加到 `_EXPECTED_PREFIXES` 和 `_ROUTER_GROUPS`

### 11.2 添加新服务

1. 在 `backend/services/` 创建服务类
2. 实现核心业务逻辑
3. 提供单例获取函数（如 `get_xxx_service()`）

### 11.3 添加新数据库模型

1. 在 `backend/db/models/` 创建模型文件
2. 继承 `Base` 类
3. 在 `backend/db/models/__init__.py` 导出

---

## 十二、附录

### 12.1 环境变量清单

| 变量名                      | 说明         | 必填                   |
| --------------------------- | ------------ | ---------------------- |
| `APP_ENV`                   | 运行环境     | 否（默认 development） |
| `SUPABASE_URL`              | Supabase URL | 生产环境必填           |
| `SUPABASE_ANON_KEY`         | 匿名公钥     | 是                     |
| `SUPABASE_SERVICE_ROLE_KEY` | 服务密钥     | 是                     |
| `DATABASE_URL`              | 数据库连接   | 否（默认 SQLite）      |
| `REDIS_URL`                 | Redis 连接   | 否                     |
| `CORS_ORIGINS`              | CORS 来源    | 否                     |

### 12.2 端口配置

| 服务     | 端口 |
| -------- | ---- |
| 前端开发 | 5173 |
| 后端 API | 8002 |
| 爬虫服务 | 5000 |

### 12.3 数据库路径

所有数据库文件存储在 `database/data/` 目录：

| 数据库       | 文件                |
| ------------ | ------------------- |
| 统一数据库   | `unified.db`        |
| 量化策略     | `quant_strategy.db` |
| 综合价格数据 | `market_prices.db`  |

---

---

## 十三、项目评审报告

### 13.1 项目概述

**项目名称**：art-supabase-pro-master  
**项目定位**：现代化数据分析平台，集成量化分析、市场数据爬取、牛肉信息系统等功能。

**技术栈**：Vue 3 + TypeScript + FastAPI + Supabase + SQLite/PostgreSQL

---

### 13.2 架构设计评估

#### 13.2.1 整体架构评分：★★★★☆ (8/10)

**优点**：

- **混合架构模式**：FastAPI + Supabase BaaS 的组合是合理的技术选型
- **双轨制路由**：Legacy 路由与 DDD 路由并存，支持渐进式重构
- **清晰的分层**：前端、API Gateway、后端服务、数据层层次分明
- **模块化设计**：后端按业务域划分模块，职责清晰

**待改进**：

- **架构文档**：缺乏完整的架构决策记录（ADR）
- **边界定义**：FastAPI 与 Supabase 的职责边界需要更清晰的定义
- **异步支持**：后端以同步为主，部分计算密集型任务可考虑异步处理

#### 13.2.2 核心架构亮点

| 架构特性       | 实现方式                                    | 评估  |
| -------------- | ------------------------------------------- | ----- |
| 认证降级策略   | HS256 → ES256 → Supabase Admin API          | ★★★★★ |
| 数据库双轨支持 | SQLite（开发）/ PostgreSQL（生产）          | ★★★★☆ |
| DDD 四层架构   | api → application → domain → infrastructure | ★★★★☆ |
| CQRS 模式      | Commands / Queries 分离                     | ★★★★☆ |

---

### 13.3 代码质量评估

#### 13.3.1 代码组织评分：★★★★☆ (8/10)

**优点**：

- **目录结构清晰**：按功能模块组织代码
- **命名规范**：文件名、函数名符合 Python/TypeScript 规范
- **类型安全**：前端使用 TypeScript，后端使用 Python 类型提示

**待改进**：

- **代码重复**：部分模块存在相似代码（需进一步确认）
- **文档覆盖率**：部分模块缺少 docstring
- **测试覆盖率**：核心模块测试覆盖较好，但边缘模块待加强

#### 13.3.2 关键模块评估

| 模块                         | 质量评估 | 说明                               |
| ---------------------------- | -------- | ---------------------------------- |
| `backend/core/auth.py`       | ★★★★★    | 认证逻辑完善，支持多种验证策略     |
| `backend/easyxt_core/api.py` | ★★★★☆    | 统一接口设计，但异常处理可增强     |
| `backend/src/apps/`          | ★★★★☆    | DDD 架构规范，但部分域缺少事件驱动 |
| `src/hooks/core/useAuth.ts`  | ★★★★☆    | 权限逻辑清晰，但可增加缓存优化     |

---

### 13.4 安全性评估

#### 13.4.1 安全评分：★★★☆☆ (7/10)

**优点**：

- **JWT 认证**：基于 Supabase Auth 的安全认证机制
- **权限控制**：支持角色权限（R_SUPER、R_ADMIN）
- **输入验证**：FastAPI Pydantic 自动验证
- **异常处理**：统一异常处理，不泄露内部错误信息

**待改进**：

- **CSRF 防护**：需确认是否启用 CSRF 保护
- **敏感数据日志**：需检查是否有敏感信息泄露到日志
- **API 限流**：建议增加接口限流机制
- **依赖安全**：定期更新依赖版本，关注安全漏洞

#### 13.4.2 安全风险点

| 风险点           | 风险等级 | 建议                                             |
| ---------------- | -------- | ------------------------------------------------ |
| 开发环境跳过鉴权 | 中       | 确保生产环境强制鉴权                             |
| JWT 密钥管理     | 高       | 使用环境变量安全存储密钥                         |
| SQL 注入防护     | 中       | SQLAlchemy ORM 已提供保护，但需确认原生 SQL 使用 |
| 文件上传安全     | 中       | 若有文件上传功能，需限制文件类型和大小           |

---

### 13.5 可维护性评估

#### 13.5.1 可维护性评分：★★★★☆ (8/10)

**优点**：

- **测试覆盖**：后端测试覆盖核心模块，前端有单元测试
- **代码规范**：使用 black、flake8、ESLint 等工具
- **提交规范**：使用 Commitizen 规范提交信息
- **配置管理**：使用 Pydantic Settings 进行类型安全配置

**待改进**：

- **技术债务**：Legacy 路由与 DDD 路由并存，迁移计划不明确
- **文档更新**：文档需要与代码同步更新
- **监控告警**：需增强监控和告警体系

---

### 13.6 性能评估

#### 13.6.1 性能评分：★★★☆☆ (7/10)

**优点**：

- **请求计时**：RequestTimingMiddleware 自动统计请求耗时
- **慢请求检测**：支持慢请求告警（>1s warn / >5s error / >10s critical）
- **缓存策略**：computation_cache 支持计算结果缓存
- **连接池**：PostgreSQL 支持连接池配置

**待改进**：

- **数据库优化**：建议增加数据库索引优化
- **异步处理**：计算密集型任务可考虑异步执行
- **静态资源优化**：前端资源可增加 CDN 和缓存策略

---

### 13.7 关键改进建议

#### 13.7.1 架构层面

| 优先级 | 建议         | 说明                                |
| ------ | ------------ | ----------------------------------- |
| 高     | 完善架构文档 | 创建 ADR（架构决策记录）文档        |
| 高     | 明确职责边界 | 定义 FastAPI 与 Supabase 的职责边界 |
| 中     | 异步化改造   | 对计算密集型任务引入异步处理        |

#### 13.7.2 代码层面

| 优先级 | 建议         | 说明                     |
| ------ | ------------ | ------------------------ |
| 高     | 完善测试覆盖 | 增加边缘模块的测试覆盖率 |
| 高     | 代码审查流程 | 建立代码审查规范         |
| 中     | 代码去重     | 识别并重构重复代码       |

#### 13.7.3 安全层面

| 优先级 | 建议      | 说明                                 |
| ------ | --------- | ------------------------------------ |
| 高     | 密钥管理  | 使用密钥管理服务或安全的环境变量管理 |
| 高     | API 限流  | 实现接口限流防止暴力攻击             |
| 中     | CSRF 防护 | 增加 CSRF 保护机制                   |

#### 13.7.4 运维层面

| 优先级 | 建议     | 说明                        |
| ------ | -------- | --------------------------- |
| 高     | 监控告警 | 完善监控体系，增加告警规则  |
| 中     | 日志聚合 | 使用 ELK 或类似工具聚合日志 |
| 中     | 性能监控 | 增加应用性能监控（APM）     |

---

### 13.8 总结

#### 13.8.1 项目优势

1. **技术选型合理**：Vue 3 + FastAPI + Supabase 是现代化的技术栈
2. **架构设计良好**：混合架构、DDD 模式、CQRS 分离
3. **代码质量较高**：类型安全、测试覆盖、代码规范
4. **功能完整**：量化分析、市场数据、爬虫服务等核心功能完善

#### 13.8.2 改进方向

1. **完善文档**：增加架构决策记录和技术文档
2. **安全加固**：加强密钥管理、API 限流、CSRF 防护
3. **性能优化**：数据库索引、异步处理、缓存策略
4. **运维增强**：监控告警、日志聚合、性能监控

#### 13.8.3 整体评分

**综合评分**：★★★★☆ (8/10)

该项目是一个架构清晰、功能完整的现代化数据分析平台。建议重点关注安全性增强和运维体系建设，以确保项目在生产环境中的稳定性和安全性。

---

_评审日期：2026-05-29_  
_评审范围：art-supabase-pro-master 项目_

---

_文档版本：v1.2_  
_生成日期：2026-05-29_  
_项目：ART Supabase Pro_

---

**文档更新记录**：

| 版本 | 日期       | 更新内容                                                                    |
| ---- | ---------- | --------------------------------------------------------------------------- |
| v1.0 | 2026-05-29 | 初始版本                                                                    |
| v1.1 | 2026-05-29 | 补充 EasyXT、爬虫服务、DDD 模块、测试模块、工具模块、错误处理、中间件等内容 |
| v1.2 | 2026-05-29 | 新增项目评审报告章节                                                        |

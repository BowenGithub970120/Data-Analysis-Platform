# ART 量化分析系统 - 整体架构设计文档

> 版本: 3.0.1 日期: 2026-07-26 状态: Phase 0-8 全部完成，DDD 模块扩展至 19 个（含 crawler/cattle_global 子模块及 Legacy shipping_freight）

---

## 📋 目录

1. [架构概览](#1-架构概览)
2. [现状分析](#2-现状分析)
3. [问题与挑战](#3-问题与挑战)
4. [架构演进路线图](#4-架构演进路线图)
5. [分层架构设计](#5-分层架构设计)
6. [Phase 2 实施进度](#6-phase-2-实施进度)
7. [独立部署服务架构（Phase 5 已就绪）](#7-独立部署服务架构phase-5-已就绪)
8. [技术选型决策](#8-技术选型决策)
9. [核心模块设计](#9-核心模块设计)
10. [可扩展性设计](#10-可扩展性设计)
11. [长期发展规划](#11-长期发展规划)
12. [架构决策记录 (ADR)](#12-架构决策记录-adr)

---

## 1. 架构概览

### 1.1 系统定位

**ART 量化分析系统** 是一个面向金融量化交易的数据分析平台，提供：

- 📊 **市场数据分析**：股票、期货、期权等行情数据
- 🤖 **量化策略管理**：策略开发、回测、模拟交易
- 📈 **因子研究**：Alpha因子构建与回测
- 🥩 **产业信息**：牛肉市场价格监测与爬虫数据
- 🔔 **告警监控**：实时行情告警与通知

### 1.2 当前技术栈

```
┌─────────────────────────────────────────────────────────────────┐
│                         前端 (Vue 3)                            │
├─────────────────────────────────────────────────────────────────┤
│  Vue 3 + TypeScript │ Pinia │ Vue Router │ Element Plus        │
│  Tailwind CSS │ ECharts │ Monaco Editor │ Socket.io           │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ HTTP/WebSocket
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                         后端 (FastAPI + Flask)                    │
├─────────────────────────────────────────────────────────────────┤
│  FastAPI (8001) │ Flask (5000) │ SQLAlchemy │ Redis │ Supabase  │
│  Backtrader │ sktime │ akshare │ APScheduler │ Playwright      │
└─────────────────────────────────────────────────────────────────┘
                              │
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
        ┌─────────┐    ┌───────────┐   ┌──────────┐
        │ SQLite  │    │   Redis   │   │ Supabase │
        │ (本地)  │    │  (缓存)   │   │  (认证)  │
        └─────────┘    └───────────┘   └──────────┘
```

### 1.3 业务领域划分

```
┌──────────────────────────────────────────────────────────────────┐
│                        业务域划分                                 │
├──────────────┬──────────────┬───────────────┬──────────────────┤
│   System     │    Market    │    Quant      │    Performance   │
│   系统域      │    市场域     │    量化域      │    绩效域        │
├──────────────┼──────────────┼───────────────┼──────────────────┤
│ - 库存管理   │ - 行情数据    │ - 策略管理     │ - 收益分析       │
│ - 缓存管理   │ - 市场洞察    │ - 回测引擎     │ - 盈亏分析       │
│ - 日志系统   │ - 实时行情    │ - 因子研究     │ - 报告生成       │
│ - 字典服务   │ - 外部数据    │ - 模拟交易     │                  │
├──────────────┼──────────────┼───────────────┼──────────────────┤
│  Monitoring  │   Gateway    │    Beef       │     Sktime       │
│   监控域      │    网关域     │    牛肉域      │     时序域       │
├──────────────┼──────────────┼───────────────┼──────────────────┤
│ - 健康检查   │ - 统一网关    │ - 爬虫数据    │ - 时间序列预测   │
│ - 告警管理   │ - WebSocket   │ - 文章管理    │ - 模型管理       │
├──────────────┴──────────────┴───────────────┴──────────────────┤
│                     DDD 应用域（19 个模块）                       │
├──────────────┬──────────────┬───────────────┬──────────────────┤
│  Article     │  Backtest    │  Business     │  CodeGenerator   │
│  文章管理     │  回测         │  业务分析      │  代码生成器       │
├──────────────┼──────────────┼───────────────┼──────────────────┤
│  Crawler     │  CRM         │  Dashboard    │  Datacenter      │
│  爬虫(含牛全球)│  客户管理    │  仪表盘        │  数据中心         │
├──────────────┼──────────────┼───────────────┼──────────────────┤
│FuturesDiscount│  IAM        │  LLMSettings  │  MacroAnalysis   │
│  期货升贴水   │  身份访问管理 │  LLM 配置      │  宏观分析         │
├──────────────┼──────────────┼───────────────┼──────────────────┤
│  MarketData  │  Monitor    │  Ollama       │  Scheduler       │
│  市场数据     │  监控        │  本地大模型    │  任务调度(svc-only)│
├──────────────┼──────────────┼───────────────┼──────────────────┤
│  Strategies  │  Trading    │               │                  │
│  策略管理     │  交易        │               │                  │
└──────────────┴──────────────┴───────────────┴──────────────────┘
```

---

## 2. 现状分析

### 2.1 已建立的优势

| 方面           | 现状                     | 评价          |
| -------------- | ------------------------ | ------------- |
| **路由管理**   | 统一 RouterRegistry 模式 | ✅ 规范统一   |
| **异常处理**   | 统一异常类 + 全局处理器  | ✅ 规范统一   |
| **认证授权**   | Supabase JWT + 白名单    | ✅ 安全可控   |
| **中间件体系** | Metrics + Auth + Logging | ✅ 扩展性好   |
| **配置管理**   | 统一 settings 单例       | ✅ 集中管理   |
| **文档**       | OpenAPI/Swagger 自动生成 | ✅ 开发者友好 |

### 2.2 核心文件结构

```
backend/
├── core/                           # 核心基础设施
│   ├── app_factory.py             # 应用工厂
│   ├── router_registry.py         # 路由注册中心
│   ├── config.py                  # 配置管理
│   ├── auth.py                    # 认证授权
│   ├── exceptions.py              # 异常处理
│   ├── logging_middleware.py      # 日志中间件
│   └── metrics.py                 # Prometheus 指标
│
├── routers/                        # API 路由层
│   ├── system/                    # 系统域路由
│   ├── market/                    # 市场域路由
│   ├── quant/                    # 量化域路由
│   ├── performance/               # 绩效域路由
│   ├── monitoring/               # 监控域路由
│   ├── gateway/                  # 网关路由
│   ├── sktime/                   # 时序路由
│   └── beef/                     # 牛肉域路由
│
├── services/                      # 业务服务层
│   ├── factor_service.py
│   ├── market_data_adapter.py
│   ├── paper_trade_service.py
│   └── market_sktime_service.py
│
├── db/                            # 数据库访问层
├── repositories/                  # 仓储模式
├── backtrader_engine/            # 回测引擎
├── crawlers/                     # 爬虫模块
└── main.py                       # 应用入口
```

### 2.3 数据库使用情况

| 数据库                  | 用途     | 模式     |
| ----------------------- | -------- | -------- |
| `quant_alerts.db`       | 量化告警 | SQLite   |
| `quant_paper.db`        | 模拟交易 | SQLite   |
| `quant_strategy.db`     | 策略管理 | SQLite   |
| `logs.db`               | 日志存储 | SQLite   |
| `profit_analysis.db`    | 收益分析 | SQLite   |
| `beeftochina_prices.db` | 牛肉价格 | SQLite   |
| `mooket_products.db`    | 批发市场 | SQLite   |
| `market_insight.db`     | 市场洞察 | SQLite   |
| `Redis/Valkey`          | 缓存层   | 内存缓存 |

---

## 3. 问题与挑战

### 3.1 当前架构问题

```
┌────────────────────────────────────────────────────────────────┐
│                    历史痛点（已解决）                           │
├────────────────────────────────────────────────────────────────┤
│                                                                │
│  1️⃣ 数据层碎片化 ✅ 已解决                                     │
│     ├─ 14+ 个独立 SQLite 文件 → DatabaseRegistry + Alembic + 多库架构 │
│     ├─ 缺乏统一的 ORM 抽象 → SQLAlchemy 2.0 异步引擎已就绪     │
│     └─ 迁移策略缺失 → Alembic 迁移框架已集成                   │
│                                                                │
│  2️⃣ 服务层耦合                                                 │
│     ├─ 路由直接调用数据层                                       │
│     ├─ 业务逻辑分散在 Router 中                                 │
│     └─ 缺乏清晰的服务边界                                       │
│                                                                │
│  3️⃣ 外部依赖耦合                                               │
│     ├─ akshare 直接嵌入业务代码                                  │
│     ├─ Backtrader 紧耦合                                        │
│     └─ 爬虫服务独立部署增加运维复杂度                            │
│                                                                │
│  4️⃣ 前端技术债务                                               │
│     ├─ API 层缺乏统一封装                                       │
│     ├─ 类型定义不完整                                           │
│     └─ 组件复用性低                                             │
│                                                                │
└────────────────────────────────────────────────────────────────┘
```

### 3.2 扩展性挑战

| 维度       | 当前     | 挑战                |
| ---------- | -------- | ------------------- |
| **用户量** | 单体服务 | 支持 1000+ 并发用户 |
| **数据量** | 本地存储 | PB 级历史数据       |
| **接入源** | 单一     | 多数据源统一接入    |
| **团队**   | 小团队   | 多人协作开发        |

---

## 4. 架构演进路线图

### 4.1 演进阶段概览

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           架构演进路线                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Phase 1          Phase 2          Phase 3          Phase 4               │
│  (当前)           (短期优化)        (中期演进)        (长期目标)             │
│  ───────          ────────         ────────         ────────              │
│                                                                             │
│  模块化单体        整洁架构          服务拆分          微服务/云原生          │
│     │                │                │                  │                   │
│     ▼                ▼                ▼                  ▼                   │
│  ┌─────┐         ┌─────┐          ┌─────┐          ┌─────┐               │
│  │Router│         │Router│         │Router│          │Router│               │
│  │  Registry │    │Clean │         │Gateway│          │API GW │               │
│  └─────┘         │Arch. │         │  微服务│          └─────┘               │
│                   └─────┘         └─────┘                                    │
│                       │               │                                       │
│                   ┌───┴───┐      ┌───┴───┐    ┌────┐  ┌────┐  ┌────┐     │
│                   │Service│      │Service│    │Market│  │Quant│ │Alert│     │
│                   │ Layer │      │ Layer │    │Svc │  │Svc │  │Svc │      │
│                   └───┬───┘      └───┬───┘    └──┬─┘  └──┬─┘  └──┬─┘     │
│                       │              │            │        │        │        │
│                   ┌───┴───┐      ┌───┴───┐  ┌───┴───┐ ┌───┴───┐ ┌───┴───┐   │
│                   │Repository│   │Repository│  │Data   │ │Data   │ │Data   │   │
│                   │ Layer   │    │ Layer  │   │Source │ │Source │ │Source │   │
│                   └─────────┘    └─────────┘  └───────┘ └───────┘ └───────┘   │
│                                          │                                      │
│                                    ┌─────┴─────┐                                 │
│                                    │ PostgreSQL│                                 │
│                                    │ + TimescaleDB │                            │
│                                    └───────────┘                                 │
│                                                                            Timeline
└─────────────────────────────────────────────────────────────────────────────┘
```

### 4.2 分阶段目标

#### Phase 1: 模块化单体 ✅ 已完成

```
✅ 统一路由注册 (RouterRegistry)
✅ 全局异常处理
✅ JWT 认证体系
✅ Prometheus 监控
✅ 缓存层集成
```

#### Phase 2: 短期优化 ✅ 已完成 (3-6个月)

```
📋 目标：建立清晰的层次架构，为扩展做准备

├── 分层重构
│   ├── Router 层（保持）
│   ├── Service 层（从 Router 提取业务逻辑）
│   ├── Repository 层（统一数据访问）
│   └── Model 层（数据模型）
│
├── 数据层整合
│   ├── SQLAlchemy ORM 统一接入
│   ├── 迁移框架 (Alembic)
│   └── 审计日志表
│
├── 外部依赖抽象
│   ├── DataSource 接口抽象
│   ├── 统一缓存策略
│   └── 爬虫服务集成
│
└── 前端工程化
    ├── API 客户端生成
    ├── 统一错误处理
    └── 类型安全强化
```

#### Phase 3: 中期演进 ✅ 已完成 (Phase 3: DDD 迁移, Phase 5: 独立部署)

```
📋 目标：服务拆分，支持独立部署和扩展

├── 服务拆分
│   ├── Core API (认证、用户、系统)
│   ├── Market Service (行情数据)
│   ├── Quant Service (策略、回测)
│   ├── Alert Service (告警通知)
│   └── Crawler Service (数据采集)
│
├── 数据架构
│   ├── PostgreSQL 主数据库
│   ├── TimescaleDB 时序数据
│   ├── Redis Cluster 缓存
│   └── S3/MinIO 文件存储
│
├── 消息队列
│   └── RabbitMQ/Kafka 事件驱动
│
└── 容器编排
    └── Docker Compose / K8s
```

#### Phase 4: 性能优化 ✅ 已完成 (2026-05-18)

✅ Prometheus 增强（指标细化 + 业务指标）✅ ComputationCache（计算缓存层，减少重复计算）✅ DB 连接池优化（pool_size + max_overflow 调优）✅ CircuitBreaker 熔断器（backend/core/circuit_breaker.py）

### 远期规划（Phase 9+）

```
📋 目标：云原生架构，弹性扩展

├── 基础设施
│   ├── Kubernetes 编排
│   ├── Helm Charts 部署
│   ├── ArgoCD GitOps
│   └── Istio 服务网格
│
├── 可观测性
│   ├── Prometheus + Grafana
│   ├── Jaeger 分布式追踪
│   ├── ELK 日志聚合
│   └── 自定义业务指标
│
├── 多租户支持
│   ├── SaaS 化改造
│   ├── 资源隔离
│   └── 计费系统
│
└── 高可用架构
    ├── 多区域部署
    ├── 自动故障恢复
    └── 蓝绿部署
```

---

---

## 5. 分层架构设计

### 5.1 目标架构分层

```
┌─────────────────────────────────────────────────────────────────────┐
│                         客户端层 (Client)                           │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐              │
│  │Web App  │  │Mobile   │  │Desktop  │  │API Client│              │
│  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘              │
└───────┼────────────┼────────────┼────────────┼──────────────────────┘
        │            │            │            │
        └────────────┴────────────┴────────────┘
                          │
                          ▼ HTTP/REST, GraphQL, WebSocket
┌─────────────────────────────────────────────────────────────────────┐
│                        API 网关层 (API Gateway)                      │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  Rate Limiting │ Auth │ Routing │ Load Balancing │ Caching   │   │
│  └──────────────────────────────────────────────────────────────┘   │
└────────────────────────────┬─────────────────────────────────────────┘
                             │
        ┌────────────────────┼────────────────────┐
        │                    │                    │
        ▼                    ▼                    ▼
┌───────────────┐    ┌───────────────┐    ┌───────────────┐
│  Core API     │    │  Market API   │    │  Quant API     │
│  (用户/系统)  │    │  (行情数据)   │    │  (策略/回测)   │
└───────┬───────┘    └───────┬───────┘    └───────┬───────┘
        │                    │                    │
        └────────────────────┼────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        服务层 (Service Layer)                       │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌───────────┐  │
│  │ User Service│  │Market Service│  │Quant Service│  │Alert Svc  │  │
│  │Auth Service │  │Factor Service│  │Backtest Svc │  │Notify Svc │  │
│  │System Svc   │  │Insight Svc   │  │Trade Svc    │  │Report Svc │  │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └─────┬─────┘  │
└─────────┼─────────────────┼─────────────────┼───────────────┼───────┘
          │                 │                 │               │
          └─────────────────┴────────┬────────┴───────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      仓储层 (Repository Layer)                      │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌───────────┐  │
│  │ User Repo   │  │Market Repo  │  │Strategy Repo│  │Alert Repo │  │
│  │ Session Repo│  │Factor Repo  │  │Backtest Repo│  │Log Repo   │  │
│  │ Config Repo │  │Article Repo │  │Order Repo   │  │Report Repo│  │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └─────┬─────┘  │
└─────────┼─────────────────┼─────────────────┼───────────────┼───────┘
          │                 │                 │               │
          └─────────────────┴────────┬────────┴───────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        数据源层 (Data Source Layer)                   │
│  ┌───────────┐  ┌───────────┐  ┌───────────┐  ┌───────────┐        │
│  │PostgreSQL │  │TimescaleDB│  │  Redis    │  │ External  │        │
│  │(主数据)   │  │(时序数据) │  │ (缓存)    │  │ (行情API) │        │
│  └───────────┘  └───────────┘  └───────────┘  └───────────┘        │
└─────────────────────────────────────────────────────────────────────┘
```

### 5.2 整洁架构映射

```
┌─────────────────────────────────────────────────────────────────────┐
│                        依赖方向 (由内向外)                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│                          ┌───────────────┐                          │
│                          │  Entities     │  ← 核心业务实体           │
│                          │ (Domain)      │    无外部依赖            │
│                          └───────┬───────┘                          │
│                                  │                                  │
│                          ┌───────┴───────┐                          │
│                          │  Use Cases    │  ← 业务用例               │
│                          │  (Services)  │    编排实体               │
│                          └───────┬───────┘                          │
│                                  │                                  │
│                          ┌───────┴───────┐                          │
│                          │  Interfaces   │  ← 端口定义               │
│                          │  (Ports)     │    抽象接口               │
│                          └───────┬───────┘                          │
│                                  │                                  │
│  ┌───────────────┐  ┌───────────┴───────────┐  ┌───────────────┐  │
│  │  Controllers  │  │      Adapters         │  │ Infrastructure│  │
│  │   (Router)   │  │  (Impl/Repository)    │  │   (DB/Redis)  │  │
│  └───────────────┘  └───────────────────────┘  └───────────────┘  │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 6. 技术选型决策

### 6.1 核心决策矩阵

| 领域 | 当前方案 | 短期方案 | 长期方案 | 决策理由 |
| --- | --- | --- | --- | --- |
| **API 框架** | FastAPI | FastAPI | FastAPI + GraphQL | 异步、高性能、生态丰富 |
| **数据库** | SQLite | PostgreSQL | PostgreSQL + TimescaleDB | 事务可靠、扩展性强 |
| **ORM** | 直接 SQL | SQLAlchemy 2.0 | SQLAlchemy + Alembic | 类型安全、迁移支持 |
| **缓存** | Redis | Redis Cluster | Redis Sentinel | 高可用、持久化 |
| **消息队列** | 无 | RabbitMQ | Apache Kafka | 解耦、事件溯源 |
| **前端** | Vue 3 | Vue 3 + Nuxt | Vue 3 + Nuxtr | SSR、SEO、性能 |
| **状态管理** | Pinia | Pinia + TanStack Query | TanStack Query | 缓存、乐观更新 |
| **API 文档** | OpenAPI | OpenAPI + Redoc | Scalar/Swagger UI | 开发者体验 |
| **监控** | Prometheus | Prometheus + Grafana | 全链路追踪 | 可观测性 |
| **容器** | Docker | Docker Compose | Kubernetes | 编排自动化 |

### 6.2 技术选型详细说明

#### 6.2.1 数据库选型

**PostgreSQL + TimescaleDB**

```python
# 统一数据访问层设计
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# 时序数据（行情、K线）
class MarketData(Base):
    __tablename__ = "market_data"
    __table_args__ = {"schema": "timeseries"}  # TimescaleDB hypertable
```

**优势**：

- ACID 事务保证数据一致性
- TimescaleDB 优化时序数据查询
- 丰富的索引类型（BRIN、GIN）
- JSON/JSONB 原生支持

#### 6.2.2 缓存架构

```
┌─────────────────────────────────────────────────────────────────┐
│                      缓存分层架构                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   L1: 本地缓存 (Cachalot/LRU)     TTL: 60s                      │
│          │                                                    │
│          ▼                                                    │
│   L2: Redis 分布式缓存           TTL: 300s                     │
│          │                                                    │
│          ▼                                                    │
│   L3: 数据库/外部 API            按需查询                      │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 6.3 迁移策略

```
┌─────────────────────────────────────────────────────────────────┐
│                    数据迁移路线图                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Phase 1: 并行运行                                              │
│  ┌─────────────────┐     ┌─────────────────┐                  │
│  │  现有 SQLite    │ ───▶ │  PostgreSQL     │                  │
│  │  (只读)        │      │  (新写入)       │                  │
│  └─────────────────┘      └─────────────────┘                  │
│            │                                                    │
│            ▼ 数据同步                                           │
│  Phase 2: 数据迁移                                              │
│  ┌─────────────────┐     ┌─────────────────┐                  │
│  │  历史数据导入   │ ───▶ │  PostgreSQL     │                  │
│  │  (ETL 脚本)    │      │  (完整数据)     │                  │
│  └─────────────────┘      └─────────────────┘                  │
│                                                                 │
│  Phase 3: 收尾                                                  │
│  - 验证数据一致性                                                │
│  - 删除旧 SQLite 文件                                            │
│  - 清理迁移代码                                                  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 7. 核心模块设计

### 7.1 统一 API 响应格式

```python
# backend/core/api_response.py
from typing import TypeVar, Generic, Optional
from pydantic import BaseModel, Field

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """统一 API 响应格式"""

    code: int = Field(..., description="业务状态码，0=成功")
    message: str = Field(..., description="提示信息")
    data: Optional[T] = Field(None, description="响应数据")
    request_id: Optional[str] = Field(None, description="请求追踪ID")
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_schema_extra = {
            "example": {
                "code": 0,
                "message": "success",
                "data": {...},
                "request_id": "req_abc123",
                "timestamp": "2026-05-15T12:00:00Z"
            }
        }


class PageResult(BaseModel, Generic[T]):
    """分页结果"""

    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int
```

### 7.2 服务基类设计

```python
# backend/services/base.py
from abc import ABC, abstractmethod
from typing import TypeVar, Generic, Optional, Type
from sqlalchemy.orm import Session

T = TypeVar("T", bound="Base")


class BaseService(ABC):
    """服务基类"""

    def __init__(self, db: Session):
        self.db = db


class BaseRepository(ABC, Generic[T]):
    """仓储基类"""

    model: Type[T]

    @abstractmethod
    async def get_by_id(self, id: str) -> Optional[T]:
        pass

    @abstractmethod
    async def create(self, entity: T) -> T:
        pass

    @abstractmethod
    async def update(self, id: str, entity: T) -> T:
        pass

    @abstractmethod
    async def delete(self, id: str) -> bool:
        pass
```

### 7.3 数据源抽象

```python
# backend/services/data_source/base.py
from abc import ABC, abstractmethod
from typing import Protocol, runtime_checkable
from datetime import datetime
from decimal import Decimal


@runtime_checkable
class MarketDataProvider(Protocol):
    """行情数据提供者接口"""

    async def get_realtime_quote(self, symbol: str) -> dict:
        ...

    async def get_kline(self, symbol: str, period: str, limit: int) -> list[dict]:
        ...

    async def get_instrument_list(self, market: str) -> list[dict]:
        ...


class AbstractDataSource(ABC):
    """数据源抽象基类"""

    @property
    @abstractmethod
    def source_name(self) -> str:
        ...

    @abstractmethod
    async def health_check(self) -> bool:
        ...


# 实现示例
class AkshareDataSource(AbstractDataSource):
    """AKShare 数据源实现"""

    source_name = "akshare"

    async def get_realtime_quote(self, symbol: str) -> dict:
        # 实现
        pass
```

### 7.4 事件驱动设计

```python
# backend/events/event_bus.py
from enum import Enum
from typing import Callable, Any
from dataclasses import dataclass
from datetime import datetime


class EventType(str, Enum):
    """事件类型枚举"""

    STRATEGY_CREATED = "strategy.created"
    STRATEGY_UPDATED = "strategy.updated"
    BACKTEST_COMPLETED = "backtest.completed"
    ORDER_PLACED = "order.placed"
    ALERT_TRIGGERED = "alert.triggered"


@dataclass
class DomainEvent:
    """领域事件基类"""

    event_type: EventType
    aggregate_id: str
    timestamp: datetime
    payload: dict


class EventBus:
    """事件总线"""

    _handlers: dict[EventType, list[Callable]] = {}

    @classmethod
    def subscribe(cls, event_type: EventType, handler: Callable):
        """订阅事件"""
        if event_type not in cls._handlers:
            cls._handlers[event_type] = []
        cls._handlers[event_type].append(handler)

    @classmethod
    def publish(cls, event: DomainEvent):
        """发布事件"""
        handlers = cls._handlers.get(event.event_type, [])
        for handler in handlers:
            handler(event)
```

---

## 8. 可扩展性设计

### 8.1 插件化架构

```
┌─────────────────────────────────────────────────────────────────┐
│                      插件化扩展架构                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │                    Core System                          │   │
│   │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐    │   │
│   │  │ Router  │  │ Service │  │  Auth   │  │  Cache  │    │   │
│   │  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘    │   │
│   └───────┼────────────┼────────────┼────────────┼──────────┘   │
│           │            │            │            │              │
│           └────────────┴─────┬──────┴────────────┘              │
│                              │                                   │
│                    ┌─────────┴─────────┐                        │
│                    │    Plugin Manager  │                        │
│                    │  (插件管理器)       │                        │
│                    └─────────┬─────────┘                        │
│                              │                                   │
│   ┌────────────┬────────────┼────────────┬────────────┐       │
│   │            │            │            │            │        │
│   ▼            ▼            ▼            ▼            ▼        │
│ ┌────┐   ┌───────┐   ┌──────────┐  ┌───────┐   ┌───────┐     │
│ │因子│   │ 数据源 │   │ 通知渠道 │  │导出器 │   │ 爬虫  │     │
│ │插件│   │ 插件   │   │ 插件     │  │插件   │   │插件   │     │
│ └────┘   └───────┘   └──────────┘  └───────┘   └───────┘     │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 8.2 插件接口定义

```python
# backend/plugins/base.py
from abc import ABC, abstractmethod
from typing import Any, Optional
from pluggy import PluginMeta, implementer


class IDataSourcePlugin(ABC):
    """数据源插件接口"""

    @property
    @abstractmethod
    def name(self) -> str:
        """插件名称"""
        pass

    @abstractmethod
    async def initialize(self, config: dict) -> None:
        """初始化"""
        pass

    @abstractmethod
    async def fetch_data(self, query: dict) -> Any:
        """获取数据"""
        pass


class INotificationPlugin(ABC):
    """通知插件接口"""

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @abstractmethod
    async def send(self, message: str, recipients: list[str]) -> bool:
        pass
```

### 8.3 扩展点清单

| 扩展点   | 接口                  | 用途                     |
| -------- | --------------------- | ------------------------ |
| 数据源   | `IDataSourcePlugin`   | 接入新的行情数据源       |
| 通知     | `INotificationPlugin` | 邮件、钉钉、企业微信通知 |
| 导出     | `IExporterPlugin`     | Excel、PDF、CSV 导出     |
| 策略引擎 | `IStrategyEngine`     | 自定义回测引擎           |
| 风控规则 | `IRiskRule`           | 自定义风控规则           |
| 爬虫     | `ICrawlerPlugin`      | 新数据采集源             |

---

## 9. 长期发展规划

> ⚠️ **已过时**：以下路线图部分内容已被最新架构演进超越。Phase 0-5 已于 2026-05 全部完成。

### 9.1 技术债务清理

| 优先级 | 任务 | 状态 |
| --- | --- | --- |
| P0 | SQLAlchemy ORM 统一接入 | ✅ 已完成（Phase 3） |
| P0 | Alembic 迁移框架集成 | ✅ 已完成（Phase 3） |
| P1 | API 响应格式标准化 | ✅ 已完成 |
| P1 | 前端类型定义补全 | ✅ Phase 1 已完成（noImplicitAny + strictNullChecks） |
| P1 | 测试覆盖率提升至 60% | 🟡 已达到 ~48%，需重新计算（pytest 6327 passed，全量覆盖率待测定） |

### 9.2 功能增强路线图（2026 Q3-Q4）

```
Q3 2026
├── 独立部署服务生产化
│   ├── 熔断器接入业务场景
│   ├── 服务健康检查完善
│   └── 全链路追踪接入
│
├── 缓存优化
│   ├── Redis Cluster 部署
│   ├── 缓存策略细化
│   └── 缓存命中率监控
│
└── 监控完善
    ├── Grafana Dashboard
    ├── 告警规则配置
    └── 日志聚合

Q4 2026
├── 事件驱动架构（远期）
│   ├── 消息队列引入
│   ├── 事件总线实现
│   └── 异步任务处理
│
├── 多租户准备
│   ├── 认证体系升级
│   ├── 资源隔离设计
│   └── 计费模型
│
└── 量化功能增强
    ├── 多数据源整合
    ├── 策略参数优化
    └── 组合回测支持
```

### 9.3 团队能力建设

| 阶段   | 技能要求             | 培训重点   |
| ------ | -------------------- | ---------- |
| 当前   | FastAPI, Vue 3, SQL  | 基础架构   |
| 6个月  | 分布式系统, 消息队列 | 服务治理   |
| 12个月 | Kubernetes, 监控告警 | 运维自动化 |
| 18个月 | 性能优化, 高可用设计 | 架构演进   |

---

## 10. 架构决策记录 (ADR)

### ADR-001: 采用模块化单体架构

**状态**: ✅ 已完成（历史决策）

**背景**: 项目初期需要快速迭代，小团队开发模式下，进程隔离微服务的运维复杂度会拖累开发效率。

**决策**: 采用模块化单体架构，通过清晰的模块边界和依赖规则，为未来的服务拆分做好准备。

**后果**:

- ✅ 开发效率高，部署简单
- ✅ 团队技术门槛低
- ❌ 未来拆分需要额外工作
- ❌ 模块间可能产生隐式耦合

---

### ADR-002: 统一路由注册中心

**状态**: ✅ 已完成（历史决策） (2026-05-15)

**背景**: 多个路由文件分散在系统中，缺乏统一的注册和管理机制。

**决策**: 创建 `RouterRegistry` 模式：

- 所有路由通过 `register_routers()` 统一注册
- API 前缀规范验证
- 文档分组支持

**后果**:

- ✅ 路由管理统一
- ✅ API 文档自动分组
- ✅ 易于审计和权限控制

---

### ADR-003: 分层架构演进

**状态**: ✅ 已完成

**背景**: 当前 Router 直接调用数据层，缺乏清晰的服务边界。

**决策**: 引入四层架构：

```
Router → Service → Repository → Data Source
```

**代价**:

- 短期重构工作量大
- 需要编写大量胶水代码
- 培训团队理解新模式

**收益**:

- 业务逻辑可测试
- 数据访问可替换
- 团队分工清晰

---

### ADR-004: 数据库迁移策略

**状态**: ✅ 已完成（Phase 3）

**背景**: 14+ 个独立 SQLite 文件难以维护，缺乏版本控制和迁移机制。

**决策**: 分阶段迁移到 PostgreSQL + TimescaleDB：

1. 并行运行阶段：新数据写入 PG，读取两边合并
2. 数据迁移阶段：ETL 脚本迁移历史数据
3. 收尾阶段：验证数据一致性，删除旧文件

**技术选型**:

- ORM: SQLAlchemy 2.0 + async
- 迁移: Alembic
- 时序: TimescaleDB hypertables

---

### ADR-005: 事件驱动架构引入

**状态**: 规划中（远期）

**背景**: 量化交易场景需要异步处理（回测完成通知、告警触发等）。

**决策**: 引入轻量级事件总线：

```python
# 本地事件总线（单体内）
class EventBus:
    _handlers: dict[str, list[Callable]]

# 未来迁移到消息队列
# Option A: RabbitMQ (易用性优先)
# Option B: Kafka (扩展性优先)
```

**代价**:

- 需要处理分布式事务
- 事件顺序不保证
- 调试复杂度增加

**收益**:

- 系统解耦
- 异步处理支持
- 审计日志天然支持

### ADR-006: 独立部署服务划分（Modular Monolith + Docker Compose）

**状态**: ✅ 已就绪（2026-05-16，2026-05-21 审计确认）

**背景**: 单体应用随业务增长，需要通过服务边界划分提升可维护性和可扩展性。经 2026-05-20/21 架构审计确认，各服务通过 `router_registry` 共享代码库，属于 **模块化单体 + 独立部署** 模式，非进程隔离微服务。

**决策**: 采用 API Gateway + 4 个独立服务的模块化单体部署架构：

- API Gateway (8001)：统一入口、JWT 认证中间件、IP 限流
- Quant Service (8003)：量化交易路由（9 条）
- Market Service (8004)：市场数据路由（5 条）
- System Service (8005)：系统管理路由（31 条）
- IAM Service (8006)：IAM 路由（5 条）

**后果**:

- ✅ 服务边界清晰，支持独立部署和扩缩容
- ✅ 模块化单体保留共享代码库的开发效率优势
- ✅ Docker Compose 双模式（单体/独立部署服务）灵活切换
- ⚠️ 非 true 微服务：共享 router_registry，无独立 DB 连接池/故障域隔离
- ⚠️ 运维复杂度随服务数量增加

---

### ADR-007: 熔断器模式（Circuit Breaker）

**状态**: ✅ 已完成（2026-05-18）

**背景**: 量化系统依赖大量外部数据源（akshare、爬虫等），需要防止级联故障。

**决策**: 在 `backend/core/circuit_breaker.py` 中实现三态熔断器：

- CLOSED：正常状态，故障率超阈值切换到 OPEN
- OPEN：熔断状态，所有请求直接返回降级响应
- HALF_OPEN：探测状态，允许少量请求尝试恢复

**后果**:

- ✅ 防止级联故障，提高系统韧性
- ✅ 优雅降级，用户体验更平滑
- ❌ 引入额外复杂性

---

### ADR-008: 多级缓存（L1 内存 + L2 Redis）

**状态**: ✅ 已完成（2026-05-18）

**背景**: 量化分析涉及大量重复计算（K线、回测等），需要多层缓存加速。

**决策**: 在 `backend/core/cache.py` 中实现两级缓存：

- L1：内存 LRU 缓存（ThreadLocal）
- L2：Redis/Valkey 分布式缓存（优雅降级）

**后果**:

- ✅ 显著降低响应时间
- ✅ 减少数据库和外部 API 压力
- ❌ 缓存一致性需要额外处理

---

### ADR-009: SSE 流式端点规范

**状态**: ✅ 已完成（2026-05-18）

**背景**: 回测执行时间较长，需要实时推送进度给前端。

**决策**: 在 `backend/core/sse_stream.py` 中实现 SSE 流式端点：

- Server-Sent Events 协议
- 自动重连和心跳
- 取消端点支持

**后果**:

- ✅ 实时推送，无需轮询
- ✅ HTTP/1.1 兼容性好
- ❌ 需要前端配合消费

### ADR-010: 架构模式变体声明机制

**状态**: ✅ 已完成（2026-05-21）

**背景**: scheduler 模块采用 service 类模式而非 CQRS，`architecture_check.py` 按标准模板检查产生 10 个误报警告。标准 DDD+CQRS 模板不适用于所有业务域（如流程编排域不需要命令/查询分离）。

**决策**: 在模块 `__init__.py` 中引入 `__architecture_pattern__` 声明变量：

- `standard`（默认）：标准 DDD 四层 + CQRS
- `service-only`：使用 service 类，跳过 CQRS 相关检查

`scheduler` 模块声明为 `service-only`，architecture_check.py 读取后自动调整检查清单。

**后果**:

- ✅ scheduler 10 个误报消除
- ✅ 新模块可按需选择架构模式
- ✅ 架构检查工具可扩展性增强（未来可新增 event-sourcing、async-cqrs 等模式）

---

## 6. Phase 2 实施进度

### 6.1 Market Data 业务域分层重构 ✅ 已完成

**实施日期**: 2026-05-15

**完成的工作**:

| 层级              | 文件                                                | 状态 |
| ----------------- | --------------------------------------------------- | ---- |
| **Model 层**      | `backend/models/market/__init__.py`                 | ✅   |
| **Repository 层** | `backend/repositories/market/product_repository.py` | ✅   |
| **Service 层**    | `backend/services/market/product_service.py`        | ✅   |
| **Router 层**     | `backend/routers/market/market_data_v2_router.py`   | ✅   |
| **单元测试**      | `tests/test_market_data_layers.py`                  | ✅   |

**架构图**:

```
┌─────────────────────────────────────────────────────────────────┐
│                     Market Data 分层架构                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │              Router Layer (API Endpoints)              │   │
│   │  market_data_v2_router.py                              │   │
│   │  - HTTP 请求/响应处理                                   │   │
│   │  - 参数验证 (Pydantic)                                  │   │
│   │  - 认证检查 (Depends)                                   │   │
│   └─────────────────────────┬───────────────────────────────┘   │
│                             │                                  │
│                             ▼                                  │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │              Service Layer (Business Logic)             │   │
│   │  services/market/product_service.py                    │   │
│   │  - CRUD 操作编排                                       │   │
│   │  - 业务规则验证                                        │   │
│   │  - 错误处理                                           │   │
│   └─────────────────────────┬───────────────────────────────┘   │
│                             │                                  │
│                             ▼                                  │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │              Repository Layer (Data Access)             │   │
│   │  repositories/market/product_repository.py              │   │
│   │  - SQL 查询构建                                        │   │
│   │  - 分页/排序/筛选                                       │   │
│   │  - 导出 CSV 生成                                       │   │
│   └─────────────────────────┬───────────────────────────────┘   │
│                             │                                  │
│                             ▼                                  │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │              Data Source (SQLite)                       │   │
│   │  roujiaosuo_products.db                                │   │
│   └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**关键文件结构**:

```
backend/
├── models/
│   └── market/
│       ├── __init__.py           # Pydantic 模型定义
│       └── product.py            # 模块导出
├── repositories/
│   └── market/
│       ├── __init__.py           # Repository 导出
│       └── product_repository.py  # 数据访问层
├── services/
│   └── market/
│       ├── __init__.py           # Service 导出
│       └── product_service.py    # 业务逻辑层
└── routers/
    └── market/
        └── market_data_v2_router.py  # 分层架构版 Router
```

**测试覆盖**:

```
tests/test_market_data_layers.py
├── TestProductModels (5 tests)
│   ├── test_product_create_model
│   ├── test_product_create_with_aliases
│   ├── test_product_query_model_defaults
│   ├── test_product_query_with_filters
│   └── test_product_query_with_aliases
├── TestProductRepository (4 tests)
│   ├── test_repository_init
│   ├── test_product_filter_from_query
│   ├── test_valid_sort_cols
│   └── test_valid_group_by
├── TestProductService (12 tests)
│   ├── test_service_init
│   ├── test_get_product_success
│   ├── test_get_product_not_found
│   ├── test_create_product_success
│   ├── test_create_product_failure
│   ├── test_update_product_success
│   ├── test_update_product_not_found
│   ├── test_delete_product_success
│   ├── test_delete_product_not_found
│   ├── test_list_products_paginated
│   ├── test_batch_delete_products
│   └── test_get_statistics
└── TestLayeredArchitectureIntegration (3 tests)
    ├── test_model_to_filter_conversion
    ├── test_service_uses_repository
    └── test_architecture_layers_exist

Total: 24 tests passed ✅
```

### 6.2 Strategy 业务域分层重构 ✅ 已完成

**实施日期**: 2026-05-15

**完成的工作**:

| 层级              | 文件                                          | 状态 |
| ----------------- | --------------------------------------------- | ---- |
| **Model 层**      | `backend/models/strategy.py`                  | ✅   |
| **Repository 层** | `backend/repositories/strategy_repository.py` | ✅   |
| **Service 层**    | `backend/services/strategy_service.py`        | ✅   |
| **Router 层**     | `backend/routers/quant/strategy_router.py`    | ✅   |
| **单元测试**      | `tests/test_strategy_layers.py`               | ✅   |

**关键文件结构**:

```
backend/
├── models/
│   ├── __init__.py              # Model 导出
│   ├── strategy.py               # Pydantic 请求/响应模型
│   └── market/                  # Market models
├── repositories/
│   ├── strategy_repository.py    # Strategy 数据访问层
│   └── market/                  # Market repositories
├── services/
│   ├── strategy_service.py       # Strategy 业务逻辑层
│   └── market/                  # Market services
└── routers/quant/
    └── strategy_router.py        # 分层架构版 Router
```

**测试覆盖**:

```
tests/test_strategy_layers.py
├── TestStrategyModels (4 tests)
│   ├── test_strategy_create_request
│   ├── test_strategy_create_request_defaults
│   ├── test_strategy_update_request_partial
│   └── test_version_save_request
├── TestStrategyRepository (4 tests)
│   ├── test_normalize_asset_class_future
│   ├── test_normalize_asset_class_option
│   ├── test_normalize_asset_class_stock
│   └── test_normalize_asset_class_already_futures
├── TestStrategyService (5 tests)
│   ├── test_get_strategy_registry
│   ├── test_get_strategy_registry_filter_category
│   ├── test_get_strategy_registry_filter_keyword
│   └── test_get_bridge_library_strategies
├── TestVersionCompare (1 test)
│   └── test_compare_versions_code_diff
└── TestStrategyServiceCRUD (2 tests)
    ├── test_list_strategies_empty
    └── test_get_strategy_not_found

Total: 15 tests passed ✅
```

### 6.3 Phase 3: PostgreSQL + SQLAlchemy 集成 ✅ 已完成

**实施日期**: 2026-05-15

**完成的工作**:

| 组件             | 文件                                                        | 状态 |
| ---------------- | ----------------------------------------------------------- | ---- |
| **ADR 文档**     | `backend/docs/ADR-004-postgresql-sqlalchemy-integration.md` | ✅   |
| **异步引擎**     | `backend/db/async_engine.py`                                | ✅   |
| **ORM 基类**     | `backend/db/base.py`                                        | ✅   |
| **会话依赖注入** | `backend/db/session.py`                                     | ✅   |
| **基础仓储类**   | `backend/repositories/base/async_base_repository.py`        | ✅   |
| **配置扩展**     | `backend/core/config.py`                                    | ✅   |
| **单元测试**     | `tests/test_async_db.py` (14 tests)                         | ✅   |

**架构图**:

```
┌─────────────────────────────────────────────────────────────────┐
│                  PostgreSQL + SQLAlchemy 架构                     │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │                   FastAPI Application                    │   │
│   │              (get_async_db Depends)                     │   │
│   └─────────────────────────┬───────────────────────────────┘   │
│                             │                                  │
│                             ▼                                  │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │              Async Session Factory                      │   │
│   │         (async_sessionmaker)                           │   │
│   └─────────────────────────┬───────────────────────────────┘   │
│                             │                                  │
│                             ▼                                  │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │              Async Engine (Singleton)                   │   │
│   │  - create_async_engine()                               │   │
│   │  - Connection Pool (pool_size=10, max_overflow=20)    │   │
│   └─────────────────────────┬───────────────────────────────┘   │
│                             │                                  │
│                             ▼                                  │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │              Database Drivers                            │   │
│   │  - PostgreSQL: asyncpg (生产环境)                      │   │
│   │  - SQLite: aiosqlite (开发/测试)                       │   │
│   └─────────────────────────┬───────────────────────────────┘   │
│                             │                                  │
│                             ▼                                  │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │              Database Server                            │   │
│   │  - PostgreSQL (生产)                                   │   │
│   │  - SQLite (本地开发)                                   │   │
│   └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**关键文件结构**:

```
backend/
├── db/
│   ├── __init__.py              # 统一导出
│   ├── base.py                  # ORM Base 基类
│   ├── engine.py                 # 同步引擎（保留）
│   └── async_engine.py          # 异步引擎配置
├── core/
│   └── config.py                # PostgreSQL 配置扩展
├── repositories/
│   └── base/
│       ├── __init__.py
│       └── async_base_repository.py  # 异步基础仓储
└── tests/
    └── test_async_db.py         # 14 个单元测试
```

**环境变量配置**:

```bash
# PostgreSQL 配置
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=art_user
POSTGRES_PASSWORD=your_password
POSTGRES_DB=art_quant

# 或使用完整 URL（优先级更高）
DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/db

# 同步 URL（用于迁移工具）
SYNC_DATABASE_URL=postgresql://user:pass@host:5432/db
```

**测试覆盖**:

```
tests/test_async_db.py
├── TestDatabaseConfig (4 tests)
│   ├── test_database_url_default_sqlite
│   ├── test_database_url_postgres_with_credentials
│   ├── test_database_url_from_env_override
│   └── test_sync_database_url
├── TestAsyncEngine (2 tests)
│   ├── test_async_engine_creation
│   └── test_async_engine_singleton
├── TestAsyncSession (2 tests)
│   ├── test_get_async_db_dependency
│   └── test_db_context_manager
├── TestBaseRepository (3 tests)
│   ├── test_repository_crud_operations
│   ├── test_repository_pagination
│   └── test_repository_bulk_operations
└── TestAsyncURLBuilding (3 tests)
    ├── test_build_async_url_postgresql
    ├── test_build_async_url_sqlite
    └── test_build_async_url_already_async

Total: 14 tests passed ✅
```

### 6.3 后续迁移计划

> ⚠️ **已过时**：以下迁移计划已于 2026-05-15 ~ 2026-05-18 期间全部完成。当前架构状态请参考 [第 7 章：独立部署服务架构](#7-独立部署服务架构phase-5-已就绪)。

**已完成迁移的域**：

| 优先级 | 业务域             | 路由文件                                  | 状态          |
| ------ | ------------------ | ----------------------------------------- | ------------- |
| P1     | Strategy           | `routers/quant/strategy_router.py`        | ✅ 已迁移 DDD |
| P1     | Alert              | `routers/monitoring/alert_router.py`      | ✅ 已迁移 DDD |
| P1     | Market Data        | `routers/market/market_data_v2_router.py` | ✅ 已迁移 DDD |
| P1     | Profit             | `routers/performance/profit_router.py`    | ✅ 已迁移 DDD |
| P1     | Crawler            | `routers/crawler/`                        | ✅ 已迁移 DDD |
| P2     | Market Insight     | `routers/market/market_insight_router.py` | ✅ 已迁移 DDD |
| P3     | 其他 System 域路由 | `routers/system/*.py`                     | ✅ 已迁移 DDD |

**迁移策略**：

1. **双轨并行**：新旧 Router 同时存在，通过 RouterRegistry 控制启用
2. **渐进式切换**：新 API 验证稳定后逐步废弃旧 API
3. **向后兼容**：保持旧 API 端点直到前端完全迁移

### 6.4 ADR 状态总览

| ADR     | 标题                                             | 状态                 | 日期       |
| ------- | ------------------------------------------------ | -------------------- | ---------- |
| ADR-001 | 双轨制路由架构（Legacy + DDD）                   | ✅ 已完成            | 2026-05-15 |
| ADR-002 | Pinia 3 storeToRefs 安全封装                     | ✅ 已完成            | 2026-05-15 |
| ADR-003 | 分层架构演进                                     | ✅ 已完成            | 2026-05-15 |
| ADR-004 | PostgreSQL + SQLAlchemy 集成                     | ✅ 已完成（Phase 3） | 2026-05-15 |
| ADR-005 | 事件驱动架构引入                                 | 规划中（远期）       | —          |
| ADR-006 | 独立部署服务划分（模块化单体 + Docker Compose）  | ✅ 已就绪            | 2026-05-16 |
| ADR-007 | 熔断器模式（Circuit Breaker）                    | ✅ 已完成            | 2026-05-18 |
| ADR-008 | 多级缓存（L1 内存 + L2 Redis）                   | ✅ 已完成            | 2026-05-18 |
| ADR-009 | SSE 流式端点规范                                 | ✅ 已完成            | 2026-05-18 |
| ADR-010 | 架构模式变体声明机制（**architecture_pattern**） | ✅ 已完成            | 2026-05-21 |

---

## 7. 独立部署服务架构（Phase 5 已就绪）

### 7.1 服务拓扑

```
┌─────────────────────────────────────────────────────────────┐
│                API Gateway (8001) v3.0.1                     │
│  - JWT 认证中间件  - IP 限流  - IAM 权限校验  - 路由转发      │
└──────────────┬──────────────────┬──────────────────┬────────┘
               │                  │                  │
   ┌───────────▼──────┐ ┌────────▼─────────┐ ┌──────▼──────────┐
   │  Quant Service   │ │  Market Service  │ │ System Service   │
   │     (8003)       │ │     (8004)       │ │     (8005)       │
   └──────────────────┘ └──────────────────┘ └─────────────────┘
```

### 7.2 服务职责

| 服务 | 端口 | 路由前缀 |
| --- | --- | --- |
| API Gateway | 8001 | 所有请求统一入口、JWT 认证中间件、IP 限流 |
| Quant Service | 8003 | `/api/v1/backtrader`, `/api/v1/strategy`, `/api/v1/paper`, `/api/v1/factor`, `/api/v1/comparison`, `/api/v1/backtest` |
| Market Service | 8004 | `/api/v1/market-data`, `/api/v1/market-insight`, `/api/v1/market-sktime` |
| System Service | 8005 | `/api/v1/inventory`, `/api/v1/iam/*`, `/api/v1/crawler`, `/api/v1/articles`, 及所有未匹配路由 |
| IAM Service | 8006 | `/api/v1/iam/*`（IAM 独立服务） |

> **注意**: 以上服务通过 `router_registry` 共享代码库，本质为 **模块化单体 + 独立部署**，非进程隔离微服务。详见架构审计报告。

### 7.3 部署模式

- **单体模式**：`docker compose up --build`（默认，向后兼容）
- **独立部署模式**：`docker compose -f docker-compose.yml -f docker-compose.microservices.yml up --build`
- **本地开发**：`python backend/start_simple.py 8001`（所有路由注册在一个 FastAPI 实例中）

### 7.4 双轨制路由说明

当前架构的核心特征是 **Legacy + DDD 双轨制**：

- **Legacy 路由**（`backend/routers/`）：Backtrader/Performance/Sktime/Beef 等域，薄路由 + Service 层，架构健康
- **DDD 路由**（`backend/src/apps/`）：19 个域全部激活，其中 18 个 standard（四层 + CQRS）+ 1 个 service-only（scheduler）
- **DDD 模块完整列表**：article, backtest, business, code_generator, crawler (含 cattle_global 子模块), crm, dashboard, datacenter, futures_discount, iam, llm_settings, macro_analysis, market_data, monitor, ollama, scheduler (service-only), strategies, trading
- **永久保留的 Legacy 模块**：Beef（59 端点）、Sktime（21 端点）— 不迁移 DDD
- **shipping_freight**：运价模块（Legacy 域，不迁移 DDD）

### 7.5 质量指标

| 指标       | 当前值                                      |
| ---------- | ------------------------------------------- |
| pytest     | 6327 passed / 0 failed / 516 skipped        |
| vitest     | 1095 passed                                 |
| vue-tsc    | 349 errors                                  |
| ruff       | 0 errors                                    |
| 后端覆盖率 | 48%（目标 ≥ 80%）                           |
| DDD 模块   | 19 个已激活（18 standard + 1 service-only） |
| 架构检查   | 0 errors / 0 warnings                       |

---

## 附录

### A. 术语表

| 术语       | 定义                                                            |
| ---------- | --------------------------------------------------------------- |
| 限界上下文 | Bounded Context，DDD 核心概念，系统中高内聚低耦合的模块边界     |
| 聚合       | Aggregate，领域驱动设计中一组相关对象的集合，作为数据修改的单元 |
| 事件溯源   | Event Sourcing，通过记录事件序列来重建状态                      |
| CQRS       | Command Query Responsibility Segregation，命令查询职责分离      |
| 整洁架构   | Clean Architecture，洋葱架构，强调依赖方向从外到内              |

### B. 参考资料

- [FastAPI Best Practices](https://fastapi.tiangolo.com/tutorial/best-practices/)
- [SQLAlchemy 2.0 Documentation](https://docs.sqlalchemy.org/en/20/)
- [Architecture Patterns with Python](https://www.cosmicpython.com/)
- [DDD Distilled](https://www.amazon.com/DDD-Distilled-Vaughn-Vernon/dp/0321834577)

### C. Phase 0-8 完成记录

| Phase | 内容 | 完成日期 | 状态 |
| --- | --- | --- | --- |
| Phase 0 | 路由注册中心（RouterRegistry） | 2026-05-15 | ✅ |
| Phase 1 | 前端 TypeScript Strict（noImplicitAny + strictNullChecks） | 2026-05-17 | ✅ |
| Phase 2 | Market/Strategy/Profit 域分层重构 | 2026-05-15 | ✅ |
| Phase 3 | PostgreSQL + SQLAlchemy + DDD 迁移（5 域） | 2026-05-16 | ✅ |
| Phase 4 | 性能优化（缓存 + 连接池 + 熔断器） | 2026-05-18 | ✅ |
| Phase 5 | 独立部署服务划分（Gateway + 4 服务，模块化单体） | 2026-05-16 | ✅ 已就绪 |
| Phase 6 | 质量加固（测试覆盖率 + 文档体系 + 安全加固 + vue-tsc 预存债清理） | 2026-06 | ✅ |
| Phase 7 | 前端深化（定时任务 UI + 监控大屏 + Lighthouse CI + Monaco/ECharts 稳定性） | 2026-06 | ✅ |
| Phase 8 | 数据整合（SQLAlchemy 2.0 + Alembic + TimescaleDB + DatabaseRegistry + Cattle Global 18 DB + shipping_freight.db） | 2026-07 | ✅ |

---

**文档信息**

| 属性     | 值                                       |
| -------- | ---------------------------------------- |
| 作者     | Software Architect Agent                 |
| 版本     | 3.0.1                                    |
| 创建日期 | 2026-05-15                               |
| 最后更新 | 2026-07-26                               |
| 状态     | Phase 0-8 全部完成，DDD 模块扩展至 19 个 |

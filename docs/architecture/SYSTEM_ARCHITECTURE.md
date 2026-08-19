# ART 量化分析系统 — 系统架构文档

> **版本**: v3.0.1 **日期**: 2026-07-26 **状态**: 已就绪（Phase 0-8 全部完成） **架构风格**: 模块化单体 + 领域驱动设计（DDD）+ 独立部署（可选）

---

## 目录

1. [架构概览](#1-架构概览)
2. [系统分层](#2-系统分层)
3. [后端模块结构](#3-后端模块结构)
4. [独立部署服务（可选）](#4-独立部署服务可选)
5. [前端架构](#5-前端架构)
6. [数据架构](#6-数据架构)
7. [基础设施](#7-基础设施)
8. [质量门禁](#8-质量门禁)
9. [架构决策摘要](#9-架构决策摘要)
10. [演进路线图](#10-演进路线图)

---

## 1. 架构概览

```
┌────────────────────────────────────────────────────────────────┐
│                      ART 量化分析系统                           │
├────────────────────────────────────────────────────────────────┤
│                                                                │
│   ┌──────────────────────────────────────────────────────┐    │
│   │              Vue 3 SPA 前端                          │    │
│   │  Element Plus · Pinia · TypeScript · Vite           │    │
│   └──────────────────────────┬───────────────────────────┘    │
│                              │ HTTP REST / SSE                 │
│   ┌──────────────────────────▼───────────────────────────┐    │
│   │         FastAPI 后端（模块化单体，端口 8002）           │    │
│   │                                                      │    │
│   │  ┌────────────┐  ┌─────────────┐  ┌─────────────┐   │    │
│   │  │ Legacy 路由 │  │ DDD 路由    │  │ 基础设施    │   │    │
│   │  │ (backend/  │  │ (backend/   │  │ JWT/APSched/ │   │    │
│   │  │  routers/) │  │  src/apps/) │  │ Prometheus)  │   │    │
│   │  └────────────┘  └─────────────┘  └─────────────┘   │    │
│   │                                                      │    │
│   │  ┌────────────────────────────────────────────────┐  │    │
│   │  │      共享基础设施层                             │  │    │
│   │  │  CacheManager(L1+L2) · DB连接池 · CircuitBreaker│  │    │
│   │  └────────────────────────────────────────────────┘  │    │
│   └──────────────────────────────────────────────────────┘    │
│                              │                                 │
│   ┌──────────────────────────▼───────────────────────────┐    │
│   │                   数据层                             │    │
│   │  Supabase(PostgreSQL) · SQLite(business) · Redis     │    │
│   └──────────────────────────────────────────────────────┘    │
│                                                                │
└────────────────────────────────────────────────────────────────┘
```

### 1.1 架构定性

| 维度           | 事实                                                                        |
| -------------- | --------------------------------------------------------------------------- |
| **架构模式**   | 模块化单体（Modular Monolith）                                              |
| **部署模式**   | 单体模式（默认）/ 独立部署服务模式（可选，Docker Compose）                  |
| **代码组织**   | 共享 `router_registry`，19 个 DDD 模块 + Legacy 路由（含 shipping_freight） |
| **进程隔离**   | 无（不是 true 微服务，无独立 DB 连接池/故障域隔离）                         |
| **服务间通信** | 进程内直接调用（单体模式）/ HTTP（独立部署模式）                            |

---

## 2. 系统分层

```
┌────────────────────────────────────────────────────────────────┐
│           Presentation Layer（展示层）                          │
│  API Controllers · Pydantic Schemas · 依赖注入                 │
├────────────────────────────────────────────────────────────────┤
│           Application Layer（应用层）                          │
│  Commands · Queries · Use Case 编排                            │
├────────────────────────────────────────────────────────────────┤
│           Domain Layer（领域层）                               │
│  Entities · Value Objects · Domain Services · Repositories     │
├────────────────────────────────────────────────────────────────┤
│           Infrastructure Layer（基础设施层）                    │
│  ORM · 缓存 · 外部 API · 调度器                               │
└────────────────────────────────────────────────────────────────┘
```

### 2.1 双轨制路由

系统当前采用 **Legacy + DDD 双轨制**，两套路由并存：

| 路由轨道 | 目录 | 域 | 架构模式 |
| --- | --- | --- | --- |
| **Legacy** | `backend/routers/` | Backtrader / Performance / Sktime / Beef 等 | 薄路由 + Service 层 |
| **DDD** | `backend/src/apps/` | 19 个域，见下节 | 四层 DDD（18 个 standard + 1 个 service-only） |

> Legacy 路由中的 Beef（59 端点）、Sktime（21 端点）为永久保留，不迁移 DDD。

---

## 3. 后端模块结构

### 3.1 DDD 模块清单（19 个）

| 模块 | 路径 | 架构模式 | 职责 |
| --- | --- | --- | --- |
| `backtest` | `src/apps/backtest/` | standard | 回测执行与结果管理 |
| `market_data` | `src/apps/market_data/` | standard | 行情数据采集与存储 |
| `trading` | `src/apps/trading/` | standard | 实盘交易接口（EasyXT） |
| `monitor` | `src/apps/monitor/` | standard | 告警监控与量化风控 |
| `strategies` | `src/apps/strategies/` | standard | 策略管理与因子研究 |
| `iam` | `src/apps/iam/` | standard | 身份认证与权限管理 |
| `crawler` | `src/apps/crawler/` | standard | 数据爬虫调度（含 cattle_global 子模块） |
| `dashboard` | `src/apps/dashboard/` | standard | 通用仪表盘 |
| `futures_discount` | `src/apps/futures_discount/` | standard | 期货贴水分析 |
| `llm_settings` | `src/apps/llm_settings/` | standard | LLM 配置管理 |
| `macro_analysis` | `src/apps/macro_analysis/` | standard | 宏观分析 |
| `ollama` | `src/apps/ollama/` | standard | 本地大模型集成 |
| `article` | `src/apps/article/` | standard | 内容管理（文章/附件） |
| `business` | `src/apps/business/` | standard | 经营分析（盈亏/保本） |
| `crm` | `src/apps/crm/` | standard | 客户关系管理 |
| `datacenter` | `src/apps/datacenter/` | standard | 数据中心（基础数据） |
| `inventory` | `src/apps/inventory/` | standard | 库存管理 |
| `code_generator` | `src/apps/code_generator/` | standard | 前端代码生成器 |
| `scheduler` | `src/apps/scheduler/` | **service-only** | 定时任务管理（无 CQRS） |

> 另有 **Legacy 域**：`shipping_freight`（海运运价：CICFI/XSI-C/FBX 三种指数），不迁移 DDD。 `__architecture_pattern__ = "service-only"` 声明跳过 CQRS 检查，见 `architecture-check-guide.md §6`。

### 3.2 standard 模块结构

```
{module}/
├── domain/
│   ├── entities/          # 聚合根 / 实体
│   ├── repositories/      # 仓储接口（抽象）
│   └── services/          # 领域服务
├── application/
│   ├── commands/          # 写操作（Command + Handler）
│   └── queries/           # 读操作（Query + Handler）
├── infrastructure/        # 仓储实现 / 外部适配器
└── api/
    ├── controllers/       # FastAPI 路由
    └── schemas/           # Pydantic 请求/响应模型
```

### 3.3 Legacy 服务层

```
backend/
├── services/              # 业务 Service 层（Legacy）
├── modules/               # 模块化 Service（alert_engine 等）
├── routers/               # Legacy 路由
│   ├── quant/             # 回测 / 策略 / 因子
│   ├── market/            # 市场数据 / 行情分析
│   ├── beef_cattle/       # 牛羊肉数据（Beef 域）
│   └── ...
└── core/                  # 核心基础设施
    ├── lifespan.py        # 应用生命周期（APScheduler）
    ├── app_state.py       # 全局状态（CacheManager）
    ├── safe_api.py        # 统一异常处理
    └── scheduler_init.py  # 遗留爬虫调度（start_legacy_schedulers）
```

---

## 4. 独立部署服务（可选）

> **架构说明**：以下服务通过 `router_registry` 共享代码库，属于**模块化单体 + 独立部署**，非进程隔离微服务。无独立 DB 连接池，无故障域隔离。

```
┌─────────────────────────────────────────────────────┐
│                 API Gateway (8001)                   │
│   JWT 认证中间件 · IP 限流(120/min) · 路由转发        │
└──────────┬──────────────┬──────────────┬────────────┘
           │              │              │
 ┌─────────▼─────┐ ┌──────▼──────┐ ┌───▼──────────────┐
 │ Quant Service │ │Market Service│ │  System Service  │
 │    (8003)     │ │   (8004)     │ │     (8005)       │
 │               │ │              │ │                  │
 │ 回测/策略/因子 │ │ 行情/洞察/时序│ │ IAM/爬虫/文章/库存│
 └───────────────┘ └──────────────┘ └──────────────────┘
           │              │              │
           └──────────────┴──────────────┘
                          │
                  ┌───────▼───────┐
                  │   IAM Service │
                  │    (8006)     │  （IAM 独立服务）
                  └───────────────┘
```

### 4.1 服务路由映射

| 服务 | 端口 | 主要路由前缀 |
| --- | --- | --- |
| API Gateway | 8001 | — |
| Quant Service | 8003 | `/api/v1/backtrader`, `/api/v1/strategy`, `/api/v1/paper`, `/api/v1/factor`, `/api/v1/backtest` |
| Market Service | 8004 | `/api/v1/market-data`, `/api/v1/market-insight`, `/api/v1/market-sktime` |
| System Service | 8005 | `/api/v1/inventory`, `/api/v1/iam/*`, `/api/v1/crawler`, `/api/v1/articles`，及所有未匹配路由 |
| IAM Service | 8006 | `/api/v1/iam/*`（IAM 独立服务） |

### 4.2 部署命令

```bash
# 默认：单体模式（推荐开发环境）
docker compose up --build

# 可选：独立部署服务模式
docker compose -f docker-compose.yml -f docker-compose.microservices.yml up --build

# 本地开发
python backend/start_simple.py 8002
```

---

## 5. 前端架构

```
src/
├── assets/styles/
│   ├── core/variables.scss        # 设计令牌（CSS 变量）
│   ├── quant-common.scss          # 量化模块样式
│   └── market/insight-theme.scss  # Market Insight 主题
├── store/modules/                 # Pinia Stores
│   ├── quant-{datasource/strategy/backtest/factor/shared}/
│   ├── market-sktime.ts
│   ├── market-insight.ts
│   └── ...（业务 + 系统共 18 个）
├── hooks/                         # 组合式 Hooks
│   ├── useTable.ts        (912行) 分页/缓存/搜索/字段权限
│   ├── useChart.ts        (763行) 单图表生命周期
│   ├── useMultiChart.ts          多图表统一生命周期
│   └── useFieldPerm.ts           字段级权限
└── api/                           # HTTP 封装（createApi）
    ├── quant/                     # 量化 API
    └── market-data.ts             # 行情 API（→ /api/python/v1）
```

### 5.1 状态管理规范

- Quant 模块：6 个子 Store + 1 个 Facade（`quant-store.ts`）
- 权限：按钮级（`useButtonPermission`）+ 字段级（`useFieldPerm`）
- Store 访问：`storeToRefs()` 访问响应式属性，避免直接解构

---

## 6. 数据架构

### 6.1 数据库分布

| 数据库 | 路径 | 用途 | 状态 |
| --- | --- | --- | --- |
| Supabase PostgreSQL | 云端 | 核心业务数据（IAM/策略/回测/告警） | 主库 |
| SQLite unified.db | `database/data/unified.db` | ORM 业务数据（backtest/paper_trade/alert/sktime/insight） | 活跃 |
| SQLite logs_db | `database/data/` | 日志（155 条表） | 活跃 |
| SQLite dict_db | `database/data/` | 字典数据（478 条表） | 活跃 |
| SQLite profit/break_even | `database/data/` | 盈亏/保本分析 | 活跃 |
| SQLite 业务库（21个） | `database/data/` | backtest/iam/quant/CRM 等 | 活跃 |
| SQLite shipping_freight.db | `database/data/` | 海运运价（CICFI/XSI-C/FBX） | 活跃 |
| SQLite cattle_global/ (18个) | `data/cattle_global/` | Brazil/USA/Argentina/Australia/Canada/Climate/Comtrade/EU/FAO/India/Japan/Korea/Mexico/MLA/New_Zealand/UK/Uruguay + 主库 cattle_global.db | 活跃 |

### 6.2 ORM 模型

- 配置：`backend/db/engine.py` → `database/data/unified.db`
- 目录：`backend/db/models/`
  - backtest/strategy/paper_trade/alert（9 张表）
  - market_sktime（6 张表）
  - market_insight（1 张 forecast_versions 表）

### 6.3 缓存架构

```
┌──────────────────────────────────────────┐
│            CacheManager                  │
├──────────────┬───────────────────────────┤
│  L1: 内存LRU  │  L2: Redis/Valkey         │
│  (进程内)    │  (read-through, 优雅降级)  │
└──────────────┴───────────────────────────┘
```

- Market Sktime Registry：`SktimeStore`（L1内存 + L2 SQLite 写穿透，重启后从 DB 自动恢复）

---

## 7. 基础设施

### 7.1 调度器

- **APScheduler**（主调度器，由 `backend/core/lifespan.py` 管理）
  - 覆盖：爬虫 / 健康检查 / 数据清理 / 日报 / 备份 / 量化告警
  - 历史遗留爬虫：通过 `start_legacy_schedulers()` 独立管理
- **AlertScheduler 已清理**（2026-05-21）：双调度器残留代码已移除，告警统一由 APScheduler 管理

### 7.2 后端服务

- **FastAPI** (端口 8001/8002)：主 API 服务，模块化单体
- **Flask** (端口 5000)：爬虫服务，独立进程

### 7.3 认证授权

- JWT 认证中间件（API Gateway 层）
- IP 限流：120 次/分钟
- 开发绕过：`AUTH_SKIP_AUTH_IN_DEV` 环境变量（默认 0）
- 字段级权限：`useFieldPerm` + Supabase RBAC

### 7.4 可观测性

- Prometheus 指标（Phase 1-4 优化）
- APScheduler 健康检查
- 后端日志：`backend.logs.uvicorn.log`

### 7.5 核心技术栈补充

- **Redis/Valkey**：L2 分布式缓存（read-through，优雅降级）
- **Backtrader**：回测引擎
- **Playwright**：浏览器自动化（爬虫数据采集）

### 7.6 架构检查

```bash
python scripts/architecture_check.py --all
# 预期: 19 模块 / 0 错误 / 0 警告
```

---

## 8. 质量门禁

| 指标       | 当前值                                      | 目标          |
| ---------- | ------------------------------------------- | ------------- |
| pytest     | **6327 passed / 0 failed / 516 skipped** ✅ | 0 failed      |
| vitest     | **1095 passed** ✅                          | 0 failed      |
| vue-tsc    | **349 errors**                              | 0 errors      |
| ruff       | **0 新增错误** ✅                           | 0 新增        |
| 后端覆盖率 | ~48%                                        | ≥ 80%         |
| 架构检查   | **19 模块 / 0 错误 / 0 警告** ✅            | 0 错误 0 警告 |

---

## 9. 架构决策摘要

| ADR     | 决策                                            | 状态        |
| ------- | ----------------------------------------------- | ----------- |
| ADR-001 | 前后端分离（Vue 3 SPA + FastAPI）               | ✅ Accepted |
| ADR-002 | 核心业务采用 DDD                                | ✅ Accepted |
| ADR-003 | 渐进式演进（模块化单体优先）                    | ✅ Accepted |
| ADR-004 | Legacy + DDD 双轨制路由                         | ✅ Accepted |
| ADR-005 | 多级缓存（L1 内存 + L2 Redis）                  | ✅ Accepted |
| ADR-006 | 独立部署服务划分（模块化单体 + Docker Compose） | ✅ Accepted |
| ADR-007 | APScheduler 统一调度（替代 AlertScheduler）     | ✅ Accepted |
| ADR-008 | `__architecture_pattern__` 架构模式变体声明     | ✅ Accepted |

完整 ADR 记录见 `docs/architecture-design.md §12`。

---

## 10. 演进路线图

### 已完成阶段

| 阶段 | 内容 | 状态 |
| --- | --- | --- |
| Phase 0 | 前端设计系统（design tokens / glass-card） | ✅ 完成 |
| Phase 1 | 字段权限系统（useFieldPerm + formFieldPerm） | ✅ 完成 |
| Phase 2 | 代码生成器（4步骤向导 + 代码预览） | ✅ 完成 |
| Phase 3 | 三项目融合（FastAPI + Vue3 + Supabase） | ✅ 完成 |
| Phase 4 | 性能优化（Prometheus + ComputationCache + DB连接池 + CircuitBreaker） | ✅ 完成 |
| Phase 5 | 独立部署服务（api_gateway / quant / market / system / iam） | ✅ 已就绪 |
| Phase 6 | 质量加固（测试覆盖率提升 + 文档体系 + 安全加固 + vue-tsc 预存债清理） | ✅ 完成 |
| Phase 7 | 前端深化（定时任务 UI + 监控大屏 + Lighthouse CI + Monaco/ECharts 稳定性） | ✅ 完成 |
| Phase 8 | 数据整合（SQLAlchemy 2.0 + Alembic + TimescaleDB + DatabaseRegistry + Cattle Global 18 DB + shipping_freight.db） | ✅ 完成 |

### 待推进事项

| 优先级 | 内容 | 说明 |
| --- | --- | --- |
| 中 | 后端测试覆盖率 48% → 80% | 补充 article/business/crawler/crm/datacenter/iam 6 个模块测试 |
| 中 | Phase 3-5（定时任务管理 UI / 监控大屏） | 前端待推进 |
| 低 | 真正进程隔离微服务 | 需独立 DB 连接池 + 故障域隔离，当前团队规模不需要 |

---

**文档维护**：

- 版本: v3.0.1
- 更新: 2026-07-26
- 关联文档: `docs/architecture-design.md`（v3.0.1）、`docs/architecture-rules.md`

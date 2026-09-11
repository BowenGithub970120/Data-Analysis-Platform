# ADR-002: DDD 模块化单体架构

| 字段         | 值                                  |
| ------------ | ----------------------------------- |
| **Status**   | Accepted                            |
| **Date**     | 2026-05-18                          |
| **Deciders** | GStack Team                         |
| **Tags**     | architecture, ddd, modular-monolith |

## Context

GStack 数据分析平台包含 19 个 DDD 业务域（含 1 个 service-only 模块和 crawler/cattle_global 子模块），另有 3 个 Legacy 域（beef、sktime、shipping_freight）永久保留不迁移。

架构选择面临两极：

- **微服务** — 每个域独立服务，技术自由度高，但运维复杂度指数级增长
- **单体** — 统一部署，开发效率高，但模块边界模糊易腐化
- **模块化单体** — 物理单体 + 逻辑模块边界，兼具两者优势

### 决策驱动因素

1. 团队规模 < 10 人，微服务运维成本不可承受
2. 19 个业务域有明确的领域边界但交互频繁（如 backtest 依赖 market_data 和 strategies）
3. 需要未来可拆分能力 — 不排除 v2.0 按域拆分微服务
4. 路由规模 87 条，需要统一注册机制避免路由冲突

## Decision

采用 **DDD 模块化单体架构**，核心设计：

### 1. 模块边界

每个业务域作为独立模块，遵循 DDD 分层：

```
backend/
├── src/
│   ├── apps/                  # DDD 域应用（19 个模块）
│   │   ├── article/           # 文章管理
│   │   ├── backtest/          # 回测域
│   │   ├── business/          # 经营分析
│   │   ├── code_generator/    # 代码生成器
│   │   ├── crawler/           # 爬虫管理（含 cattle_global 子模块）
│   │   ├── crm/               # 客户关系管理
│   │   ├── dashboard/         # 仪表盘
│   │   ├── datacenter/        # 数据中心
│   │   ├── futures_discount/  # 期货贴水分析
│   │   ├── iam/               # 身份认证与权限管理
│   │   ├── inventory/         # 库存管理
│   │   ├── llm_settings/      # LLM 配置管理
│   │   ├── macro_analysis/    # 宏观分析
│   │   ├── market_data/       # 行情数据
│   │   ├── monitor/           # 监控域
│   │   ├── ollama/            # 本地大模型集成
│   │   ├── scheduler/         # 定时任务管理（service-only）
│   │   ├── strategies/        # 策略域
│   │   └── trading/           # 交易域
│   ├── infrastructure/        # 基础设施
│   └── shared/                # 共享内核
├── routers/                   # Legacy 路由（beef/sktime/shipping_freight 等）
├── services/                  # Legacy 业务服务层
└── core/                      # 核心基础设施
```

### 2. router_registry 统一注册

87 条路由通过 `router_registry` 集中管理：

- 每个模块通过 `registerRoutes()` 声明自己的路由
- 主路由器在启动时扫描所有模块的注册函数
- 支持路由前缀隔离（如 `/api/backtest/*`、`/api/trading/*`）
- 路由冲突在注册时检测，而非运行时

### 3. 跨域通信

- **同步调用**：通过 Repository 层接口，禁止 Store 直接导入其他域的 Store
- **异步事件**：通过 EventBus（QuantEventBus / businessEventManager）松耦合通信
- **共享内核**：`src/shared/` 包含跨域共享的类型定义和工具函数

## Consequences

### 正面

- **开发效率高** — 单体部署，无分布式调试成本，新功能开发周期短
- **边界清晰** — DDD 分层 + 模块物理隔离，防止大泥球
- **未来可拆分** — 每个模块保持独立的路由/服务/模型，拆分时按模块切割即可
- **路由治理** — router_registry 提供路由全视图，冲突检测前置

### 负面

- **模块边界维护成本** — 需要持续 code review 确保无跨域直接依赖，否则模块化会退化
- **部署耦合** — 任一模块变更需全量部署，无法按域独立发布
- **运行时无隔离** — 模块间无进程隔离，一个模块的内存泄漏影响全局

### 缓解措施

- ESLint 自定义规则禁止跨域 Store 直接 import（`no-cross-domain-store-import`）
- 每个模块提供 `index.ts` 作为公共 API，内部实现不对外暴露
- 集成测试覆盖跨域交互场景，防止边界腐化
- v2.0 路线图中规划微服务拆分，架构保持可演进

---

**状态更新 (2026-07-26)**: 本 ADR 决策已全面实施，当前 19 个 DDD 模块全部运行在 `backend/src/apps/` 下。其中 18 个采用 standard 模式（四层 + CQRS），1 个（scheduler）采用 service-only 模式。另有 3 个 Legacy 域（beef、sktime、shipping_freight）永久保留在 `backend/routers/` 下不迁移。

**状态更新 (2026-09-11，ADR-028 纠正)**: 永久保留的 Legacy 域实为 **beef + sktime** 两个。`shipping_freight` 已**不再作为独立 Legacy 包**存在——其 shipping 路由现位于 `backend/src/apps/crawler/cattle_global/`（DDD）下。legacy 实际为 8 个子包（quant/market/beef/system/sktime/monitoring/performance/gateway，合计 814 端点），权威分类与计数以 ADR-028 为准。

# 目标架构设计 — ART 数据分析平台 v2.0

> ⚠️ **已归档 (2026-07-26)** — 本文档设计于 2026-06-13，已被 `docs/architecture/architecture-design.md` v3.0.1 覆盖。保留仅供历史参考。当前架构以 architecture-design.md 为准。

> **设计日期**: 2026-06-13 **设计原则**: 每层有边界，边界有合约，违约必被发现

---

## 一、领域边界（Bounded Contexts）

```
┌──────────────────────────────────────────────────────────────────────────┐
│                         ART 数据分析平台                                 │
├────────────┬───────────┬──────────┬──────────┬────────────┬──────────────┤
│  量化分析   │  行情数据   │ 牛肉信息  │ 系统管理  │  经营分析   │  数据中心     │
│  (Quant)   │  (Market)  │  (Beef)  │ (System) │ (Business) │ (Datacenter) │
├────────────┼───────────┼──────────┼──────────┼────────────┼──────────────┤
│  策略回测   │  实时行情   │ 文章爬取  │ 认证鉴权  │  盈亏分析   │  字典管理     │
│  因子分析   │  历史数据   │ 翻译服务  │ 用户管理  │  库存分析   │  附件管理     │
│  模拟交易   │  因子计算   │ AI分类   │ 权限管理  │  客户分析   │  SQL控制台   │
│  实盘交易   │  时间序列   │ 数据清洗  │ 系统监控  │  宏观分析   │  代码生成     │
│  工作流     │  期货折价   │          │ 爬虫调度  │            │              │
│  实验管理   │  市场洞察   │          │ 通知告警  │            │              │
└────────────┴───────────┴──────────┴──────────┴────────────┴──────────────┘
```

六个限界上下文，各自独立维护自己的数据模型和 API。跨上下文通信通过**事件总线 + REST API**。

---

## 二、目标技术架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│                            前端层 (Vue 3)                               │
│                                                                         │
│   Views ──→ Composables ──→ Stores (Pinia) ──→ Repositories ──→ API    │
│                                                                         │
│   铁律：View 不直调 API，Store 不直调 HTTP                               │
└────────────────────────────────┬────────────────────────────────────────┘
                                 │
                    ┌────────────┴────────────┐
                    │                         │
        ┌───────────▼──────────┐   ┌─────────▼──────────┐
        │   FastAPI Gateway    │   │   Supabase BaaS    │
        │   (Python)           │   │                    │
        │                     │   │  - Auth / JWT      │
        │  /api/v1/quant/*    │   │  - Realtime DB     │
        │  /api/v1/market/*   │   │  - Storage         │
        │  /api/v1/beef/*     │   │  - Edge Functions  │
        │  /api/v1/system/*   │   │                    │
        │  /api/v1/business/* │   │                    │
        └───────────┬──────────┘   └────────────────────┘
                    │
     ┌──────────────┼──────────────┐
     │              │              │
┌────▼─────┐  ┌────▼─────┐  ┌─────▼──────┐
│ Services │  │  DDD     │  │  Quant     │
│ (Legacy) │  │  Apps    │  │  Engine    │
│          │  │ (新架构)  │  │            │
│ - Beef   │  │          │  │ - Backtrader│
│ - Sktime │  │ 14个 DDD │  │ - EasyXT   │
│ - Market │  │ 域应用   │  │ - Factors  │
│ - 量化   │  │          │  │ - Alphalens│
└────┬─────┘  └────┬─────┘  └─────┬──────┘
     │             │              │
     └─────────────┼──────────────┘
                   │
        ┌──────────▼───────────┐
        │    数据存储层        │
        │                     │
        │  - PostgreSQL (生产) │
        │  - SQLite (开发)    │
        │  - Redis (缓存)     │
        │  - TimescaleDB (时序)│
        └─────────────────────┘
```

---

## 三、后端分层架构（统一后）

### 单一后端入口结构

```
backend/
├── main.py                         # 应用入口（唯一）
├── core/                           # 核心基础设施
│   ├── app_factory.py              # FastAPI 工厂
│   ├── router_registry.py          # 统一路由注册
│   ├── config.py                   # 全局配置
│   ├── auth.py                     # 认证模块
│   ├── dependencies.py             # 依赖注入
│   ├── exceptions.py               # 异常处理
│   ├── middleware/                  # 中间件
│   │   ├── auth.py
│   │   ├── timing.py
│   │   ├── request_id.py
│   │   └── rate_limit.py
│   ├── errors/                     # 错误处理
│   └── tasks/                      # 后台任务
│
├── db/                             # 数据库基础设施
│   ├── engine.py                   # 同步引擎
│   ├── async_engine.py             # 异步引擎
│   └── models/                     # ORM 模型
│
├── src/                            # DDD 域应用（新架构）
│   ├── apps/
│   │   ├── article/               # 文章管理
│   │   ├── backtest/              # 回测
│   │   ├── business/              # 经营分析
│   │   ├── crawler/               # 爬虫管理
│   │   ├── iam/                   # 身份认证
│   │   ├── market_data/           # 市场数据
│   │   ├── strategies/            # 策略管理
│   │   ├── trading/               # 交易
│   │   └── ...                    # 其他DDD应用
│   ├── infrastructure/            # 基础设施
│   └── shared/                    # 共享内核
│
├── services/                       # 业务服务层（Legacy保留）
│   ├── beef_service.py
│   ├── factor_service.py           # [待拆分] 87KB
│   ├── market_data_adapter.py
│   ├── computation/                # [迁入] 从 database/computation/
│   │   ├── inventory_data_computation.py
│   │   └── customer_data_computation.py
│   └── ...
│
├── routers/                        # Legacy 路由层
│   ├── beef/                       # Beef域（永久不迁移）
│   ├── quant/                      # Quant域（待迁移到DDD）
│   ├── market/                     # Market域
│   └── sktime/                     # Sktime域（永久不迁移）
│
├── crawlers/                       # [合并] 统一爬虫
│   ├── beef/                       # 新闻爬虫（原beef_crawler/）
│   ├── commodity/                  # 商品爬虫（原crawlers/）
│   └── scheduler.py               # 统一调度器
│
├── quant/                          # [集中] 量化引擎
│   ├── backtrader_engine/         # 回测引擎
│   ├── easyxt_core/               # 行情接口
│   └── modules/                   # 量化模块
│
└── tests/                          # 单元测试
    ├── test_services/
    ├── test_routers/
    └── test_apps/
```

### 路由注册规则

```python
# router_registry.py 中的分组（仅作说明）

# DDD 路由（src/apps 自动扫描）
DDD_APPS = [
    "article", "backtest", "business", "code_generator",
    "crawler", "crm", "datacenter", "futures_discount",
    "iam", "inventory", "macro_analysis", "market_data",
    "monitor", "scheduler", "strategies", "trading"
]

# Legacy 路由（明确列出，逐步减少）
LEGACY_ROUTERS = [
    "beef",      # 永久保留
    "quant",     # → 待迁移到 DDD
    "market",    # → 与 DDD market_data 共存
    "sktime",    # 永久保留
]
```

---

## 四、前端分层架构（标准化后）

```
src/
├── api/                    # API 层（仅封装 HTTP，不包含业务逻辑）
│   └── [domain]/          # 按域分目录
│       └── *.ts           # 纯 fetch 函数
│
├── repositories/           # 数据仓库（封装 API 调用，新增统一必经层）
│   └── [domain].ts         # 带类型 + 错误处理 + 缓存策略
│
├── store/                  # Pinia 状态管理（thin wrapper）
│   └── modules/
│       └── [domain].ts     # 只存状态 + 调用 Repository
│
├── logic/                  # 纯业务逻辑（无框架依赖，可单测）
│   └── [domain]/
│       └── *.ts            # 纯函数，不 import Vue/Pinia
│
├── hooks/                  # 通用 composables（跨域复用）
│   └── core/
│       └── use*.ts
│
├── composables/            # 业务级 composables（跨页面复用）
│   └── [domain]/
│       └── use*.ts
│
├── components/             # 组件（三层）
│   ├── core/               # 基础组件（art-* 系列）
│   ├── common/             # 通用业务组件
│   └── [domain]/           # 领域组件
│
├── views/                  # 页面（每页面自含 composables/components）
│   └── [domain]/
│       └── [feature]/
│           ├── index.vue
│           ├── components/     # 页面级组件
│           └── composables/    # 页面级逻辑
│
├── utils/                  # 纯工具函数（无业务含义）
│   └── [category]/
│
├── config/                 # 全局配置
├── types/                  # 类型定义
├── router/                 # 路由（模块化）
└── constants/              # 常量
```

### 数据流铁律

| 层级         | 可以 import                     | 禁止 import       |
| ------------ | ------------------------------- | ----------------- |
| Views        | composables, components, stores | `@/api/*`         |
| Composables  | stores, logic, repositories     | `@/api/*`         |
| Stores       | repositories, logic             | `@/api/*`         |
| Repositories | `@/api/*`, `@/utils/http`       | —                 |
| Logic        | types, utils                    | stores, Vue/Pinia |
| API          | `@/utils/http`                  | —                 |

---

## 五、跨上下文通信

```
┌──────────┐   Event Bus    ┌──────────┐
│  Quant   │ ◄────────────► │  Market  │
│  Context │                │  Context │
└────┬─────┘                └────┬─────┘
     │                           │
     │  REST API (同步)          │
     │                           │
     ▼                           ▼
┌──────────────────────────────────────┐
│          Shared Kernel               │
│  - User (from IAM)                   │
│  - Money/Currency types              │
│  - Timestamp conventions             │
└──────────────────────────────────────┘
```

- **同步通信**: REST API（跨上下文查询）
- **异步通信**: Redis Pub/Sub（事件通知）
- **共享内核**: 类型定义、用户信息、货币/时间规范

---

## 六、质量属性保障

| 属性         | 策略                               | 衡量标准                    |
| ------------ | ---------------------------------- | --------------------------- |
| **可维护性** | 单一路由注册 + 依赖方向控制        | 新人能在1小时内找到代码位置 |
| **可测试性** | 每层可独立 mock                    | 核心模块测试覆盖率 > 80%    |
| **可观测性** | 结构化日志 + Prometheus + 请求追踪 | 故障定位 < 5分钟            |
| **安全性**   | 密钥环境变量化 + 依赖扫描          | 零明文密钥, OWASP Top 10    |
| **演进性**   | DDD 模块可独立替换                 | 单模块迁移不影响其他模块    |

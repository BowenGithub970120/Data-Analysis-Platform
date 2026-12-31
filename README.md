# Data-analysis

Modern data analysis platform built with Vue 3 + TypeScript + Element Plus + Pinia, FastAPI + Flask 双后端, Supabase, SQLite/PostgreSQL, and quant/crawler services.

## 项目概述

这是一个现代化的数据量化分析平台，包含以下核心功能：

- **量化分析**：因子分析（builtin / alpha101 / alpha191 / custom）、策略回测、模拟交易、Alphalens 集成
- **市场数据**：实时行情、历史数据、因子指标计算、市场洞察
- **牛肉信息系统**：文章管理、数据爬取、翻译服务、全球牛肉数据
- **宏观分析**：宏观经济指标分析
- **期货升贴水**：期货升贴水分析
- **LLM 集成**：Ollama 本地大模型 + LLM 配置管理
- **系统管理**：认证鉴权（IAM）、缓存管理、日志监控、任务调度（APScheduler）

**技术架构**：

- **混合后端架构**：FastAPI (8002) + Flask (5000) + Supabase BaaS
- **前端**：Vue 3 + TypeScript + Element Plus + Pinia
- **数据库**：SQLite 联邦（**唯一真相源**，ADR-034）— 活库在 `data/` 下（2026-12-30 实测 41 库 / 3.14 GB / 484 表）；生产镜像不引入 PostgreSQL
- **依赖真相源**：仓库根 `pyproject.toml`（2026-12-30 起；`backend/requirements.txt` 已于 10-28 移除，CI / Docker / pip-audit 三处同源）
- **量化引擎**：Backtrader + Alphalens + EasyXT
- **架构模式**：Legacy + DDD 双轨制

---

## 快速开始

### 环境要求

- Node.js **>=20.19.0**（package.json `engines.node` 强制）
- pnpm **>=8.8.0**（推荐；项目使用 pnpm，已配置 `.npmrc` 的 `package-manager=pnpm`）
- Python **>=3.10**（pyproject.toml `requires-python` 强制）
- Git LFS（拉取 SQLite 等大文件）

### 安装与启动

```bash
# 1. 安装前端依赖
pnpm install

# 2. 安装后端 Python 依赖（pyproject 为唯一真相源）
pip install -e ".[test]"
# 可选领域集成（按需，按体积分卷安装）
#   .[crawler] 爬虫适配层   .[ml] ML/时序模型   .[market-data] 外部行情源   .[infra] 消息/缓存
# 独立量化 venv（推荐，避免 matplotlib/seaborn 与主后端 ASGI 的 GUI 后端冲突）
pip install -e ".[ml,market-data]"

# 3. 准备环境变量
cp .env.example .env.local   # Windows: copy .env.example .env.local

# 4. 启动开发服务器（前端 + 后端）
pnpm dev:portable
```

**访问地址**：

- 前端：http://localhost:5173
- 后端 API (FastAPI)：http://localhost:8002
- 后端 API (Flask)：http://localhost:5000
- 后端文档 (FastAPI)：http://localhost:8002/docs

**说明**：

- `pnpm dev` 脚本保留用于原始的本地 Windows 虚拟环境路径
- 在新机器或 CI 环境上请使用 `pnpm dev:portable`

### 单独启动

**前端开发**：

```bash
pnpm dev:frontend
```

**后端开发**：

```bash
python -m uvicorn backend.main:app --reload --port 8002
```

---

## 常用命令

```bash
# 前端相关
pnpm dev:frontend      # 开发模式
pnpm build             # 生产构建
pnpm lint              # 代码检查
pnpm type-check        # 类型检查
pnpm test              # 测试
pnpm test:coverage     # 测试覆盖率

# 后端相关
python -m pytest backend/tests --tb=short  # 运行测试
python -m pytest backend/tests --cov=backend --cov-report=html  # 覆盖率报告

# 全栈开发
pnpm dev:portable     # 便携版开发模式
pnpm dev:python:portable  # 便携版后端
```

---

## 环境配置

### 环境变量

复制 `.env.example` 到 `.env.local` 用于本地开发。生产部署应使用真实的环境变量（仓库不再提供 `.env.production.example`，可用 `.env.example` 为模板自行裁剪）。

**重要生产环境变量**：

| 变量名 | 必填 | 说明 |
| --- | --- | --- |
| `APP_ENV` | 否 | 运行环境 (development/production)，默认 development |
| `SUPABASE_URL` | 生产环境是 | Supabase 项目 URL |
| `SUPABASE_ANON_KEY` | 是 | 匿名公钥 |
| `SUPABASE_SERVICE_ROLE_KEY` | 是 | 服务密钥 |
| `SUPABASE_JWT_SECRET` | 否 | JWT 密钥（HS256 验证）或 JWKS 支持的 Supabase URL |
| `DATABASE_URL` | 否 | 数据库连接 URL，默认使用 SQLite |
| `REDIS_URL` | 否 | Redis 连接 URL |
| `CORS_ORIGINS` / `ALLOWED_ORIGINS` | 否 | CORS 允许来源 |

### 安全说明

**不要提交**以下文件到版本控制：

- `.env`、`.env.local`、生产环境文件
- 本地数据库文件（`database/data/*.db`）
- 生成的模型文件
- 爬虫凭证

---

## 技术栈

### 前端

| 技术                  | 版本    | 说明            |
| --------------------- | ------- | --------------- |
| Vue                   | ^3.5.21 | 前端框架        |
| TypeScript            | ~5.6.3  | 类型安全        |
| Element Plus          | 2.11.2  | UI 组件库       |
| Pinia                 | ^3.0.3  | 状态管理        |
| Vue Router            | ^4.5.1  | 路由管理        |
| ECharts               | ^6.0.0  | 图表库          |
| @supabase/supabase-js | ^2.88.0 | Supabase 客户端 |
| Vite                  | ^7.1.5  | 构建工具        |

### 后端

| 技术              | 说明                 |
| ----------------- | -------------------- |
| FastAPI           | 主 Web 框架 (8002)   |
| Flask             | 辅助 Web 框架 (5000) |
| SQLAlchemy        | ORM                  |
| Pydantic Settings | 配置管理             |
| python-dotenv     | 环境变量加载         |
| PyJWT             | JWT 验证             |
| cryptography      | 加密                 |
| pandas            | 数据分析             |
| numpy             | 数值计算             |
| APScheduler       | 任务调度             |

### 量化相关

| 技术       | 说明               |
| ---------- | ------------------ |
| Backtrader | 策略回测引擎       |
| Alphalens  | 因子分析引擎       |
| akshare    | 免费行情数据源     |
| sktime     | 时间序列分析       |
| EasyXT     | 统一行情与交易接口 |

### 运维

| 技术           | 说明     |
| -------------- | -------- |
| Docker         | 容器化   |
| Docker Compose | 容器编排 |
| GitHub Actions | CI/CD    |

---

## 项目架构

### 混合架构模式

```
┌─────────────────────────────────────────────────────────┐
│                    前端层 (Vue 3 + Pinia)               │
└─────────────────────────────────────────────────────────┘
                           │
        ┌──────────────────┼──────────────────┐
        │                  │                  │
        ▼                  ▼                  ▼
┌───────────────────┐ ┌──────────────┐ ┌───────────────┐
│  FastAPI (8002)   │ │  Flask (5000)│ │  Supabase API │
│  - 核心业务逻辑   │ │ - 辅助服务   │ │  - Auth       │
│  - 量化引擎       │ │ - 爬虫辅助   │ │  - Realtime   │
│  - REST API       │ │              │ │  - Storage    │
└───────────────────┘ └──────────────┘ └───────────────┘
        │
        ▼
┌─────────────────────────┐
│   数据存储层            │
│  - SQLite (开发/业务)   │
│  - PostgreSQL (生产)    │
│  - Redis/Valkey (缓存)  │
└─────────────────────────┘
```

### 后端目录结构

```
backend/
├── core/                  # 核心模块
│   ├── errors/           # 异常处理
│   ├── middleware/       # 中间件
│   ├── auth.py           # 认证模块
│   ├── config.py         # 配置管理
│   ├── app_factory.py    # 应用工厂
│   ├── router_registry.py  # 统一路由注册（Legacy + DDD 双轨制）
│   ├── cache.py          # 多级缓存（L1 内存 + L2 Redis）
│   ├── circuit_breaker.py  # 熔断器
│   └── sse_stream.py     # SSE 流式端点
├── db/                   # 数据库
│   ├── models/           # ORM 模型
│   ├── engine.py         # 数据库引擎
│   └── async_engine.py   # 异步引擎
├── services/             # 业务服务（Legacy Service 层）
│   ├── factor_service.py
│   ├── market_data_adapter.py
│   └── ...
├── modules/              # 量化引擎模块
│   ├── alert_engine/     # 告警引擎
│   ├── easyxt/           # EasyXT 行情接口
│   ├── factor_engine/    # 因子引擎
│   ├── paper_trade_engine/  # 模拟交易引擎
│   ├── live_trading/     # 实盘交易
│   ├── workflow_engine/  # 工作流引擎
│   └── ...
├── factors/              # 因子分析（builtin / alpha101 / alpha191 / custom）
├── routers/              # Legacy 路由（已冻结 ADR-002）
│   ├── beef/             # 牛肉域（59 端点，永久保留）
│   ├── quant/            # 量化域
│   ├── market/           # 市场域
│   ├── performance/      # 绩效域
│   ├── monitoring/       # 监控域
│   ├── gateway/          # 网关域
│   ├── sktime/           # 时序域（21 端点，永久保留）
│   └── system/           # 系统域
├── src/apps/             # DDD 应用（活跃开发）
│   ├── article/          # 文章管理
│   ├── backtest/         # 回测
│   ├── business/         # 业务
│   ├── code_generator/   # 代码生成器
│   ├── crawler/          # 爬虫（含 cattle_global 子模块）
│   ├── crm/              # 客户管理
│   ├── dashboard/        # 仪表盘
│   ├── datacenter/       # 数据中心
│   ├── futures_discount/ # 期货升贴水
│   ├── iam/              # 身份与访问管理
│   ├── llm_settings/     # LLM 配置
│   ├── macro_analysis/   # 宏观分析
│   ├── market_data/      # 市场数据
│   ├── monitor/          # 监控
│   ├── ollama/           # Ollama 本地大模型
│   ├── scheduler/        # 任务调度（service-only 模式）
│   ├── strategies/       # 策略管理
│   └── trading/          # 交易
├── crawlers/             # 爬虫服务
├── industry_news_crawler/         # 行业新闻爬虫（Scrapy，22 个媒体 Spider）
├── utils/                # 工具函数
├── tests/                # 测试
├── main.py               # FastAPI 应用入口
├── start_flask.py        # Flask 应用入口
└── pyproject.toml        # Python 依赖
```

> **架构模式**：Legacy + DDD 双轨制。Legacy 路由（`backend/routers/`）已冻结，禁止新增端点。所有新功能必须在 DDD 应用（`backend/src/apps/`）中实现。DDD 模块采用四层架构（api → application → domain → infrastructure）+ CQRS 模式（13 个 standard + 1 个 service-only）。

### 前端目录结构

```
src/
├── api/                  # API 调用（按业务域组织）
│   ├── auth/
│   ├── quant/
│   ├── market/
│   └── ...
├── assets/               # 静态资源（样式核心: assets/styles/core/tailwind.css）
├── components/           # 组件
├── composables/          # 组合式函数（按业务域组织）
├── hooks/                # 框架/基础能力 hook
│   └── core/
├── store/                # Pinia 状态（使用安全版 storeToRefs）
│   └── modules/
├── router/               # 路由
├── config/               # 配置
├── directives/           # 自定义指令
├── plugins/              # 插件
├── types/                # TypeScript 类型定义
├── utils/                # 工具函数
├── views/                # 页面级容器
├── repositories/         # 前端仓储模式
├── services/             # 前端服务层
├── strategies/           # 策略相关
├── __tests__/            # 测试
├── App.vue
└── main.ts
```

---

## 核心功能

### 1. 量化分析

- **策略回测**：基于 Backtrader 的策略回测引擎
- **因子分析**：Alphalens 因子分析，IC 计算，分层收益
- **模拟交易**：实时模拟交易，信号触发
- **回测报告**：性能指标分析，可视化图表

### 2. 市场数据

- **实时行情**：EasyXT 接口，支持多种数据源
- **历史数据**：批量下载，本地存储
- **因子计算**：技术指标，因子挖掘
- **时间序列**：sktime 时间序列分析

### 3. 牛肉信息系统

- **文章管理**：爬虫采集，内容展示
- **数据爬取**：定时任务，增量更新
- **翻译服务**：内容翻译，多语言支持

### 4. 系统管理

- **用户认证**：Supabase Auth，JWT 验证
- **权限管理**：IAM（身份与访问管理），角色权限，字段权限
- **系统监控**：Prometheus 指标，慢请求检测
- **日志管理**：结构化日志，请求追踪

### 5. 宏观分析

- **宏观经济指标**：宏观经济数据分析
- **全球牛肉数据**：cattle_global 多源数据集成

### 6. 期货升贴水

- **升贴水分析**：期货升贴水计算与监控

### 7. LLM 集成

- **Ollama 本地大模型**：本地部署大语言模型
- **LLM 配置管理**：多模型配置与切换

---

## 质量保证

### 代码规范

- **前端**：ESLint + Prettier
- **后端**：black + flake8
- **提交规范**：Commitizen

### 测试

```bash
# 前端测试
pnpm test
pnpm test:coverage

# 后端测试
python -m pytest backend/tests --tb=short

# 测试覆盖率
python -m pytest backend/tests --cov=backend --cov-report=html
```

### CI/CD

GitHub Actions 自动执行：

- 前端 lint/type/build 检查
- 后端 lint/format/security/test 检查
- npm audit 安全扫描
- 非阻塞式 Lighthouse 基线测试

---

## 部署

### Docker 部署

```bash
# 生产环境
docker compose -f docker-compose.yml up -d

# 开发环境
docker compose -f docker-compose.dev.yml up -d
```

### 监控栈部署（可选）

```bash
# Prometheus + Grafana + Alertmanager
docker compose -f docker-compose.monitoring.yml up -d
```

### 部署冒烟测试

参见 [docs/runbooks/deployment-smoke-test.md](docs/runbooks/deployment-smoke-test.md) 获取部署后的轻量级检查清单，验证前端、后端和选定的 API 路由。

---

## 文档

- **文档中心**：[docs/README.md](docs/README.md) — 项目唯一文档入口，含场景化导航
- **架构决策**：[docs/ADR/](docs/ADR/) — 19 个 ADR（架构决策记录）
- **调试陷阱**：[docs/runbooks/troubleshooting.md](docs/runbooks/troubleshooting.md) — 前端图表、pandas、pytest 高频踩坑
- **部署清单**：[docs/runbooks/deployment-smoke-test.md](docs/runbooks/deployment-smoke-test.md)
- **运维手册**：[docs/runbooks/ops-runbook.md](docs/runbooks/ops-runbook.md)

---

## 数据库路径规范

项目使用 SQLite 联邦作为唯一真相源（ADR-034）。活库实测 **41 个 / 3.14 GB**（2026-12-30），按用途分布在：

| 路径                   | 用途                                        |
| ---------------------- | ------------------------------------------- |
| `data/app/`            | 应用数据（unified.db, market_prices.db 等） |
| `data/crawler/`        | 爬虫数据                                    |
| `data/cattle_global/`  | 全球牛肉数据                                |
| `data/scheduler/`      | 调度器数据                                  |
| `data/training_locks/` | 训练锁文件                                  |
| `data/ers_downloads/`  | ERS 下载文件                                |

> 回测数据唯一落点是 `backtest_history`（结果快照）；`quant_backtests` 是**归档禁写表**（保留空表 + 外键引用，ADR-057 D1 Step 3 起写方法物理封死，`db_layout_check` 第 5 条守零行）。 `database/` 目录当前已无 `.db`（2026-12-30 实测），历史副本已清理；备份产物不落在仓库内。

核心数据库清单见 [docs/database/db-inventory.md](docs/database/db-inventory.md)。

> 禁止将 `.db`、`.db-wal`、`.db-shm` 文件提交到版本控制。

---

## 验证清单（按本文档操作能否跑通）

读者在全新环境按本 README 步骤操作时的预期结果（用于排查安装/启动问题）：

- [ ] **Windows 全新克隆**：
  - [ ] `node -v` 输出 `v20.19.x` 或更高（`engines.node` 不满足则 `pnpm install` 警告但可继续，CI 报错）
  - [ ] `pnpm install` 无错误
  - [ ] `pip install -e ".[test]"` 无错误
  - [ ] `cp .env.example .env.local` 后修改必要项
  - [ ] `pnpm dev:portable` 同时拉起前端 5173 + 后端 8002
  - [ ] 浏览器访问 http://localhost:5173 能看到登录页
  - [ ] http://localhost:8002/docs 能看到 Swagger UI
- [ ] **macOS / Linux 全新克隆**：步骤同上
- [ ] **Docker 部署**：`docker compose -f docker-compose.yml up -d` 拉起 backend + frontend + redis
- [ ] **监控栈**：`docker compose -f docker-compose.monitoring.yml up -d` 拉起 Prometheus + Grafana

> 任何一步失败请优先查看 [docs/runbooks/troubleshooting.md](docs/runbooks/troubleshooting.md) 与 [docs/runbooks/ops-runbook.md](docs/runbooks/ops-runbook.md)。

---

## 许可证

Private project.

---

> 最后更新: 2026-07-25

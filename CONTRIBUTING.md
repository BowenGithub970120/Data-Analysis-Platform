# CONTRIBUTING

> **当前版本**：3.0.1（唯一真相源：仓库根目录 `VERSION` 文件）
> ART 量化分析系统 — 贡献指南

欢迎参与项目开发！请花几分钟阅读本指南，确保代码质量和协作效率。

---

## 目录

- [开发环境准备](#开发环境准备)
- [项目结构](#项目结构)
- [编码规范](#编码规范)
- [提交规范](#提交规范)
- [Pull Request 流程](#pull-request-流程)
- [代码审查标准](#代码审查标准)
- [安全检查](#安全检查)
- [常见问题](#常见问题)

---

## 开发环境准备

### 前置要求

| 工具 | 最低版本 | 用途 |
|------|---------|------|
| Node.js | >=20.19.0 | 前端构建 |
| pnpm | >=8.8.0 | 包管理 |
| Python | 3.10+ | 后端运行 |

### 安装步骤

```bash
# 1. 克隆项目
git clone <repo-url>
cd Data-analysis

# 2. 安装前端依赖
pnpm install

# 3. 安装后端依赖
pip install -r backend/requirements.txt

# 4. 配置环境变量
cp .env.example .env.local
# 编辑 .env.local 填入本地配置（至少填 Supabase 相关）

# 5. 初始化数据库
alembic upgrade head

# 6. 初始化 Git hooks
pnpm prepare  # 自动创建 .husky hooks
```

### 启动开发服务器

```bash
# 前后端同时启动（推荐）
pnpm dev

# 或分别启动
pnpm dev:frontend   # 前端 Vite :5173
pnpm dev:python     # 后端 FastAPI :8002
```

访问 http://localhost:5173 即可。

---

## 项目结构

```
Data-analysis/
├── src/                     # 前端源码（Vue 3 + TypeScript）
│   ├── api/                 # API 层（按模块划分）
│   ├── views/               # 页面组件
│   ├── components/          # 公共组件
│   ├── store/               # Pinia 状态管理
│   ├── composables/         # Vue Composables（hooks）
│   ├── router/              # 路由配置
│   ├── assets/styles/       # 全局样式（SCSS 设计令牌）
│   └── utils/               # 工具函数
├── backend/                 # 后端源码（FastAPI :8002 + Flask :5000）
│   ├── src/apps/            # DDD 应用模块（核心业务逻辑）
│   │   ├── backtest/        #   回测管理 (api/application/domain/infrastructure)
│   │   ├── market_data/     #   行情数据
│   │   ├── trading/         #   交易管理
│   │   ├── monitor/         #   监控告警
│   │   ├── strategies/      #   策略管理
│   │   ├── crawler/         #   爬虫模块
│   │   │   ├── cattle_global/   #   全球牛肉数据（25+子路由）
│   │   │   └── infrastructure/  #   公众号价格爬虫等
│   │   ├── macro_analysis/  #   宏观分析（CPI SARIMAX预测）
│   │   ├── iam/             #   身份认证与权限
│   │   ├── dashboard/       #   仪表盘
│   │   ├── scheduler/       #   调度管理
│   │   ├── article/         #   文章管理
│   │   ├── crm/             #   客户管理
│   │   ├── datacenter/      #   数据中心
│   │   ├── business/        #   利润分析
│   │   ├── llm_settings/    #   LLM 配置
│   │   └── code_generator/  #   代码生成器
│   ├── routers/             # 路由注册层（router_registry.py 自动发现）
│   ├── core/                # 基础设施（中间件、认证、权限）
│   ├── db/                  # 数据库（ORM模型、引擎、迁移）
│   ├── crawlers/            # 爬虫调度器（APScheduler）
│   ├── engine/              # 量化引擎
│   └── tests/               # 后端测试
├── data/                    # SQLite 数据库文件
│   ├── app/                 #   应用数据库（unified.db, shipping_freight.db 等）
│   ├── cattle_global/       #   Cattle Global 各国数据库（18个）
│   └── crawler/             #   爬虫数据库
├── docs/                    # 项目文档
│   ├── api/                 #   API 文档（macro-analysis, shipping-freight, cattle-global）
│   ├── database/            #   DB Schema 文档（unified, shipping_freight, cattle_global, global_psd）
│   ├── runbooks/            #   爬虫 Runbook（wechat_price, secex, shipping）
│   ├── code-review-standards.md  # 代码审查标准 (v4.1.0)
│   ├── frontend-conventions.md   # 前端架构约定
│   └── api-conventions.md        # API 设计约定
├── scripts/                 # 工具脚本
│   ├── pr_review.py         # 🔍 代码审查自动化检查
├── .husky/                  # Git hooks
│   ├── pre-commit           # 提交前检查
│   └── commit-msg           # commit message 规范
├── .github/workflows/       # CI/CD
└── config/                  # 运行时配置
```

---

## 编码规范

### 必读文档

修改代码前，请先阅读对应的规范文档：

| 文档 | 何时阅读 |
|------|---------|
| `docs/frontend-conventions.md` | 修改任何前端代码前 |
| `docs/api-conventions.md` | 新增或修改 API 接口时 |
| `docs/code-review-standards.md` | 提交 PR 或审查代码时 |

### 关键规则速查

**前端（TypeScript + Vue 3）**

- `vue-tsc` 必须 **0 错误**（noImplicitAny + strictNullChecks）
- 禁止新增 `any` 类型；存量 175 个 any 正在逐步清除
- API 响应统一 `res.data || []` 防空
- Store 引用用 `toRef(store, 'xxx')` 替代 `storeToRefs`
- Element Plus 组件通过 AutoImport 全局注入，禁止 `await import('element-plus')`
- 红涨绿跌，¥ 货币符号

**后端（Python 3.10 + FastAPI :8002 + Flask :5000）**

- `ruff` 必须 **0 错误**（py310, line-length 120）
- 排除目录：`library/`、`alembic/versions/`
- API 路由注册通过 `router_registry.py` 自动发现（当前约 87 个路由）
- 前端 API 路径必须精确匹配后端路由前缀，禁止依赖兜底 rewrite

**DDD 架构规范**

后端采用领域驱动设计（DDD）四层架构，新增模块必须遵循：

```
backend/src/apps/<domain>/
├── api/              # 接口层（路由、schemas、依赖注入）
│   ├── controllers.py
│   └── schemas.py
├── application/      # 应用层（commands、queries、handlers、dependencies）
│   ├── commands.py
│   ├── queries.py
│   ├── handlers.py
│   └── dependencies.py
├── domain/           # 领域层（entities、value objects、services）
│   ├── entities.py
│   └── services.py
└── infrastructure/   # 基础设施层（repositories、adapters、collectors）
    ├── repositories.py
    └── adapters.py
```

**已有 DDD 模块**: backtest, market_data, trading, monitor, strategies, crawler, macro_analysis, iam, dashboard, scheduler, article, crm, datacenter, business, llm_settings, code_generator

### 本地检查

```bash
# 前端
pnpm type-check          # vue-tsc 类型检查
pnpm lint                # ESLint
pnpm lint:prettier       # Prettier 格式化
pnpm test                # Vitest

# 后端
ruff check backend/      # Ruff lint
ruff format backend/     # Ruff 格式化
pytest backend/tests     # Pytest

# 代码审查（推荐在 push 前运行）
python scripts/pr_review.py                     # 检查变更 vs main
python scripts/pr_review.py --security-only     # 仅安全检查
```

---

## 提交规范

项目使用 [Conventional Commits](https://www.conventionalcommits.org/) 规范。

### 格式

```
<type>(<scope>): <subject>

<body>

<footer>
```

### Type 类型

| 类型 | 说明 |
|------|------|
| `feat` | 新增功能 |
| `fix` | 修复缺陷 |
| `docs` | 文档变更 |
| `style` | 代码格式（不影响功能） |
| `refactor` | 代码重构 |
| `perf` | 性能优化 |
| `test` | 测试相关 |
| `build` | 构建流程或依赖变更 |
| `ci` | CI 配置变更 |
| `revert` | 回滚 commit |
| `chore` | 构建/辅助工具变更 |
| `wip` | 开发中（临时提交） |

### 示例

```
feat(auth): 添加双因素认证功能

实现 TOTP 双因素认证，支持 Google Authenticator。
涉及后端 /api/v1/auth/2fa 端点和前端设置页面。

Closes #123
```

### 提交工具

推荐使用 commitizen 交互式提交（自动格式化）：

```bash
pnpm commit    # 等同于 git-cz
```

### Hook 拦截

本地 commit-msg hook 会自动校验格式，不符合规范的提交会被拒绝。

---

## Pull Request 流程

### 1. 创建分支

```bash
git checkout develop
git pull origin develop
git checkout -b feat/your-feature
```

分支命名约定：`<type>/<short-description>`

- `feat/add-user-export`
- `fix/wechat-cookie-parsing`
- `refactor/simplify-auth-middleware`

**分支策略**:
- `main`: 生产就绪代码，仅通过 PR 从 `develop` 合并
- `develop`: 开发主分支，所有功能分支从此创建
- `<type>/<description>`: 功能/修复分支，合并到 `develop`

### 2. 开发与测试

- 确保所有本地检查通过
- 新功能必须附带测试
- 更新相关文档

### 3. 提交 PR

PR 描述请使用[模板](.github/PULL_REQUEST_TEMPLATE.md)，必须包含：

- **变更说明**：做了什么、为什么做
- **测试情况**：怎么测的、测了什么
- **自查清单**：前后端字段一致性、API 路径匹配等

### 4. 审查与合并

- CI 自动运行：ESLint、vue-tsc、Prettier、Ruff、Bandit、测试
- 审查者按 `docs/code-review-standards.md` 标准审查
- PR 自动按变更量标记 size（S/M/L/XL）
- 覆盖率下降超过 5% 将阻止合并

---

## 代码审查标准

详见 [`docs/code-review-standards.md`](docs/code-review-standards.md)。

**优先级速查：**

| 级别 | 含义 | 处理 |
|------|------|------|
| 🔴 Blocker | 安全漏洞、数据丢失、API 契约破坏 | 必须修复才能合并 |
| 🟡 Suggestion | 缺输入校验、命名不清、性能问题、缺测试 | 建议修复，审查者可接受理由充分的不改 |
| 💭 Nit | 风格不一致、命名建议、文档补充 | 可选修复 |

---

## 安全检查

### 提交前安全自查

每次提交前，运行自动化安全检查脚本（推荐）或手动检查：

```bash
# 推荐：一键运行所有安全 + 反模式检查
python scripts/pr_review.py --security-only

# 检查当前分支 vs main 的全部变更
python scripts/pr_review.py

# 手动检查（备选方案）
grep -rnP "(execute|executemany|raw)\s*\(\s*f['\"]" backend/ --include="*.py"
grep -rn "shell=True" backend/ --include="*.py"
grep -rn "v-html" src/ --include="*.vue" --include="*.ts"
grep -rnP "(secret|password|token|api_key)\s*=\s*['\"]" backend/ src/ --include="*.py" --include="*.ts" --include="*.vue"
```

如果脚本输出 Blocker 级别问题（🔴），必须修复后再提交。详见 `scripts/pr_review.py` 和 `docs/code-review-standards.md` §13。

### 安全相关变更

如果你的 PR 涉及以下任何一项，请在 PR 描述中明确标注：
- 新增公开端点（无认证访问）
- 修改认证/授权逻辑
- 修改文件上传/下载功能
- 引入新的外部依赖

详见 `docs/code-review-standards.md` 第 2 节。

---

## 常见问题

### Q: vue-tsc 报错怎么办？

```bash
# 先确认类型错误位置
pnpm type-check 2>&1 | head -50

# 常见原因：
# 1. 新增了 any 类型 → 用具体类型替换
# 2. API 响应缺字段 → 检查前后端字段名是否一致
# 3. 第三方库缺类型 → 在 src/types/ 下补充声明
```

### Q: 提交被 pre-commit hook 拦截了？

```bash
# 查看 hook 做了什么检查
cat .husky/pre-commit

# lint-staged 只检查暂存文件，修复后重新 add
pnpm lint-staged

# 如果需要跳过（不推荐）
git commit --no-verify
```

### Q: commit message 被拒绝？

```bash
# 使用 commitizen 交互式提交，自动符合规范
pnpm commit
```

### Q: 如何添加新的 API 接口？

1. 在后端创建 DDD 模块：`backend/src/apps/<domain>/api/controllers.py`
2. 通过 `router_registry.py` 注册（自动发现，无需手动注册）
3. 前端在 `src/api/` 下调用，路径必须精确匹配后端路由前缀
4. 禁止依赖 Vite proxy 兜底 rewrite

### Q: 数据库在哪里？如何查询？

项目使用 SQLite 多库架构：

| 类别 | 路径 | 说明 |
|------|------|------|
| 应用库 | `data/app/` | unified.db, shipping_freight.db, global_psd.db 等 |
| 产区库 | `data/cattle_global/` | 18 个国家级数据库 |
| 爬虫库 | `data/crawler/` | market_prices.db, beeftochina_prices.db 等 |

```bash
# 查询示例
sqlite3 data/app/shipping_freight.db "SELECT COUNT(*) FROM shipping_prices"
sqlite3 data/cattle_global/cattle_brazil.db ".tables"
```

### Q: 爬虫如何管理？

项目包含 6 个爬虫，通过 `backend/crawlers/scheduler.py` 统一调度：
- **肉交所** (roujiaosuo): 牛肉价格行情
- **必孚** (beeftochina): 进口牛肉数据
- **牧集** (mooket): 冻品价格 + 宏观数据
- **公众号价格** (wechat_price): 13 个牛肉行业公众号报价
- **Cattle Global**: 25+ 数据源全球采集（SECEX/USDA/FAO 等）
- **海运运价** (shipping): CICFI/SCFI/CCFI/BDI/BDTI 五大指数

详见 `docs/runbooks/` 目录下的各爬虫 Runbook。

### Q: `python scripts/pr_review.py` 报了误报怎么办？

脚本有智能误报过滤机制：
- SQL 注入检查会识别 `safe_table_name`、`_VALID_TABLES` 白名单模式
- `IN ({placeholders})` 等安全参数化模式自动排除
- 模板文件（`templates/`）、迁移脚本（`alembic/versions/`）自动跳过

如果仍有误报，在对应代码行添加注释说明安全原因，审查时人工确认即可。不要因为误报删掉整个检查！

### Q: Windows 上 Playwright 相关测试崩溃？

项目已在 `_PlaywrightManager` 中统一管理 ProactorEventLoop 生命周期。如果遇到 `NotImplementedError`，确认使用 `_pw_manager.start/stop` 而非裸 `async_playwright().start()`。

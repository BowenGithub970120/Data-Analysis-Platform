# 架构演进路线图 — ART 数据分析平台

> **基准日期**: 2026-06-13
> **当前阶段**: Phase 1 (双轨制 + 散乱)
> **最终目标**: Phase 3 (标准化 + 可扩展)

---

## 路线图总览

```
Phase 1: 止血 (Week 1-2)        Phase 2: 标准化 (Week 3-6)        Phase 3: 演进 (Week 7+)
┌─────────────────┐           ┌──────────────────────┐          ┌─────────────────────┐
│ 🔴 安全 + 清理   │    →     │ 🟡 结构重组          │    →    │ 🟢 架构升级          │
│                 │           │                      │          │                     │
│ · 明文密钥修复   │           │ · 目录标准化         │          │ · 超大文件拆分       │
│ · 垃圾文件清理   │           │ · 爬虫整合           │          │ · Quant Legacy→DDD   │
│ · 空壳目录删除   │           │ · 量化引擎集中       │          │ · 前端数据流修复     │
│ · __init__.py   │           │ · tools→scripts合并  │          │ · 测试覆盖率提升     │
│                 │           │ · Dockerfile归类     │          │ · 性能基准建立       │
│ 风险: 极低      │           │ 风险: 低-中          │          │ 风险: 中             │
│ 工时: 4-8h      │           │ 工时: 40-60h         │          │ 工时: 60-80h         │
└─────────────────┘           └──────────────────────┘          └─────────────────────┘
```

---

## Phase 1: 止血 (Week 1-2) 🔴

> 目标：消除安全漏洞和架构噪音，为后续重组扫清障碍

### 1.1 安全修复 (P0)

| 动作 | 详情 | 工时 |
|------|------|------|
| 移除硬编码密钥 | `crawlers/config.json` → `.env` (`BAIDU_APP_ID`, `BAIDU_SECRET`) | 1h |
| 轮换泄露密钥 | 登入百度API控制台，重新生成密钥 | 0.5h |
| Git历史清理 | `git filter-branch` 移除密钥提交记录 | 1h |
| `.gitignore` 审查 | 确保 `.env`, `*.db`, `*.png` 等不进入版本库 | 0.5h |

### 1.2 垃圾清理

| 动作 | 详情 | 工时 |
|------|------|------|
| 删除嵌套目录 | `backend/backend/factors/` — 确认无引用后删除 | 0.5h |
| 删除异常文件 | `backend/test_cifer_aquatic.py` → 移到 tests/ 或删除 | 0.2h |
| 删除 PNG 文件 | `backend/cifer_category_*.png` — 移到 assets/ 或删除 | 0.2h |
| 删除空壳目录 | `backend/crawlers/routes/` (25字节) | 0.1h |
| 删除空配置 | `config/realtime_config.json` (空对象) | 0.1h |

### 1.3 最小修复

| 动作 | 详情 | 工时 |
|------|------|------|
| 补充 __init__.py | `backend/utils/`, `backend/src/apps/crawler/` | 0.3h |
| 移动覆盖率文件 | `backend/coverage.json` → `backend/htmlcov/` | 0.1h |
| 移动架构文档 | `backend/data-source-architecture.md` → `docs/` | 0.1h |

### Phase 1 验收标准
- [ ] `grep -r "baidu_secret\|baidu_app_id"` 在代码中无结果（仅在 .env）
- [ ] `backend/` 根目录无 `.py` 测试文件、无 `.png` 文件
- [ ] 所有 Python 包目录含 `__init__.py`
- [ ] `git status` 显示预期变更

---

## Phase 2: 标准化 (Week 3-6) 🟡

> 目标：重组项目结构，使每种文件只有一个"合法"位置

### 2.1 业务代码归位

| 动作 | 源路径 | 目标路径 | 工时 |
|------|--------|----------|------|
| 迁入计算逻辑 | `database/computation/` | `backend/services/computation/` | 4h |
| 更新所有 import | 全局搜索替换 | — | 2h |
| 验证计算流程 | 运行库存分析/客户分析端到端 | — | 2h |

### 2.2 爬虫整合

| 动作 | 详情 | 工时 |
|------|------|------|
| 合并 beef_crawler | `backend/beef_crawler/` → `backend/crawlers/beef/` | 6h |
| 整合路由 | `beef_crawler/routes/` → `crawlers/routes/` | 2h |
| 统一调度器 | `crawlers/scheduler.py` + `beef_crawler/schedulers/` → 统一 | 4h |
| 统一 Dockerfile | `Dockerfile.beef_crawler` → 合并到 `Dockerfile` 或 `docker/Dockerfile.crawler` | 2h |

### 2.3 量化引擎集中

| 动作 | 详情 | 工时 |
|------|------|------|
| 创建 `backend/quant/` | 量化引擎统一入口 | 0.5h |
| 迁入 backtrader | `backend/backtrader_engine/` → `backend/quant/backtrader_engine/` | 3h |
| 迁入 easyxt | `backend/easyxt_core/` → `backend/quant/easyxt_core/` | 2h |
| 迁入 modules | `backend/modules/` → `backend/quant/modules/` | 2h |
| 更新 import | 全局替换路径引用 | 2h |

### 2.4 工具脚本合并

| 动作 | 详情 | 工时 |
|------|------|------|
| 分类 scripts/ | 按 `dev/`, `migration/`, `validation/`, `deploy/` 分目录 | 1h |
| 迁入 tools/ | `tools/analysis/`, `tools/crawl/`, `tools/migration/` → `scripts/` | 1h |
| 删除 tools/ | 确认迁移完成后删除 | 0.1h |

### 2.5 Docker 归类

| 动作 | 详情 | 工时 |
|------|------|------|
| 创建 docker/backend/ | 移入 `Dockerfile`, `Dockerfile.dev` | 0.5h |
| 创建 docker/frontend/ | 移入 `Dockerfile.frontend` | 0.2h |
| 更新 compose | `docker-compose.yml` 更新 context 路径 | 0.5h |

### Phase 2 验收标准
- [ ] `database/` 目录仅含 `.db` 数据文件
- [ ] `backend/` 根目录 ≤ 30 个顶级项
- [ ] `crawlers/` 统一入口，`beef_crawler/` 已删除
- [ ] `quant/` 统一入口，`backtrader_engine/`、`easyxt_core/`、`modules/` 已移动
- [ ] `tools/` 目录已删除
- [ ] Docker 文件不再平铺根目录
- [ ] 所有测试通过，应用正常运行

---

## Phase 3: 演进 (Week 7+) 🟢

> 目标：解决深度技术债务，提升代码质量和系统可扩展性

### 3.1 超大文件拆分

| 文件 | 当前大小 | 拆分策略 | 预计工时 |
|------|----------|----------|----------|
| `services/factor_service.py` | 87KB | 按因子类型拆分 (momentum/value/quality/... ) | 12h |
| `crawlers/mooket_crawler.py` | 93KB | 按职责拆分 (auth/fetch/parse/store) | 8h |
| `services/backtest_execution.py` | 32KB | 按回测阶段拆 | 6h |
| `services/market_data_adapter.py` | 39KB | 按数据源拆分 | 6h |

### 3.2 Quant Legacy → DDD 迁移

| Legacy 路由 | DDD 目标 | 工时 |
|-------------|----------|------|
| `routers/quant/strategy_router.py` | → `src/apps/strategies/` | 8h |
| `routers/quant/backtest_router.py` | → `src/apps/backtest/` (已有) | 4h |
| `routers/quant/factor_router.py` | → 新建 `src/apps/factor_analysis/` | 12h |
| `routers/performance/` | → `src/apps/business/` (已有) | 6h |

### 3.3 前端数据流修复

| 域 | 当前状态 | 目标 | 工时 |
|----|----------|------|------|
| `views/business-analysis/` | View 直调 API | → Store + Repository | 4h |
| `views/inventory-analysis/` | View 直调 API | → Store + Repository | 3h |
| `views/market-analysis/` | View 直调 API | → Store + Repository | 6h |
| `views/quant-analysis/` | Composables 直调 API | → Repository (保持现状) | 8h |

### 3.4 测试覆盖提升

| 模块 | 当前状态 | 目标 | 工时 |
|------|----------|------|------|
| DDD article/business/crawler/crm | 无测试 | 核心service单测 | 16h |
| DDD datacenter/iam/inventory | 无测试 | API集成测试 | 12h |
| services/factor_service.py | 无测试 | 关键计算路径测试 | 8h |

### 3.5 质量基础设施

| 动作 | 详情 | 工时 |
|------|------|------|
| 架构 lint 规则 | CI 中加入目录结构检查 (`scripts/validation/architecture_check.py`) | 2h |
| 依赖方向检查 | `import-linter` 或自定义脚本验证分层依赖 | 4h |
| 性能基准 | 关键 API 的响应时间基准测试 | 4h |
| API 版本策略 | 制定 `/api/v2/` 迁移计划 | 2h |

### Phase 3 验收标准
- [ ] `factor_service.py` ≤ 500行/文件
- [ ] Quant Legaxy 路由 ≤ 3 个 (beef, sktime, 临时)
- [ ] 前端 0 处 View 直调 API
- [ ] DDD 模块测试覆盖率 ≥ 80%
- [ ] CI 包含架构合规检查

---

## 风险矩阵

| 风险 | 可能性 | 影响 | 缓解措施 |
|------|--------|------|----------|
| Import 路径变更导致运行时错误 | 高 | 中 | 每次迁移后运行全量测试 |
| Scrapy 框架迁移后启动失败 | 中 | 中 | 先在开发分支验证，保留原目录备份 |
| 量化引擎重组影响回测结果 | 低 | 高 | Phase 2.3 用软链接过渡 |
| env 合并导致生产配置错误 | 中 | 高 | 先在 staging 环境验证 |
| 前端数据流重构引入 bug | 中 | 中 | 逐域迁移，每域做回归测试 |

---

## 立即能做的 5 件事（今天）

1. ⚡ **修复安全漏洞** — 把 `crawlers/config.json` 中的 Baidu 密钥移到 `.env`，轮换密钥
2. ⚡ **删除垃圾文件** — `backend/backend/factors/`, PNG文件, 测试文件, 空壳目录
3. ⚡ **补充 __init__.py** — `backend/utils/`, `backend/src/apps/crawler/`
4. ⚡ **移动架构文档** — `backend/data-source-architecture.md` → `docs/`
5. ⚡ **提交 `.gitignore` 规则** — 防止未来再引入同类问题

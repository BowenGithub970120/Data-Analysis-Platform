# 项目冗余文件扫描报告

**日期**: 2026-05-21 | **扫描范围**: 全项目（排除 node_modules）

---

## 总览

| 类别 | 数量 | 预估大小 |
|------|------|----------|
| 🔴 结构重复（模块级） | 4 组 | ~500 KB |
| 🟡 根目录杂物 | 15 项 | ~95 MB |
| 🟡 过时备份 | 4 目录 + 3 文件 | ~350 KB |
| 💭 一次性脚本/文档 | 8 项 | ~25 KB |
| **合计** | **34 项** | **~96 MB** |

---

## 🔴 结构重复 — 应优先处理

### 1. `backend/iam/` ← 死代码，已被 `backend/src/apps/iam/` 取代

**证据**：`backend/core/router_registry.py` 明确导入 `backend.src.apps.iam.api.controllers`，旧的 `backend/iam/` 没有任何外部引用。

```
backend/iam/                    (旧，无引用)
  api/controllers.py            (344 行)
  domain/entities.py            (203 行)
  domain/repositories.py        (137 行)
  domain/services.py            (154 行)
  infrastructure/repositories.py (637 行)
  ...共 11 个文件

backend/src/apps/iam/           (活跃)
  api/controllers.py            (785 行) ← router_registry 导入
  domain/entities.py            (341 行)
  ...共 11 个文件，内容更丰富
```

**建议**：删除 `backend/iam/`，保留 `backend/src/apps/iam/`。

---

### 2. `backend/core/errors.py` (文件) 被 `backend/core/errors/` (目录) 遮蔽

同时存在 `errors.py` (12KB) 和 `errors/__init__.py` 目录时，Python 优先导入目录版。

**证据**：
- `app_factory.py`: `from backend.core.errors.handlers import ...` → 目录版
- `monitor.py` 第12行: `from backend.core.errors import LOGS_DB_PATH` → 实际上从目录版 `__init__.py` 导入，`errors.py` 文件完全不被触及

**建议**：删除 `backend/core/errors.py`（文件），目录版已是权威来源。

---

### 3. `backend/core/middleware.py` (文件) 被 `backend/core/middleware/` (目录) 遮蔽

完全相同的模式。

**证据**：
- `app_factory.py`: `from backend.core.middleware.request_id import ...` → 目录版
- `event_bus.py`: `from backend.core.middleware.request_id import ...` → 目录版

**建议**：删除 `backend/core/middleware.py`（文件）。

---

### 4. `backend/database/data/` 中的 DB 文件已过时

与 `database/data/` 重复，且版本更旧：

| 文件 | `backend/database/data/` | `database/data/` |
|------|--------------------------|-------------------|
| `beef_cattle.db` | **0 字节** (空) | 8.0 MB |
| `market_insight.db` | 324 KB (May 21) | 328 KB (Apr 24) |
| `quant_alerts.db` | 32 KB (May 3) | 32 KB (Apr 19) |
| `quant_paper.db` | 36 KB (May 5) | 44 KB (May 1) |
| `quant_strategy.db` | 28 KB (May 2) | 28 KB (Apr 18) |

**`unified.db`** 只在 `database/data/` 中有内容 (400KB)，`backend/database/data/` 中为空。

**建议**：删除 `backend/database/data/` 中的 `.db` 文件，统一使用 `database/data/`。

---

### 5. `break_even_service.py` 命名混淆

两份文件**内容不同**，不是真正重复：
- `backend/routers/performance/break_even_service.py` (91 行) — 实际是 **FastAPI Router**，不应叫 service
- `backend/services/break_even_service.py` (208 行) — 真正的 **Service 层**

**建议**：将 Router 文件重命名为 `break_even_router.py`。

---

## 🟡 根目录杂物 — 可直接清理

### 高危（确定可删除）

| 文件 | 大小 | 说明 |
|------|------|------|
| `nul` | 1 KB | `dir` 命令误输出产物 |
| `=24.0.0` | 1 KB | pip 版本号误写为文件名 |
| `.cursor-ignore-does-not-exist` | 0 字节 | 空标记文件 |
| `coverage.json` | 1.4 MB | 根目录覆盖率数据转储 |
| `coverage_gaps.txt` | 4 KB | 临时覆盖率缺口分析 |
| `coverage-report.md` | 4 KB | 过时覆盖率报告 |
| `coverage-report-2026-05-16.md` | 4 KB | 过时覆盖率报告 |
| `.coverage` | 100 KB | 根目录覆盖率 SQLite DB |
| `.vue-tsc-errors.txt` | 176 KB | 类型检查错误转储 |
| `backend.logs.uvicorn.log` | 124 KB | 服务器日志 |
| `backendlogsuvicorn.log` | 12 KB | 服务器日志 |
| `frontend.log` | 8 KB | 前端开发日志 |

### 大目录

| 目录 | 大小 | 说明 |
|------|------|------|
| `htmlcov/` | **47 MB** | HTML 覆盖率报告（可重新生成） |
| `dist/` | **46 MB** | 前端构建产物（`npm run build` 可重建） |
| `.pytest_cache/` | 355 KB | pytest 缓存 |
| `.ruff_cache/` | 2.2 MB | ruff 缓存 |

> `dist/` 已在 `.gitignore` 中，`htmlcov/` 未在 `.gitignore` 中（建议添加）。

---

## 🟡 过时备份

| 路径 | 大小 | 建议 |
|------|------|------|
| `cache_backup_20260520/` | 18 KB | 删除（已有日期标记，超过30天） |
| `stale_tests_backup_20260521/` | 12 KB | 删除（测试已迁移） |
| `src/views/quant-analysis/backtest-hub/index.vue.bak` | 124 KB | 删除（CSS 已拆分完成） |
| `src/views/quant-analysis/strategy/index.vue.bak` | 48 KB | 删除 |
| `backend/database/data/market_insight.db.backup` | 128 KB | 删除 |
| `public/market-insight/research_archive/` | 0 字节 | 删除空目录 |
| `dist/market-insight/research_archive/` | 0 字节 | 随 dist 重建消失 |

---

## 💭 一次性脚本/文档

| 文件 | 大小 | 说明 |
|------|------|------|
| `audit_compare.py` | 3 KB | Flask vs FastAPI 路由对比 |
| `audit_old_code.py` | 5 KB | 未注册路由审计 |
| `find_issues.py` | 2 KB | Vue 模板问题查找 |
| `test-page.mjs` | 1 KB | Playwright 页面测试 |
| `test-store.mjs` | 1 KB | Pinia store 代理测试 |
| `test-store2.mjs` | 2 KB | Pinia 量化 store 测试 |
| `art-design-pro-edge-analysis.md` | 7 KB | 项目对比分析文档 |
| `test_alpha101_integration.py` | — | backend 根目录集成测试 |

这些是历史分析工具，不再需要可以归档或删除。

---

## 💭 其他发现

### 策略库命名
- `011_abberation/` 和 `024_abbration/` — 两个都是 "aberration" 的拼写错误

### `__init__.py` 代码膨胀
- `backend/routers/system/easyxt/__init__.py`: **1,433 行** — 应拆分到子模块
- `backend/easyxt_core/alpha_factors/__init__.py`: **379 行**

### 未跟踪的大目录
- `htmlcov/` 不在 `.gitignore` 中（应在 `coverage/` 条目旁添加）

---

## 建议清理顺序

### 第一阶段（零风险，纯清理）
1. 删除根目录 12 个临时文件
2. 删除 `htmlcov/`、`dist/`、`.pytest_cache/`、`.ruff_cache/`
3. 删除 3 个 `.bak` 文件和备份目录

### 第二阶段（需确认）
4. 删除 `backend/iam/`（确认无引用后）
5. 删除 `backend/core/errors.py` 和 `backend/core/middleware.py`
6. 清理 `backend/database/data/` 中的过时 DB

### 第三阶段（可选）
7. 归档/删除一次性脚本
8. 重命名 `break_even_service.py` → `break_even_router.py`
9. 更新 `.gitignore` 添加 `htmlcov/`

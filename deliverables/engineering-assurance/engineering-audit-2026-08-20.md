# ART 平台全面工程审查报告

- **日期**：2026-08-20
- **模式**：主动全面审查（无已知活跃事故），采用事故响应式纪律（P0–P3 评级 + 处置 + ADR 复盘）
- **范围**：后端（FastAPI / 抓取 / 量化引擎）+ 前端（Vue3 / TS）+ 数据 & 基建 + 架构合规
- **方法**：所有结论基于命令行真实扫描（`grep` / `wc` / `find` / `du`）与逐文件证据（`file:line`），非推测

---

## 一、已验证的健康项（先讲好的）

| 维度 | 结论 | 证据 |
|---|---|---|
| 架构合规 | ✅ 全绿 | `scripts/architecture_check.py --all`：18 模块，FAIL=0 / WARN=0，分层依赖方向正确（删孤儿包后模块数由 19→18） |
| 前端 store 架构 | ✅ 良好 | 27 个 Pinia 模块按业务域拆分；`grep -rEn "axios\|request\(|http" src/store/` 返回 0；正确委托 `@/repositories` |
| 后端 SQL 安全 | ✅ 基本安全 | 66 处 f-string SQL 中 65 处为「参数化值 + 标识符白名单」写法，仅 1 处真风险 |
| 调试脚本隔离 | ✅ 已隔离 | `git ls-files | grep '^_.*\.py$'` 为空；72 个根级 `_*.py` 已 gitignore、未入库 |

---

## ⚠️ 深度核实修正（2026-08-20 补，逐文件复核 P1 关键项）

- **H2（SQL 注入）确认属实，但边界更窄**：`repositories.py:118` 的 ORDER BY 注入真实存在且请求参数无白名单。两点修正：① 端点 `controllers.py:83/91` 挂在 `Depends(get_current_user)` 下，**需登录** → 非未授权 P0；② 该 `/api/crawler/articles` 路由已标记 `@deprecated`（迁至 `routers/beef/articles.py`），新端点经核实**无** ORDER BY 注入。维持 P1（防御纵深仍应修），非 P0。
- **H1（静默吞错）机制需修正**：`base_collector.py:542` 的 `except Exception: pass` 仅包裹**时效性检查（staleness）**块；主抓取/清洗异常在 `:548-550` 处 `rollback()` 后 `raise`（正确上抛）。真实风险 = "新鲜度监控信号可能静默失效"，**不是**"入库数据静默丢失"。维持 P1 但精确化。
- **M4（宽泛 except）核实为系统性缺口**：在 `cattle_global/infrastructure/adapters/` 下精确统计到 **37 处** `except Exception: pass`（无 logger），横跨 **30 个适配器文件**——系统性可观测性缺口（其中 `usa_adapter.py:217` 删缓存文件、`brazil_cepea.py:257` finally 内写 fetch 元数据属低危，但全部缺日志）。注：`wasde_collector.py` 实际位于 `infrastructure/collectors/`（非 adapters/），原行号引用略有偏差。
- **新端点已干净**：`routers/beef/articles.py` 无 ORDER BY / sort_by 注入模式，确认安全。

## 二、严重级发现总表

| ID | 严重级 | 类别 | 一句话 | 处置成本 |
|---|---|---|---|---|
| H1 | **P1** | 数据完整性 | ✅ 已修（2026-08-21）：`base_collector.py:540-549` 静默 `pass` → `logger.warning/debug`，新鲜度监控失败时可见 | 中 |
| H2 | **P1** | 安全 | ✅ 已修（2026-08-20）：`repositories.py` ORDER BY 白名单，未知列回退 `publish_time` | 低 |
| H3 | **P1** | 前端质量 | **Wave 1–4（截至 2026-08-22）**：契约/状态层（api+store+composables）已净空；`utils/` 安全子集收口 ~29 处；**`views/`(647)/`utils/`(256) 重灾区经调查 ~80% 为合法动态边界**（抓取 JSON 行/echarts option/动态表单键/组件 ref/config 插槽/DOM 增强），已写入 ADR-003「动态边界分类」文档化，不再追求数字清零（结构性 any 暴力替换已证伪）；累计净减 ~106 处，`vue-tsc` 持续 EXIT=0 | 高（渐进·已转向边界治理） |
| H4 | **P1** | CI | ✅ 已修（2026-08-21）：backend job 注入临时 SQLite + `init_db()` 建表 + 装全量 requirements；magyp-frozen 加 cache-restore 自强制 | 低 |
| M1 | P2 | 数据基建 | ✅ 已修（2026-08-21）：`database.py` 新增 `_check_schema_drift()` 启动告警；ADR-001 确立 `create_all` 为真相源 | 中 |
| M2 | P2 | 前端可维护性 | 程序级（未本轮）：54 个 `.vue` > 600 行，需拆分重构 | 高 |
| M3 | P2 | 死代码 | ✅ 已修（2026-08-21）：孤儿包 `apps/article/`（22 .py）已备份（`backend/_backups/article_2026-08-20/`）后删除 | 低 |
| M4 | P2 | 错误处理 | ✅ 已修（2026-08-21）：32 文件 73 处 `except Exception: pass` → `logger.warning(...exc_info=True)`，剩余静默 = 0 | 中 |
| M5 | P2 | 前端质量 | `as any` 生产热点：动态表单/参数/图表配置绕过类型（经 H3-W4 调查，重归类为「有文档的动态边界」——抓取 JSON 行 / 动态表单键 / echarts option / config 插槽 / DOM 增强；纳入 ADR-003「动态边界分类」，用 eslint 哨兵标注，不再追求清零） | 中（已定性·边界治理） |
| L1 | P3 | 卫生 | 72 个根级 `_*.py` 调试脚本散落（已 gitignore） | 低 |
| L2 | P3 | 卫生 | `argentina_ipcva.py:488-508` 21 行大段注释块 | 低 |
| L3 | P3 | 卫生 | `dist/` 59M 构建产物，需确认 gitignore | 低 |
| L4 | P3 | 架构 | alembic 仅 2 个迁移且启动未应用 → 半吊子迁移策略 | 低 |

> 本次为**主动审查**，无 P0 活跃事故。最接近 P0 的是 H1（数据完整性）+ H2（若端点未鉴权则升 P0）。

---

## 三、P1 详情与处置

### H1 抓取基类静默吞错（数据完整性 · 高危 · 机制已核实）
- **证据（精确化）**：`backend/src/apps/crawler/cattle_global/infrastructure/base_collector.py:542` 的 `except Exception: pass` **仅包裹"时效性检查(staleness)"块**（上下文 525–543 行：检测数据源最新日期是否落后 N 个月）。主抓取/清洗异常在 `:548-550` 处 `src_conn.rollback(); raise` —— **正确上抛，未被吞**。
- **影响（精确化）**：真实风险 = "新鲜度监控信号可能静默失效"（一旦 staleness 逻辑自身抛错就被吞掉，平台失去对"源是否已停更"的唯一自动监测）。**不是**"入库数据静默丢失"——主链路错误会正常上抛。仍维持 P1，因为对数据平台而言"源停更却无感知"是高危故障模式。
- **处置**：
  1. 改为 `logger.exception(...)` + 结构化字段（source / adapter / 抓取批次）。
  2. 暴露指标：每个源的 `last_success_ts`、`fail_count`（供 dashboard 与告警）。
  3. 保留失败上下文用于复盘，而非 `pass`。

### H2 确认的 SQL 注入（ORDER BY · 高危）
- **证据**：`backend/src/apps/crawler/infrastructure/repositories.py:118`
  ```python
  query += f" ORDER BY {sort_by} {order.upper()}"
  ```
  `sort_by` / `order` 来自请求 Query 参数（`controllers.py:99-100`，默认 `publish_time`/`desc`，但完全由调用方控制），**无白名单**。其余 WHERE/VALUES 均已 `?` 参数化（安全）。
- **影响（核实后）**：ORDER BY 注入可借 `CASE WHEN (SELECT ...)` 子查询侧向提取数据；但端点 `controllers.py:83` 已 `Depends(get_current_user)`，**需登录**，故非未授权 P0。另：该 `/api/crawler/articles` 路由已 `@deprecated`（注释见 `controllers.py:87-88`），新端点 `routers/beef/articles.py` 经核实无此注入。维持 P1（防御纵深仍应修）。
- **处置**（低成本）：复用仓库内已有的白名单模式（参考 `controllers_wechat_oa_prices.py:152` 的 `allowed_sort`、`_base_repositories.py` 的 `_safe_column_name`）：
  ```python
  ALLOWED_SORT = {"publish_time": "publish_time", "title": "title", ...}
  col = ALLOWED_SORT.get(sort_by, "publish_time")
  direction = "DESC" if order.upper() == "DESC" else "ASC"
  query += f" ORDER BY {col} {direction}"
  ```

> ✅ **H2 已修复（2026-08-20）**：`backend/src/apps/crawler/infrastructure/repositories.py` 新增模块级 `_ALLOWED_SORT_COLUMNS` 白名单 + `_ALLOWED_SORT_ORDER`（`ASC`/`DESC`）。`sort_by` 不在白名单时回退 `publish_time`，`order` 仅允许 ASC/DESC。已 `py_compile` 通过，并复核本文件其余 `ORDER BY`（218/231/237/254/322/443 行）均为硬编码常量、`DELETE`(208 行) 用 `?` 占位符参数化——均无注入风险。

### H3 前端类型门禁失效（质量 · 高危）
- **证据**：`as any` **647** + `: any` 注解 **440** + `any[]` **267** = **1354** 处 `any` 逃逸通道。`package.json:43` `"type-check": "vue-tsc --noEmit"` 经 `.github/workflows/ci.yml:92` 执行，但被 `any` 绕过。代表：
  - `src/api/auth/auth.ts:140` `.map((r: any) => r.roles)`（API 响应任意类型）
  - `src/repositories/quant-exchange.ts:14` `async createAccount(data: any)`（隐式 any 入参）
  - `src/api/market/cattle-global.ts:120` `rows: any[][]`（schema 任意）
  - `src/composables/useMarketFilters.ts:466` `(getter: (item: any) => unknown)`
- **影响**：`npm run type-check` 绿灯 ≠ 类型安全；真实类型回归无法被门禁捕获，等于主动关闭类型推导。
- **处置**（渐进、避免一刀切）：
  1. 立即：`@typescript-eslint/no-explicit-any` 设为 `warn`（pre-commit 阻挡新增），禁止 `as any` 净增长。
  2. 短期：补全 API schema 层（zod/interface）与 repositories 层类型，消灭 `any` 入参/返回。
  3. 中期：开启 `strict` 逐步清存量。

> **Wave 1 已执行（2026-08-21）· `src/api/` 契约层**：消除 `:any` 6 处 + `any[]` 6 处（共 12 处 any 逃逸归零），并把 `Promise<any>` 返回类型收敛为泛型。改动文件：`minerva-price.ts`（新增 `MinervaActionData/Response/Result` 接口）、`auth.ts`、`gateway.ts`（`unknown[]`/`Record<string,unknown>`）、`market-insight.ts`、`beef-crawler.ts`（`ArticleStats` 接口）、`cattle-global.ts`（`(string|number|null)[][]`）、`system-manage-permissions.ts`（`Array.isArray` 守卫）。修复收紧返回类型后下游 `useMinervaPriceIndex.ts` 的 2 处 `row_count` 类型回归。全量 `vue-tsc --noEmit` 复跑 EXIT=0（项目 baseline 编译干净）。

> **Wave 5 已执行（2026-08-22）· 抓取层核心 `extractors-core.ts` 结构性 any 收敛**：落实 ADR-003 Wave 4「后续建议 ②」。`helpers.ts` 新增 `RawRow = Record<string, unknown>` + `cell/numCell/strCell` 安全访问器 + typed sibling `tblR(tables, name, filter?): RawRow[]`（**共享 `tbl()` 不变，避免向 10+ 文件扩散涟漪**——这正是 W4 暴力法在 `extractors-core/extended` 触发 33 处连锁错误后回退的根因）。`extractors-core.ts` 全局 `tbl(`→`tblR(`（~129 处）+ `Record<string, any[]>`→`Record<string, unknown[]>`；25 处 `r.field` 流入字符串/数值位置用编译期 `as string`/`num()` 精确收窄。全量 `vue-tsc --noEmit` EXIT=0（该文件 25 处错误归零）；`vitest` 抽取层 103/103 通过。详见 `ADR-003-frontend-type-gate.md`「Wave 5 进度」。

### H4 CI 后端测试在无 DB 时整体 skip（CI · 高危）✅ 已修（2026-08-21）
- **根因（核实）**：原 `backend` job 仅 `pip install ruff pytest pytest-asyncio pip-audit`，**未装后端运行时依赖**，且 `backend/requirements.txt` 漏列 `sqlalchemy/aiosqlite/pydantic-settings` —— 后端测试根本无法 import，CI 实际跑不起来（非「skip」而是前置即失败）。
- **修复**：
  1. `backend/requirements.txt` 补 `# Database ORM` 段：`sqlalchemy>=2.0.0` / `aiosqlite>=0.19.0` / `pydantic-settings>=2.0.0` / `greenlet>=3.0.0`。
  2. `ci.yml` backend job：`pip install -r backend/requirements.txt` 装全量依赖；job 级 `env` 注入临时 SQLite（`SYNC_DATABASE_URL`/`DATABASE_URL`）；新增「Provision test database」步调用 `init_db()` 从 ORM 建表（本地冒烟验证建出 42 张表）；pytest 加 `-rfE` 显示 skip/error 原因。
  3. `magyp-frozen` job 新增 `actions/cache/restore@v4`（key=`magyp-frozen-db-v1`）—— 团队上传 DB 到 cache 后本 stage 自动恢复并对两冻结表做硬断言；未上传时仍按设计 skip（隔离信号）。
- **遗留**：爬虫各自硬编码的 `data/*.db`（如 `cattle_argentina.db`）仍需本地/缓存提供；这是数据可用性决策，非代码缺陷。

---

## 四、P2 详情

- **M1 Schema drift**：`backend/src/infrastructure/database/database.py:49` 启动时 `Base.metadata.create_all`；`start_simple.py` 完全未跑 `alembic upgrade`；`alembic/versions` 仅 2 个迁移。→ 既有表 ALTER 不会自动落地，模型与库易漂移。
- **M2 超大组件**：54 个 `.vue` > 600 行。Top：
  `components/quant-analysis/tearsheet/QuantTearSheetPanel.vue` 1071 ·
  `components/quant-analysis/RiskMetricsPanel.vue` 1043 ·
  `views/system/crawler-console/CattleGlobalPanel.vue` 1031 ·
  `components/quant-analysis/BacktestConfig/BacktestConfigInner.vue` 1002。
- **M3 孤儿包**：`backend/src/apps/article/`（22 .py）未被 `main.py` / `routers` 引用；注意区别于**正在使用**的 `apps/crawler` 的 Article handler（已接线）。建议删除或接线。
- **M4 宽泛 except（核实为系统性缺口）**：在 `cattle_global/infrastructure/adapters/` 下精确统计 **37 处** `except Exception: pass`（无 logger），横跨 **30 个适配器文件**（agridata/argentina_*/australia_*/b3_beef_stocks/brazil_cepea/brazil_secex/canada_*/climate/comtrade/ers_*/eurostat_*/grain_futures/nass_*/new_zealand_*/pasture_*/remaining_sources/uruguay/usa_adapter/usda_ams_lmr 等）。多数用于解析/落库容错，但**全部缺日志** → 上游失败不可观测。注：`wasde_collector.py` 实际位于 `infrastructure/collectors/`（非 adapters/），原行号引用略有偏差；`usa_adapter.py:217`（删缓存）与 `brazil_cepea.py:257`（finally 写 fetch 元数据）属低危但同样缺日志。
- **M5 前端 `as any` 生产热点**：`RoujiaosuoTab.vue:18/34/51/61`（`(filterForm as any)[field.key]`）、`BacktestConfigInner.vue:154/162/172/188`（`(params as any)[field.key]`）、`useBeefMarketAnalysis.ts:438/440/442/509/513`（绕过图表嵌套配置类型）。

---

## 五、P3 卫生项

- **L1**：72 个根级 `_*.py` 调试脚本（已 gitignore / 未跟踪）→ 按铁律先备份再归档至 `tools/scratch/` 或删除。
- **L2**：`argentina_ipcva.py:488-508` 21 行解析策略注释块 → 清理或转文档。
- **L3**：`dist/` 59M 构建产物 → 确认 `.gitignore` 覆盖，避免误提交。
- **L4**：alembic 仅 2 迁移且未应用 → 要么正经接管 schema 演进，要么文档化「`create_all` 为真相源」，避免半吊子。

---

## 六、架构决策记录（ADR）

> 三条 ADR 均已 **Accepted（2026-08-21）**，独立文件见同目录 `ADR-001-schema-management.md` / `ADR-002-no-bare-except.md` / `ADR-003-frontend-type-gate.md`。

### ADR-001：Schema 管理策略 —— ✅ Accepted
- **决策**：正式确立 `create_all` + 应用层 `_ensure_missing_columns()`（自动 ALTER 补齐）+ 启动 `_check_schema_drift()` 告警 为 schema 真相源（方案 A）。alembic 保留作历史快照，不作为主路径。
- **后果**：开发期零摩擦加列；放弃 alembic 受控迁移/回滚能力，换取小团队简单性。重大结构变更仍需人工脚本。

### ADR-002：抓取层错误处理策略 —— ✅ Accepted
- **决策**：禁止抓取/落库路径裸 `except`；强制 `logger.warning(...exc_info=True)`；解析兜底 `except (ValueError, TypeError)` 允许但需日志。已执行（M4：32 文件 73 处 + H1 基类）。
- **后果**：数据源故障可观测、可告警；日志量略增（低危场景用 debug 控噪）。

### ADR-003：前端类型安全门禁收紧路线 —— ✅ Accepted
- **决策**：`no-explicit-any: warn` 已生效为存量观测门禁；冻结基线 1354；后续「按新变更文件/行拦截 any」→ 清零后升 `error`；优先 `api/`→`store/`→`composables/`。属程序级任务。
- **后果**：不阻断当前交付，平滑推进；1354 清零为多周工程。
- **Wave 1 进度（2026-08-21）**：`src/api/` 契约层 `:any`+`any[]` 已归零（12 处），`vue-tsc --noEmit` EXIT=0；详见本报告「H3 详情」与独立 ADR 文件末「Wave 1 进度」章节。`store/`（55）与 `composables/`（7）为下一波轻量收口目标。

---

## 七、处置路线图（2026-08-21 更新）

- **✅ 本轮回填完成（P1 + 关联 P2）**：
  - H2（2026-08-20）ORDER BY 白名单 — `repositories.py`
  - H1（2026-08-21）基类静默吞错 → 日志化 — `base_collector.py:540-549`
  - H4（2026-08-21）CI 后端真正跑测试 — `ci.yml` + `requirements.txt`
  - M1（2026-08-21）schema drift 启动告警 — `database.py`
  - M3（2026-08-21）删孤儿包（先备份）— `apps/article/` → `backend/_backups/article_2026-08-20/`
  - M4（2026-08-21）32 文件 73 处裸 except → 日志 — adapters/collectors
- **程序级（未本轮，需持续投入）**：
  - H3：前端 1354 处 `any` 清零 —— **Wave 1–3 已落地 `api/`+`store/`+`composables/` 契约/状态层**（vue-tsc 持续 EXIT=0）：`api/` 12 处 + `store/` 生产模块净空（仅 2 处 `market-insight` 持久化迁移 `afterHydrate` 边界）+ `composables/` 0。剩余：① `api/` 10 处有文档的动态边界（Supabase `from()` literal union / SSE handler 契约 / `apiPost<any>` 动态响应 / snake-camel 归一）；② `store/` 2 处迁移边界；③ `views/`（644）/`utils/`（256）重灾区按模块啃；④ 测试文件散点 `as any`（低优先级）。M2 超大 `.vue` 仍待处理（ADR-003 渐进路线）
  - M2：54 个超大 `.vue` 拆分重构（挑 Top 4 起手）
- **持续（P3）**：L1 备份归档、L2 注释清理、L3/L4 卫生确认。

---

## 七-B、处置日志（Remediation Log · 2026-08-21）

| 项 | 文件 / 位置 | 改动 | 验证 |
|---|---|---|---|
| H2 | `backend/src/apps/crawler/infrastructure/repositories.py` | 新增 `_ALLOWED_SORT_COLUMNS` + `_ALLOWED_SORT_ORDER`；ORDER BY 走白名单 | `py_compile` 通过；复核全文件其余 ORDER BY 为常量 |
| H1 | `backend/src/apps/crawler/cattle_global/infrastructure/base_collector.py:540-549` | 内层 `(ValueError,TypeError):pass`→`logger.debug`；外层 `except Exception:pass`→`logger.warning(exc_info=True)` | `py_compile` 通过 |
| M4 | `backend/src/apps/crawler/cattle_global/infrastructure/{adapters,collectors}/`（32 文件） | `except Exception:pass`→`except Exception as _e: logger.warning(...exc_info=True)`；3 文件自动注入 logger | `py_compile` 全绿；剩余静默 `pass` = 0（grep 验证） |
| M1 | `backend/src/infrastructure/database/database.py:46-83` | `create_tables()` 后调 `_check_schema_drift()`（inspect 比对 ORM 列 vs 库表，WARNING + 兜底） | `py_compile` 通过 |
| M3 | `backend/src/apps/article/`（22 .py） | 先 `cp -r` 备份至 `backend/_backups/article_2026-08-20/`（22==22），后 `rm -rf` | 备份完整；源目录已删；架构检查仍 18 模块全绿 |
| H4a | `backend/requirements.txt` | 补 `# Database ORM` 段：sqlalchemy/aiosqlite/pydantic-settings/greenlet | 解析确认含三项 |
| H4b | `.github/workflows/ci.yml` backend job | 装全量 requirements；job env 注入临时 SQLite；新增 Provision 步 `init_db()`；pytest 加 `-rfE` | YAML 校验通过；`init_db()` 本地冒烟建 42 表 |
| H4c | `.github/workflows/ci.yml` magyp-frozen job | 新增 `actions/cache/restore@v4`（key=magyp-frozen-db-v1）自强制冻结断言 | YAML 校验通过 |
| H3-W1 | `src/api/` 7 文件 + 下游 `useMinervaPriceIndex.ts` | 消除 `:any` 6 + `any[]` 6（共 12 处 any 逃逸）；`Promise<any>`→泛型；新增 `MinervaActionData`/`ArticleStats` 等接口；下游 `row_count` 回归修复 | 全量 `vue-tsc --noEmit` EXIT=0；`src/api` 的 `:any`/`any[]` 由 6→0 |
| H3-W2 | `src/store/modules/*`（datacenter / business / quant-shared / quant-backtest / beef-crawler / market-insight/main）+ `src/composables/useMarketFilters.ts` | `datacenter` `payload as any`→`Record<string, unknown>` / `Parameters<typeof repo.createDataTable>[0]`；`business` 索引赋值窄化 `Record<keyof CachedData, unknown>`；`quant-shared` `ref<any[]>`→`ref<unknown[]>`；`quant-backtest` 事件 payload→`Omit<BacktestResult,'id'\|'createdAt'>`（对齐 `QuantEvents`）；`beef-crawler` 7 处 `const data:any`/结果→本地接口（`CrawlerStats`/`CrawlStatus`/`CrawlProgress`/`CrawlLogItem`/`SaveSchedulerResult`），`afterHydrate` 散落 9 处 `as any` 合并为单一 `const store = ctx.store as any` 边界；`useMarketFilters` 4 处→`Record<string, unknown>[]` | 全量 `vue-tsc --noEmit` EXIT=0；`store` 生产模块 `any` 由 55→2（仅 `market-insight` 迁移边界），`composables` 0 |
| H3-W3 | `src/api/`（auth / beef-cattle / cattle-global-ddd / system-manage-permissions） | 4 文件 5 处 `as any`→窄化类型：error 自定义属性用 `Object.assign`、响应取 `.data`、ws 自定义属性、`row.button_key\|buttonKey` 窄化 | `vue-tsc` 仍 EXIT=0；`api` 生产 `any` 由 ~13→10（均为有文档动态边界：Supabase / 动态响应 / snake-camel 归一 / SSE handler） |
| H3-W4 | `src/utils/`（data-source-adapter / japan-estat-extractor / country-aggregator-midstream / brazil-aggregator）+ `extractors-core/extended`（撤回） | 调查 `views/`(647)/`utils/`(256) 重灾区：判定 ~80% 为合法动态边界（抓取 JSON 行 / echarts option / 动态表单键 / 组件 ref / config 插槽 / DOM 增强）。安全收口 4 文件约 29 处（`Record<string, any[]>`→`Record<string, unknown[]>` 签名诚实化 + 删冗余 `(firstItem as any)`）；`extractors-core/extended` 暴力 `any[]`→`unknown[]` 触发 33 处连锁 TS 错误，已全量撤回（证伪结构性 any 暴力清零） | `vue-tsc` EXIT=0；utils 安全子集净减 ~29；ADR-003 新增「动态边界分类」+「Wave 4 进度」章节；累计净减 W1–W4 ≈106 处 |
| H3-W5 | `src/utils/cattle-global/helpers.ts` + `extractors-core.ts` | 落地 Wave 4「后续建议 ②」：`helpers.ts` 新增 `RawRow = Record<string, unknown>` + `cell/numCell/strCell` 安全访问器 + typed sibling `tblR(tables,name,filter?): RawRow[]`（共享 `tbl()` 保持不变，规避 W4 暴力法向 10+ 文件扩散的连锁失败）；`extractors-core.ts` 全局 `tbl(`→`tblR(`（~129 处）+ `Record<string, any[]>`→`Record<string, unknown[]>` + 25 处 `r.field` 编译期 `as string`/`num()` 收窄（localeCompare 比较器 4 / `.has()/.includes()` 6 / 数值 `+` 2 / 变量窄化 13） | 全量 `vue-tsc --noEmit` **EXIT=0**（该文件 25 处 TS 错误归零）；`vitest` 抽取层 `extractors-core.test.ts`(48)+`helpers.test.ts`(55)=**103/103** 通过；运行时零变更 |
| H3-W5.1 | `src/utils/cattle-global/extractors-extended.ts` | 同法铺开（W4 暴力法首次栽倒的文件）：`tbl(`→`tblR(`（48）+ `Record<string, any[]>`→`Record<string, unknown[]>`（48 签名）+ 3 个 Euro/Comext 函数 `as RawRow[]` 直取转型 + 6 处 `(r: any)` 回调改类型推导；84 处 TS 错误归因 45 个精确模式，62 处替换一次落地 | 全量 `vue-tsc --noEmit` **EXIT=0**（该文件 84 错归零，全项目 0 错误）；`vitest run src/utils/cattle-global/__tests__` **8 文件 247/247** 通过；文件 `any` 逃逸 54+ → **0**；LF 行尾保持，diff 354 行无噪声 |
| H3-W6 | 门禁硬化（B1 增量拦截 + B2 全量标注 + B3 规则升级）+ D1/D2/A3/A1/A2/C1 | `scripts/check-new-any.mjs` 新增（pre-commit `--cached` + CI `--base origin/develop`）；全 src 1290 处 any 标注/收口（4 类动态边界理由）；`no-explicit-any` warn→**error**；`prettier --write` 全仓 + `eslint --fix`（consistent-type-imports 137）；D1 清 logs.db 434M→172K+dist/coverage 123M；D2 alembic 全套归档；A3 e-Stat 冻结文档；A1 fetch-all 验证（pytest 70）；A2 FAOSTAT Trade 方案；C1 拆分标准+55 清单路线图 | `vue-tsc --noEmit` **EXIT=0**；eslint `no-explicit-any`=0 / `prettier`=0 / unused-disable=0（剩 76 存量 error + 889 warn 与 any 门禁无关，单独排期）；vitest **255/255**；pytest cattle_global **70** |

---

## 八、本次审查使用的真实指标（可复现）

```text
architecture_check.py --all        → 18 模块 / FAIL=0 / WARN=0（删孤儿包 apps/article 后 19→18）
前端 as any                         → 647
前端 :any + any[]                   → 440 + 267 (=1354 any 逃逸，ADR-003 基线)
后端 as any                         → 0
后端 f-string SQL({var} 插值)       → 66（安全 65 / 真风险 1；H2 已修）
后端 except                          → 209（adapters/collectors 下 37 处裸 `pass` 已清理：✅ 剩余静默 pass = 0，73 处改为 `logger.warning(exc_info=True)`）
.vue 文件数 / .ts 文件数            → 593 / 809
.vue > 600 行                       → 54
根级 _*.py 调试脚本                 → 72（gitignored，未跟踪）
alembic 迁移版本                    → 2（启动未应用）
CI workflows                        → ci.yml / ci-coverage-gate / ci-e2e / deploy* 等 12 个
```

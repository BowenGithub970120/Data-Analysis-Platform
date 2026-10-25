# 量化域演进设计（QUANT EVOLUTION，Q-P0 → Q-P4）

> 版本：v1.0 | 日期：2026-10-25 | 状态：Accepted（owner 2026-10-25 批准）上游文档：`deliverables/gstack/quant-architecture-review-2026-10-25.md`（审查报告，含全部证据链）决策记录：`docs/ADR/ADR-051~054` | 地图：`docs/architecture/quant-bc-map.md` 与项目 ROADMAP 的关系：Q-Px 是 quant 域子线，与项目 Px **并行不悖**，挂靠不另起。

---

## 0. 原则（从项目文化推导）

1. **可逆优先**：每期独立可回滚；物理拆 app 是低可逆动作，放最后。
2. **门禁即宪法**：architecture_gate / backend_gate / 契约测试是执法机器，新设计必须能被它们表达。
3. **SQLite 联邦不动**（ADR-034）：不引入新存储引擎；读优化用物化视图/缓存。
4. **业务阶段对齐边界**：域划分第一依据是研究员工作流（数据→因子→策略→回测→绩效→执行→盯盘）。
5. **单一字段单源、禁止臆造数据**：本线所有动作服从数据治理红线。

---

## 1. 总线（Q-P0 → Q-P4）

```
现在 ── Q-P0 清障 ──▶ Q-P1 地基 ──▶ Q-P2 收敛 ──▶ Q-P3 硬化 ──▶ Q-P4 按需毕业
      (≈2周)          (M1-3)        (M3-6)       (M6-12)       (M12-24)
     消双注册/审计     端口化/分层    单存储/删遗留   双引擎评估    热库/大山分级
```

**可扩展性判据**（以后新需求来了用它验收）：加一条新能力（新因子类型/新回测模式/新交易所）应该是"**加一个实现 + 注册一行**"，而不是"**改五个 app 的三个层**"。

---

## 2. Q-P0 — 清障（≈2 周，纯执行不引入新架构）

| # | 任务 | 决策依据 | 产出 | 验证 | 回滚 |
| --- | --- | --- | --- | --- | --- |
| Q0-1 | performance 双注册收口 | ADR-053 | 删 backtest mock performance_router（239 行）；manifest/registry/契约清单/契约测试同步 | `/api/v1/performance` 单注册；契约测试绿；verify_manifest diff=0 | git revert |
| Q0-2 | 回测双轨审计 | ADR-052 | `backend/scripts/audit_backtest_dual_track.py` + 审计报告 | 只读查询生产 unified.db；报告含两表行数/调用面/只写不读清单 | 纯只读 |
| Q0-3 | 路由悬空处置 | 审查报告 F4 | 删 advanced_router（670 行，前端零引用，能力经 backtrader_router 暴露）；删 node_registry_router（37 行，workflow_router 已服务 /nodes） | skip 清单与前端契约一致；contract-inventory 重生 | git revert |
| Q0-4 | 前端遗留收敛 | ADR-054 | 删 strategy-template（915 行）+ strategy-workbench 壳（796 行）；workflow/experiment 取消 isHide；i18n/API_PREFIX 同步 | 全仓零引用（已核）；vitest + vue-tsc 绿 | git revert |

**退出标准**：`/api/v1/performance` 单注册且无假数据端点；审计报告在手；skip 清单与前端契约一致；六道门禁 + 契约测试 + vue-tsc 全绿；git status 干净。

### Q-P0 执行清单（2026-10-25 批次，全部完成）

- [x] Q0-1a `router_registry.py`：`_DDD_ROUTER_MODULES` 移除 backtest performance_router 条目
- [x] Q0-1b 删除 `backend/src/apps/backtest/api/performance_router.py`（239 行假数据面）
- [x] Q0-1c `backtest/tests/test_api_contract.py`：删 `/api/v1/performance/summary` 信封断言，MIN_ROUTES 45→41（`test_api.py` 第二处基线同步）
- [x] Q0-3a 删除 `backend/src/apps/backtest/api/advanced_router.py`（670 行，前端零引用，能力经 backtrader_router 暴露）+ 清 `_SKIP_MODULES` 条目
- [x] Q0-3b 删除 `backend/src/apps/workflow/api/node_registry_router.py`（37 行，workflow_router 已服务 /nodes）+ 清 `_SKIP_MODULES` 条目
- [x] Q0-1d/Q0-3c `generate_app_manifest.py` 重生 app.yaml → `verify_manifest.py` diff=0 → `contract_inventory.py` 重生契约清单（另补回存量漏登记的 `system.api.jobs_router`）
- [x] Q0-4a `src/router/modules/quant-analysis.ts`：删 strategy-template / strategy-workbench 路由；workflow/experiment 去 isHide；更新头部注释
- [x] Q0-4b 删除 `src/views/quant-analysis/strategy-template/`（5 文件 915 行）与 `strategy-workbench/`（10 文件 796 行）
- [x] Q0-4c i18n（zh/en）删 `strategyTemplate`/`strategyWorkbench` 两键；`app.config.ts` 删 `API_PREFIX.BACKTEST_ADVANCED`（零消费者死配置）
- [x] Q0-2a 落 `backend/scripts/audit_backtest_dual_track.py` 并只读运行 → `deliverables/gstack/backtest-dual-track-audit-2026-10-25.md`（结论：B 轨 44 行全为测试夹具残留，ADR-052 默认方案强化）
- [x] 门禁：ruff check+format / db_layout / ddl_drift / architecture / backend rules / frontend / check-new-any / vue-tsc 全绿
- [x] 测试：backtest+performance+workflow+strategies 契约及 registry/manifest 测试 802 passed；vitest 全量与 HEAD 失败面逐项一致（65 failed 全存量，零回归）
- [x] 提交（项目铁律：备份 → patch → status-before → msg 文件 → commit -F → 收尾双核）

---

## 2.5 v2 复审修订（2026-10-25 晚，架构审计 v2）

> 依据：`deliverables/gstack/quant-architecture-audit-v2-2026-10-25.md`（Q-P0 后复审）｜ADR-055（workflow 装配契约）/ ADR-056（执行域资金安全基线，均 Proposed）

复审推翻了"Q-P0 收工即进入结构改造"的排序假设：**先问功能是不是真的在跑，再谈结构好不好**。新增四期热修，Q-P1 优先级重排。

| # | 动作 | 依据 | 规模 | 可回滚 |
| --- | --- | --- | --- | --- |
| **Q-P0.5** | **workflow 节点注册表装配修复**：`nodes/__init__.py` 显式导入全部节点模块（或修正 node_loader 指向真实目录，二选一）；加载器扫描为空必须 raise；契约测试加"节点数 ≥ 30"断言 | P0-1：生产端点返回 `data:[]`，41 节点/4,780 行不可达，4 个存量工作流卡死 | 1 文件 + 1 测试 | 是 |
| **Q-P0.6** | **执行域资金安全基线**：实盘显式 opt-in + 风控接入下单路径（BLOCK 级） + 限额必填（fail-closed） + 下单幂等 + 失败改 5xx + 报价失败拒单 + live_trading 补 mock 测试 | P0-2：风控 0 引用、默认实盘、无上限、无幂等、失败 200+code:1 | 中（破坏性变更，需 owner 决策） | 需设计 |
| **Q-P0.7** | **mock 行情显式化**：多标的回测接真实行情或响应加 `data_source=mock` 红标；删/改 `command_handlers` 的臆造回测与空实现优化 | P0-3 / P0-4 | 小-中 | 是 |
| **Q-P0.8** | **默认值不再伪装测量值**：dashboard 聚合失败改 `data_unavailable` 显式态；因子批量扫描失败时 `error` 正确置位（不再 `error:None`） | P0-4 / P0-5 | 小 | 是 |

**Q-P1 优先级重排**（原顺序 = 结构优先，新顺序 = 可信度优先）：

1. ⬆️ **54 处 async 端点内同步阻塞收敛**（workflow_service 16 / exchange_service 6 / experiment_service 7 等，无一线程池包装）
2. ⬆️ **关键 composable 补行为测试**（70 个 composable 零覆盖，先补 10 个核心路径）
3. ⬆️ **口径统一**：`formatPercent` 11 处收敛为 1（**`AccountPanel.vue:204` 不乘 100 的量纲冲突必须先修**）、IC 分级 2 套合并
4. ➡️ backtest 三子域重组（原 Q1-1，**降级**——结构问题后置）
5. ➡️ `shared/ports/` 三协议端口化（原 Q1-2，不变）
6. ➡️ 前端分层统一（原 Q1-3，quant-strategy 的 `@/logic` 旁路破口 + barrel + quant-shared 拆分）
7. ➡️ BC 地图进门禁（原 Q1-4，不变）
8. ⬇️ >500 行文件拆分（原 Q1-5，**降级**——全口径 27 个，口径含 `components/quant-analysis`）

---

## 3. Q-P1 — 可逆性地基（M1-3）

| # | 任务 | 说明 | 退出判据 |
| --- | --- | --- | --- |
| Q1-1 | backtest 内部子域重组 | execution/experiment/analytics 三包 + 内部依赖规则 + docstring 契约；纯搬移 + import 改写，行为零变化 | 契约测试绿；巨文件计数不增 |
| Q1-2 | 引擎/数据端口化 | `shared/ports/` 三协议（Quote/FactorEngine/BacktestEngine）；backtest→backtrader_engine 30 处 import 收敛经 adapter；workflow 节点与 backtest 取数改经 QuotePort | 新 Port 有契约测试；跨 app import 面（除 ALLOWLIST）零新增 |
| Q1-3 | 前端分层统一（ADR-054-2） | quant-shared 拆 4 store（各带测试）；repository 补齐/豁免二选一；api barrel 按上下文重组；3 store 补测试 | 9/9 store 经 repository；vitest 覆盖新 store |
| Q1-4 | BC 地图进门禁 | architecture_gate 增加地图漂移 WARN（不阻断）；地图纳入 quarterly review | WARN 可观测；存量 64 条 ALLOWLIST 只减不增 |
| Q1-5 | >500 行文件第一批 | 19 个超标文件拆 8-10 个（backtest-hub/factor 优先） | frontend_gate 基线更新，趋势向下 |

---

## 4. Q-P2 — 收敛（M3-6）

| # | 任务 | 说明 | 前置 |
| --- | --- | --- | --- |
| Q2-1 | 回测单写路径（ADR-052） | 以 Q0-2 审计结论执行：双写对拍 → 切读 → 停旧写 → 删旧路径；`db_snapshot --tag pre-converge-backtest` 备份先行 | Q0-2 审计报告；七步对拍协议 |
| Q2-2 | 前端遗留删除 | paper-trade/live-trading 能力核对后删；e2e + 权限配置同批 | trading 三 Tab 能力覆盖核对 |
| Q2-3 | strategy-workbench 决策落地 | ADR-054 推荐（取消 isHide + 删壳）已在 Q-P0 执行；本项仅留记录 | — |
| Q2-4 | 读模型试点（挂项目 P2） | dashboard/performance 物化视图，读脱离写者；P95 前后对比报告 | Q2-1 单一写路径 |

---

## 5. Q-P3 — 模块硬化（M6-12，为加人铺路）

| # | 任务 | 说明 |
| --- | --- | --- |
| Q3-1 | 因子双引擎统一评估 | 对拍脚本：IC/分层两引擎偏差分布；<1% 持续一季度 → 启动统一，否则继续双轨并记录（盯条件不赌时间，ADR-009） |
| Q3-2 | quant 全链路契约 | 补 Port 层契约 + backtrader_engine 引擎级契约（无路由面，用引擎 API 测试） |
| Q3-3 | CODEOWNERS + 端到端拥有验证 | 按 app 分 owner；模拟第二人端到端改一个 app 不碰他人库（项目 P3 判据） |

## 6. Q-P4 — 数据毕业与大山治理（按需，M12-24）

| # | 任务 | 触发条件 |
| --- | --- | --- |
| Q4-1 | 热库判定 | 仅当 Q2-4 读试点 + 压测显示 backtest_history 真撞单写者天花板 → 迁 Postgres 热层；否则保持纯 SQLite |
| Q4-2 | vendored 分级 | backtrader 121 策略按运行记录分热/温/冷；冷策略移出加载扫描路径（不删） |
| Q4-3 | beef 域独立评估 | 加人后评估（与 crawler 域同构） |

---

## 7. 风险与明确不做的事

### 7.1 主要风险

| 风险 | 概率 | 影响 | 缓解 |
| --- | --- | --- | --- |
| Q2-1 回测存储收敛丢历史数据 | 中 | 高 | 备份先行 + 双写对拍 + 七步协议；每步可回滚 |
| Q0-1 删端点有未发现消费方 | 低 | 中 | 删除前全仓 grep（路由/测试/文档/前端）零消费方，已实证 |
| ADR-051 地图过期成新装饰文档 | 高 | 中 | quarterly review + 跨 app 改动提交清单 + 门禁 WARN（Q1-4） |
| 前端删除影响未发现引用（e2e/权限/埋点） | 中 | 低 | 删除前三件套 grep + 同批更新（本轮实证零影响） |

### 7.2 Non-Goals（本线明确不做）

- ❌ 拆微服务 / 上消息队列代替单体（ADR-002 继续有效）
- ❌ 引入新存储引擎（除 Q4-1 实测撞天花板后的热库，且 opt-in）
- ❌ 重命名 URL 前缀 / 大规模重定向
- ❌ 现在统一因子双引擎（盯 ADR-009 数据化退出条件）
- ❌ 推 git 远端（保持空 remote，备份是唯一兜底）
- ❌ 现在拆 experiment / beef 为独立 app（留 Q-P3/P4 评估）

---

## 8. 附：Q-P0 执行记录（2026-10-25）

### 8.1 改动清单（本批提交）

| 面 | 文件 | 动作 |
| --- | --- | --- |
| 后端删除 | `backtest/api/performance_router.py`（239 行） | 删——四端点全硬编码假数据，前端零调用；`POST /attribution` 与 performance app 真实路由碰撞且按字母序**假数据胜出**（影子覆盖） |
| 后端删除 | `backtest/api/advanced_router.py`（670 行） | 删——WIP 未注册（`/api/v1/backtest-advanced`），前端 `advanced.ts` 实际打 `API_PREFIX.BACKTRADER`，能力已由 backtrader_router 暴露 |
| 后端删除 | `workflow/api/node_registry_router.py`（37 行） | 删——`workflow_router.py:83-89` 已服务同款 `/nodes`，纯重复模块（ADR-032 当年"保持 SKIP"的维持态终结） |
| 后端修改 | `bootstrap/router_registry.py` | 三张表各清一条（2 skip + 1 DDD 模块） |
| 后端修改 | `backtest/tests/test_api_contract.py`、`backtest/tests/test_api.py` | 删 mock 信封断言；两处 MIN_ROUTES 45→41（契约测试正确捕获路由下降） |
| 前端删除 | `views/quant-analysis/strategy-template/`（5 文件 915 行） | 删——能力已被 `strategy/TemplatesTab` + `constants/templates/` 吸收 |
| 前端删除 | `views/quant-analysis/strategy-workbench/`（10 文件 796 行） | 删——空壳（`goToWorkflow/goToExperiment` 跳回旧路由），"替代"未发生 |
| 前端修改 | `router/modules/quant-analysis.ts` | 删 2 路由；workflow/experiment 去 isHide（ADR-054 决策 b）；头部注释改遗留处置记录 |
| 前端修改 | `locales/langs/{zh,en}.json`、`config/app.config.ts` | 删 2 i18n 键；删 `API_PREFIX.BACKTEST_ADVANCED` 死配置 |
| 生成物 | `backtest/app.yaml`、`workflow/app.yaml`、`docs/contract-inventory.md` | 脚本重生；契约清单另补回存量漏登记的 `system.api.jobs_router`（26→27 apps 漂移一并修正） |
| 新工具 | `backend/scripts/audit_backtest_dual_track.py` | 只读双轨审计（可重复运行） |

### 8.2 验证输出（本批实测）

- `verify_manifest.py`：三方 diff = 0 ✅
- 装配探针：backtest 路由 45→41、GET 18→16、performance 路径归零；`performance_router` 仅剩 performance app 一次注册 ✅
- 后端测试：802 passed；2 个**存量红**（`system.api.health` 导入链缺 `backup_probe` + `TestHealthRouter`，均 dced6cc1 误删所致，干净 HEAD 复证）
- 前端：vue-tsc exit 0；vitest 全量 32 文件/65 测试 failed——与干净 HEAD **逐项一致**（零回归）
- 门禁：ruff check/format、db_layout、ddl_drift、architecture、backend rules、frontend、check-new-any、vue-tsc 全绿

### 8.3 本批发现并修复的存量破损（超出 Q-P0 原范围，不修则提交被钩子拦截）

| 存量问题 | 根因 | 修复 |
| --- | --- | --- |
| `db_layout_check.py` / `scan_db_catalog.py` 失踪，package.json + pre-commit 仍引用 → 钩子第 3 步必红 | `dced6cc1`（archive backup mechanisms）误删两个数据治理门禁脚本（非备份工具） | 从 `dced6cc1^` 恢复，实测通过（catalog 零漂移） |
| `backend_gate` GiantFile 新增 1（`shared/core/alphalens_engine.py:888` 不在基线） | `a1f1533c` 把该文件从 backtest 迁至 shared/core 未同步 `gate_baseline.json` 路径（该提交"门禁全绿"的宣称对 GiantFile 规则不成立） | 基线条目旧路径→新路径（44→44，计数不变，非新增违规） |
| `ruff format --check backend/` 8 个文件漂移 → 钩子 ruff 步骤必红 | 存量格式漂移（HEAD 复证 8 个） | 用项目自带 ruff format 修复（60 insertions/25 deletions，纯格式） |

### 8.4 遗留事项（移交后续期）

- `TestHealthRouter` / `system.api.health` 的 `backup_probe` 导入链修复（Q-P1 或独立小修：health 端点改容错或补模块）
- vitest 65 个存量失败测试（auth/system/market/beef/cattle-global/ui 域，与本线无关）
- `db_snapshot.py`（带 tag 备份工具）随 dced6cc1 归档至桌面——Q2-1"备份先行"需先确认等效机制（桌面归档或重写）
- 后端 `strategy_template_router` + 前端 `strategy-templates.ts` 客户端成为孤儿面（ADR-054-4，Q-P1 连同契约基线一并评估）

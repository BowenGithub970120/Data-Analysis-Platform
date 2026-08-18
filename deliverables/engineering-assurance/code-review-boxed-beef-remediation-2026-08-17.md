# AMS LMR Boxed Beef 审查发现 — 修复修订报告（Remediation Addendum）

**日期**：2026-08-17 **工作流**：工作流 1（全面代码审查）· 修订 / 收口 **参与成员**：Cody（代码审查师）/ Archi（系统架构师）/ Tessa（测试专家）/ Docu（技术文档师）原始评估；主理人（甄宇航）汇编并牵头修复与验证

> 本文件是 `code-review-boxed-beef-2026-08-17.md` 的收口附录，逐条标注原报告 14 条审查发现的处理结果（已修复 / 延期），并记录验证证据。

---

## 📌 TL;DR（执行摘要）

- **整体结论：🟢 通过（原 🟡 有条件通过已收敛）**——14 条发现中 12 条已代码级修复并验证，2 条 🟡 中危架构债（#8 / #10 维表化）延期至下一迭代，**当前不影响数据正确性**，仅影响按 `quality_grade` 细过滤的精度与 `section_name` 大小写健壮性。
- **修复后剩余严重度分布**：🔴严重 0 / 🟠高 0 / 🟡中 2（均延期）/ 🟢低 0。
- **验证证据**：15 个新增后端单测 `15 passed`（route 矩阵 / 未来日期护栏 / UNIQUE 迁移 / 浮点 / grade 推导 / 幂等）；前端 `vue-tsc --noEmit` EXIT=0；后端 API 模块 import OK（routes = `/cattle-prices` `/boxed-beef` `/boxed-beef-cuts`）。
- **仍需人类动作**：项目无热加载，后端改动需重启 `start_simple.py`、前端改动需重启 vite dev 才能生效；浏览器翻页 / 真实 total 需人工点验。

---

## 🎯 核心结论卡片

| 项目       | 内容                                      |
| ---------- | ----------------------------------------- |
| 整体评级   | 🟢 通过（原 🟡 已收敛）                   |
| 阻塞项数量 | 0                                         |
| 关键行动项 | 2 条延期（#8 / #10 维表化）+ 重启进程生效 |
| 建议下一步 | 上线前重启前后端点验；排期 #8/#10 维表化  |

---

## 🔍 14 条审查发现 — 修复状态总表

| 原# | 严重度 | 发现摘要 | 状态 | 修复落点 / 说明 |
| --- | --- | --- | --- | --- |
| 1 | 🟠高 | 前端契约错误被静默吞成 `[]`（UI 误显"暂无数据"） | ✅ 已修复 | `src/api/market/cattle-global.ts` 新增 `unwrapList<T>()`（`:922`）；三个 `getAmsLmr*` 改走 `res.data.items ?? []`；`!res.success` 时 `console.warn` 不再静默成空。`usa-extended-aggregator.ts` 三处 `allSettled` 补 `rejected` 分支 `console.warn`。 |
| 2 | 🟠高 | `/boxed-beef-cuts` 无分页（全量 10,832 行往返） | ✅ 已修复 | `api/ams_lmr.py` 新增 `_paginate()`（`:62`）与 `_ALLOWED_FILTER_COLS` 白名单（`:30`）；三个端点新增 `page`/`page_size` Query，返回 `{items, total, page, page_size}`，`page_size=0` 向后兼容全量。 |
| 3 | 🟠高 | 明细 tab 把 10,832 行静默 `slice` 到 300 | ✅ 已修复（上轮） | `AmsLmrSection.vue` 三 tab 改真实 `el-pagination`（pageSize 默认 100，可选 50/200/500），本轮已确认落地、type-check 通过。 |
| 4 | 🟡中 | cuts `UNIQUE` 不含 `quality_grade`，[8] 段同描述不同等级被静默丢行 | ✅ 已修复 | DDL `UNIQUE(report_date, section_name, cut_description, quality_grade)`（`:140`）；新增 `_migrate_cuts_unique()`（`:162`，RENAME→CREATE→INSERT OR IGNORE SELECT→DROP，仅拷纯数据列让 DEFAULT 生效，幂等）；`fetch_ams_lmr` 建表序列后调用（`:238`）。 |
| 5 | 🟡中 | 明细行路由 cuts 失败 → 两表都不落库静默丢失 | ✅ 已修复 | `usda_ams_lmr.py:401-413`：明细行 `_insert_boxed_beef_cut` 返回 False 时回退 `_insert_boxed_beef`，两者皆败才 `logger.debug` 记日志。 |
| 6 | 🟡中 | cuts 增量 `last_date` 语义错位（共享汇总表跳过阈值） | ✅ 已修复 | `usda_ams_lmr.py:376-382`：当 `table=="ams_lmr_boxed_beef"` 时额外取 `ams_lmr_boxed_beef_cuts` 的 last_date 取更早者。 |
| 7 | 🟡中 | `total_pounds` 用 `_safe_int` 遇浮点串（"12345.5"）静默变 0 | ✅ 已修复 | `usda_ams_lmr.py:711`：`_safe_float` + `int(round(...))` 替换。 |
| 8 | 🟡中 | cuts `quality_grade` 仅由段名子串推导，[8]→"Choice/Select" 过滤漏行 | ⏸ 延期 | **仅文档注明过滤语义**（`NAMING_CONVENTION.md`），未做维表化。根因是 `section_name` 自由文本 + 段名更名会静默致 grade 错/空。属下一迭代维表化范畴（与 #10 同源）。当前不影响落库正确性，仅影响按单等级的细过滤精度。 |
| 9 | 🟡中 | 双层解包契约潜伏雷（`createRawApi` 不解包 `data`） | ✅ 已修复 | 采用 `unwrapList<T>()` 集中解包（见 #1），消除 `getAmsLmr*` 与 `getCftcCot` 等 wrapper 端点处理不一致；约定固化进 `NAMING_CONVENTION.md`（"前端 API 约定"一节）。未大改其他端点，避免级联风险。 |
| 10 | 🟡中 | `section_name` 自由文本、SQLite 大小写敏感，更名会分裂分组 | ⏸ 延期 | 维表化（`ams_lmr_sections(section_name, quality_grade, sort_order)`）未做，仅文档标注。与 #8 同源，排期下一迭代。 |
| 11 | 🟢低 | `_build_where` 列名 f-string 插值缺白名单 | ✅ 已修复 | `_ALLOWED_FILTER_COLS`（`:30`）+ `_build_where` 列名白名单校验（`:54`），拒绝非白名单列。 |
| 12 | 🟢低 | `AmsLmrBoxedBeefCutRow` 与 `AmsLmrBoxedBeefCutPoint` 字段重复易漂移 | ✅ 已修复 | `cattle-global.ts:972`：`export type AmsLmrBoxedBeefCutRow = AmsLmrBoxedBeefCutPoint`（单一来源）。 |
| 13 | 🟢低 | 未来日期护栏 `return False` 无日志，丢弃不可见 | ✅ 已修复 | `usda_ams_lmr.py:691` 未来日期、`:698` 空 cut_description、`:702-705` 缺 weighted_average，均补 `logger.debug` 记录被拦原因。 |
| 14 | 🟢低 | cuts 端点返回未用的 `sections`/`section_names` 分组（冗余负载） | ✅ 已修复 | `api/ams_lmr.py` `get_boxed_beef_cuts` 删除未用分组，仅保留 `items`/`total`/`page`/`page_size`。 |

**汇总**：✅ 已修复 12 条（含上轮已修 #3）、⏸ 延期 2 条（#8 / #10，均为 ⟡ 中危架构/数据模型债、同源维表化）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | **重启前后端进程使改动生效**：后端 `start_simple.py 8002`、前端 vite dev；浏览器点验明细 tab 翻页、真实 `total`、错误分支 `console.warn` 可见。 | 主理人 / 运维 | P0 | 上线前 |
| 2 | 上线前人工复核：走查 `unwrapList` 解包 + 聚合器 rejected 日志是否暴露故障（而非"暂无数据"误判）。 | 前端负责人 | P0 | 上线前 |
| 3 | 排期 #8 / #10 维表化：建 `ams_lmr_sections` 维表，grade 由行内/维表解析而非段名子串，`section_name` 改为外键引用。 | 后端（Archi/Cody） | P1 | 下一迭代 |
| 4 | 真实服务端分页翻页（前端传参重构）评估：当前为"后端分页能力 + 真实 total + 前端 section 过滤下拉"折中方案（见 `AmsLmrSection.vue` 新增 `cutsSectionFilter`）。如需真·翻页可立项。 | 前端 + 架构 | P2 | 待定 |

---

## ⚠️ 待完善 / 已知局限

- **#8 / #10 维表化延期**：`quality_grade` 由段名子串推导、`section_name` 自由文本大小写敏感仍是真实脆弱点。USDA 已于 2025-12 迁移 slug/格式，段名更名会静默使 grade 为空或错、大小写差异分裂分组。当前不影响落库正确性，仅影响按单等级细过滤精度与未来分组健壮性，**需在下一迭代收敛**。
- **后端无热加载**：所有后端改动需重启 `start_simple.py` 才生效；本报告不替代人工复核与浏览器点验。
- **真·服务端分页翻页未实现**：采用"后端分页能力 + 真实 total + 前端 section 过滤下拉"折中（Tessa P0 可达性补充），前端仍走客户端分页逻辑。
- 仓库测试框架已接入（15 用例覆盖本次核心逻辑），但仅覆盖 AMS LMR cuts 解析/迁移/护栏/API 参数；其余改动（前端契约运行时、聚合器错误兜底）靠 type-check + 手动冒烟。

---

## 📚 数据来源 & 成员产出索引

- **Cody（代码审查师）原始产出**：12 条结构化发现（0🔴/3🟠/5🟡/4🟢）→ 见原报告。本轮由其发现的 #1/#2/#4/#5/#7/#11/#13/#14 已全部代码级修复。
- **Archi（架构师）原始产出**：双层解包契约核心风险（#9）→ `unwrapList<T>()` 收口；维表化建议（#8/#10）→ 延期标注。
- **Tessa（测试专家）原始产出**：测试缺口清单（P0×5 / P1×3）→ 新增 `backend/tests/test_ams_lmr_cuts.py`（15 用例）覆盖路由矩阵 / 未来日期护栏 / UNIQUE 迁移 / 浮点 / grade 推导 / 幂等。
- **Docu（技术文档师）原始产出**：API 文档草案 + 文档债（3 项）→ `NAMING_CONVENTION.md` 已补"前端 API 约定（createRawApi 响应解包）"与"AMS LMR 端点与两表职责"两节。
- **主理人（甄宇航）汇编与实施**：调度成员独立评估（原报告）→ 牵头本轮 12 条代码修复 + 15 单测 + 文档固化 + 验证（type-check 0 / 15 passed / API import OK）→ 本修订报告落盘。

---

> 本报告由工程保障团队 AI 协作生成，关键决策（尤其 #8/#10 维表化排期与重启生效）请由人类工程负责人复核。

# AMS LMR Boxed Beef 解析重写 + 明细切块扩展 + 前端契约修复 — 综合代码审查

**日期**：2026-08-17 **工作流**：工作流 1（全面代码审查） **参与成员**：Cody（代码审查师）/ Archi（系统架构师）/ Tessa（测试专家）/ Docu（技术文档师）

---

## 📌 TL;DR（执行摘要）

- 整体结论：**🟡 有条件通过**——无 🔴 阻断项，核心改动（双表拆分、字段归一化、契约 bug 修复）方向正确且已验证；但存在 3 项 🟠 高风险需在合并/上线前收敛。
- 严重度分布：🔴严重 0 项 / 🟠高 3 项 / 🟡中 7 项 / 🟢低 4 项。
- 阻塞 / 非阻塞：无阻塞；🟠 项建议先修后上线（其中"明细 tab 静默截断"已在本轮顺手修复）。
- 本轮已落地：前端三个 tab 的 `slice` 静默截断全部改为真实客户端分页（type-check 通过），明细 10,832 行现可翻页完整浏览。
- 最大遗留风险：**前端契约错误被静默吞掉**（后端 500 → `[]` → UI 显示"暂无数据"而非报错），以及后端 `/boxed-beef-cuts` 无分页（全量 10,832 行往返）。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                               |
| ---------- | ---------------------------------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过                                                                      |
| 阻塞项数量 | 0                                                                                  |
| 关键行动项 | 6 条（见下方行动清单）                                                             |
| 建议下一步 | 先修「错误静默」「后端分页」两项 🟠，补齐最小测试集与团队级 API 文档，再做常规合并 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🟠高 | 正确性/可观测 | `src/api/market/cattle-global.ts:927-932,991` | `!res.success \|\| !res.data → return []` 把后端异常静默成空数组；聚合器用 `allSettled` 且不记 rejected，失败不可见，UI 显示"暂无数据"而非报错。与 `getTableData`/`Secex`（抛错）行为不一致。 | 错误分支 `console.warn`/`throw`，或返回 `{data, error}`；聚合器补 rejected 日志，避免"无数据"误判。 | Cody #2 / Tessa P1 |
| 2 | 🟠高 | 性能 | `backend/.../api/ams_lmr.py:230-304` | `/boxed-beef-cuts` 无 `LIMIT`/分页，按日期过滤后仍可返回全部 10,832 行；此前前端仅取前 300。每次调用传全量，浪费带宽且只显部分。 | 加 `LIMIT`/`OFFSET` 分页，默认 cap（如 1000）并返回真实 `total`。 | Cody #1 |
| 3 | 🟠高 | 正确性/UX | `AmsLmrSection.vue`（原 `slice(0,300)`） | 明细切块 tab 把 10,832 行静默截断到 300 行渲染，且前端无 `section_name` 过滤 UI，单段 ~1,800 行仍 >300。绝大多数明细不可见。 **已在本轮修复为真实客户端分页**。 | 见行动项 #1（已实施）。长期建议后端分页 + 前端 section 过滤下拉。 | Cody #3 / Archi / Tessa P0 |
| 4 | 🟡中 | 正确性 | `usda_ams_lmr.py:139` | `UNIQUE(report_date, section_name, cut_description)` 不含 `quality_grade`；[8] Choice and Select Cuts 若同描述重复 → `INSERT OR IGNORE` 静默丢行。 | 评估并入 `quality_grade`/子标识，或先查重并记冲突日志。 | Cody #4 |
| 5 | 🟡中 | 正确性 | `usda_ams_lmr.py:572-591` | `_is_boxed_beef_detail` 仅靠字段存在性判定；带 `item_description` 但缺 `weighted_average` 的行被路由到 cuts 后返回 False，两表都不落库 → 静默丢失。 | 判定中加入 `weighted_average` 存在性，或 cuts 插入失败时回退 `_insert_boxed_beef`。 | Cody #5 |
| 6 | 🟡中 | 正确性 | `usda_ams_lmr.py:321-327` | 增量 `last_date` 仅取 `ams_lmr_boxed_beef`；cuts 共享同一跳过判定，初始回填失败的旧日期在增量运行永不再补（功能无害但语义错位）。 | 为 cuts 单独记录 last_date/爬取元，或 `full_refresh` 强制两表同步。 | Cody #6 / Tessa 附带 |
| 7 | 🟡中 | 正确性 | `usda_ams_lmr.py:636` | `total_pounds` 用 `_safe_int(...replace(",",""))`；若值为浮点串（"12345.5"）`_safe_int` 静默返回 0。 | 改用 `_safe_float` 后 `int(round(...))`。 | Cody #7 |
| 8 | 🟡中 | 正确性 | `usda_ams_lmr.py:638-646` + 端点 | cuts `quality_grade` 仅由段名子串推导，[8]→"Choice/Select"；按 `quality_grade="Choice"` 过滤会漏掉合并段的 Choice 切块。 | 评估 [8] 行内解析单等级，或文档注明过滤语义。 | Cody #8 / Archi |
| 9 | 🟡中 | 架构 | `src/api/market/cattle-global.ts` | 双层解包契约潜伏雷：`getAmsLmr*` 已返回解包数组，但 `getCftcCot`/`getColdStorage`/`getNassCropProgress` 仍返回 `ApiResponse` wrapper，聚合器处理不一致（本次 bug 根因）。 | 统一为单一列表契约：列表端点一律返回 domain 数组 + 共享 `unwrapList<T>()`（`res.data?.items ?? res.data?.data ?? []`）。 | Archi 核心风险 |
| 10 | 🟡中 | 数据模型 | `usda_ams_lmr.py` DDL | `section_name` 为自由文本 `TEXT`，SQLite 区分大小写，更名/大小写差异会分裂分组。 | 建 `ams_lmr_sections(section_name, quality_grade, sort_order)` 维表显式映射。 | Archi |
| 11 | 🟢低 | 安全 | `ams_lmr.py:50-52` | `_build_where` 列名 f-string 插值（未参数化）；当前键名硬编码安全，但缺白名单。 | 加列名白名单校验。 | Cody #9 |
| 12 | 🟢低 | 可维护 | `cattle-global.ts:951` vs `country.ts:694` | `AmsLmrBoxedBeefCutRow` 与 `AmsLmrBoxedBeefCutPoint` 字段重复，易漂移。 | 抽取共享类型作 single source。 | Cody #10 |
| 13 | 🟢低 | 可观测 | `usda_ams_lmr.py:619-625` | 未来日期护栏 `return False` 无日志，解析异常致未来日期时丢弃不可见。 | 丢弃时 `logger.debug` 记录被拦日期。 | Cody #11 |
| 14 | 🟢低 | 性能 | `ams_lmr.py:293-300` | cuts 端点返回 `sections`/`section_names`/`total` 前端未用（total 可达 10,832），浪费负载。 | 如不需要可移除或按需返回。 | Cody #12 |

---

## 🏗️ 架构影响评估（Archi）

### 关键决策记录（ADR 草案）

- **新表 splits 决策：合理，不并入原表。** `ams_lmr_boxed_beef` 是"周级 cutout 时间序列"（宽→长），`ams_lmr_boxed_beef_cuts` 是"事件级明细"（无价格列，用 `item_description`/`weighted_average`/`number_trades`/`total_pounds`）。粒度与列集完全不同，合并会污染按 `cutout_name` 建 series 的时间序列图。DDL 与 `UNIQUE(report_date, section_name, cut_description)` 设计正确。
- **前端契约双层隐患（核心风险）。** `createRawApi` 不解包 `data`，业务层须取 `.items`。聚合器对 `getAmsLmr*` 与 `getCftcCot/getColdStorage/getNassCropProgress` 处理不一致，正是此前"wrapper 当数组 `.map` → 静默失败、tab 空白"的根因。建议统一为 `unwrapList<T>()`。
- **`section_name` 应维表化**，质量等级由段名子串推导脆弱（USDA 已于 2025-12 迁移 slug/格式，段名更名会静默使 grade 为空或错）。
- **字段归一化一致但有跨模块偏差**：两 AMS LMR 端点均用 `avg_price_cwt`；而 MARS 同类端点仍用 `price_dollars_per_cwt`。建议团队选定规范名（倾向 `avg_price_cwt`）。
- **整体架构评级：🟡 可接受有改进点** —— 表拆分、字段归一化、bug 修复均正确；但双层解包契约、grade 推导脆弱、分页缺失需收敛。

---

## 🧪 测试覆盖评估（Tessa）

### 现有验证充分性

- 类型检查（`vue-tsc`）+ 后端冒烟 **不足以** 覆盖本次改动：类型检查只验证 TS 结构，抓不到运行时契约 bug（本次 `res.data.items` 正是类型过但运行时取错字段）；冒烟只验 happy path（10,832 行落库、端点可用），未覆盖解析路由、幂等、未来日期护栏、字段异常、API 参数校验、前端契约运行时、聚合器错误兜底。
- 仓库无单测/集成测试，所有新逻辑 0 覆盖率。

### 测试缺口（按优先级）

- **P0**：① 解析路由单测 `_is_boxed_beef_detail`（6 明细段 + 汇总段 + 3 边界）；② 未来日期护栏（today+30 返回 False、0 落库；today+7 内落库）；③ 幂等（full_refresh 连跑 2 次行数不变、无 IntegrityError）；④ 前端契约 mock（返回 wrapper → 断言取 `.items`，空 items → `[]`）；⑤ **明细 tab 数据可达性**（喂 10,832 条 → 修复前 `paginatedBoxedBeefCuts.length===300` 断言 FAIL，驱动修复；修复后翻页可完整到达）。
- **P1**：字段归一化（`total_pounds` "1,234"→1234、""→0、`"abc"`→0；price_range None→NULL）；聚合器错误兜底（后端 500 → 当前静默置 null，应暴露错误）；端点集成（`start>end`、非法 `section_name`、空区间 → total:0 或 400；补 LIMIT/OFFSET）。

### 整体测试就绪度

🟡 **基本可用，需补关键用例** —— happy path 已验证，但解析/幂等/护栏/契约运行时/错误兜底均 0 覆盖，且聚合器会静默吞故障。

---

## 📝 文档评估（Docu）

- **API 文档草案已就绪**（见下方"数据来源"索引），`GET /boxed-beef-cuts` 用途/参数/响应/示例齐全，可直接粘贴进团队文档。
- **两表职责对比**：`ams_lmr_boxed_beef`（周级汇总时间序列）vs `ams_lmr_boxed_beef_cuts`（事件级明细），`section_name` 6 类原文枚举：Choice Cuts / Select Cuts / Choice and Select Cuts / Ground Beef / Blended Ground Beef / Beef Trimmings。
- **文档债（3 项）**：① 缺团队级 API 文档；② `createRawApi` 不解包 data 的约定未固化进 `NAMING_CONVENTION.md`（已踩坑）；③ 新端点缺 Runbook（回填命令 `fetch_ams_lmr(full_refresh=True)`、回滚：清/重建 `ams_lmr_boxed_beef_cuts` 表）。
- **评级：🟡 可用待补**。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | **明细切块 tab 静默截断 → 真实客户端分页（已实施本轮）**：AmsLmrSection.vue 三个 tab 的 `slice` 改为 `el-pagination`（pageSize 默认 100，可选 50/200/500）。type-check 已通过，待后端重启后浏览器验证翻页。 | 前端 + 主理人 | P0（已修） | 已落地，本轮验证 |
| 2 | 前端契约错误静默：`cattle-global.ts:927-932,991` 失败分支改为 `console.warn`/`throw` 或返回 `{data,error}`，聚合器补 rejected 日志，避免"无数据"误判。 | 前端（Cody 发现） | P0 | 合并前 |
| 3 | 后端 `/boxed-beef-cuts` 加 `LIMIT`/`OFFSET` 分页（ams_lmr.py:230-304），默认 cap 并返回真实 `total`，避免全量 10,832 行往返。 | 后端（Cody 发现） | P0 | 合并前 |
| 4 | 解析健壮性：UNIQUE 并入 `quality_grade`（#4）、`_is_boxed_beef_detail` 加 `weighted_average` 存在性 + 回退（#5）、`total_pounds` 改用 `_safe_float`（#7）、grade 推导脆弱（#8）→ 避免静默丢行/精度丢失。 | 后端（Archi/Cody） | P1 | 下一迭代 |
| 5 | 统一列表契约：抽象 `unwrapList<T>()`，消除 `createRawApi` 双层解包歧义（#9）；`section_name` 维表化（#10）。 | 架构 + 前端 | P1 | 下一迭代 |
| 6 | 补最小测试集（Tessa 5 用例）：路由矩阵 / 未来日期护栏 / 幂等 / 前端契约 mock / 聚合器错误兜底 / cuts 分页可达性。 | QE（Tessa 建议） | P1 | 合并前或紧随 |
| 7 | 文档债：粘贴 API 文档草案、固化 `createRawApi` 约定进 `NAMING_CONVENTION.md`、补端点 Runbook（回填/回滚）。 | Docu | P2 | 两周内 |

---

## ⚠️ 待完善 / 已知局限

- 增量 `last_date` 仅取自汇总表，cuts 增量去重语义错位（功能无害但语义不准，见 #6）。
- 聚合器对 AMS LMR 三个 `get*` 失败一律静默置 null（可见性缺口，与 #2 同源）。
- `section_name` 自由文本大小写敏感，建议维表化（见 #10）。
- cuts 端点 `sections`/`section_names` 分组前端未用（冗余负载，见 #14）。
- 仓库无测试框架集成，仅类型检查 + 手动冒烟；本次无自动化回归保护。
- 后端改动需重启进程生效（项目无热加载）；本报告不替代人工复核。

---

## 📚 数据来源 & 成员产出索引

- **Cody（代码审查师）原始产出**：12 条结构化发现（0🔴/3🟠/5🟡/4🟢），含专项评估（路由稳健性、未来日期护栏、UNIQUE 冲突、错误静默、total_pounds 转换）。文件涉及 `usda_ams_lmr.py` / `ams_lmr.py` / `cattle-global.ts` / `AmsLmrSection.vue` / `country.ts`。
- **Archi（架构师）原始产出**：ADR 草案（双表拆分合理）、双层解包契约核心风险、`section_name` 维表化建议、字段归一化跨模块偏差、分页不一致、整体 🟡 评级。
- **Tessa（测试专家）原始产出**：验证充分性评估（类型检查+冒烟不足以覆盖）、测试缺口清单（P0×5 / P1×3）、最小测试集建议、切片截断缺陷增补（已并入 #3）、就绪度 🟡。
- **Docu（技术文档师）原始产出**：`/boxed-beef-cuts` API 文档草案（用途/参数/响应/示例 JSON）、两表职责对比、`section_name` 6 类枚举、3 项文档债、评级 🟡。
- **主理人（甄宇航）汇编与实施**：合并去重 14 条发现，排序严重度；本轮顺手修复 AmsLmrSection.vue 三 tab 静默截断为真实分页，并重跑 `vue-tsc --noEmit`（exit 0）。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

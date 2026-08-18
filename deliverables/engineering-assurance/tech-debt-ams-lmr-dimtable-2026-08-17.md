# AMS LMR Boxed Beef 明细切块 —— 维表化收口报告（#8 / #10 技术债收敛）

**日期**：2026-08-17 **工作流**：工作流 5（技术债评估）+ 工作流 2（系统设计）+ 工作流 1（代码审查）综合 **参与成员**：Archi（系统架构师）、Rex（SRE 工程师）、Cody（代码审查师）、Tessa（测试专家）、Docu（技术文档师）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：🟢 通过。此前正式审查报告中标注的两条 🟡 中危同源技术债（#8 `quality_grade` 段名子串推导脆弱、#10 `section_name` 自由文本大小写敏感）已通过引入 `ams_lmr_sections` 维度表 **彻底收敛**，并将约束层 UNIQUE 升级为含 `section_slug`（从根上根治）。
- **真实库已在线迁移**：`cattle_usa.db` 的 `ams_lmr_boxed_beef_cuts` 10,832 行零丢行、`null_slug=0`、UNIQUE 切到 V2、维度表 6 行、迁移幂等。
- **Cody 审查 9 项发现**：1 🟠 高（迁移崩溃恢复）已修（升级为 restore-then-drop 自愈守卫）、3 🟡 中（回归护栏 / curated 陷阱 / 性能短路）已修；其余 2 🟡 + 3 🟢 为非阻塞，纳入已知局限/技术债跟踪。
- **验证**：后端 29 个单测全绿（`15 原 + 10 维表化 + 4 崩溃自愈守卫`），前端 `vue-tsc --noEmit` 通过；`_migrate_cuts_dimension` 在副本与真实库均验证零丢行、幂等。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟢 通过（原 🟡 两条技术债已收敛） |
| 阻塞项数量 | 0 |
| 关键行动项 | 5 条（重启进程生效 + 上线前 pre-flight + 监控 needs_review + 跟踪 report_slug 既有债） |
| 建议下一步 | 上线前重启前后端进程点验；排期监控 `needs_review` 未知段 |

---

## 一、背景与目标（债务清单溯源）

正式审查报告 `code-review-boxed-beef-2026-08-17.md` 标记的 14 条发现中，2 条 🟡 中危、同源、被用户明确"排上"修复：

- **#8 quality_grade 段名子串推导脆弱**：`quality_grade` 在原插入路径用 `section_name.lower()` 做子串硬匹配（`"choice" in ... and "select" in ...`）。脆弱点：① USDA 若更名 section（去掉 choice/select 词），grade 会 **静默成空串**；② 推导逻辑散落在插入代码，无法集中维护/人工校准。
- **#10 section_name 自由文本大小写敏感**：`section_name` 直接存 API 返回自由文本。SQLite TEXT 比较大小写敏感，若 USDA 返回 `"Choice Cuts"` 与 `"choice cuts"`，会被存成两条、前端分组分裂、UNIQUE 不兜底去重。

目标：把"段名 → 展示名/等级"映射集中到维度表，用稳定大小写无关的 `section_slug` 作规范键，根治两处脆弱性；历史 10,832 行不丢、迁移幂等可回滚、前端/API 契约不断裂。

---

## 二、设计决策（Archi · ADR-001 摘要）

> 完整 ADR：`deliverables/ams_lmr_dimtable_migration_adr_001.md`

**选型对比**（最终采纳选项 C）：

- A 仅正则/枚举硬编码：只缓解 #8 表象，不解决 #10 → 否决。
- B 维度表 + 硬 FK：最规范但破坏现有 API/前端契约、迁移回滚更重，当前规模收益不足 → 否决。
- **C 维度表 + 反范式冗余 TEXT（采纳）**：`ams_lmr_sections` 为真相源；`cuts` 保留 `section_name`/`quality_grade` 作反范式冗余，**新增 `section_slug` 规范键（软引用，索引但不设硬 FK）**；UNIQUE 改为含 `section_slug`。

**关键设计点**：

- `derive_slug(raw)`：`strip → lower → 非字母数字连续段替换为单 "_" → 去首尾 "_"`，空结果兜底 `"__unspecified__"`。根治 #10 的大小写归一与去重。
- `_resolve_section(conn, raw)`：写入路径按 slug 查维度表得 `(display_name, quality_grade)`；未知段自动 upsert 并标 `needs_review=1`（不再静默成空）→ 根治 #8。
- `_SECTION_CACHE` 模块级缓存，`fetch_ams_lmr` 启动时 `_load_section_cache` 加载；upsert 时同步刷新缓存。
- **加固/可选小节**：RENAME 模式下建议迁移脚本用 `BEGIN IMMEDIATE ... COMMIT` 串行化写事务（已被遗漏时的兜底）；与 runbook 1.3 一致，幂等 ≠ 并发安全，暂停采集护栏仍为权威前置。

---

## 三、实现改动清单

**`backend/src/apps/crawler/cattle_global/infrastructure/adapters/usda_ams_lmr.py`**

- 新增 `_LMR_SECTIONS_DDL`（维度表）、`_LMR_BOXED_BEEF_CUTS_DDL_V2`（UNIQUE 含 `section_slug`）。
- 新增函数群：`derive_slug` / `_heuristic_grade` / `_SECTION_CACHE`+`_load_section_cache` / `_resolve_section` / `_CURATED_SECTIONS` / `_cuts_has_column` / `_cuts_has_slug_unique` / `_assert_slug_injective` / `_seed_sections`（增强）/ `_normalize_cuts_rows` / `_migrate_cuts_dimension`。
- `fetch_ams_lmr`：`_migrate_cuts_unique` 之后挂 `_migrate_cuts_dimension` + `_load_section_cache`。
- `_insert_boxed_beef_cut`：子串推导替换为 `_resolve_section`，INSERT 写入 `section_slug` + 维度表 `display_name`/`quality_grade`；并加 `_cuts_has_column` 缺列护栏（缺失显式告警跳过，不静默失败）。
- 崩溃自愈守卫：新增共享 `_heal_crashed_rename` + `_table_exists` helper（restore-then-drop 三分支：救回唯一副本 / 清残留 / 未知态 fail-loud），挂在两个迁移函数开头、幂等守卫之前，取代裸 `DROP TABLE IF EXISTS _cuts_old`（避免 RENAME 后崩溃时销毁唯一副本）。
- 性能短路：`_assert_slug_injective` 仅在"尚未切到 V2"时执行（已 V2 后不再每次 fetch 全表 DISTINCT 扫描）。

**`backend/src/apps/crawler/cattle_global/api/ams_lmr.py`**

- `_ALLOWED_FILTER_COLS` 新增 `section_slug`（白名单）。
- `get_boxed_beef_cuts` 新增 `section_slug` Query 参数，`SELECT` 与返回 payload 增加 `section_slug` 字段（稳定键过滤能力，不影响现有 `section_name` 过滤）。

---

## 四、迁移与验证

- **迁移安全前提已核查**：真实库 6 段无空值、`distinct_raw=6 == distinct_lower=6`（无大小写变体碰撞）、撞 UNIQUE 预检 `collision_rows=0`。
- **真实库已迁移**：`total=10832`（零丢行）、`null_slug=0`、`dim=6`、UNIQUE 切 V2、grade 分布与迁移前一致、幂等重跑安全。
- **副本库对账**：RENAME→重建→DROP + 归一在亚秒级完成（WAL 下读不阻塞）。
- **Iron rule 备份**：迁移前已 `cp cattle_usa.db cattle_usa.db.pre-dim-20260817`。

---

## 五、Cody 代码审查发现与处理

审查结论：**可合并**，无安全类阻塞项。共 9 项：

| # | 严重度 | 问题 | 处理 |
| --- | --- | --- | --- |
| 1 | 🟠高 | 迁移 RENAME→CREATE 间崩溃遗留 `_cuts_old`，重跑因 PRAGMA 守卫识别不了半完成态而整段失败 | ✅ 已修：升级为 `_heal_crashed_rename` restore-then-drop 自愈守卫（救回唯一副本 / 清残留 / 未知态 fail-loud），禁用裸 DROP；补 4 个自愈用例覆盖 |
| 2 | 🟡中 | `_insert_boxed_beef_cut` 强依赖 section_slug 列，旧库/独立调用被外层 except 静默吞掉明细 | ✅ 已修：插入前 `_cuts_has_column` 校验，缺失显式告警并返回 False |
| 3 | 🟡中 | `_CURATED_SECTIONS` 非运行时真相源，已自动创建的 needs_review=1 行无法被后续 curated 扩展修正 | ✅ 已修：`_seed_sections` 非空时 UPDATE 命中 curated 的待审行 |
| 4 | 🟡中 | 每次 fetch 都跑 `_assert_slug_injective` 全表扫描 | ✅ 已修：移入 `if not _cuts_has_slug_unique` 块内，已 V2 后短路 |
| 5 | 🟡中 | `_migrate_cuts_unique`（既有 #4）拷贝 SELECT 遗漏 `report_slug`，新行回落默认 'LM_CT106'（真实应为 '2461'） | ⏸ 延后：既有技术债，非本 PR 引入，记入跟踪 |
| 6 | 🟢低 | `_build_where` 白名单跨表复用 + 非白名单列静默 skip | ⏸ 延后：当前调用方无越表，按表拆分属优化 |
| 7 | 🟢低 | V1 DDL 易误用 | ⏸ 延后：加注释成本极低，可后续补 |
| 8 | 🟢低 | `_resolve_section` 未知段 upsert 提交失败被吞，未持久化段仅进程内有效 | ⏸ 接受：无刷屏、不写错误 grade，符合设计 |
| 9 | 🟢低 | `_load_section_cache` 每次 fetch 全表扫（仅 ~6 行，非 10832） | ⏸ 接受：6 行扫描开销可忽略，过度缓存反而引跨连接状态污染（已踩坑并修正） |

> 注：修复 #2/#3/#4 过程中曾引入 `_CUTS_SCHEMA_V2` 全局缓存，导致测试跨连接状态污染（3 个用例失败）；随即回退为直接 `_cuts_has_column` 调用，25 个单测全绿。后续 Cody 与 Archi 将 🟠 修复语义最终锁定为「restore-then-drop 自愈守卫」（禁用裸 DROP）——已由主理人落地为 `_heal_crashed_rename` 共享 helper + 4 个自愈用例，29 例全绿。合并结论：**可合并**（🟠 已合入前落地），待 Cody 最终 patch review。

---

## 六、Tessa 测试结论

`backend/tests/test_ams_lmr_cuts.py` 由 15 例扩至 **29 例**，**全部通过**（退出码 0）：

- 新增覆盖（维表化 10 例）：`derive_slug` 单元（大小写归一/特殊字符/空兜底）、`_resolve_section` 已知段与未知段 upsert+`needs_review=1`、`_migrate_cuts_dimension` 端到端（零丢行/无空 slug/UNIQUE 变 V2/维度表行数/幂等）、`_insert_boxed_beef_cut` 新路径（V2 写入 `choice_cuts`/`Choice`）。
- 新增覆盖（崩溃自愈 4 例）：`_heal_crashed_rename` 在 `_migrate_cuts_unique` / `_migrate_cuts_dimension` 两处的「RENAME 后崩溃救回唯一副本」「两者皆存清残留」「双缺失 fail-loud」。
- 运行命令：`python -m pytest backend/tests/test_ams_lmr_cuts.py -o addopts="" -q`。

---

## 七、Docu 文档索引

- `backend/src/apps/crawler/cattle_global/infrastructure/NAMING_CONVENTION.md`：新增「AMS LMR section 维度表（维表化，修复 #8 / #10）」章节（约 1900 字符），含维度表职责、slug 派生、grade 新推导、cuts 表变更、迁移说明、API 变更、已知局限，并与上节交叉链接（前端 `section_name` 过滤/分组零改动已注明）。
- `deliverables/ams_lmr_dimtable_migration_adr_001.md`：Archi ADR-001 权威文件（含加固/可选小节）。
- `deliverables/ams_lmr_dimtable_migration_ops_plan.md`：Rex 迁移可运维性评估 + Go/No-Go 上线/回滚/对账清单（含 pre-flight 一键脚本）。

---

## 八、Rex 上线 / 回滚清单摘要

> 完整版：`deliverables/ams_lmr_dimtable_migration_ops_plan.md`

- **翻车三红线**：① 大小写归一撞 UNIQUE（已 pre-flight 校验，当前真实库 0 碰撞）；② 与增量采集并发（RENAME 模式必加"暂停 ams_lmr 调度 + 禁手动 fetch"硬护栏）；③ 代码改了没重启致新行 `section_slug` 为 NULL（代码改动 + 重启须与迁移同步上线）。
- **Go/No-Go**：备份成功 + 行数已记 + 无采集 + 撞键预检空 + 降级就位 → 执行。
- **迁移中**：采集暂停窗口内走自愈路径（触发一次 `fetch_ams_lmr`）；行数对账 == 基线；UNIQUE 零撞键；每阶段日志。
- **迁移后**：重启 `start_simple.py`（无热加载必须手动重启）；grade/section 分布前后对比；前端「明细切块」tab 分组/筛选/翻页点验；恢复采集并 24h 复跑对账。
- **回滚**：首选整体恢复（停采集 → 备份覆盖 → 重启）；库内不留可逆快照（RENAME 模式已 DROP `_cuts_old`）。
- **监控**：维度表为空/`needs_review=1` 告警（未知段需人工校准）；slug 空率突增提示降级路径被触发。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 重启后端 `start_simple.py 8002` + vite dev（项目无热加载，改动须重启才生效） | 运维/你 | P0 | 上线前 |
| 2 | 浏览器点验：明细 tab 翻页、`total`、`section_name` 分组/下拉、grade 筛选、控制台 `unwrapList` 告警可见性 | 你 | P0 | 重启后 |
| 3 | 监控 `ams_lmr_sections.needs_review`：USDA 若新增 section 会自动 upsert 待审，需人工校准 grade/display | 运维 | P1 | 持续 |
| 4 | 跟踪既有技术债：`_migrate_cuts_unique` 遗漏 `report_slug`（#4 引入，非本 PR），如 cuts 的 report_slug 参与下游则单列修复 | 主理人 | P2 | 下个迭代 |
| 5 | （可选）将 `_build_where` 白名单按表拆分，避免越表 `no such column` | 主理人 | P3 | 按需 |

---

## ⚠️ 待完善 / 已知局限

- **反范式传播**：改维度表 `quality_grade`/`display_name` 后，历史 10,832 行不会自动更新（写入时快照）。需重跑 `_normalize_cuts_rows`（幂等）传播；文档已注明。
- **新增 USDA 段**：依赖 `_CURATED_SECTIONS` 扩展或 upsert + 人工校准 `needs_review`；slug 碰撞（两个不同段 → 同 slug）由 `_assert_slug_injective` 在迁移前置检测并中止。
- **RENAME 模式取舍**：Archi 采纳 RENAME（runbook 1.1 推荐 ADD COLUMN 更稳，但 RENAME 已验证且护栏就位）；保持现状，不回退。
- **report_slug 既有债**：见行动项 #4，非本 PR 阻塞。

---

## 📚 数据来源 & 成员产出索引

- Archi（系统架构师）原始产出：`deliverables/ams_lmr_dimtable_migration_adr_001.md`（ADR-001 + 加固小节）
- Rex（SRE 工程师）原始产出：`deliverables/ams_lmr_dimtable_migration_ops_plan.md`（可运维性评估 + Go/No-Go + 回滚 + 对账 + pre-flight）
- Cody（代码审查师）原始产出：内部审查报告（9 项发现，见本文第五节）
- Tessa（测试专家）原始产出：`backend/tests/test_ams_lmr_cuts.py`（29 例，全绿）
- Docu（技术文档师）原始产出：`backend/.../NAMING_CONVENTION.md` 新增「AMS LMR section 维度表」章节
- 实现代码：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/usda_ams_lmr.py`、`backend/src/apps/crawler/cattle_global/api/ams_lmr.py`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

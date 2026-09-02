# 陈旧数据源根因修复 · 工程保障闭环报告

**日期**：2026-08-31 **工作流**：综合（工作流 1 代码审查 + 架构决策 + 测试验证 + 文档） **参与成员**：Cody（代码审查师）、Archi（架构师）、Tessa（测试专家）、Docu（技术文档师）

---

## 📌 TL;DR（执行摘要）

- 新鲜度扫描暴露的 8 张"真实陈旧"表，逐源连通性验证 + 代码审查后确认：**3 个是代码 bug / 可修项，5 个是上游客观滞后（非代码）**。
- 本轮已落地并验证 **3 项代码修复**（FAOSTAT 解析上限截断、Eurostat completed 永久冻结、euro_milk 停更白名单豁免），其余上游滞后项不改代码、随上游自然补齐。
- 严重度分布：🔴严重 0 项 / 🟠高 1 项（FAO 上游宕机阻断，已修解析上限，待上游恢复重跑）/ 🟡中 0 项 / 🟢低 0 项
- 阻塞 / 非阻塞：唯一硬阻塞 = FAO 上游宕机（外部故障，非本仓库代码），其余全通。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                            |
| ---------- | --------------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（代码缺陷已清零，剩 1 项外部上游阻断）            |
| 阻塞项数量 | 1（FAOSTAT 主 API 宕机，代码侧已修，仅待上游恢复重跑）          |
| 关键行动项 | 3 条（见行动清单）                                              |
| 建议下一步 | 监控 FAOSTAT 恢复后跑一次 `run_faostat_trade_sync` 补齐 2024→今 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🟠高 | 正确性 | faostat_adapter.py:41 | `_YEAR_MAX = 2024` 硬编码，解析循环只读 ≤2024 年，即使上游 ZIP 刷新也**静默截断在 2024** | 改为 `datetime.now().year`（动态上限） | Cody |
| 2 | 🟠高 | 正确性 | eurostat_agri.py:430 | `_slice_done` 一旦某数据集 `completed=1` 后续增量**永久跳过**，与"数据应始终可重新抓取"ADR 相悖，会冻结迟发/停更后恢复的序列 | 加 `ttl_days=30`，超期允许重抓 | Cody |
| 3 | 🟡中 | 可维护性 | freshness_scan.py:118 | `europe.euro_milk_price` 上游确认停更至 2024，freshness 仍报 CRIT 误报 | 入 `WHITELIST_TABLES` 豁免（标注"上游停更"） | Cody/Archi |
| 4 | 🟢低 | 一致性 | faostat_adapter.py:401 | 返回键为 `rows`/`skipped_no_m49`，与项目约定 `inserted`/`skipped` 不一致（历史遗留，非本次引入） | 未来统一改名（清理项，不在本轮） | Docu |

## 🏗️ 架构影响评估（ADR）

- **ADR-010（pasture_soil_moisture）**：实测适配器已是 `MAX(year)` 增量游标，非硬编码；2026 缺失系 NASA POWER 返回 422（上游未发布），**非代码缺陷**，随上游自然补齐，本轮不动。
- **ADR-011（euro_milk_price）**：Eurostat `agr_r_milkpr` curl 探测最新期 = 2024（无 2025/2026），确为上游停更；走监控层白名单豁免，保留可见性+倒退检测；上游恢复出新行后移除白名单即自动复参与 CRIT。
- **ADR-012（faostat_trade）**：`_YEAR_MAX` 改动态后治本；上游恢复后按缺失年窗增量重跑 `run_faostat_trade_sync(years=(1961, datetime.now().year), force_download=True)`，幂等 upsert；该入口当前 orphaned（无调度），恢复后需手动触发或接回 `FAOCollector`/`fetch_all`。

## 🧪 测试覆盖评估

- 新增 `test_stale_source_fixes.py`：**5 passed**（`_YEAR_MAX` 动态断言 + `_slice_done` 4 case：近期完成跳过 / 过期重抓 / 未完重抓 / NULL 安全降级）。
- `test_data_integrity.py`：**18 passed**（含 `FRESHNESS_WHITELIST` 已同步 `europe.euro_milk_price`，消除 CI 误报隐患）。
- `test_uk_collector_regression.py`：**17 passed**（Tessa 报告）。
- 集成层（FAOSTAT 实际重解析到 2026 / Eurostat 30 天后实际重抓 / freshness 真实库降级）因上游/网络限制未在本环境跑通，需在可达环境冒烟。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | FAOSTAT 主 API 恢复后，跑 `run_faostat_trade_sync(db_path, years=(1961, datetime.now().year), force_download=True)` 补齐 `faostat_trade`（2024→今）；并将该入口接回 `FAOCollector`/`fetch_all` 防再次 orphaned | 运维/主理人 | P0 | 上游恢复后即时 |
| 2 | 监控 `europe.euro_milk_price`：Eurostat 恢复 2025+ 后，从 `freshness_scan.py` WHITELIST_TABLES 删除该条目，重跑扫描确认回到 CRIT 巡检 | 运维 | P1 | 上游恢复后 |
| 3 | 未来重构统一 `faostat_adapter` 返回键名（`rows`/`skipped_no_m49` → `inserted`/`skipped`）以贴合项目约定 | 代码 | P2 | 下个清理窗口 |
| 4 | 已知非代码滞后（随上游自然补齐，无需动作）：`pasture_soil_moisture`(NASA 未发布2026)、`australia`×3(ABS 月滞后)、`uk`×2(UK gov 滞后) | — | 观察 | — |

---

## ⚠️ 待完善 / 已知局限

- FAO 上游（`fenixservices.fao.org` 超时、`bulks` 403）截至本报告仍宕机，属外部故障；代码侧 `_YEAR_MAX` 已修，恢复后即可拉全量。
- `faostat_trade` 入口仍 orphaned，无自动调度，依赖手动/恢复探测触发。
- 集成冒烟（真实重解析/真实 freshness 降级）需在上游可达环境补做。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：三处根因审查（faostat 硬编码 2024 / eurostat completed 冻结 / euro_milk 上游停更），精确行号与修复建议。
- Archi（架构师）原始产出：ADR-010/011/012（pasture 增量游标 / euro_milk 白名单豁免 / faostat 恢复后增量重跑）。
- Tessa（测试专家）原始产出：回归验证报告——38 项测试全过、三修复 PASS、建议补单测+同步测试侧白名单。
- Docu（技术文档师）原始产出：`docs/runbook_stale_sources_2026-08-31.md`（重跑 SOP / 移除白名单 / TTL 机制 / 残留风险）。
- 主理人实测证据：NASA POWER 2026→422（上游未发布）、Eurostat agr_r_milkpr→最新 2024、FAOSTAT API→HTTP 000、FAOCollector 连通性抓取 0 行。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

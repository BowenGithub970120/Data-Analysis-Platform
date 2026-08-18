# cattle-global 假数据彻底清理 & India 死代码移除报告

**日期**：2026-08-17 **工作流**：数据清洗 / 技术债清理（去假数据 + 去死代码） **参与成员**：主理人甄宇航直接执行数据清理与删除；本报告为清理动作归集（未启用子团队，因属确定性删除/复核动作，无独立专业评审需求）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 本次对 cattle-global 板块做**端到端**假数据清理：拔除了全部假数据生成源 `seed_new_collectors.py` 与 India 死代码，板块内已无任何 `random.Random(42)` 合成数据残留（含其注释）。
- India（`cattle_india.db` 本就不存在）相关代码/文档/注释已**全量移除**；通用国家标签 `IN: '印度'`（PSD/宏观真实数据用）保留，因其不依赖 `cattle_india.db`。
- 补真尝试：AMS LMR 活牛价表成功补入 **80,903 行真实数据**；`boxed_beef` 与 `imf_weo` 因上游/解析问题暂为空（**诚实空缺，非假**）。
- 严重度分布：🔴严重 0 / 🟠高 0 / 🟡中 2（boxed_beef 解析缺陷、imf_weo 403）/ 🟢低 0
- 阻塞项：2（需后续适配器开发 / 替代源）

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                   |
| ---------- | ---------------------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（假数据已清，2 张表待补真）                              |
| 阻塞项数量 | 2                                                                      |
| 关键行动项 | 3 条                                                                   |
| 建议下一步 | 修复 boxed_beef 解析分支 / 为 imf_weo 找替代源 / 本地肉眼复核 4 国 tab |

---

## 一、假数据清理（端到端，含注释）

### 1.1 数据源根因已拔除

- **删除 `scripts/seed_new_collectors.py`**（备份至 `data/cattle_global/_backups_india_cleanup_2026-08-17/seed_new_collectors.py.bak`）。
- 该脚本是板块内**全部** `random.Random(42)` 合成数据的唯一种子源，文档字符串明写"写入合理基准占位数据"，含假数据注释与 India 种子定义。删除即端到端清除其代码与注释，杜绝未来误跑重新引入假数据。

### 1.2 三张种子假表此前已清空（本次复核确认）

| 表 | 清前 | 清后 | 说明 |
| --- | --- | --- | --- |
| `cattle_japan.db`.`japan_imports` | 106 | **10** | 删 96 种子行，留 10 行真实 Comtrade（2024） |
| `cattle_global.db`.`imf_weo` | 480 | **0** | 全表种子假（本次待补真） |
| `cattle_usa.db`.`ams_lmr_boxed_beef` | 1152 | **0** | 全表种子假（本次待补真） |

> 5 国（墨/巴/南非/韩）屠宰/存栏/产量 + 日本 e-Stat 已于前序步骤替换为 FAOSTAT/e-Stat 真实数据，本次复扫确认 16 个国家级 DB 内无 `2026-07-22` 种子时间戳残留。

---

## 二、India（cattle_india.db）死代码移除

`cattle_india.db` 在 seed 时因库不存在被跳过，印度本就无数据。端到端删除所有相关项：

| 删除项 | 类型 | 备份 |
| --- | --- | --- |
| `scripts/seed_new_collectors.py` 中 india 种子定义（`india_exports` / `india_production`） | 代码 | 随脚本整体备份 |
| `backend/htmlcov/z_bf66aa962b098aaa_india_collector_py.html` | 过时覆盖率产物（源 `india_collector.py` 早已不存在） | 移至备份目录 |
| `deliverables/engineering-assurance/india-estat-next-steps-2026-07-30.md` | 过时规划文档 | 备份 |
| `scan_databases.py` / `scan_databases_v2.py` 中 `cattle_india.db` 路径行 | 调试脚本引用 | 直接删行（工具保留） |
| `backend/docs/runbooks/cattle-global-db-recovery.md` 中 `cattle_india.db` 行 | 恢复 runbook | 直接删行 |

**保留（非 India-tab 相关，不依赖 `cattle_india.db`）**：前端 `IN: '印度'` 通用国家标签（`global-target-countries.ts` / `macro-aggregator.ts` / `australia-labels.ts`）——这些用于 USDA FAS PS&D、宏观聚合、Comtrade 伙伴国等**真实数据**场景，删除会破坏合法功能，故保留。

**验证**：源码（`.py`/`.ts`/`.vue`）与真实文档已无任何 `cattle_india` / `seed_new_collectors` 引用（仅 `.workbuddy/memory/` 历史日志保留，作为工作记录不改）。

---

## 三、补真结果（用户批准）

| 表 | 结果 | 说明 |
| --- | --- | --- |
| `cattle_usa.db`.`ams_lmr_cattle_prices` | ✅ **80,903 行真实**（2019-08-05 ~ 2026-08-14） | USDA AMS LMR API 可达，成功补入 |
| `cattle_usa.db`.`ams_lmr_boxed_beef` | ⚠️ 0 行 | API 返回 200 + 3.3MB 真实数据，但 adapter 解析分支结构错配：`_insert_boxed_beef` 强制要求 `cutout_name` 字段，真实响应无此字段（用 `primal_desc`/`item_description`/`trim_description` 等）→ 全行 `ValueError`，需重写解析分支 |
| `cattle_global.db`.`imf_weo` | ⚠️ 0 行 | IMF WEO 旧端点 **403 Access Denied**，上游被挡，需替代源/新端点 |

> 两张空表为**诚实空缺**（adapter 不写假兜底），不构成假数据。

### boxed_beef 真实响应结构（供后续修复参考）

返回 12 个 section，每个含 `results` 数组，典型字段：

- `Weekly Composite Primal Values`：`primal_desc`, `choice_600_900`, `select_600_750` …
- `Weekly Summary Cutout Values`：`choice_load`, `select_load`, `trim_load`, `total_load` …
- `Choice Cuts` / `Select Cuts`：`item_description`, `number_trades`, `total_pounds`, `weighted_average` …
- `Beef Trimmings` / `Ground Beef` / `Blended Ground Beef`：`trim_description`, `weighted_average` …

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 重写 `usda_ams_lmr.py` 的 boxed_beef 解析分支：用 `primal_desc`/`item_description`/`trim_description` 映射 `cutout_name`，选取各 section 价格/load 字段落库（需先确认保留哪些维度） | 后端 | P1 | 待用户确认后 |
| 2 | 为 `imf_weo` 寻找替代数据源或新端点（旧 `WEODataService.aspx` 403） | 后端 | P2 | 待排期 |
| 3 | 本地 `pnpm dev` 打开墨/巴/南非/韩 4 国 tab 肉眼复核真实数据展示 | 前端/用户 | P1 | 建议本周 |
| 4 | （已完成）清理临时脚本 `_backfill_real.py` | — | — | 已完成 |

---

## ⚠️ 待完善 / 已知局限

- **boxed_beef / imf_weo 暂为空**：非假数据，但无真实数据可展示，相关 UI 图表为空。
- **韩国价格/等级折线为空**：FAOSTAT 无韩牛 `price_krw_per_kg`/`grade`（原值系假，已诚实留空）。
- **贸易表历史年（2018–2023）空缺**：Comtrade 免费预览源客观无法覆盖，仅 2024 年有真实数据。
- **印度 tab 无数据**：India 在 PSD/宏观中仍为合法目标国（真实数据路径），但 cattle-global 的印度屠宰/存栏 tab 因无源而无数据——与本次删除的 `cattle_india.db` 假数据无关。

---

## 📚 数据来源 & 成员产出索引

- 主理人（甄宇航）直接执行：DB 清理、文件删除、补真脚本编写与运行、JSON 结构分析。
- 备份目录：
  - `data/cattle_global/_backups_india_cleanup_2026-08-17/`（seed 脚本、india 规划文档、htmlcov 产物）
  - `data/cattle_global/_backups_fake_residual_2026-08-17/`（3 张种子假表清理备份）
  - `data/cattle_global/_backups_faostat_2026-08-17/`（FAOSTAT 接入备份）
- 真实数据源：FAOSTAT QCL bulk CSV（5 国）、USDA AMS LMR API（活牛价）、Comtrade（贸易）、IMF WEO（待替代）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

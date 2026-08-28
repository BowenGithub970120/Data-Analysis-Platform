# 4 国落地表治理误报核查与修正（ADR-003 合规）

**日期**：2026-08-28 **工作流**：技术债评估（治理脚本过时断言修正） **参与成员**：工程督导 Zhen（主理人，直接执行审计与修正；本环境 `code-reviewer`/`architect` 子代理不可用）

---

## 📌 TL;DR（执行摘要）

- 治理脚本 `check_cattle_governance.py` 原有 **8 个 FAIL**（4 国 Comtrade 快照表 `korea_imports/mexico_exports/paraguay_exports/south_africa_exports` + 4 国 FAOSTAT 替代表 `korea_hanwoo/mexico_slaughter/paraguay_slaughter/south_africa_slaughter`）经全仓引用核查 + DB 实测，确认为**过时误报**。
- 这 8 张表是 2026-08-28 四国适配器重构后 **KREI / SENASICA / SENACSA / DAFF 真实本土源 + UN Comtrade 投影的落地表**，被 `korea_krei.py`、`mexico_senasica.py`、`paraguay_senacsa.py`、`south_africa_daff.py` 真实写入，被 `trade_router.py` 直接 serving，被 `test_data_integrity.py` 断言"存在且 rows>0"。它们**不是孤儿表、不是快照残留**。
- **处置决策：修正治理脚本逻辑（翻转误报），绝不 DROP 这些表**——直接删除会毁掉真实 4 国数据并打断采集器 / API / 测试，属灾难性误操作。
- 验证：治理脚本 **33 通过 / 0 失败**（原 21 通过 / 8 失败）；`test_data_integrity` 无新增失败（4 国表断言本就要求存在且已填充，已通过）。
- 阻塞：无。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟢 通过（误报已修正，真实数据零损失） |
| 阻塞项数量 | 0 |
| 关键行动项 | 2 条（见行动清单 #2/#3） |
| 建议下一步 | 提交修正；另核 `source_catalog` 对 slaughter 表的"种子"标注是否同为过时；freshness 滞后另行处理 |

---

## 🔍 技术债清单（按优先级）

| # | 债务 | 影响 | 根因 | 处置 | 来源 |
| --- | --- | --- | --- | --- | --- |
| 1 | 治理脚本检查 7/10 断言过时，误报 8 张表"应删除" | 误导 CI / 人工核查去删真实 4 国数据 | 断言写在"4 国改用本土源 + Comtrade 投影"重构（2026-08-28）之前，脚本未随架构同步更新 | 翻转逻辑：由"不得存在→FAIL"改为"必须存在且已填充真实数据→OK"；FAOSTAT 替代表严禁出现在 `cattle_fao.db` 的断言保留 | 督导（实测 + 代码核查） |

---

## 🧪 核查证据

**全仓引用（确认非孤儿）**

- `infrastructure/adapters/korea_krei.py`：`CREATE TABLE korea_hanwoo / korea_imports`，写入 KREI 真实韩牛/进口数据（含 `FAOCollector 写入 cattle_fao.db（korea_hanwoo/korea_inventory 已迁移）` 注释，确认已由 FAOSTAT 迁移至 KREI）。
- `infrastructure/adapters/mexico_senasica.py` / `paraguay_senacsa.py` / `south_africa_daff.py`：分别 `CREATE TABLE` 并写入 `mexico_slaughter/mexico_exports`、`paraguay_slaughter/paraguay_exports`、`south_africa_slaughter/south_africa_exports`。
- `infrastructure/shared/comtrade_exports.py:204`：`_ALLOWED_TABLES = frozenset({"mexico_exports","paraguay_exports","south_africa_exports"})` —— 即 Comtrade 投影的**目标落地表**（非快照残留）。
- `infrastructure/collectors/{korea,mexico,paraguay,south_africa}_collector.py`：`_TABLES` 均指向上述 8 张。
- `api/trade_router.py`：直接 serving `korea_imports / mexico_exports / paraguay_exports / south_africa_exports`。
- `tests/test_data_integrity.py:143-150,389-400`：断言这 8 张表**存在且 rows>0**（与"应删除"的治理断言直接矛盾，证明测试侧认知已更新）。

**DB 实测（`data/cattle_global/`，行数饱满、最大日期真实）** | 表 | 行数 | MAX(date) | | --- | --- | --- | | cattle_korea.db.korea_hanwoo | 96 | 2025-12-01 | | cattle_korea.db.korea_imports | 105 | 2025-12-01 | | cattle_mexico.db.mexico_slaughter | 96 | 2025-12-01 | | cattle_mexico.db.mexico_exports | 69 | 2025-01-01（年度粒度，正常） | | cattle_paraguay.db.paraguay_slaughter | 96 | 2025-12-01 | | cattle_paraguay.db.paraguay_exports | 451 | 2025-01-01 | | cattle_south_africa.db.south_africa_slaughter | 96 | 2025-12-01 | | cattle_south_africa.db.south_africa_exports | 672 | 2025-01-01 |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | ✅ 修正 `scripts/check_cattle_governance.py` 检查 7（4 国贸易落地表）与检查 10（4 国本土源落地表）逻辑：由"不得存在→FAIL"改为"必须存在且已填充真实数据→OK"；保留 `cattle_fao.db` 不得含 4 国 FAOSTAT 替代表断言 | 督导 | P0 | 已完成，待提交 |
| 2 | 核实 `source_catalog.py:97/125/130` 对 `mexico/paraguay/south_africa_slaughter` 的"占位/种子数据，待真实抓取（非真实源）"标注是否同为过时（适配器已真实抓取 SENASICA/SENACSA/DAFF，则更正标注） | 督导 | P2 | 后续 |
| 3 | `test_freshness_per_threshold` 真实数据新鲜度滞后（多表 MAX(refdate) 落后超阈值）为采集器未近期运行导致，与本议题无关；建议跑 collectors 刷新或重评阈值，勿为过关放宽阈值掩盖真实滞后 | 督导 | P2 | 后续 |

---

## ⚠️ 待完善 / 已知局限

- **未删除任何表**（保护真实 4 国数据，符合 ADR-003"只留真实原始数据"）。
- `source_catalog` 对 3 张 slaughter 表的"种子/占位"标注与适配器实际行为（真实抓取）可能冲突，且 `mexico_slaughter` 等表无 `source` 列可溯源；该标注大概率与本次治理误报同源（重构后未同步），需单独核查更正（行动 #2）。
- 4 国 exports 表为**年度粒度**（MAX=2025-01），slaughter 为月度（MAX=2025-12），属正常采集粒度，非数据丢失（与"回退 11 个月"同类，系上游粒度降级）。
- 治理脚本另存 `data/cattle_global/` 与 `data/app/` 双副本；本次仅校验/依赖 `data/cattle_global/` 权威副本，双副本一致性未纳入本次范围。

---

## 📚 数据来源 & 成员产出索引

- 数据库实测：`data/cattle_global/cattle_{korea,mexico,paraguay,south_africa}.db`（8 表行数/日期，见上表）
- 代码核查：`backend/src/apps/crawler/cattle_global/infrastructure/{adapters,collectors,shared,repositories,source_catalog}.py`、`api/trade_router.py`、`scripts/check_cattle_governance.py`、`tests/test_data_integrity.py`
- 治理脚本修正前后：21 通过/8 失败 → **33 通过/0 失败**
- `code-reviewer` / `architect` 子代理：本环境不可用，未产出独立报告，修正由督导直接完成并汇编。

---

> 本报告由工程保障团队 AI 协作生成，关键决策（不删真实表、翻转治理断言）请由人类工程负责人复核。

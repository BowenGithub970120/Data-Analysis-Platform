# MAGyP 命名空间数据源纯度验证报告

**日期**：2026-08-01 **工作流**：工作流 1（综合代码审查）· 数据源纯度专项 **参与成员**：Cody（代码审查师）、Tessa（测试专家）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：MAGyP 命名空间当前无第三方源（USDA / StatsCan / MLA / CEPEA / FRED 等）混入。代码层已彻底移除跨源拼凑逻辑，live 主库两张对比表正确冻结于 2025-12，4 张活跃表仅含 MAGyP 官方西语列。
- **严重度分布**：🔴严重 0 项 / 🟠高 0 项 / 🟡中 4 项 / 🟢低 1 项
- **阻塞 / 非阻塞**：**非阻塞**。数据纯度本身已达标（用户核心关切已消除）；待办均为防御性加固（CI 静默 skip、备份库防误还原、活跃表刷新职责澄清）。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟢 通过（纯度达标，附 🟡 防御性加固建议） |
| 阻塞项数量 | 0 |
| 关键行动项 | 6 条 |
| 建议下一步 | 冻结测试拆为独立 CI stage（绕开整仓收集中断）；落地 P0/P1 测试加固（Tessa 已给出可落地代码）；处理备份库防误还原 |

---

## 🔍 审查发现（按严重度排序）

### 一、核心确认（无混入证据，来自 Cody 实际 grep + SQL）

| # | 严重度 | 类别 | 文件:行 / 证据 | 问题描述 | 结论 |
| --- | --- | --- | --- | --- | --- |
| 1 | 🟢通过 | 代码 | argentina_magyp.py:271-294 | `update_comparison_tables()` 已是 no-op，仅 log + return frozen，不打开 DB、不写任何行 | 跨源拼凑逻辑已彻底移除 |
| 2 | 🟢通过 | 代码 | argentina_magyp.py:84-105 | 两对比表 `skip_auto_fetch=True` 且 `url=""`；`:183-185` fetch 循环显式 `continue` 跳过 | 两表永不被写入 |
| 3 | 🟢通过 | 代码 | 全仓 grep `update_arg_comparison` | 0 命中（仅 `htmlcov/`、`coverage.json` 产物残留）；旧脚本 `scripts/update_arg_comparison.py` 确已删除 | 无残留引用 |
| 4 | 🟢通过 | 数据库 | 主库 `data/cattle_global/cattle_argentina.db` | `magyp_mercosur_price` / `magyp_international_price` 各 132 行，`MAX(period)=2025-12`，`COUNT(period>='2026-01')=0` | 两对比表正确冻结 |
| 5 | 🟢通过 | 数据库 | 同上，4 张活跃表 | `industry_indicators`(437,2026-05) / `cattle_price`(89,2026-05) / `cattle_slaughter`(86,2026-05) / `monthly_summary`(126,2026-06)；扫描 usda/statscan/mla/cepea/fred/fao 列名 → NONE | 纯 MAGyP 官方西语列 |
| 6 | 🟢通过 | 代码 | data_cleaner.py / cattle_feature_bridge.py / scripts | USDA/StatCan/MLA/FAO 清洗规则仅作用于 `source_db="usa"/"canada"/...`，绝不触及 magyp\_\*；特征桥/图表脚本仅只读 | 无第三方写入路径 |

### 二、🟡 中风险项（防御性，非纯度缺陷）

| # | 严重度 | 类别 | 位置 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 7 | 🟡中 | 运维风险 | `data/cattle_global/backup_pre_revert_20260730/` | 备份库仍含治理前 2026 污染快照（如备份 `cattle_argentina.db` 的 `magyp_mercosur_price` MAX=2026-06，6 行≥2026-01）。非 live，但误操作还原会重新引入污染 | 标记"已废弃/禁止还原"，或从备份中剔除 magyp 对比表 2026 行 | Cody |
| 8 | 🟡中 | 测试缺口(P0) | `test_magyp_comparison_frozen.py` + 整仓收集 | **主导风险：冻结测试在默认 `pytest backend/tests` 收集中根本不会执行**——收集阶段被 2 个无关导入错误（见项 11）`Interrupted: 2 errors` 中断，连带冻结测试一并中止；即使有真实 DB 也跑不到。次要风险：无真实 DB 时 `pytest.skip` 静默跳过 | 冻结测试必须作为**独立 CI stage**运行（`pytest backend/tests/test_magyp_comparison_frozen.py -p no:cacheprovider`），不可并入默认收集；并固定 `CATTLE_ARGENTINA_DB` 指向主库，避免 skip | Tessa / Cody |
| 9 | 🟡中 | 刷新职责 | argentina_magyp.py:84-105 | 4 张活跃表中仅 `industry_indicators` 有真实 URL 并被 fetch 写入；`cattle_price/slaughter/monthly_summary` `skip_auto_fetch=True`+`url=""`，当前靠历史加载支撑"持续更新"声明 | 明确三表刷新职责（补回 fetch 路径 or 接受快照态并文档化） | Cody |
| 11 | 🟡中 | 测试债(CI阻断) | `test_src_apps_boost.py:91`（另一处已修复，见修复落地记录） | 默认收集 `Interrupted` 错误由 2 处降至 **1 处**：①`test_alpha_factors_boost.py:29` 从 `factor_metadata` 误导入 `ALPHA101_METADATA/ALPHA191_METADATA` —— **已于 2026-08-01 按修复A落地**（改从 `alpha_factors.metadata` 导入，93 passed）；②`test_src_apps_boost.py:91` 从已删除的 `src.apps.scheduler` 导入（模块已不存在），**待决** | ②`src.apps.scheduler` 已不存在，需决策该测试去留（quarantine/删除或恢复模块） | Cody |

### 三、🟢 低风险项

| # | 严重度 | 类别 | 位置 | 问题描述 | 来源 |
| --- | --- | --- | --- | --- | --- |
| 10 | 🟢低 | 产物残留 | `htmlcov/`、`coverage.json`、`**/__pycache__/test_update_arg_comparison.*.pyc` | 残留旧版 `from update_arg_comparison import run_update` 片段与死 .pyc，非运行代码，无运行影响 | Cody / Tessa |

---

## 🏗️ 架构影响评估

不适用。本次为数据源纯度确认，未涉及架构层调整。ADR-002（MAGyP 对比表数据归属与冻结）已于 2026-08-01 落地，本次验证确认其不变式在代码层与数据层均已生效。

---

## 🧪 测试覆盖评估（来自 Tessa）

**结论：冻结测试当前有效，但作为纯度回归防护网不完整。**

- ✅ 实测 `pytest backend/tests/test_magyp_comparison_frozen.py -v -o addopts=""` → **1 passed**（非 skip），真实连接主库并断言通过。
- ✅ **Mutation 验证**：注入 2026-01/2026-03 行后重跑 → **FAILED**（报错 `magyp_mercosur_price max period = 2026-01, expected frozen at 2025-12`），证明非真空通过、能抓住续更/注入回归。
- ⚠️ **Skip 验证**：移走真实 DB 后重跑 → **1 skipped**，暴露 P0（CI 零保护）。
- ⚠️ **整仓收集中断**：`pytest backend/tests` 因 `test_alpha_factors_boost.py`（`ImportError: ALPHA101_METADATA`）与 `test_src_apps_boost.py`（`ModuleNotFoundError: src.apps.scheduler`）2 个无关模块报错而 `Interrupted: 2 errors`，冻结测试在默认收集中不会被执行。

**测试缺口（按优先级）：**

- P0：无 DB 时静默 SKIP（CI 零保护）
- P1a：缺 `update_comparison_tables()` 行为 no-op 单元测试（仅数据态，无行为态）
- P1b：缺 4 张活跃表"未被误冻结"守护测试
- P2：整仓 pytest 2 个无关模块报错阻断收集；死 .pyc 待清理

**Tessa 已给出可落地补充测试代码（4 项）**，覆盖 no-op 行为、活跃表前进、CI 严格化、import 冒烟，详见成员产出索引。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 冻结测试拆为独立 CI stage（`pytest backend/tests/test_magyp_comparison_frozen.py -p no:cacheprovider`），固定 `CATTLE_ARGENTINA_DB` 指向主库，绕开整仓收集中断 | Tessa / Cody | P0 | 本周 |
| 2 | 补充 `test_update_comparison_tables_writes_no_rows`（no-op 行为测试） | Tessa | P1 | 本周 |
| 3 | 补充 `test_active_tables_advance_past_freeze`（4 张活跃表未被误冻结守护） | Tessa | P1 | 本周 |
| 4 | 整仓 pytest 报错修复：`test_alpha_factors_boost.py` 修复A已落地（93 passed）+ 死 .pyc 已清理；`test_src_apps_boost.py`（scheduler）待用户决策；冻结测试仍须独立 CI stage 运行 | Cody / Tessa | P1 | ✅ 部分完成 |
| 5 | 备份库 `backup_pre_revert_20260730/` 加"已废弃/禁止还原"标识，或剔除 magyp 对比表 2026 行 | Cody / SRE | 🟡中 | 下周 |
| 6 | 明确 `magyp_cattle_price/slaughter/monthly_summary` 三表刷新职责（补 fetch 或文档化快照态） | Archi / 用户决策 | 🟡中 | 待定 |

---

## 🔧 修复落地记录（2026-08-01，用户批准修复A + 清理死 pyc）

- **修复A 已落地**：`backend/tests/test_alpha_factors_boost.py:29-35` 拆导入——`ALPHA101_METADATA`/`ALPHA191_METADATA` 改从 `...alpha_factors.metadata` 导入，`ALL_FACTORS_METADATA`/`get_factor_info`/`list_all_factors` 仍从 `factor_metadata` 导入。验证 `pytest backend/tests/test_alpha_factors_boost.py -o addopts=""` → **93 passed**，无 ImportError。
- **死字节码已清理**：`backend/tests/__pycache__/test_update_arg_comparison.*.pyc`、`scripts/__pycache__/update_arg_comparison.*.pyc` 已删除（删除前 Glob 确认源 .py 全仓不存在）。
- **冻结测试不受影响**：`pytest backend/tests/test_magyp_comparison_frozen.py -o addopts=""` → **1 passed**。
- **默认收集错误由 2 处降为 1 处**：仅剩 `test_src_apps_boost.py`（scheduler，待用户决策），按指示未改动、未提交 git。
- 结论不变：冻结测试仍须以**独立 CI stage** 运行（或默认套件加 `--continue-on-collection-errors`），并固定 `CATTLE_ARGENTINA_DB`，确保结果不被残留收集错误掩盖。

---

## ⚠️ 待完善 / 已知局限

- 备份库仍含治理前 2026 污染快照（非 live，但需防误还原）。
- 3 张活跃表当前靠历史加载支撑"持续更新"声明，非代码主动续更。
- 覆盖率产物（`htmlcov/`、`coverage.json`）残留旧片段，无运行影响，下次清理可删。
- 本次验证基于当前 live 主库快照；若未来有人重新启用续更或注入数据，需依赖行动 1-4 的加固测试才能被 CI 拦截。

---

## 📚 数据来源 & 成员产出索引

- **Cody（代码审查师）原始产出**：
  - 代码层：grep `update_arg_comparison` 0 命中；读取 `argentina_magyp.py`(:47/:74-83/:84-105/:183-185/:271-294)、`argentina_collector.py`(:74-77/:96-110)、`data_cleaner.py`(:699-704)、`cattle_feature_bridge.py`(:91-116)、`scripts/collect_mag_full.py`、`scripts/generate_cattle_charts.py`，确认无第三方写入路径。
  - 数据库层：实跑 SQL 于 `data/cattle_global/cattle_argentina.db`，确认两对比表 132 行 / MAX 2025-12 / 0 行≥2026-01；4 活跃表纯 MAGyP 列。
  - **补充（CI 收集中断根因）**：实测 `pytest backend/tests` 在收集阶段即 `Interrupted: 2 errors`，冻结测试被连带跳过；定位两报错根因——`test_alpha_factors_boost.py:29`（从已重构的 `factor_metadata` 误导入 `ALPHA101_METADATA`，符号已移至 `metadata/__init__.py:6-7`）、`test_src_apps_boost.py:91`（导入已删除的 `src.apps.scheduler`）；并确认死 `.pyc` 残留（`backend/tests/__pycache__/test_update_arg_comparison.*.pyc`、`scripts/__pycache__/update_arg_comparison.*.pyc`）。给出修复A（改测试导入）/修复B（补 re-export）及 scheduler 测试去留待决。
- **Tessa（测试专家）原始产出**：
  - 实跑 `test_magyp_comparison_frozen.py` → 1 passed；mutation 注入 → FAILED（证明有效）；无 DB → skipped（暴露 P0）。
  - 核对 `update_comparison_tables()` 为 async 真 no-op（不碰 DB）。
  - 评估 3 类缺口（P0 静默 skip / P1a no-op 行为 / P1b 活跃表守护 / P2 收集中断 + 死 .pyc），并给出 4 项可落地补充测试代码。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

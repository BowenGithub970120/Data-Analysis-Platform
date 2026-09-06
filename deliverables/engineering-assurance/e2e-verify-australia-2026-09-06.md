# 澳大利亚数据源端到端验证报告

**日期**：2026-09-06 **工作流**：端到端验证（E2E Verify，参考工作流 4 Go/No-Go 验证思路） **参与成员**：Rex（SRE，端到端健康检查）、Tessa（测试专家，测试状态确认）、Zhen（主理人，交叉验证）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：澳大利亚（ABS `australia` + MLA `mla` 两个数据源）端到端**已修复、链路健康**——治理脚本 30/0、DB 完整、12 张 MLA 表真实落入主库、级联逻辑静态闭合。
- **严重度分布**：🔴严重 0 项 / 🟠高 0 项 / 🟡中 1 项（测试回归守卫盲区）/ 🟢低 2 项（状态表字面量小瑕疵 + 2 个无关测试失败）。
- **阻塞 / 非阻塞**：**无阻塞**，当前生产数据可用。
- **⚠️ 关键风险提示**：链路本身已修好，但**测试守卫不足**——`australia→mla` 级联、MLA 频率 `daily`/`skipped` 取值、MLA 并入主库这 3 个修复点**缺少 pytest 自动回归守卫**（仅由手动脚本守护），一旦被误改将"无声回归"。建议尽快补齐（见行动清单 P2）。

---

## 🎯 核心结论卡片

| 项目                   | 内容                                                                    |
| ---------------------- | ----------------------------------------------------------------------- |
| 整体评级（端到端链路） | 🟢 通过                                                                 |
| 回归守卫评级           | 🟡 有条件（级联/频率/并入仅手动守护，缺自动回归）                       |
| 阻塞项数量             | 0                                                                       |
| 关键行动项             | 5 条（P1×1、P2×3、P3×1）                                                |
| 建议下一步             | 先保持现状（数据可用）；排期补 3 个测试守卫盲区，再修状态表字面量小瑕疵 |

---

## 一、端到端健康验证（Rex / SRE）

### 1.1 治理脚本

`python backend/scripts/check_cattle_governance.py` → **30 通过 / 0 失败**（退出码 0）。其中与本次修复直接相关的两项：

- `cattle_australia.db`：ABS + MLA 双源归一 ✓
- `cattle_mla.db`：孤儿库已清理 ✓

### 1.2 DB 完整性

`PRAGMA integrity_check` = `ok`（仅一行 ok，无损坏/游离页）。`data/cattle_global/cattle_australia.db` 共 **25 张表**（2 源业务表 + 系统状态表）。孤儿库 `cattle_mla.db` 确已删除，桌面备份 `db_backup_2026-09-06/cattle_mla.db`（202 MB）存在。

### 1.3 表行数核对（全部直接查 `cattle_australia.db`，证实数据真实在主库）

**ABS 核心表：**

| 表名                 | 行数   | 最新日期            |
| -------------------- | ------ | ------------------- |
| aus_slaughter_v2     | 35,937 | 2026-Q2             |
| aus_meat_prod_v2     | 31,665 | 2026-Q2             |
| aus_export_price_idx | 3,048  | 2026-Q2             |
| report2_herd         | 426    | 2021-22（无日期列） |

**MLA 表（共 12 张，全部 > 0 行，均在主库）：**

| 表名                                | 行数      | 最新日期           |
| ----------------------------------- | --------- | ------------------ |
| mla_report1_exports                 | 1,507     | 2026-05-01         |
| mla_report3_slaughter_prod          | 5,982     | 2026-06-01         |
| mla_report4_yardings                | 4,502     | 2026-08-28         |
| mla_report5_indicators_by_indicator | 75,878    | 2026-08-29         |
| mla_report6_indicators_by_saleyard  | 1,331,803 | 2026-08-29         |
| mla_report7_global_cattle           | 9,457     | 2026-08-29         |
| mla_report8_us_domestic             | 3,587     | 2026-08-28         |
| mla_report9_us_import               | 6,723     | 2026-08-28         |
| mla_report10_nlrs_slaughter         | 8,234     | 2026-08-28         |
| mla_saleyards                       | 107       | 字典表（无日期列） |
| mla_reports_index                   | 13        | 字典表（无日期列） |
| mla_indicators                      | 19        | 字典表（无日期列） |

> 注：简报称"11 张 mla\_ 表"，实际为 12 张（report1/3/4/5/6/7/8/9/10 加 3 张字典表，report2 预留给 ABS 的 `report2_herd`）。全部有数据，无空表。

### 1.4 级联逻辑确认（静态闭合 ✅）

- `backend/src/apps/crawler/cattle_global/api/router.py`
  - L300–315：australia 采集完成的 `else` 分支内，`if source_name == "australia":` 串行 `await service.fetch_source_guarded("mla", ...)`（L305），规避同库 SQLITE_BUSY；另 L262–265 注释与 `fetch_source_guarded`（per-DB 锁）对齐审计 #11。
- `src/utils/cattle-global/fetcher.ts`
  - L547：主循环 `if (table.startsWith('mla_') || ...) continue` —— 跳过 mla\_。
  - L582–595：P2 Australia 额外循环，`if (!table.startsWith('mla_') || ...) continue` —— 仅处理 mla\_。

### 1.5 状态表可信度（部分错位）

`_fetch_state` 实际两行：

- `('australia_abs', last_date='2026-Q2', row_count=68902)` → ✅ 正常。
- `('australia_mla', last_date='date', row_count=1567)` → ⚠️ `last_date` 为字面量 `'date'`（列名泄漏），非真实日期。

历史 bug 评估：`row_count 恒 0` 已修复（两行均有值）；`source_name 存日期` 未出现。但 `australia_mla.last_date='date'` 仍错位 → **新鲜度监控对该源不可依赖 `_fetch_state`**（补充：`fetch_state_v2` 中 `australia_mla` 各 report 切片 `last_data_date` 正常，如 '2026-06-01'，真实新鲜度数据可用）。

### 1.6 真实端到端抓取（未执行，非致命）

按"纯验证、不改文件"约束，未触发真实 australia 增量 fetch（会写库）。本地一切健康；如需联网验证级联，可另行安排短超时（120s）增量抓取，不计入失败判定。

---

## 二、测试状态确认（Tessa / 测试专家）

> 验证方式：在 `backend/` 下用 `Python310 -m pytest` 实际运行，针对真实源库断言，未修改任何文件。

### 2.1 测试整体状态

| 测试文件 | 结果 | 耗时 |
| --- | --- | --- |
| `tests/test_data_integrity.py`（含 `test_four_country_monthly_tables_in_source_dbs`、空态豁免） | 16 passed / **2 failed** | 100.95s |
| `tests/test_e2e_link_verification.py` | 45 passed / 0 failed | 1.84s |
| `tests/test_collectors.py`（australia/mla 注册校验） | 9 passed / 0 failed | 0.59s |

**与本次修复直接相关的用例全部通过**：`test_four_country_monthly_tables_in_source_dbs`（korea_hanwoo 空态豁免生效）、`KNOWN_EMPTY_TABLES` 含 `("korea","korea_hanwoo")`、`test_all_core_collectors_in_registry`（`"australia"`/`"mla"` 注册存在）。

### 2.2 两个失败用例（均与 australia/mla 修复无关，属既有独立问题）

- `test_freshness_no_regression_against_baseline` → `canada.statcan_cattle_inventory`：基线存在但当前表缺失（数据被删/回滚）。加拿大域问题，**非本次回归**。
- `test_no_future_dates` → `imf_weo.imf_weo`：662 行年份 > 2027（MAX=2028）。IMF WEO 域问题，**非本次回归**（豁免表仅含 `wasde_data`）。
  > 建议单独建 issue 跟踪这两项，避免其噪声掩盖未来真实回归；不计入本次 2026-09-06 修复的回归判定。

### 2.3 覆盖评估表（4 个修复点 + mla 频率子点）

| 修复点 | 是否覆盖 | 覆盖方式 |
| --- | --- | --- |
| ① MLA 并入 cattle_australia.db（cattle_mla.db 删除） | ⚠️ 仅脚本层 | `check_cattle_governance.py` 第5/6项运行时断言。无 pytest 覆盖（test*data_integrity_extended.py 仅校验 aus*\_ 表，不含 mla\_\_）。 |
| ② australia 采集完成级联跑 mla（router.py） | ❌ 缺失 | `router.py` L300-315 级联链 + `fetch_source` 对 australia 置 `total=2`（L396）。无任何 pytest 断言级联触发或任务计数=2。 |
| ③ 治理脚本断言反转 + KNOWN_EMPTY_TABLES + four_country 空态豁免 | ✅ 充分 | pytest：`KNOWN_EMPTY_TABLES`(+`("korea","korea_hanwoo")`)、`test_four_country_monthly_tables_in_source_dbs` 空态豁免均通过；脚本：第5/6/10/11项。 |
| ④ mars 加工表删除 + korea_hanwoo 已知空态 | ✅ 充分 | 脚本：第4项（mars 源列）、第11项（加工表已移除）；pytest：`KNOWN_EMPTY_TABLES` 含 `("korea","korea_hanwoo")`。 |
| ⑤ mla_collector 频率 daily / skipped 取值 | ❌ 缺失 | `mla_collector.py` L29 `_update_frequency="daily"`。`FREQ_OVERRIDES` 未校验采集器声明；`skipped` 仅 `test_base_collector.py` 通用测试，非 mla 专属。 |

### 2.4 缺口与改进建议

1. **（高优先）补齐 australia→mla 级联 pytest**：直接测试 `router.fetch_source("australia")` 时任务 `total==2` 且 mla 被级联触发（用 fake collector 验证 cascade 链调用）。当前级联逻辑一旦被误删/回归，无任何测试会报错——这是本次修复最大的自动回归盲区。
2. **（高优先）将治理脚本接入 pytest/CI**：新增 `test_governance.py`，调用 `check_cattle_governance.py` 核心断言函数（cattle_australia.db 含 MLA 表、cattle_mla.db 已删、mars 加工表已移除）。当前 MLA 并入主库这一关键修复点仅由手动脚本守护，CI 不会自动拦截回归。
3. **（中优先）为 mla 频率加断言**：新增测试验证 `MLACollector._update_frequency == "daily"`，并用 `evaluate_fetch_success` 校验"非 15 号手动更新返回 success 而非 skipped"，防止 B1 修复被改回 monthly 导致手动更新被 SKIPPED。

### 2.5 测试关键结论

**当前测试不足以完全守住这次修复**：治理断言/空态豁免与 mars 清理已双覆盖，但 **australia→mla 级联（修复②）与 mla 频率 daily/skipped（⑤）缺少 pytest 自动回归守卫，且 MLA 并入主库（①）仅由手动脚本守护**——级联逻辑一旦被改将无声回归；2 个失败用例则与本次修复无关、属既有独立数据问题，建议单独建 issue 跟踪。

---

## 三、主理人交叉验证（Zhen）

- `PRAGMA integrity_check = ok`，25 张表；ABS 3 核心表数据新（2026-06 季度），MLA 12 张表已物理并入主库且有真实数据（周度表追平 2026-08-29）。
- 级联代码点 `router.py:300-315` + `fetcher.ts:547/582` 静态确认闭合。
- 历史"状态表错位 bug"主体已修复、可信（仅 MLA 行 `last_date` 残留字面量小瑕疵）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修复 `_fetch_state.australia_mla.last_date` 字面量 `'date'` → 写真实 `MAX(日期列)`（如 mla_report6 的 2026-08-29），恢复 MLA 源新鲜度监控可用性 | Rex / Cody | P1 | 下个维护窗口 |
| 2 | 补齐 `australia→mla` 级联 pytest：断言 `fetch_source("australia")` 时 `total==2` 且 mla 被级联触发（fake collector 验证 cascade 链） | Tessa | P2 | 本迭代内 |
| 3 | 将治理脚本接入 pytest/CI：新增 `test_governance.py` 调用 `check_cattle_governance.py` 核心断言（MLA 并入主库 / 孤儿库已删 / mars 加工表已移除） | Tessa | P2 | 本迭代内 |
| 4 | 为 mla 频率加断言：`MLACollector._update_frequency == "daily"`，并用 `evaluate_fetch_success` 校验非 15 号更新返回 success 而非 skipped | Tessa | P2 | 本迭代内 |
| 5 | 单独建 issue 跟踪 2 个无关的既有测试失败（canada.statcan_cattle_inventory 基线缺失、imf_weo 未来日期），避免噪声掩盖真实回归 | Rex / Tessa | P3 | 本周 |

---

## ⚠️ 待完善 / 已知局限

- **状态表 MLA 行错位**（存量监控 bug，非本次回退）：`_fetch_state.australia_mla.last_date='date'`，仪表盘若该源新鲜度依赖此表会误报（但 `fetch_state_v2` 真实日期可用）。
- **测试回归守卫盲区**：级联（②）、MLA 频率（⑤）、MLA 并入主库（①）缺 pytest 自动回归，仅手动脚本守护（详见 §2.3）。
- **2 个无关测试失败**：`canada.statcan_cattle_inventory`、`imf_weo.imf_weo`，与本次修复无关，属既有数据问题。
- **残留空壳表**（低）：`indicators` / `saleyards` / `reports_index`（0 行、无 mla\_ 前缀）为 MLA 重命名迁移遗留空表，无害但建议清理以免混淆。
- **路径表述**（信息）：简报"backend/data/cattle_global"不存在；真实路径 `Data-analysis/data/cattle_global`，建议统一文档。
- **真实端到端抓取未触发**：受"纯验证不写库"约束，级联仅静态 + 治理脚本验证，未联网实跑；如需，可单独安排短超时增量 fetch。

---

## 📚 数据来源 & 成员产出索引

- **Rex（SRE 工程师）原始产出**：端到端健康验证报告——治理脚本重跑（30/0）、DB 完整性（ok）、12 张 MLA 表行数/最新日期直查、级联逻辑 `router.py:300-315` + `fetcher.ts:547/582` 静态确认、状态表可信度评估、`_fetch_state.australia_mla.last_date='date'` 残留风险。
- **Tessa（测试专家）原始产出**：测试状态确认报告——`test_data_integrity.py`（16 passed/2 failed）、`test_e2e_link_verification.py`（45 passed）、`test_collectors.py`（9 passed）实际运行结果；覆盖评估表（①~⑤）；3 条改进建议；"测试不足以完全守住修复"结论。
- **Zhen（主理人）交叉验证**：脚本 `C:/Users/Scarcity/AppData/Local/Temp/australia_e2e_check.py` + DB 直查 + 级联代码点确认。
- **历史基线**：`fix-australia-mla-merge-2026-09-06.md` / `fix-australia-cleanup-2026-09-06.md` / `governance-cleanup-remaining-2026-09-06.md`（同目录）。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

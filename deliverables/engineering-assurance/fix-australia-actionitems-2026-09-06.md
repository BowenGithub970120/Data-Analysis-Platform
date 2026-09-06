# 澳大利亚修复行动清单 — 全部落地报告

**日期**：2026-09-06 **工作流**：修复执行（Fix Execution，行动清单闭环） **参与成员**：Rex（SRE，状态表修复）、Tessa（测试专家，测试守卫补齐）、Zhen（主理人，交叉验证）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：2026-09-06 端到端验证报告行动清单中**可落地的 4 项（①②状态表、级联测试、治理接入 CI、mla 频率测试）已全部完成**，无阻塞。
- **严重度分布**：🔴严重 0 项 / 🟠高 0 项 / 🟡中 0 项（已闭环）/ 🟢低 2 项（get_last_date 系统性坑、2 个无关测试用例，均转待办）。
- **阻塞 / 非阻塞**：**无阻塞**，生产数据可用，CI 现可自动守住本轮修复。
- 一手核查：`_fetch_state.australia_mla.last_date` 已为 `'2026-08-29'`（修复前 `'date'`），代码根因已修，13 个新测试全绿且未破坏现有测试。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                            |
| ---------- | --------------------------------------------------------------- |
| 整体评级   | 🟢 通过（原清单 4 项全闭环）                                    |
| 阻塞项数量 | 0                                                               |
| 关键行动项 | 已完成 4 项；遗留 3 项（P2×1、P3×2）                            |
| 建议下一步 | 排期收尾 get_last_date 系统性加固；2 个无关失败用例人工建 issue |

---

## 一、修复项 ①：状态表 `australia_mla.last_date='date'`（Rex / SRE）

### 1.1 根因

- 文件：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/australia_mla.py` 原 finally 块（提交 `d75767aac`，2026-08-01 引入）。
- 原代码：`_last = get_last_date(conn, "mla_report10_nlrs_slaughter", "date")`。
- 但 `mla_report10_nlrs_slaughter` 的日期列实际名为 **`result_date`**，并非 `date` → `get_last_date` 执行 `SELECT MAX("date") FROM ...`，SQLite 把缺失列名当字符串字面量，`MAX('date')` 直接返回 `'date'`，污染 `_fetch_state.last_date`。
- 排除 schema DEFAULT / 系统脏数据：`last_date` 列默认 `NULL`，且 `fetch_state_v2` 中 australia_mla 各切片 `last_data_date` 均正常（2026-06-01~2026-08-29），属单点 writer 列名误用。

### 1.2 修改内容

1. **DB 修正**（仅该行，不动 row_count / australia_abs）：
   ```sql
   UPDATE _fetch_state SET last_date='2026-08-29' WHERE source_name='australia_mla';
   ```
2. **代码根因修复**（`australia_mla.py` finally 块 L304-317）：改为从 `fetch_state_v2` 读取 `MAX(last_data_date)`（=2026-08-29），对单表列名变更免疫；移除已不再使用的 `get_last_date` 导入。

### 1.3 备份（铁律，确认成功）

- `C:\Users\Scarcity\Desktop\db_backup_2026-09-06_fix2\cattle_australia.db`（212,848,640 字节，`integrity_check=ok`，含脏数据可回滚）。

### 1.4 验证（前后对比）

| source_name   | 修复前            | 修复后                                  |
| ------------- | ----------------- | --------------------------------------- |
| australia_abs | 2026-Q2 / 68902   | 2026-Q2 / 68902（未触动）               |
| australia_mla | **'date'** / 1567 | **2026-08-29** / 1567（row_count 不变） |

- `integrity_check = ok`；`py_compile` 通过；**复发验证**：模拟新 writer 计算 `_last` → `2026-08-29`，与已写入值一致 ⇒ 下次采集不再现 `'date'`。

---

## 二、修复项 ②③④：3 个测试守卫盲区补齐（Tessa / 测试专家）

### 2.1 新增测试文件（均在 `backend/tests/`，未改动任何业务代码）

| 文件 | 覆盖盲区 | 测试数 | 关键断言 |
| --- | --- | --- | --- |
| `tests/test_router_cascade.py` | ② australia→mla 级联 | 4 | `fetch_source("australia")` 的 job `total==2`；`_fetch_single_background` 完成后串行级联 `fetch_source_guarded("mla")`，且 mla 在 australia 之后；非 australia 源不级联 |
| `tests/test_governance.py` | ① MLA 并入主库 | 5 | 复用 `scripts/check_cattle_governance.py` 的 `main()` 退出码：合规态返回 0；孤儿库 cattle_mla.db 重现 / MLA 表被移出 cattle_australia.db / mars 加工表重现 → 均返回 1（CI 拦截） |
| `tests/test_mla_frequency.py` | ⑤ mla 频率 daily/skipped | 4 | `MLACollector._update_frequency == "daily"`；非 15 号 `should_collect` 返回 True（防改回 monthly:15 被 SKIPPED）；`evaluate_fetch_success` 带数据返回 success、增量 0 行仍为 success、全量 0 行正确判失败 |

### 2.2 pytest 结果

- 基线（3 个指定文件）：`70 passed, 2 failed`（~34s）
- 新增 3 组：**`13 passed, 0 failed`**
- 合并跑：`83 passed, 2 failed`（新增未引入任何新失败）
- 标准 CI 配置（`--cov` 开启）：`13 passed`（确认可被真实 CI 收集）

### 2.3 覆盖闭环

- **① MLA 并入主库**：`test_governance.py` 守住——`main()` 退出码 0 为 CI 绿条；若 MLA 表被移出或孤儿库重现，返回 1 拦截。
- **② australia→mla 级联**：`test_router_cascade.py` 守住——直接调用真实 `fetch_source`/`_fetch_single_background`，断言 total==2 且 mla 被级联触发。
- **⑤ mla 频率**：`test_mla_frequency.py` 守住——`_update_frequency=="daily"` 硬断言 + 非 15 号必须 True。

### 2.4 发现的真实 bug

- 本次 3 盲区相关代码无真实 bug（router 级联 / MLACollector 频率 / 治理脚本断言均符合修复意图）。
- 基线 2 个预先存在的失败（与本次无关）：`imf_weo.imf_weo` 存在 662 行年份 > 2027（MAX=2028，IMF WEO 预测数据被"未来年份"检查拦截）；`canada.statcan_cattle_inventory` 基线缺失。建议单独评估 `test_no_future_dates` 的 YEAR_LIMIT 对预测类源是否过严。

---

## 三、主理人一手交叉验证（Zhen）

- **DB**：`_fetch_state` 仅 2 行：`australia_abs → 2026-Q2/68902`、`australia_mla → 2026-08-29/1567`；`integrity_check = ok`；桌面备份 212MB 存在。
- **代码**：`australia_mla.py:305-313` 已改从 `fetch_state_v2` 读 `MAX(last_data_date)`，`get_last_date` 误用已消除（grep 仅注释提及）。
- **测试文件**：`backend/tests/test_router_cascade.py`、`test_governance.py`、`test_mla_frequency.py` 均在位。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | 修复 `_fetch_state.australia_mla.last_date` 字面量 `'date'` + writer 根因（改从 fetch_state_v2 取最大值） | Rex / Cody | P1 | ✅ 已完成 |
| 2 | 补齐 `australia→mla` 级联 pytest（`test_router_cascade.py`） | Tessa | P2 | ✅ 已完成 |
| 3 | 治理脚本接入 pytest/CI（`test_governance.py`） | Tessa | P2 | ✅ 已完成 |
| 4 | 加 mla 频率 `daily` 断言测试（`test_mla_frequency.py`） | Tessa | P2 | ✅ 已完成 |
| 5 | **（遗留）`get_last_date` 系统性加固**：传入不存在的列名时返回 `None` 而非字面量（约 40 处调用方同样隐患，同类坑已在 base_collector.py:718 / canada_collector.py:32 注释点名）+ 补一条回归测试 | Cody / Rex | P2 | ⏳ 建议下个迭代 |
| 6 | **（遗留）2 个无关失败用例人工建 issue 跟踪**：`canada.statcan_cattle_inventory` 基线缺失、`imf_weo.imf_weo` 未来日期（当前无可用 issue 系统，转人工） | 用户 / Rex | P3 | ⏳ 转人工 |
| 7 | **（遗留，低）**清理 MLA 重命名迁移遗留空壳表 `indicators`/`saleyards`/`reports_index`（0 行、无 mla\_ 前缀，无害） | Cody | P3 | ⏳ 可选 |

---

## ⚠️ 待完善 / 已知局限

- **`get_last_date` 系统性坑（雷克斯发现）**：该函数传入缺失列名时仍把列名当字面量返回，约 40 处调用方同样隐患。本次仅修了 australia_mla 的调用点（改用 fetch_state_v2），未对函数本身加固——建议后续专项修复 + 补回归测试（行动清单第 5 项）。
- **2 个无关测试失败**：`canada`/`imf_weo` 域，与澳大利亚修复无关，属既有数据问题，需人工建 issue（无 issue 系统）。
- **残留空壳表**：3 张 0 行表，无害但建议清理（第 7 项）。
- **真实端到端抓取未触发**：受"纯验证/不写库"约束，级联仅由静态逻辑 + 测试守卫守护，未联网实跑；如需可单独安排短超时增量 fetch。

---

## 📚 数据来源 & 成员产出索引

- **Rex（SRE 工程师）原始产出**：状态表修复报告——根因（australia_mla.py writer 误用 `date` 列）、DB UPDATE + 代码改为 fetch_state_v2、`db_backup_2026-09-06_fix2/` 备份（212MB）、前后验证、复发验证、get_last_date 系统性坑预警。
- **Tessa（测试专家）原始产出**：测试守卫补齐报告——`test_router_cascade.py`(4) / `test_governance.py`(5) / `test_mla_frequency.py`(4) 共 13 测试全绿；pytest 基线对比；3 盲区覆盖闭环；2 个无关基线失败说明。
- **Zhen（主理人）交叉验证**：DB 直查（`_fetch_state` 两行 + integrity + 备份存在）、代码 grep（australia_mla.py:305-313）、测试文件 glob 确认。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

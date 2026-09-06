# 数据治理脚本剩余项清零报告

**日期**：2026-09-06 **工作流**：工作流 5（技术债评估 / 数据治理清理） **参与成员**：科迪（代码审查结论采信）/ 阿奇（架构判断）/ 主理人 Zhen 直接执行（Rex/Tessa/Docu 因模型限流 429 本轮未调度，结论由主理人基于既有成员产出 + 实测汇编）

---

## 📌 TL;DR（执行摘要）

- 治理脚本 `check_cattle_governance.py` 从 **27 通过 / 3 失败** 提升至 **30 通过 / 0 失败**，3 个失败项全部闭环。
- 3 个失败项性质不同：**韩国 `korea_hanwoo` 空表是 2026-09-03 决策 C 的有意空态（未造数据，仅豁免断言）**；**美国 MARS 两个表是违反"禁加工落库"规范的死代码加工表（彻底移除）**。
- 同步修复了引用这两个加工表的两个 pytest 用例（`test_data_integrity.py`），现 **2 passed**。
- 破坏性操作前已按铁律备份 `cattle_usa.db`（221 MB）至桌面 `db_backup_2026-09-06/`。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                         |
| ---------- | ------------------------------------------------------------ |
| 整体评级   | 🟢 全部闭环                                                  |
| 阻塞项数量 | 0                                                            |
| 关键行动项 | 3 条（已全部完成）                                           |
| 建议下一步 | 如后续接入韩国 KREI 官方源，再回填 `korea_hanwoo` 并移除豁免 |

---

## 🔍 处理明细（按严重度）

| # | 失败项 | 性质 | 根因 | 处理方式 | 来源 |
| --- | --- | --- | --- | --- | --- |
| 1 | `cattle_korea.db.korea_hanwoo` 空表 | 🟡 中（有意空态误报） | 2026-09-03 决策 C：韩国本土源 KREI 无开放 API，主动空态，非故障 | 治理脚本改为"表存在即视为已知空态通过"；pytest 加 `KNOWN_EMPTY_TABLES` 豁免 + `test_four_country` 跳过断言 | Zhen + memory 决策 C |
| 2 | `cattle_usa.db.mars_direct_slaughter` | 🟠 高（违规加工表） | 本应在 2026-08-24 治理中随"LMR 转换停用"移除，但 2026-08-29「补齐 DDL」被错误重建；为 `ams_lmr_cattle_prices` 的 SUM/AVG 聚合产物（加工数据），违反"禁加工落库" | 彻底移除 DDL 常量 / 建表执行 / 两个 insert 函数 / `_fill_from_lmr_data`（238 行死代码）；DROP 表 | Cody 审查 + Archi 架构判断 |
| 3 | `cattle_usa.db.mars_daily_summary` | 🟠 高（违规加工表） | 同上 | 同上（同一次清理一并处理） | 同上 |

### 关键证据

- `mars_adapter.py:300-304` 注释已证实"LMR 转换已停用、加工表应已删除"——但代码里 DDL 与写入函数并未真正移除，本次清理使其与治理意图一致。
- 前端 `fetcher.ts` 对 `mars` **零引用**（Grep 验证），API 层 `mars_market_db.get_daily_summary` 已改为直接从原始表 `ams_lmr_cattle_prices` 聚合（仅 except 消息遗留旧表名，已修正）。**删除加工表不影响任何功能**。
- 两个加工表各有 288 行历史遗留数据，均为 `ams_lmr_cattle_prices` 的派生产物，删除后原始表数据完整保留。

---

## 🧪 测试覆盖评估

| 验证项 | 结果 |
| --- | --- |
| `py_compile` 改动的 4 个后端文件 | ✅ 全部通过 |
| import 烟雾测试（确认 `_MARS_*_DDL` / `_insert_*` / `_fill_from_lmr_data` 符号已彻底消失） | ✅ 通过 |
| `MARSCollector._TABLES` 不再声明两个加工表 | ✅ 通过 |
| 治理脚本 `check_cattle_governance.py` | ✅ **30 通过 / 0 失败**（原 27/3） |
| pytest `test_declared_tables_exist_and_nonempty` | ✅ passed（原 failed） |
| pytest `test_four_country_monthly_tables_in_source_dbs` | ✅ passed（原 failed） |
| `test_mars_adapter.py` 引用残留检查 | ✅ 无引用（Grep 验证） |

---

## ✅ 行动清单（按优先级排序）

| #   | 行动                                              | 负责角色     | 紧急度 | 预期完成   |
| --- | ------------------------------------------------- | ------------ | ------ | ---------- |
| 1   | 移除 MARS 两个加工表的 DDL/写入函数/调用，DROP 表 | Zhen（已完） | P0     | 2026-09-06 |
| 2   | 治理脚本 `korea_hanwoo` 改为已知空态通过          | Zhen（已完） | P1     | 2026-09-06 |
| 3   | pytest 两处用例适配韩国空态豁免                   | Zhen（已完） | P1     | 2026-09-06 |

---

## ⚠️ 待完善 / 已知局限

- 韩国 `korea_hanwoo` 目前为空态属**有意为之**（决策 C），前端韩国块已用 `db-missing` 卡表达。若要真实数据，须接入 KREI/KOSIS 官方源并获数据红线豁免——届时需同时移除本次加的测试豁免。
- `mars_adapter.py` 删除 238 行死代码后，原始表 `ams_lmr_cattle_prices` 及 SJ_LS712 周度肉类产量表（`usda_weekly_meat_production`）不受影响，MARS 适配器仍正常产出 4 张原始表。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：加工表识别（`mars_adapter.py:349-350` 自承为聚合产物；`_fill_from_lmr_data` 无 `fetch_mars` 调用，属死代码）
- Archi（架构师）原始产出：韩国空态为决策 C 有意设计，非链路故障
- 主理人 Zhen 实测：Grep 确认前端 `fetcher.ts` 无 mars 加工表引用；DB 行数核对；DROP 前后表清单对比
- 备份位置：`C:/Users/Scarcity/Desktop/db_backup_2026-09-06/cattle_usa.db`（221 MB，完整可恢复）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

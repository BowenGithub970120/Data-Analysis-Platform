# 澳大利亚修复遗留项（R2）闭环报告

**日期**：2026-09-06 **工作流**：工作流 5（技术债评估）延伸 · 综合修复 **参与成员**：Cody（代码审查师）/ Rex（SRE 工程师）/ Tessa（测试专家）

---

## 📌 TL;DR（执行摘要）

- 本轮把上一轮端到端验证抛出的 3 个"下一轮决策项"全部闭环。
- **项1（get_last_date 系统性坑）**：已根治。函数级加固，缺失列从"静默返回字面量污染下游"变为"契约化返回 None + warning"，全仓 64 处调用方零改动即获 fail-safe 保护，并补 6 条回归测试。
- **项2（2 个无关失败用例）**：根因清晰、最小改动修复，`test_no_future_dates`、`test_freshness_no_regression_against_baseline` 现已转绿。
- **项3（空壳表）**：当前已 DROP（库表数 25→22），但为**非持久清理**——采集器每轮会重建；彻底去除需改 `australia_mla.py`，列为已知局限。
- **综合 pytest：21 passed / 0 failed**（2 个历史失败 + 6 个新 Test D + 13 个既有新测试）。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟢 通过（R2 遗留项全部闭环） |
| 阻塞项数量 | 0 |
| 关键行动项 | 3 条（其中 2 条为后续可选跟进，1 条为需代码改造的深层闭环） |
| 建议下一步 | 空壳表若要根绝，需改 `australia_mla.py` 去掉无前缀表创建+兜底（建议交 code-reviewer 评审） |

---

## 🔧 修复明细

### 项1 — `get_last_date` 系统性加固（Cody + Tessa）

**根因**：`incremental_utils.py:77` 的 `get_last_date` 只校验"表存在"，未校验 `date_col` 是否真实为列。当列不存在时 SQLite 把 `"date_col"` 当字符串字面量，`MAX("date")` 返回 `'date'`，污染 `_fetch_state.last_date` 等下游。这是 `australia_mla.py` 历史 bug 的同类系统性隐患，全仓约 64 处调用方同款风险。

**加固 diff（incremental_utils.py:112-125）**：

```python
        # 校验日期列是否真实存在。若 date_col 在表中不存在，SQLite 会把
        # "date_col" 当作字符串字面量处理，使 MAX("date_col") 返回列名本身
        # （如 MAX("date") 返回 'date'），进而污染调用方。列缺失时直接返回 None。
        columns = {
            row[1]
            for row in conn.execute(f'PRAGMA table_info("{table}")').fetchall()
        }
        if date_col not in columns:
            logger.warning(
                "get_last_date: column %r not found in table %r, returning None",
                date_col, table,
            )
            return None
```

- **安全红线守住**：表名/列名仍走 `_is_safe_identifier` 白名单，注入被拦截返回 `None`，无注入面。
- **契约变更**：缺失列 / 表不存在 / 空表 / 错误 → 均返回 `None`（此前缺失列返回字面量，是 bug）。
- **64 处调用方影响评估**：56 处正常（列存在路径不变）、8 处动态表名调用点（如 `country_adapter_base.py:244/249` 对各国表硬编码 `"date"`、`usda_ams_lmr.py`、`mars_adapter.py`、`japan_estat.py`、`agridata_adapter.py`）由"静默污染"降级为"返回 None + warning"，更可控。**无需改动即有 fail-safe 保护**。

**回归测试（Tessa）**：`backend/tests/test_get_last_date_guard.py`（6 passed），锁住：缺失列返回 `None` 且 ≠ `'date'`、正常列返回 MAX、注入拦截、表不存在、空表、带 where 取 MAX，并断言产生 warning 日志。

### 项2a — `test_freshness_no_regression_against_baseline`（canada 基线残留，Rex）

**根因**：基线 `_freshness_baseline.json` 残留旧表名 `canada.statcan_cattle_inventory`，但 `cattle_canada.db` 已重命名为 `cattle_inventory`（StatCan cube 32100130，51,554 行，新鲜），且新名条目已在基线中。属重命名残留，非数据丢失。

**修复**：删除基线中残留旧名条目 `canada.statcan_cattle_inventory`；`canada.cattle_inventory` 仍受基线回归 + 阈值新鲜度双守卫。备份：`db_backup_2026-09-06_round2/_freshness_baseline.json.bak`。**pytest：PASSED**。

### 项2b — `test_no_future_dates`（imf_weo 预测年误判，Rex）

**根因**：`imf_weo` 为 IMF 官方前瞻预测（含未来 2-3 年），`year` 列 MAX=2028，662 行 > 2027 被"未来年份"守卫拦截。与已豁免的 `wasde_data`（USDA WASDE 预测）语义一致。

**修复**：沿用 `FUTURE_DATE_EXEMPT_TABLES` 白名单机制，将 `imf_weo` 加入（`test_data_integrity.py:174`：`frozenset({"wasde_data", "imf_weo"})`），与 `wasde_data` 同机制——仅豁免预测类源，不掩盖真实未来日期错误。备份：`db_backup_2026-09-06_round2/test_data_integrity.py.bak`。**pytest：PASSED**。

### 项3 — 空壳表清理（Rex）

**动作**：`DROP TABLE indicators / saleyards / reports_index`（均 0 行、无 FK 依赖），`PRAGMA integrity_check = ok`，`mla_*` 三表行数不变（19/107/13），总表数 25→22。备份：`db_backup_2026-09-06_round2/cattle_australia.db`（212,848,640 B）。

**⚠️ 关键事实（非持久清理）**：grep 发现这三张无前缀表**不是真孤儿**——

- `australia_mla.py:819-841` `_ensure_mla_tables()` 每轮采集都 `CREATE TABLE IF NOT EXISTS` 重建它们；
- `:532-537` `_get_indicator_ids()` 以 `indicators` 作为 `mla_indicators` 之后的**兜底读源**；`:555` 写回 `indicators`；
- 前端 `fetcher.ts:84-86` `SKIP_TABLES` 拒绝名单仍列它们。

即：本次 DROP 是**运行时零影响但非持久**的——下轮采集会重建空壳，`fetcher.ts` 的 `SKIP_TABLES` 应保留（否则重建后前端会误拉取空壳）。**彻底去除需改 `australia_mla.py` 去掉无前缀表的创建+兜底逻辑（属代码改动，建议交 code-reviewer 评审）**。本次控制改动面，未改采集器/前端。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | （已完成）`get_last_date` 加固 + 6 条回归测试；2 个历史失败用例转绿；空壳表 DROP | Cody/Rex/Tessa | P0 | 2026-09-06 |
| 2 | 空壳表彻底去除：改 `australia_mla.py` 去掉 `indicators/saleyards/reports_index` 的创建+兜底读源，并同步移除 `fetcher.ts` 的 `SKIP_TABLES` 条目 | code-reviewer | P2 | 下一迭代 |
| 3 | 8 个动态表名 `get_last_date` 调用点（尤其 `country_adapter_base.py:244/249` 硬编码 `"date"`）逐一核对 schema，确认无同款隐患 | code-reviewer | P3 | 后续排期 |
| 4 | （可选）`get_last_date` 加表级列名缓存以极致优化（当前每次调用多一次廉价 `PRAGMA table_info`，开销可忽略） | — | P4 | 可选 |

---

## ⚠️ 待完善 / 已知局限

- **空壳表清理非持久**：当前库已 DROP，但采集器每轮重建（见项3）。若只想要"库干净"，本次已达成；若要"代码层根绝"，需走行动项 #2 的代码改造，本次未做以控制改动面。
- **8 个动态表名调用点**：已通过函数级加固 fail-safe，但仍有"返回 None + warning"而非"正确返回日期"的潜在情况，建议核对 schema（行动项 #3）。
- **canada 重命名链**：本次仅删基线旧名，未碰采集器。若未来 canada 再重命名，需同步更新基线。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：`get_last_date` 根因定位 + 加固 diff + 64 调用方评估（incremental_utils.py:77-136）。
- Rex（SRE 工程师）原始产出：项3 空壳表 DROP + 备份 + 非持久说明；项2a 基线旧名删除；项2b imf_weo 豁免白名单。
- Tessa（测试专家）原始产出：`test_get_last_date_guard.py`（6 passed）；综合 pytest 21 passed 验证（含 2 历史失败转绿 + 13 既有新测试）。

**改动文件清单**：

- `backend/src/apps/crawler/cattle_global/infrastructure/shared/incremental_utils.py`（加固 get_last_date）
- `backend/src/apps/crawler/cattle_global/tests/test_data_integrity.py`（FUTURE_DATE_EXEMPT_TABLES + imf_weo）
- `backend/src/apps/crawler/cattle_global/tests/../_freshness_baseline.json`（删 canada 旧名）
- `backend/tests/test_get_last_date_guard.py`（新增，Test D）
- `backend/tests/test_router_cascade.py` / `test_governance.py` / `test_mla_frequency.py`（既有，R2 前已建，本次回归确认 13 passed）
- `data/cattle_global/cattle_australia.db`（DROP 3 空壳表，integrity ok）

**备份位置**：`C:\Users\Scarcity\Desktop\db_backup_2026-09-06_round2\`（cattle_australia.db + -shm/-wal、\_freshness_baseline.json.bak、test_data_integrity.py.bak）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

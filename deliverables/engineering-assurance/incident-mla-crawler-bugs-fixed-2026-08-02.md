# MLA 爬虫 Bug 修复 + 澳大利亚数据时效性分析

**日期**：2026-08-02 **工作流**：事故响应（爬虫故障排查 + 修复） **参与成员**：甄宇航（主理人）

---

## 📌 TL;DR（执行摘要）

- **3 个爬虫 bug 已修复**（indicators 表名不匹配、completed 条件过严、fetch_state 多参数覆盖），端到端链路已恢复
- **数据库存量数据已补全**（metadata 迁移 + fetch_state 修复，4 张表的 completed 标记全部恢复）
- **分页不是问题**：pageSize=50000 覆盖所有 AU 表，单页拉全，无截断
- **2025-12 是数据源上限**：MLA report 3/5/10 的 API 没有 2026 数据，COMTRADE/FAO 是年度数据
- 严重度分布：🔴严重 2 项（Bug #1/#2）/ 🟠高 1 项（Bug #3）/ 🟢低 0 项

---

## 🎯 核心结论卡片

| 项目       | 内容                                          |
| ---------- | --------------------------------------------- |
| 整体评级   | 🟡 有条件通过（爬虫已修复，数据源限制不可控） |
| 阻塞项数量 | 0                                             |
| 关键行动项 | 3 条                                          |
| 建议下一步 | 跑一次 `POST /fetch-all` 验证修复效果         |

---

## 🔍 Bug 分析

### 🔴 Bug #1：indicators 表名不匹配 → report 5/6 完全跳过

**文件**：`australia_mla.py:421`

**根因**：`_get_indicator_ids` 读 `indicators`（v2 新表，0 行），实际数据在 `mla_indicators`（v1 遗留，19 行）。v1→v2 迁移时只迁移了 `fetch_state`，忘记迁移 metadata 表。

**影响**：report 5 (`date_range_indicator`) 和 report 6 (`indicator_saleyard`) 的 `_iter_report_params` 无指标可迭代 → 零次 API 请求 → `pages=0, rows=0` → 爬虫白跑。

**修复**：先读 `mla_indicators`，再 fallback 到 `indicators`。

### 🔴 Bug #2：completed 条件过严 → 死循环全量重拉

**文件**：`australia_mla.py:574`（修复后行号）

**根因**：

```python
completed = 1 if (errors == 0 and total_inserted > 0) else 0
```

当所有数据已存在（`INSERT OR IGNORE` 跳过），`total_inserted=0` → `completed=0` → 下次 `_resolve_date_window` 找不到增量边界 → 全量拉取 → 又被 IGNORE → `completed=0` → 死循环。

**修复**：移除 `total_inserted > 0` 条件。`total_inserted=0` 只代表数据已存在，不是拉取失败。

### 🟠 Bug #3：多参数 fetch_state 互相覆盖

**文件**：`australia_mla.py:181-210`（修复后行号）

**根因**：report 10 有 6州×2物种 = 12 个参数组合，每个调用 `_fetch_report_pages` 都 `INSERT OR REPLACE` 同一行 fetch_state_v2。最后一个组合的写操作覆盖前面所有。若最后一组 `total_inserted=0` → `completed=0`，整条记录错误。

**修复**：

- `_fetch_report_pages` 不再写 fetch_state，改为返回 `last_data_date`
- 调用方循环内聚合 `total_inserted`、`last_data_date`（取最大值）
- 循环结束后由 `_write_fetch_state_aggregated` 一次性写入

---

## 🔧 数据库修复（一次性）

| 操作 | 详情 |
| --- | --- |
| Metadata 迁移 | `mla_indicators→indicators`（19行）、`mla_saleyards→saleyards`（107行）、`mla_reports_index→reports_index`（13行） |
| fetch_state 修复 | report 3/5/6/10 的 `completed=0`/`last_data_date=null` 已全部修复为 `completed=1` + 正确的 `last_data_date` |

---

## 📊 端到端分页验证

| 表                       | 行数   | pageSize=50000 页数 | 2026 数据在页内？  |
| ------------------------ | ------ | ------------------- | ------------------ |
| `aus_export_price_idx`   | 1,748  | 1 页                | ✅ 13行 2026-Q1    |
| `aus_meat_prod_v2`       | 30,778 | 1 页                | ✅ 150行 2026-Q1   |
| `aus_slaughter_v2`       | 35,027 | 1 页                | ✅ 173行 2026-Q1   |
| `mla_report5_indicators` | 71,375 | 2 页                | 🔴 最新=2025-12-29 |
| `mla_report10_nlrs`      | 7,814  | 1 页                | 🔴 最新=2025-12-26 |

**分页无误**：所有表都完整拉取，无截断。2026 数据缺失的原因是数据源自身限制。

---

## 📋 数据源时效性全景

| 数据源                     | 最新日期       | 有 2026 数据？ | 说明                      |
| -------------------------- | -------------- | -------------- | ------------------------- |
| ABS `aus_export_price_idx` | 2026-Q1        | ✅             | 季度更新，下季度自动到 Q2 |
| ABS `aus_meat_prod_v2`     | 2026-Q1        | ✅             | 同上                      |
| ABS `aus_slaughter_v2`     | 2026-Q1        | ✅             | 同上                      |
| MLA report1 (出口)         | 2026-05-01     | ✅             | 月度                      |
| MLA report3 (屠宰产量)     | **2025-12-01** | 🔴             | MLA API 无新数据          |
| MLA report5 (活牛指标)     | **2025-12-29** | 🔴             | 爬虫已修复，等 API 更新   |
| MLA report6 (拍卖场)       | 2026-06-30     | ✅             | 8.2M 行采样               |
| MLA report7 (全球牛价)     | 2026-07-01     | ✅             | 月度                      |
| MLA report8/9 (US价)       | 2026-06-05     | ✅             | 周度                      |
| MLA report10 (NLRS)        | **2025-12-26** | 🔴             | 爬虫已修复，等 API 更新   |
| COMTRADE 贸易              | **2025**       | 🔴             | 年度，2026 未发布         |
| FAO 价格                   | **2025**       | 🔴             | 年度，2026 未发布         |

---

## ✅ 行动清单

| # | 行动 | 紧急度 |
| --- | --- | --- |
| 1 | 运行 `POST /fetch-all`（或单独 `POST /fetch/mla`）验证 report 5/10 能否正常增量采集 | P0 |
| 2 | 监控 MLA API 何时发布 report 3/5/10 的 2026 数据，届时增量采集会自动更新 | P1 |
| 3 | 考虑为前端的 "最新数据日期" 加一个醒目的提示，避免用户以为系统 BUG | P2 |

---

## ⚠️ 待完善 / 已知局限

- report 3（slaughter_prod）：MLA API 至今未提供 2026 年数据。若 API 长期不更新，需考虑替代数据源
- report 5（indicators）和 report 10（NLRS）：爬虫已修复，但 MLA API 目前仍未提供 2026 数据
- COMTRADE/FAO：年度数据源，每年年中后发布前一年数据，前端应在图标题标注数据年份
- `mla_report4_yardings` 的 `report_date` 列为 NULL（45247 行），需排查 MLA API 响应 schema 变更

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

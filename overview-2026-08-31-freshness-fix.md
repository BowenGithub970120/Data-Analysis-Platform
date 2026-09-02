# 新鲜度扫描监测规则修复（2026-08-31）

**提交**：`a69c42ab`（husky 全绿：ruff format/check + check-new-any + commitlint）

## 做了什么

把上一轮全量巡检暴露的「假阳性 CRIT」逐个定位并修复——这些都是**监控规则 bug**，不是数据问题。

### 1. WASDE 未来日期误报（#48）

WASDE 月报含下一营销年度**前瞻预测值**（日期到 2026-12），旧逻辑把原始 MAX 当新鲜度 → 误判 CRIT。

- 新增 `PROJECTION_TABLES` 豁免这类表，加 `not_after` 参数取「最晚已观测日期」（2026-08-10）。

### 2. 基线污染连锁 bug

旧基线存的是原始未来日期（`wasde=2026-12-10`、`canada.statcan=2026-12-31`），新逻辑算观测口径 max 比基线小 → 误报 `regression`。

- **修复 = 监测逻辑变更后重生成基线**（跑一次不带 `--no-baseline` 的扫描即覆盖写观测口径 max）。

### 3. 6 个频率/白名单误标（消除假阳性）

| 表 | 误标 | 实情 | 修正 |
| --- | --- | --- | --- |
| `climate.grace_tws` | 白名单键 `grace.grace_tws` ≠ 监控源 `climate.grace_tws`（重复登记）→ 误报 | 删 climate 段重复项 | 转 WHITELISTED |
| `australia.*`（3 表） | weekly | ABS 实为月粒度 | → monthly |
| `europe.euro_milk_price/comext_beef_trade/euro_slaughter` | monthly | 列仅含年份（年粒度） | → annual |
| `climate.pasture_spei` | weekly | 月频产品（~1 月滞后） | → monthly |

### 4. IPEA 监控盲区闭合（#52）

10 张 IPEA 表此前仅在白名单、**未进 CORE_TABLES** → 既不扫描也不显形。已全部加进 brazil CORE_TABLES：9 张无日期列→WHITELISTED，1 张(deral12)有日期列→WARN stale，全部可见。

## 修复后全量扫描结果

表数 100 → 109，**CRIT 14 → 8**，且剩余 8 个全部是**真实数据陈旧**（非误报）：

| 源 | 表 | 最新 | 滞后 | 性质 |
| --- | --- | --- | --- | --- |
| australia | aus_export_price_idx | 2026-03 | 183d | 真实陈旧 |
| australia | aus_meat_prod_v2 / aus_slaughter_v2 | 2026-06 | 91d | 真实陈旧 |
| uk | uk_deadweight_prices / uk_retail_prices | 2026-07 | 51-58d | 真实陈旧 |
| europe | euro_milk_price | 2024-12 | 608d | **疑似序列停更/适配器仅载历史，需排查** |
| fao | faostat_trade | 2024-01 | 973d | **适配器近期落地，疑似仅载到 2024，需重跑** |
| climate | pasture_soil_moisture | 2025-12 | 273d | GRACE 数据缺口 |

## 下一步（Task #53）

8 张表需跑采集器刷新（一键更新 / `fetch_all` 或单源 `fetch_source`）。

- `euro_milk_price`、`faostat_trade` 滞后 1.5–2.5 年，**先排查适配器再决定是否重跑**，不要盲目刷新。
- bootstrap `FetchService` 需 Session+4 repos 无现成 CLI；外部 API 联网受频限 → 触发一键更新或下轮执行。

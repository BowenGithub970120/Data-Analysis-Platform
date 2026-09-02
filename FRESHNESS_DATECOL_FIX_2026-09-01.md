# freshness_scan 日期列识别修复报告（2026-09-01）

> 配套前序诊断 `DATA_SOURCE_STATUS_2026-09-01.md`。本次落地"修 `_detect_date_column` 支持 year/month/文本日期/week_ending"并消除误报。

## 改动文件

`backend/src/apps/crawler/cattle_global/scripts/freshness_scan.py`

## 1. `_detect_date_column` 扩展识别列

- **DAY_COLUMNS** 新增 `end_dt`（加拿大周度屠宰 `end_dt` 日级列，值 `2026-08-22`）
- 新增 **MONTH_COLUMNS** = `("month","mes","mês")`：仅当表**无年份列**时作为月级日期列使用（如加拿大月度表 `month="2026-08"`、乌拉圭西语 `mes`）
- 优先级（保持不变，铁律：月级列绝不压日级列）：日级 > period_norm > 纯月份(无 year 时) > 文本周期 > 年份
- 年份列若实际存文本日期（如 `nz_livestock.year` = "As at June 30 2025"），仍返回 `is_year=True`，由 `_parse_max_date` 在解析不出年份时 **fallthrough 到文本解析**

## 2. `_parse_single_date` 支持文本日期

新增可解析格式（月份映射表扩展含全称 January..December）：

- `Jul 24, 2026` / `August 21, 2026`（月名+日+年）
- `As at June 30 2025` / `June 30, 2025` / `30 June 2025`（去 `As at/As of` 前缀，支持月日前置/后置）

## 3. `_parse_max_date` is_year 分支修复（关键 bug）

原逻辑：取最大年→构造年末(12-01)→若被 `not_after` 过滤则**直接返回 None（整年丢失）**；且仅识英文 `month` 不识西语 `mes`。修复后：

- 收集 `(year, month)` 对，支持 `month`/`mes`/`mês` 月份列取最细粒度，构造**月末**日期
- `not_after` 过滤时**回退到 ≤not_after 的最近年**（不再整年排除，治好了 oni/usa 年表被误判 None）
- 年份列值实为文本日期（解析不出年份）→ fallthrough 到非年基文本解析

## 4. 频率重分类（自然滞后源，消除误报 CRIT，与 CRIT 7 一致模式）

| 表                        | 原频率  | 新频率      | 理由                         |
| ------------------------- | ------- | ----------- | ---------------------------- |
| climate.oni               | monthly | monthly_lag | NOAA 月度指数源滞后数月      |
| fas_psd.psd_raw           | monthly | annual_slow | WASDE/PSD 年度发布滞后 ~1 年 |
| usa.ers_feed_grains       | weekly  | annual_slow | USDA 年度报告                |
| usa.ers_livestock_outlook | monthly | annual_slow | USDA 年度报告                |
| usa.nass_cattle_inventory | monthly | annual_slow | USDA 年度/季度报告           |
| usa.nass_cold_storage     | monthly | annual_slow | USDA 报告滞后                |
| new_zealand.nz_livestock  | annual  | annual_slow | 年报(6/30)滞后 ~1 年         |

## 验证结果

重跑 `freshness_scan`（已重置基线重建）：**crit=7 / warn=22 / ok=49 / whitelisted=29**。

- **17/18 误报表已正确识别日期**；仅 `nz_weekly_slaughter` 因仅有 `season+week` 周编号列、无标准日期列，保持 None（超出本次 year/month/文本/week_ending 范围）
- 代表修复：
  - `mars.usda_weekly_meat_production` → **2026-08-28**（此前"停 2025-08"是 `week_ending` 字符串排序误导，真实 `report_date` 文本日期已解析）
  - `nz_livestock` → 2025-06-30（文本日期 "As at June 30 2025" 解析成功）
  - `uruguay.inac_faena_*` → 2025-12-31（ano+mes 配套）
  - `usa.ers_feed_grains` / `nass_*` → 2025-12-31（年基 not_after 回退）
  - `canada.*` → 2026-08（monthly）+ 2026-08-22（end_dt）

---

# 续修：残留 CRIT=7 全部清零（同日）

## 6 张乌拉圭 INAC 表：**不是采集缺口，是监控 bug**

实证过程：跑 `fetch_uruguay` → `inserted=31372 / errors=0`，但 6 张表行数与最新月**完全未变**；进一步查库发现它们**含 2026-01..12 全部月份**（如 `inac_faena_bovinos_mensual` 每月 1 行）。

根因：上一轮 is_year 修复中，对每个年份只取 `MAX(month)`。而 2026 年含**未来月占位行**（12 月，在 2026-09 时点为 0 值未填充），构造出的 `2026-12-31` 被 `not_after` 排除 → 整年丢失 → 回退到 2025-12，掩盖了 2026-01..08 的真实观测月。

修复：改为收集每个年份下的**所有**月份（`SELECT DISTINCT month WHERE year = ?`），并对月份做 `1..12` 合法性防护（非法月跳过，避免 `monthrange` 抛错）。

结果：6 张表真实最新 = **2026-08-31**（stale=1 天）→ **OK**。

## usa.exchange_rate：**频率误标**

该表实为**年度平均汇率表**（`year INTEGER PRIMARY KEY`，由 market_prices.db 的日度 USD/CNY 按年聚合为年均值），却在 CORE_TABLES 标了 `daily`（crit=10）。最新完整年=2025 属正常语义。

修复：频率 `daily` → `annual`（warn380/crit400）。结果：stale=244 → **OK**。

## 最终验证

重跑 `freshness_scan`：**crit=0 / warn=22 / ok=56 / whitelisted=29**，退出码 0。原 7 张 CRIT 全部转 OK；此前已修复的 17 张表与 CRIT 7 表抽样核对**无回归** （uk_retail OK / uk_deadweight WARN 10d / aus_slaughter_v2 OK / canada OK / mars OK / oni OK / psd_raw OK / nz_livestock OK / ers_feed_grains OK / faostat_trade WARN 974d）。

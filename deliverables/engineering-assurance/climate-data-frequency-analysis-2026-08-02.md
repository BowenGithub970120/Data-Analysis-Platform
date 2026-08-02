# 气候数据源更新频率全量分析

**日期**：2026-08-02
**工作流**：数据源审计
**范围**：cattle_climate.db 全部 20 个 NOAA/NASA/BOM 指数 + 9 个辅助数据源

---

## 📌 TL;DR

- 20 个气候指数中 15 个为月频、2 个周频、1 个日频、2 个季频
- **月频数据统一在每月 5-15 号更新上月**，在此之前拉取是浪费（得到 -999.9 占位符）
- **周频数据有明确更新日**：BOM IOD 周一、CFTC COT 周二、USDA NASS 周一
- 3 个 PSL correlation 源（tni/tna_tsa/whwp）停在 2025-12，疑似年度批次更新
- **建议按频率分层拉取**，而非每次 fetch-all 全拉

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 月频源数量 | 15 个 |
| 月频最佳拉取窗口 | **每月 8-15 号** |
| 周频源数量 | 4 个（nino_weekly/iod_weekly/cftc_cot/nass_*） |
| 日频源数量 | 3 个（mjo_rmm/pasture_weather/grain_futures） |
| 已知滞后源 | 5 个（nino_weekly源文件过期/tni/tna_tsa/whwp/qbo） |
| 建议下一步 | 实现 `last_data_date` 驱动的智能跳过 |

---

## 📊 逐源频率详情

### 日频（建议每天拉）

| 数据源 | 表名 | 源最新 | 更新说明 |
|--------|------|--------|---------|
| mjo_rmm | omi_daily | 2026-06-24 | NOAA PSL OMI daily，~40天发布延迟正常 |
| pasture_weather_daily | pasture_weather_daily | 2026-08-02 | Open-Meteo 实时天气 |
| grain_futures | grain_futures | 2026-07-15 | CME 谷物期货，交易日更新 |

### 周频（建议每周拉一次）

| 数据源 | 表名 | 源最新 | 更新日 | 说明 |
|--------|------|--------|--------|------|
| nino_weekly | nino_weekly | 2026-07-01 | 每周三 | ⚠️ 源文件 wksst8110.for 停在2021-01，DB数据来源待确认 |
| iod_weekly | iod_weekly | 2026-07-26 | 每周一 | BOM 周度 IOD，可靠 |
| cftc_cot | cftc_cot | 2026-07-28 | 每周二 | CFTC 持仓报告（上周五数据） |
| nass_crop_progress | nass_crop_progress | 2026-07-26 | 每周一 | USDA NASS |
| nass_pasture_condition | nass_pasture_condition | 2026-07-26 | 每周一 | USDA NASS |

### 月频（建议每月 8-15 号拉一次）

这些数据源**全部在每月上旬更新上月数据**。例如 8 月 5-10 号才会出现 7 月数据。

| 数据源 | 表名 | 源最新 | 占位符 | 说明 |
|--------|------|--------|--------|------|
| nino_sst | nino_sst | 2026-06 | - | CPC Niño SST，可靠 |
| soi | soi | 2026-06 | -999.9 | CPC SOI，7月=占位符（正常，等8月更新） |
| pdo | pdo | 2026-06 | 99.99 | NCEI ERSSTv5 PDO，7月=占位符 |
| nao | nao | 2026-06 | - | CPC NAO |
| ao_aao | ao_aao | 2026-06 | - | CPC AO |
| amo | amo | 2026-06 | - | NCEI ERSSTv5 AMO |
| iod | iod | 2026-06 | - | CPC ERSSTv5 DMI |
| teleconn | teleconn | 2026-06 | - | CPC PNA |
| nino34_bom | nino34_bom | 2026-06 | -99.99 | PSL Nino3.4 ERSSTv6，7月=占位符 |
| nasa_gistemp | nasa_gistemp | 2026-06 | *** | NASA GISTEMP v4，月中更新 |
| pasture_weather_monthly | pasture_weather_monthly | 2026-08 | - | Open-Meteo，实时 |
| pasture_spei | pasture_spei | 2026-08 | - | SPEI 全球干旱，~1周延迟 |
| us_pdsi_state | us_pdsi_state | 2026-06 | - | NOAA NCEI PDSI，4-6周延迟 |

### 双月/季度

| 数据源 | 表名 | 源最新 | 更新说明 |
|--------|------|--------|---------|
| oni | oni | 2026 AMJ (4-6月) | CPC 季度 ONI，滞后~2周。最佳窗口：1/4/7/10月底 |
| roni | roni | 2026 AMJ (4-6月) | 同上 |
| mei | mei | 2026-06 (MJ) | PSL MEI.v2，双月滚动 |

### 已知滞后/问题源

| 数据源 | 问题 | 严重度 |
|--------|------|--------|
| nino_weekly | 源 URL (wksst8110.for) 只到 2021-01，但 DB 有 2026-07 数据。**需要确认实际数据来源** | 🟠高 |
| tni | PSL correlation data 停在 2025-12，疑似年度批次 | 🟡中 |
| tna_tsa | 同上 | 🟡中 |
| whwp | 同上 | 🟡中 |
| qbo | 只到 2026-02，PSL 更新频率低 | 🟡中 |
| pasture_ndvi | NASA POWER API 截止 2025-12-31 | 🟡中 |

---

## 💡 智能跳过策略建议（不改代码，仅分析）

当前问题：每次 fetch-all 全拉 43 源（含 20 个气候指数），大量月频数据在月初拉取得到占位符。

### 策略 A：基于 last_data_date 的简单跳过（最小改动）

```
if grain == '月' and last_data_date 是上个月:
    跳过（等本月 10 号之后再拉）
if grain == '周' and last_data_date 在 7 天内:
    跳过
if grain == '日' and last_data_date 在 24 小时内:
    跳过
```

**问题**：无法处理 NOAA 占位符情况（例如 8 月 1 号拉 soi 得到 7 月 -999.9，被当成"有数据"跳过）。

### 策略 B：基于日历的拉取窗口（推荐）

```
月频数据：仅在每月 8-28 号拉取（避开月初占位符期）
周频数据：仅在每周二/三拉取（对应数据发布时间）
日频数据：每天拉取
季频数据：仅在 1/4/7/10 月 15-30 号拉取
```

**优点**：简单可靠，不依赖数据质量判断
**缺点**：需要硬编码窗口，不够灵活

### 策略 C：占位符检测 + last_data_date（最稳健）

```
拉取 → 解析 → 如果最新月份是占位符(-999.9/99.99/***) → 不更新 fetch_state → 下次继续尝试
如果最新月份是真实数据 → 更新 fetch_state.last_data_date
增量模式下：比较当前日期与 last_data_date + 预期更新周期，决定是否跳过
```

**优点**：最智能，自动适应各源延迟
**缺点**：改动较大

---

## ✅ 建议行动清单

| # | 行动 | 紧急度 |
|---|------|--------|
| 1 | 确认 nino_weekly 的实际数据来源（源文件过期但 DB 有数据） | P1 |
| 2 | 评估 tni/tna_tsa/whwp 是否为年度批次更新，考虑标记为低频源 | P2 |
| 3 | 后续实现智能跳过时，建议用策略 B（日历窗口）作为 MVP，策略 C 作为长期方案 | P2 |
| 4 | 考虑为 fetch_state 增加 `frequency` 和 `next_expected_update` 字段 | P3 |

---

> 本报告由工程保障团队 AI 协作生成。数据基于 2026-08-02 实际 HTTP 抓取和数据库查询。

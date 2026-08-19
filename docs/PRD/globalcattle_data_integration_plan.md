# GlobalCattle 牛肉产业链数据接入方案

> **版本**: 1.0 | **日期**: 2026-07-17 | **作者**: 高级数据分析师  
> **基于**: 13 个源 DB 审计报告 + 35 个后端 adapter/collector 代码审计

---

## 目录

1. [总体策略](#1-总体策略)
2. [模块一：CFTC COT 期货持仓](#2-模块一cftc-cot-期货持仓)
3. [模块二：CBOT/CME 谷物&活畜期货](#3-模块二cbotcme-谷物活畜期货)
4. [模块三：NASS 冷库/牧草/干旱三件套](#4-模块三nass-冷库牧草干旱三件套)
5. [模块四：ERS 饲料谷物 & 畜牧展望](#5-模块四ers-饲料谷物--畜牧展望)
6. [模块五：USDA WASDE 月度供需展望](#6-模块五usda-wasde-月度供需展望)
7. [模块六：EU MARS 作物监测](#7-模块六eu-mars-作物监测)
8. [模块七：汇率数据（BRL/ARS）](#8-模块七汇率数据brlars)
9. [模块八：海运冷藏运费指数](#9-模块八海运冷藏运费指数)
10. [模块九：全球 GDP/人均收入](#10-模块九全球-gdp人均收入)
11. [模块十：ASF 非洲猪瘟疫情数据](#11-模块十asf-非洲猪瘟疫情数据)
12. [前端集成方案](#12-前端集成方案)
13. [实施路线图](#13-实施路线图)

---

## 1. 总体策略

### 1.1 三层分级

| 层级 | 定义 | 本批模块 | 交付周期 |
| --- | --- | --- | --- |
| 🟢 **L1 - 直接激活** | 后端 adapter+collector 已完成，仅需调度激活 + 前端 API 暴露 | CFTC COT、Grain/Cattle Futures、NASS 三件套、ERS 双件、MARS | 2-3天/模块 |
| 🟡 **L2 - 补齐 Collect** | 后端 adapter 已有，缺 collector，需新建 | USDA WASDE | 3-5天/模块 |
| 🔴 **L3 - 全新建设** | 无现有代码，需 adapter + collector + API + 前端 | 汇率、运费、GDP、ASF | 5-8天/模块 |

### 1.2 数据库分布策略

```
现有 DB：
  cattle_usa.db       ← USA 主库（36 表, 186MB）
  cattle_climate.db   ← 气候库（42 表, 28MB）
  cattle_brazil.db    ← 巴西库（14 表, 9MB）
  cattle_europe.db    ← 欧洲库（3 表, 50MB）

新增表分配：
  cattle_usa.db       ← + cftc_cot（已建 DDL）、nass_cold_storage（已建 DDL）、
                         nass_pasture_condition（已建 DDL）、us_drought_monitor（已建 DDL）、
                         ers_feed_grains（已建 DDL）、ers_livestock_outlook（已建 DDL）
  cattle_climate.db   ← + grain_futures（已建 DDL）、mars_crop_monitor（已建 DDL）
  cattle_global.db    ← + exchange_rates（新建）、reefer_freight（新建）
  cattle_global.db    ← + global_gdp（新建）、asf_outbreaks（新建）
```

---

## 2. 模块一：CFTC COT 期货持仓

### 2.1 数据概况

| 属性 | 值 |
| --- | --- |
| **数据源** | CFTC Commitments of Traders (COT) Disaggregated Futures |
| **覆盖品种** | 活牛 (code=057)、育肥牛 (code=061) |
| **频率** | 每周（周二截止，周五发布） |
| **历史范围** | 2006 至今（CFTC 公共档案） |
| **存储库** | `cattle_usa.db` / 表 `cftc_cot` |
| **后端就绪度** | ✅ adapter (`cftc_cot_adapter.py`) + collector (`cftc_cot_collector.py`) + registry 已注册 |

### 2.2 字段定义

| 字段                   | 类型 | 说明                                 | 单位 |
| ---------------------- | ---- | ------------------------------------ | ---- |
| `report_date`          | TEXT | 报告日期 (YYYY-MM-DD)                | —    |
| `commodity_code`       | TEXT | CFTC 品种代码 (057/061)              | —    |
| `commodity_name`       | TEXT | 品种名称 (Live Cattle/Feeder Cattle) | —    |
| `prod_merc_long`       | REAL | 生产商/贸易商多头持仓                | 手   |
| `prod_merc_short`      | REAL | 生产商/贸易商空头持仓                | 手   |
| `managed_money_long`   | REAL | 管理基金多头持仓                     | 手   |
| `managed_money_short`  | REAL | 管理基金空头持仓                     | 手   |
| `managed_money_spread` | REAL | 管理基金套利持仓                     | 手   |
| `other_rept_long`      | REAL | 其他报告商多头持仓                   | 手   |
| `other_rept_short`     | REAL | 其他报告商空头持仓                   | 手   |
| `total_long`           | REAL | 总多头持仓                           | 手   |
| `total_short`          | REAL | 总空头持仓                           | 手   |
| `conc_gross_le4_long`  | REAL | 前4大交易商多头集中度                | %    |
| `conc_gross_se4_short` | REAL | 前4大交易商空头集中度                | %    |

约束：`UNIQUE(report_date, commodity_code)`

### 2.3 派生指标（前端实时计算）

| 派生指标 | 公式 | 说明 |
| --- | --- | --- |
| `net_managed_money_position` | `managed_money_long - managed_money_short` | 基金净多/净空——核心资金面信号 |
| `net_prod_merc_position` | `prod_merc_long - prod_merc_short` | 产业净套保——反映现货商预期 |
| `speculative_pressure_index` | `(net_managed_money / total_long) * 100` | 投机压力指数 |
| `cot_sentiment_zscore` | `(net_managed_money - μ_52w) / σ_52w` | 标准化持仓情绪 |
| `long_short_ratio` | `total_long / total_short` | 多空比 |

### 2.4 后端 API

**CPI 批处理：** 已在 router.py 中自动注册为数据源 `"cftc_cot"`，通过以下端点操作：

| 方法   | 端点                                     | 说明     |
| ------ | ---------------------------------------- | -------- |
| `POST` | `/api/v1/cattle-global/fetch/cftc_cot`   | 触发采集 |
| `GET`  | `/api/v1/cattle-global/sources/cftc_cot` | 查看状态 |

**新增业务查询 API：**

```
GET /api/v1/cattle-global/cot/net-position
  参数: commodity_code (str, 默认 "057"), lookback_weeks (int, 默认 52)
  返回: { dates[], live_net[], feeder_net[], managed_money_long[], managed_money_short[] }

GET /api/v1/cattle-global/cot/sentiment
  参数: commodity_code (str, 默认 "057")
  返回: { dates[], sentiment_zscore[], spec_pressure[] }

GET /api/v1/cattle-global/cot/latest
  参数: 无
  返回: { report_date, live: {net, long, short}, feeder: {net, long, short} }
```

**API 路由实现路径：** 新建 `backend/src/apps/crawler/cattle_global/api/cot.py`，注册到 `router.py` 的 `api_router.include_router(cot_router)`。

### 2.5 前端 TypeScript API 层

在 `src/api/market/cattle-global.ts` 新增方法：

```typescript
// 获取 CFTC COT 净持仓时间序列
export function getCftcNetPosition(params: { commodity_code?: string; lookback_weeks?: number }) {
  return api.get('/cot/net-position', { params })
}

// 获取 CFTC COT 持仓情绪指标
export function getCftcSentiment(params: { commodity_code?: string }) {
  return api.get('/cot/sentiment', { params })
}

// 获取 CFTC COT 最新快照
export function getCftcLatest() {
  return api.get('/cot/latest')
}
```

### 2.6 前段 TypeScript 类型定义

在 `src/types/cattle-global/cot.ts` (新建)：

```typescript
export interface CftcNetPositionPoint {
  date: string
  live_net: number
  feeder_net: number
  managed_money_long: number
  managed_money_short: number
}

export interface CftcSentimentPoint {
  date: string
  sentiment_zscore: number | null
  spec_pressure: number
}

export interface CftcLatestSnapshot {
  report_date: string
  live: { net: number; long: number; short: number }
  feeder: { net: number; long: number; short: number }
}
```

### 2.7 前段展示位置

- 新建组件 `src/views/market-analysis/cattle-global/components/us/CftcCotSection.vue`
- 嵌入 `USADashboard.vue` 中，与 `USABeefPriceComposite`、`USALiveCattleComposite` 并列
- 图表类型：双轴面积图（基金净多/净空）+ 价格叠加线（CME 活牛期货连续价）

---

## 3. 模块二：CBOT/CME 谷物&活畜期货

### 3.1 数据概况

| 属性 | 值 |
| --- | --- |
| **数据源** | Yahoo Finance (yfinance) |
| **覆盖品种** | ZC=F(玉米)、ZS=F(大豆)、ZM=F(豆粕)、ZL=F(豆油)、ZW=F(小麦)、KE=F(硬红冬麦)、ZO=F(燕麦)、**LE=F(CME活牛)**、**GF=F(CME育肥牛)**、HE=F(瘦肉猪)、DC=F(三级牛奶) |
| **频率** | 日度 |
| **历史范围** | 2020-01-01 起增量 |
| **存储库** | `cattle_climate.db` / 表 `grain_futures` |
| **后端就绪度** | ✅ adapter (`grain_futures_adapter.py`) + collector (`grain_futures_collector.py`) + registry 已注册 |

### 3.2 字段定义

| 字段          | 类型 | 说明                  | 单位         |
| ------------- | ---- | --------------------- | ------------ |
| `date`        | TEXT | 交易日期 (YYYY-MM-DD) | —            |
| `symbol`      | TEXT | 期货合约代码          | —            |
| `symbol_name` | TEXT | 合约中文名            | —            |
| `open`        | REAL | 开盘价                | USD/合约单位 |
| `high`        | REAL | 最高价                | 同上         |
| `low`         | REAL | 最低价                | 同上         |
| `close`       | REAL | 收盘价                | 同上         |
| `volume`      | REAL | 成交量                | 手           |

约束：`UNIQUE(date, symbol)`

### 3.3 11 个品种一览

| Symbol | 中文名            | 合约单位   | 产业链关联    |
| ------ | ----------------- | ---------- | ------------- |
| `ZC=F` | CBOT玉米连续      | USD/蒲式耳 | 饲料成本 50%+ |
| `ZS=F` | CBOT大豆连续      | USD/蒲式耳 | 豆粕原料      |
| `ZM=F` | CBOT豆粕连续      | USD/短吨   | 蛋白质饲料    |
| `ZL=F` | CBOT豆油连续      | USD/磅     | 油脂成本      |
| `ZW=F` | CBOT小麦连续      | USD/蒲式耳 | 替代饲料      |
| `KE=F` | KC硬红冬小麦      | USD/蒲式耳 | 饲料替代      |
| `ZO=F` | CBOT燕麦连续      | USD/蒲式耳 | 饲料原料      |
| `LE=F` | **CME活牛期货**   | USD/磅     | 活牛定价基准  |
| `GF=F` | **CME育肥牛期货** | USD/磅     | 架子牛定价    |
| `HE=F` | CME瘦肉猪期货     | USD/磅     | 替代蛋白      |
| `DC=F` | CME三级牛奶       | USD/英担   | 乳制品        |

### 3.4 派生指标（前端实时计算）

| 派生指标            | 公式                                | 说明                      |
| ------------------- | ----------------------------------- | ------------------------- |
| `feed_cost_index`   | `ZC*40 + ZM*0.8 + ZW*10` / 加权公式 | 综合饲料成本指数          |
| `live_cattle_ma_20` | LE=F 20日均线                       | 短期趋势                  |
| `live_cattle_ma_60` | LE=F 60日均线                       | 中期趋势                  |
| `crush_spread`      | LE=F - (ZC*系数 + ZM*系数)          | 养殖利润模拟              |
| `corn_live_ratio`   | ZC=F / LE=F                         | 玉米/活牛比——价值回归信号 |
| `volatility_20d`    | LE=F 20日年化波动率                 | 风险指标                  |

### 3.5 后端 API

**新增业务查询 API：**

```
GET /api/v1/cattle-global/grain-futures/ohlc
  参数: symbols (str, CSV格式), start_date (str), end_date (str)
  返回: { [symbol]: { dates[], open[], high[], low[], close[], volume[] } }

GET /api/v1/cattle-global/grain-futures/feed-index
  参数: start_date (str), end_date (str)
  返回: { dates[], feed_index[], corn[], soymeal[], wheat[] }

GET /api/v1/cattle-global/grain-futures/cattle-futures
  参数: start_date (str), end_date (str)
  返回: { dates[], live_cattle[], feeder_cattle[], lean_hog[] }

GET /api/v1/cattle-global/grain-futures/spreads
  参数: start_date (str), end_date (str)
  返回: { dates[], corn_live_ratio[], crush_spread_estimate[] }

GET /api/v1/cattle-global/grain-futures/symbols
  参数: 无
  返回: { symbols: [{code, name, unit, category}] }
```

**API 路由实现路径：** 新建 `backend/src/apps/crawler/cattle_global/api/grain_futures.py`，注册到 `router.py`。

### 3.6 前端实现

**API 层** (`src/api/market/cattle-global.ts`)：

```typescript
export function getGrainFuturesOhlc(params: {
  symbols: string
  start_date?: string
  end_date?: string
})
export function getFeedCostIndex(params: { start_date?: string; end_date?: string })
export function getCattleFutures(params: { start_date?: string; end_date?: string })
export function getFuturesSpreads(params: { start_date?: string; end_date?: string })
export function getFuturesSymbols()
```

**类型定义** (`src/types/cattle-global/grain-futures.ts`):

```typescript
export interface FuturesOhlcData {
  [symbol: string]: {
    dates: string[]
    open: number[]
    high: number[]
    low: number[]
    close: number[]
    volume: number[]
  }
}

export interface FeedCostIndexPoint {
  date: string
  feed_index: number
  corn: number
  soymeal: number
  wheat: number
}

export interface CattleFuturesPoint {
  date: string
  live_cattle: number
  feeder_cattle: number
  lean_hog: number
}
```

**展示位置：**

- 新建 `src/views/market-analysis/cattle-global/components/us/USAGrainFuturesSection.vue`
- 嵌入 `USADashboard.vue` 中饲料成本分析区域
- 图表类型：K线图 (LE=F) + 叠加玉米/豆粕线（次坐标轴）
- 新独立 KPI：玉米/活牛比卡片、养殖利润变动率

---

## 4. 模块三：NASS 冷库/牧草/干旱三件套

### 4.1 NASS 冷冻肉库存 (Cold Storage)

#### 数据概况

| 属性           | 值                                       |
| -------------- | ---------------------------------------- |
| **数据源**     | USDA NASS Quick Stats API                |
| **采集方式**   | REST API (`api_GET`)                     |
| **频率**       | 月度                                     |
| **存储库**     | `cattle_usa.db` / 表 `nass_cold_storage` |
| **后端就绪度** | ✅ adapter + collector + registry 已注册 |
| **环境依赖**   | 需环境变量 `USDA_NASS_API_KEY`           |

#### 字段定义

| 字段                | 类型    | 说明                              |
| ------------------- | ------- | --------------------------------- |
| `year`              | INTEGER | 年份                              |
| `period_type`       | TEXT    | 周期类型 (POINT IN TIME)          |
| `period_desc`       | TEXT    | 周期描述 (END OF JAN...)          |
| `commodity_desc`    | TEXT    | 商品 (BEEF/PORK/TURKEYS/CHICKENS) |
| `short_desc`        | TEXT    | 精确描述 (NASS short_desc)        |
| `statisticcat_desc` | TEXT    | 统计类别 (STOCKS)                 |
| `unit_desc`         | TEXT    | 单位 (LB)                         |
| `value`             | REAL    | 库存量（磅）                      |
| `state_name`        | TEXT    | 州名 (US TOTAL)                   |
| `state_alpha`       | TEXT    | 州缩写                            |

约束：`UNIQUE(year, period_desc, commodity_desc, short_desc, statisticcat_desc, state_name)`

#### 派生指标

| 派生指标                  | 说明                                  |
| ------------------------- | ------------------------------------- |
| `beef_storage_mlb`        | 牛肉冻品库存（百万磅）                |
| `pork_storage_mlb`        | 猪肉冻品库存                          |
| `beef_storage_yoy`        | 牛肉库存同比                          |
| `beef_storage_mom`        | 牛肉库存环比                          |
| `beef_pork_storage_ratio` | 牛肉/猪肉库存比——替代效应信号         |
| `days_of_supply`          | 库存可供应天数 = 库存 / (月消费 ÷ 30) |

#### 后端 API

```
GET /api/v1/cattle-global/cold-storage/series
  参数: commodity (str, 默认 "BEEF"), lookback_months (int, 默认 60)
  返回: { months[], beef_lb[], beef_yoy[], pork_lb[], total_red_meat_lb[] }

GET /api/v1/cattle-global/cold-storage/latest
  参数: 无
  返回: { latest_month, beef_mlb, beef_yoy, pork_mlb, pork_yoy, chicken_mlb }
```

已存在 API 路由：`backend/src/apps/crawler/cattle_global/api/cold_storage.py`（router.py 中已注册）

#### 前端展示位置

- 新建 `src/views/market-analysis/cattle-global/components/us/USAColdStorageSection.vue`
- 嵌入 `USADashboard.vue` 供需缓冲区域
- 图表：堆叠面积图（牛肉/猪肉/鸡肉库存）+ 同比变化标签

---

### 4.2 NASS 牧草状况评级 (Pasture Condition)

#### 数据概况

| 属性 | 值 |
| --- | --- |
| **数据源** | USDA NASS Quick Stats API (Crop Progress) |
| **频率** | 周度（生长季 4-11月） |
| **存储库** | `cattle_usa.db` / 表 `nass_pasture_condition` |
| **后端就绪度** | ✅ adapter (`nass_pasture_crop_adapter.py`) + collector (`nass_pasture_condition_collector.py`) + registry 已注册 |

#### 字段定义

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `year` | INTEGER | 年份 |
| `week_ending` | TEXT | 周截止日 |
| `state_alpha` | TEXT | 州缩写 |
| `state_name` | TEXT | 州名 |
| `condition_category` | TEXT | 评级等级 (VP/P/F/G/EXC) |
| `condition_pct` | REAL | 该等级占比 % |
| `pasture_condition_index` | REAL | 加权指数 (Excellent*1 + Good*0.75 + Fair*0.5 + Poor*0.25 + VeryPoor\*0) |

#### 派生指标

| 指标           | 说明                       |
| -------------- | -------------------------- |
| `national_pci` | 全国加权牧草指数           |
| `texas_pci`    | 德州牧草指数（最大养牛州） |
| `pci_3yr_min`  | 3年最低值——干旱信号        |
| `pci_yoy_diff` | 同比变化——恢复/恶化信号    |

#### 后端 API

```
GET /api/v1/cattle-global/pasture/condition
  参数: state (str, 默认 "US"), lookback_weeks (int), start_year (int)
  返回: { weeks[], pci[], vp_pct[], p_pct[], f_pct[], g_pct[], exc_pct[] }

GET /api/v1/cattle-global/pasture/states
  参数: 无
  返回: { states: [{alpha, name, latest_pci, yoy_change}] }
```

API 路由：新建 `backend/src/apps/crawler/cattle_global/api/pasture.py`

#### 前端展示位置

- 新建 `src/views/market-analysis/cattle-global/components/forage/USAPastureSection.vue`
- 嵌入 `USAForageSection.vue` 牧草子区域
- 图表：100% 堆叠面积（VP→EXC 各等级占比）+ PCI 趋势线 + 关键州迷你热力图

---

### 4.3 美国干旱监测 (Drought Monitor)

#### 数据概况

| 属性 | 值 |
| --- | --- |
| **数据源** | USDA Drought Monitor REST API |
| **频率** | 每周 |
| **历史范围** | 2000-01-01 至今 |
| **存储库** | `cattle_usa.db` / 表 `us_drought_monitor` |
| **后端就绪度** | ✅ adapter (`us_drought_monitor_adapter.py`) + collector (`us_drought_collector.py`) + registry 已注册 |

#### 字段定义

| 字段                  | 类型    | 说明                           | 单位     |
| --------------------- | ------- | ------------------------------ | -------- |
| `week_start`          | TEXT    | 周起始日 (YYYY-MM-DD)          | —        |
| `week_end`            | TEXT    | 周结束日                       | —        |
| `drought_level`       | TEXT    | 干旱等级 (None/D0/D1/D2/D3/D4) | —        |
| `area_pct`            | REAL    | 该等级面积占比                 | %        |
| `area_sqmi`           | REAL    | 该等级面积                     | 平方英里 |
| `total_area_pct`      | REAL    | 累计占比                       | %        |
| `population_affected` | INTEGER | 受影响人口                     | 人       |

约束：`UNIQUE(week_start, drought_level)`

DM 等级说明：

- `None`：无干旱
- `D0`：异常干燥（Abnormally Dry）
- `D1`：中度干旱（Moderate Drought）
- `D2`：严重干旱（Severe Drought）
- `D3`：极端干旱（Extreme Drought）
- `D4`：异常干旱（Exceptional Drought）

#### 派生指标

| 指标                       | 公式                        | 说明                          |
| -------------------------- | --------------------------- | ----------------------------- |
| `drought_severity_index`   | `D1*1 + D2*2 + D3*3 + D4*4` | 综合干旱严重度                |
| `d1_d4_pct`                | D1 + D2 + D3 + D4           | 总体上受旱面积                |
| `d3_d4_pct`                | D3 + D4                     | 严重+极端干旱（牧区停产风险） |
| `cattle_state_drought_pct` | 15 个养牛州加权平均         | 牛肉供给风险指数              |

#### 后端 API

```
GET /api/v1/cattle-global/drought/series
  参数: lookback_weeks (int, 默认 520)
  返回: { weeks[], none_pct[], d0_pct[], d1_pct[], d2_pct[], d3_pct[], d4_pct[], dsi[] }

GET /api/v1/cattle-global/drought/latest
  参数: 无
  返回: { week_start, week_end, d1_d4_pct, d3_d4_pct, dsi, prev_week_d1_d4 }
```

API 路由：新建 `backend/src/apps/crawler/cattle_global/api/drought.py`

#### 前端展示位置

- 新建 `src/views/market-analysis/cattle-global/components/us/USADroughtSection.vue`
- 与 `USAPastureSection.vue` 组成牧区健康双联卡
- 图表：水平堆叠面积（D0→D4 逐级展开）+ 养牛州迷你地图热力
- 与 `usa_pdsi`（已有 SPEI/PDSI 数据）联动展示长期+短期干旱信号

---

## 5. 模块四：ERS 饲料谷物 & 畜牧展望

### 5.1 ERS 饲料谷物供需 (Feed Grains)

#### 数据概况

| 属性 | 值 |
| --- | --- |
| **数据源** | USDA ERS Feed Grains Yearbook CSV |
| **频率** | 年度 |
| **覆盖商品** | Corn、Sorghum、Barley、Oats |
| **存储库** | `cattle_usa.db` / 表 `ers_feed_grains` |
| **后端就绪度** | ✅ adapter (`ers_feed_grains_adapter.py`) + collector (`ers_feed_grains_collector.py`) + registry 已注册 |

#### 字段定义

| 字段         | 类型    | 说明                                         |
| ------------ | ------- | -------------------------------------------- |
| `commodity`  | TEXT    | 商品 (Corn/Sorghum/Barley/Oats)              |
| `metric`     | TEXT    | 指标 (Feed Use/Production/Stocks/Exports...) |
| `unit`       | TEXT    | 单位                                         |
| `year`       | INTEGER | 年份                                         |
| `value`      | REAL    | 数值                                         |
| `source_url` | TEXT    | 源URL                                        |

约束：`UNIQUE(commodity, metric, year)`

#### 派生指标

| 指标                     | 说明                     |
| ------------------------ | ------------------------ |
| `corn_feed_use_pct`      | 玉米饲用占比             |
| `corn_stocks_to_use`     | 库存消费比——价格压力指标 |
| `feed_grains_total_feed` | 四种谷物饲用总量         |

#### 后端 API

已存在 API 路由：`backend/src/apps/crawler/cattle_global/api/ers_feed_grains.py`（router.py 中已注册）

**现有端点：**

```
GET /api/v1/cattle-global/ers-feed-grains/summary
GET /api/v1/cattle-global/ers-feed-grains/series
  参数: commodity, metric, start_year, end_year
```

**前端展示位置：**

- `USAFeedComposite.vue` 中新增 ERS Feed Grains KPI 卡片
- 图表：玉米/大豆 Feed Use 年度柱状图 + Stocks-to-Use 比率折线

---

### 5.2 ERS 畜牧展望 (Livestock Outlook)

#### 数据概况

| 属性 | 值 |
| --- | --- |
| **数据源** | USDA ERS Livestock and Meat Domestic Data |
| **频率** | 年度 + 季度预测 |
| **存储库** | `cattle_usa.db` / 表 `ers_livestock_outlook` |
| **后端就绪度** | ✅ adapter (`ers_livestock_outlook_adapter.py`) + collector (`ers_livestock_outlook_collector.py`) + registry 已注册 |

#### 字段定义

| 字段          | 类型    | 说明                                                 |
| ------------- | ------- | ---------------------------------------------------- |
| `category`    | TEXT    | 类别 (production/consumption/exports/imports/prices) |
| `metric`      | TEXT    | 指标名称                                             |
| `unit`        | TEXT    | 单位                                                 |
| `year`        | INTEGER | 年份                                                 |
| `quarter`     | TEXT    | 季度                                                 |
| `value`       | REAL    | 数值                                                 |
| `is_forecast` | INTEGER | 是否预测值 (0=历史, 1=预测)                          |
| `source_url`  | TEXT    | 源URL                                                |

约束：`UNIQUE(category, metric, year, quarter)`

#### 派生指标

| 指标                       | 说明         |
| -------------------------- | ------------ |
| `beef_production_forecast` | 牛肉产量预测 |
| `steer_price_forecast`     | 阉牛价格预测 |
| `per_capita_consumption`   | 人均牛肉消费 |
| `export_import_balance`    | 净出口量     |

#### 后端 API

已存在 API 路由：`backend/src/apps/crawler/cattle_global/api/ers_livestock_outlook.py`

```
GET /api/v1/cattle-global/ers-livestock-outlook/summary
GET /api/v1/cattle-global/ers-livestock-outlook/series
  参数: category, metric, start_year, end_year
```

**前端展示位置：**

- `USALiveCattleComposite.vue` 中新增 ERS 生产/消费/价格预测线
- 图表：历史（实线）+ 预测（虚线）对比图

---

## 6. 模块五：USDA WASDE 月度供需展望

### 6.1 数据概况

| 属性           | 值                                                          |
| -------------- | ----------------------------------------------------------- |
| **数据源**     | USDA WASDE (World Agricultural Supply and Demand Estimates) |
| **频率**       | 月度（每月10日前后发布）                                    |
| **覆盖商品**   | Corn、Soybeans、Soybean Meal、Wheat                         |
| **存储库**     | `cattle_climate.db` / 表 `usda_wasde` (新建)                |
| **后端就绪度** | 🔴 adapter 已有 (`usda_wasde.py`)，缺 collector 和 DDL      |

### 6.2 字段定义（DDL 新建）

```sql
CREATE TABLE IF NOT EXISTS usda_wasde (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,        -- WASDE 报告日期
    commodity TEXT NOT NULL,          -- Corn/Soybeans/Soybean Meal/Wheat
    metric TEXT NOT NULL,             -- Production/Domestic Consumption/Exports/...
    marketing_year TEXT NOT NULL,     -- 作物年度 (如 "2025/26")
    unit TEXT NOT NULL DEFAULT '',    -- 单位
    value REAL,                       -- 估计值
    is_forecast INTEGER DEFAULT 0,    -- 1=预测, 0=历史
    source_url TEXT NOT NULL DEFAULT '',
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, commodity, metric, marketing_year)
)
```

### 6.3 关注指标

| Metric               | 英文                 | 中文       | 对养牛业意义 |
| -------------------- | -------------------- | ---------- | ------------ |
| Production           | Production           | 产量       | 饲料供给     |
| Domestic Consumption | Domestic Consumption | 国内消费   | 饲料需求     |
| Exports              | Exports              | 出口       | 全球可出口量 |
| Imports              | Imports              | 进口       | 补充供给     |
| Ending Stocks        | Ending Stocks        | 期末库存   | 供需缓冲     |
| Stocks-to-Use        | Stocks-to-Use        | 库存消费比 | 定价核心     |
| Yield                | Yield                | 单产       | 供给能力     |
| Area Harvested       | Area Harvested       | 收获面积   | 供给潜力     |

### 6.4 后端实现

**新建 Collector：** `backend/src/apps/crawler/cattle_global/infrastructure/collectors/wasde_collector.py`

```python
class WasdeCollector(BaseCollector):
    source_name = "wasde"
    source_type = DataSourceType.API
    _TABLES = ["usda_wasde"]
```

注册到 `collectors/__init__.py` 的 `COLLECTOR_REGISTRY`。

**新建 API 路由：** `backend/src/apps/crawler/cattle_global/api/wasde.py`

```
GET /api/v1/cattle-global/wasde/latest
  返回: { report_date, commodities: [{name, metrics[]}] }

GET /api/v1/cattle-global/wasde/series
  参数: commodity (str), metric (str), start_year (str)
  返回: { reports[], values[], forecasts[], unit }
```

### 6.5 前端展示位置

- 新建 `src/views/market-analysis/cattle-global/components/global/WASDEOverview.vue`
- 嵌入 `GlobalDashboard.vue` 饲料供给区域
- 图表：玉米/大豆 Stocks-to-Use 历史趋势（标记 WASDE 发布日垂直线）

---

## 7. 模块六：EU MARS 作物监测

### 7.1 数据概况

| 属性 | 值 |
| --- | --- |
| **数据源** | EU JRC MARS (Monitoring Agricultural Resources) |
| **频率** | 旬度（每10天） |
| **覆盖区域** | 欧洲牧草/作物生长条件 |
| **存储库** | `cattle_climate.db` / 表 `mars_crop_monitor` |
| **后端就绪度** | ✅ adapter (`mars_adapter.py`) + collector (`mars_collector.py`) + registry 已注册 |

### 7.2 字段定义

| 字段          | 类型 | 说明                                         |
| ------------- | ---- | -------------------------------------------- |
| `date`        | TEXT | 观测日期                                     |
| `region`      | TEXT | 区域 (如 France/Germany/Ireland)             |
| `crop_type`   | TEXT | 作物/牧草类型                                |
| `indicator`   | TEXT | 指标 (NDVI/LAI/Soil Moisture/Yield Forecast) |
| `value`       | REAL | 数值                                         |
| `anomaly_pct` | REAL | 距平 %                                       |
| `unit`        | TEXT | 单位                                         |

### 7.3 后端 API

已存在 API 路由：`backend/src/apps/crawler/cattle_global/api/mars_market.py`

```
GET /api/v1/cattle-global/mars/summary
GET /api/v1/cattle-global/mars/series
  参数: region, crop_type, indicator
```

### 7.4 前端展示位置

- 新建 `src/views/market-analysis/cattle-global/components/climate/MARSSection.vue`
- 嵌入 `ClimateDashboard.vue` 牧草监测区域
- 图表：欧洲主要牧区 NDVI 距平热力图 + 土壤湿度时序

---

## 8. 模块七：汇率数据（BRL/ARS）

### 8.1 数据概况

| 属性           | 值                                                            |
| -------------- | ------------------------------------------------------------- |
| **数据源**     | Yahoo Finance / FRED / 央行公开 API                           |
| **频率**       | 日度                                                          |
| **币种**       | BRL/USD（雷亚尔）、ARS/USD（比索）、AUD/USD、NZD/USD、EUR/USD |
| **存储库**     | `cattle_global.db` / 表 `exchange_rates` (新建)               |
| **后端就绪度** | 🔴 全新建设                                                   |

### 8.2 字段定义（DDL 新建）

```sql
CREATE TABLE IF NOT EXISTS exchange_rates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    currency_pair TEXT NOT NULL,      -- BRLUSD/ARSUSD/AUDUSD/NZDUSD/EURUSD
    open REAL,
    high REAL,
    low REAL,
    close REAL NOT NULL,
    volume REAL,
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, currency_pair)
)
```

### 8.3 对牛肉产业链的核心意义

| 币种        | 关联逻辑                 | 关键影响                                     |
| ----------- | ------------------------ | -------------------------------------------- |
| **BRL/USD** | 巴西是全球最大牛肉出口国 | 雷亚尔贬值 → 巴西出口竞争力↑ → 全球牛肉价格↓ |
| **ARS/USD** | 阿根廷第二大出口国       | 比索剧烈贬值 → 短期出口激增                  |
| **AUD/USD** | 澳元与大宗商品周期共振   | 澳元升值 → 中国进口成本↑                     |
| **NZD/USD** | 新西兰乳制品/牛肉        | 与 AUD 高度联动                              |
| **EUR/USD** | 欧盟内部贸易结算         | 欧元区牛肉进口性价比                         |

### 8.4 后端实现

**Adapter：** `backend/src/apps/crawler/cattle_global/infrastructure/adapters/exchange_adapter.py`

- 使用 yfinance（项目已可用，grain_futures_adapter 已引入）
- 币种对：BRLUSD=X、ARSUSD=X、AUDUSD=X、NZDUSD=X、EURUSD=X
- 增量采集（基于现有 `fetch_state` 机制）
- 写入 `cattle_global.db` / `exchange_rates`

**Collector：** `exchange_collector.py`，注册到 `COLLECTOR_REGISTRY`

**API 路由：** `backend/src/apps/crawler/cattle_global/api/exchange.py`

```
GET /api/v1/cattle-global/exchange/series
  参数: pairs (str, CSV), start_date, end_date
  返回: { dates[], brlusd[], arsusd[], audusd[] }

GET /api/v1/cattle-global/exchange/latest
  返回: { date, brlusd, arsusd, audusd, nzdusd, eurusd }
```

### 8.5 前端展示位置

- 新建 `src/views/market-analysis/cattle-global/components/global/ExchangeRateSection.vue`
- 嵌入 `GlobalDashboard.vue` 宏观因子区域
- 图表：BRL/ARS 双轴折线 + 与巴西活牛价格 (cepea_precos) 联动显示相关性

---

## 9. 模块八：海运冷藏运费指数

### 9.1 数据概况

| 属性           | 值                                              |
| -------------- | ----------------------------------------------- |
| **数据源**     | Drewry / Freightos Baltic Index (FBX)           |
| **频率**       | 周度                                            |
| **覆盖航线**   | 南美→中国、澳新→中国、北美→亚洲                 |
| **存储库**     | `cattle_global.db` / 表 `reefer_freight` (新建) |
| **后端就绪度** | 🔴 全新建设                                     |

### 9.2 字段定义（DDL 新建）

```sql
CREATE TABLE IF NOT EXISTS reefer_freight (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    route TEXT NOT NULL,              -- SAE-CN / ANZ-CN / NAM-ASIA
    route_name TEXT NOT NULL,         -- 南美→中国 / 澳新→中国
    rate_40rf REAL,                   -- 40尺冷藏柜运费 (USD)
    rate_change_wow REAL,             -- 周环比%
    rate_change_yoy REAL,             -- 同比%
    source TEXT NOT NULL DEFAULT 'Drewry',
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, route)
)
```

### 9.3 数据获取策略

Freightos Baltic Index (FBX) 为付费数据。替代方案：

| 方案                                   | 成本     | 可行性                     |
| -------------------------------------- | -------- | -------------------------- |
| Drewry Reefer Container Index          | 付费订阅 | 最权威但付费               |
| Freightos FBX 公开摘要                 | 免费     | 只提供综合指数，无细分航线 |
| SCFI (上海出口集装箱运价指数)          | 免费 CSV | 可用，关注南美航线         |
| Clarksons 数据库                       | 付费     | 海运经纪行业标准           |
| **推荐：SCFI 南美航线周度 + 手动补充** | **免费** | **首选方案**               |

### 9.4 后端实现

**Adapter：** 解析 SCFI（上海航运交易所公开 CSV）

**Collector：** `reefer_freight_collector.py`

**API 路由：**

```
GET /api/v1/cattle-global/freight/series
  参数: route, start_date, end_date
  返回: { dates[], rates[], wow_changes[] }

GET /api/v1/cattle-global/freight/latest
  返回: { date, routes: [{name, rate, wow}] }
```

### 9.5 前端展示位置

- 新建 `src/views/market-analysis/cattle-global/components/global/FreightSection.vue`
- 嵌入 `GlobalDashboard.vue` 贸易物流区域
- 图表：三航线运费趋势（迭代表）+ 与 `beeftochina_prices`（进口到岸价）联动

---

## 10. 模块九：全球 GDP/人均收入

### 10.1 数据概况

| 属性           | 值                                              |
| -------------- | ----------------------------------------------- |
| **数据源**     | World Bank API / IMF WEO / OECD                 |
| **频率**       | 年度                                            |
| **覆盖国家**   | 11 个 USDA PS&D 目标国 + 中国                   |
| **存储库**     | `cattle_global.db` / 表 `global_gdp` (新建)     |
| **后端就绪度** | 🔴 全新建设（但 OECD collector 已存在类似模式） |

### 10.2 字段定义（DDL 新建）

```sql
CREATE TABLE IF NOT EXISTS global_gdp (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    country_code TEXT NOT NULL,       -- ISO 3-letter
    country_name TEXT NOT NULL,
    year INTEGER NOT NULL,
    gdp_usd_bn REAL,                  -- GDP 十亿美元
    gdp_growth_pct REAL,              -- GDP 增速 %
    gdp_per_capita_usd REAL,          -- 人均 GDP (USD)
    population_million REAL,          -- 人口 (百万)
    urban_pop_pct REAL,               -- 城镇化率 %
    cpi_index REAL,                   -- CPI 指数 (2010=100)
    source TEXT DEFAULT 'World Bank',
    fetched_at TEXT DEFAULT (datetime('now')),
    UNIQUE(country_code, year)
)
```

### 10.3 派生指标

| 指标                        | 公式                    | 说明               |
| --------------------------- | ----------------------- | ------------------ |
| `protein_income_elasticity` | Δ牛肉消费 / Δ人均GDP    | 牛肉收入弹性       |
| `middle_class_pct`          | 实际/估算               | 牛肉消费主力人群   |
| `urbanization_beef_premium` | 城镇化率 → 牛肉需求乘数 | 城镇化驱动牛肉消费 |

### 10.4 后端实现

**Adapter：** World Bank API (免费，无需 Key) → `global_gdp_adapter.py`

```python
# World Bank API endpoint
url = f"https://api.worldbank.org/v2/country/{code}/indicator/NY.GDP.PCAP.CD?format=json"
```

**Collector：** `global_gdp_collector.py`

**API 路由：**

```
GET /api/v1/cattle-global/gdp/series
  参数: countries (str CSV), start_year, end_year
  返回: { years[], countries: {BR: [], CN: [], US: []...} }

GET /api/v1/cattle-global/gdp/latest
  返回: { year, countries: [{code, gdp_pcap, growth, population, urban}] }
```

### 10.5 前端展示位置

- 新建 `src/views/market-analysis/cattle-global/components/global/GlobalMacroSection.vue`
- 嵌入 `GlobalDashboard.vue` 宏观需求因子区域
- 图表：各国人均 GDP vs 人均牛肉消费量散点图（Bubble chart）

---

## 11. 模块十：ASF 非洲猪瘟疫情数据

### 11.1 数据概况

| 属性           | 值                                             |
| -------------- | ---------------------------------------------- |
| **数据源**     | OIE WAHIS / FAO EMPRES-i（需采集/爬取）        |
| **频率**       | 事件驱动（爆发时更新）                         |
| **覆盖**       | 中国、东南亚、欧洲的 ASF 爆发记录              |
| **存储库**     | `cattle_global.db` / 表 `asf_outbreaks` (新建) |
| **后端就绪度** | 🔴 全新建设                                    |

### 11.2 字段定义（DDL 新建）

```sql
CREATE TABLE IF NOT EXISTS asf_outbreaks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    country_code TEXT NOT NULL,
    country_name TEXT NOT NULL,
    region TEXT,                      -- 省/州
    outbreak_count INTEGER,           -- 当周爆发次数
    animals_lost INTEGER,             -- 扑杀/死亡头数
    cumulative_outbreaks INTEGER,     -- 累计爆发
    cumulative_lost INTEGER,          -- 累计损失
    source TEXT DEFAULT 'OIE/FAO',
    source_url TEXT,
    fetched_at TEXT DEFAULT (datetime('now')),
    UNIQUE(report_date, country_code, region)
)
```

### 11.3 派生指标

| 指标                        | 说明                                       |
| --------------------------- | ------------------------------------------ |
| `china_asf_intensity_index` | 中国 ASF 强度——猪肉供给缺口 → 牛肉替代需求 |
| `global_hog_cull_pct`       | 全球生猪扑杀率                             |
| `beef_pork_price_ratio`     | 牛肉/猪肉价格比——替代弹性信号              |

### 11.4 后端实现

**数据获取策略：**

- OIE WAHIS 公开接口（REST API，需申请 Token）
- 可降级为 FAO EMPRES-i 公告页面结构化爬取
- 已有 `meat_import_list` Scrapy spider 可复用框架

**API 路由：**

```
GET /api/v1/cattle-global/asf/summary
  返回: { latest_outbreaks[], cumulative_by_country[], china_timeline[] }

GET /api/v1/cattle-global/asf/china-impact
  返回: { dates[], outbreak_count[], pork_production_yoy[], beef_import_yoy[] }
```

### 11.5 前端展示位置

- 新建 `src/views/market-analysis/cattle-global/components/global/ASFSection.vue`
- 嵌入 `GlobalDashboard.vue` 供给冲击区域
- 图表：中国 ASF 爆发时间线 + 猪肉产量 + 牛肉进口量 三线叠加

---

## 12. 前端集成方案

### 12.1 新增页面组件一览

```
src/views/market-analysis/cattle-global/components/
├── us/
│   ├── CftcCotSection.vue              ← 模块一：CFTC COT
│   ├── USAGrainFuturesSection.vue      ← 模块二：期货数据
│   ├── USAColdStorageSection.vue       ← 模块三：冷冻肉库存
│   └── USADroughtSection.vue           ← 模块三：干旱监测
├── forage/
│   └── USAPastureSection.vue           ← 模块三：牧草评级
├── climate/
│   └── MARSSection.vue                 ← 模块六：MARS
├── global/
│   ├── WASDEOverview.vue               ← 模块五：WASDE
│   ├── ExchangeRateSection.vue         ← 模块七：汇率
│   ├── FreightSection.vue              ← 模块八：运费
│   ├── GlobalMacroSection.vue          ← 模块九：GDP
│   └── ASFSection.vue                  ← 模块十：ASF
```

### 12.2 Dashboard 嵌入位置

| Dashboard | 当前 tabs/sections | 新增 sections |
| --- | --- | --- |
| **USADashboard.vue** | BeefPrice / LiveCattle / Slaughter / Feed / Export | + CftcCot / + GrainFutures / + ColdStorage / + Drought |
| **GlobalDashboard.vue** | GlobalProduction / GlobalStocks / GlobalTrade / ChinaBeef | + WASDE / + ExchangeRate / + Freight / + Macro / + ASF |
| **ClimateDashboard.vue** | ClimateIndex / SPEI / PDSI / Weather | + MARS |
| **USAForageSection.vue** | 牧草分析 | + PastureCondition |

### 12.3 新增 TypeScript 类型文件

```
src/types/cattle-global/
├── cot.ts              ← CftcNetPositionPoint, CftcSentimentPoint, CftcLatestSnapshot
├── grain-futures.ts    ← FuturesOhlcData, FeedCostIndexPoint, CattleFuturesPoint
├── cold-storage.ts     ← ColdStoragePoint, ColdStorageLatest
├── drought.ts          ← DroughtPoint, DroughtLatest
├── wasde.ts            ← WasdeReport, WasdeMetric
├── exchange.ts         ← ExchangeRatePoint
├── freight.ts          ← FreightRatePoint
├── gdp.ts              ← GdpPoint
└── asf.ts              ← AsfOutbreakPoint
```

### 12.4 前端 API 层新增方法

全部通过 `src/api/market/cattle-global.ts` 的 `createRawApi` 统一入口：

```typescript
// — CFTC COT —
getCftcNetPosition() / getCftcSentiment() / getCftcLatest()

// — Grain/Cattle Futures —
getGrainFuturesOhlc() / getFeedCostIndex() / getCattleFutures() / getFuturesSpreads()

// — Cold Storage —
getColdStorageSeries() / getColdStorageLatest()

// — Pasture —
getPastureCondition() / getPastureStates()

// — Drought —
getDroughtSeries() / getDroughtLatest()

// — WASDE —
getWasdeLatest() / getWasdeSeries()

// — ERS —
getErsFeedGrainsSummary() / getErsFeedGrainsSeries()
getErsLivestockSummary() / getErsLivestockSeries()

// — Exchange Rates —
getExchangeRates() / getExchangeLatest()

// — Freight —
getFreightRates() / getFreightLatest()

// — GDP —
getGdpSeries() / getGdpLatest()

// — ASF —
getAsfSummary() / getAsfChinaImpact()
```

---

## 13. 实施路线图

### Phase 1: 🟢 快速激活（Week 1-2，后端已完成 90%）

| 序号 | 模块 | 工作内容 | 工期 | DOD |
| --- | --- | --- | --- | --- |
| 1.1 | CFTC COT | collector 激活 + 新建 API 路由 `cot.py` + 新建前端 Section | 2天 | 前端实时展示净持仓线 |
| 1.2 | Grain/Cattle Futures | collector 激活 + 新建 API 路由 `grain_futures.py` + 新建前端 Section | 3天 | K线图 + 饲料成本指数 |
| 1.3 | NASS Cold Storage | collector 激活（API 已有）+ 新建前端 Section | 1天 | 库存趋势图 |
| 1.4 | NASS Pasture Condition | collector 激活 + 新建前端组件 | 2天 | 牧草指数热力图 |
| 1.5 | US Drought Monitor | collector 激活 + 新建 API 路由 `drought.py` + 新建前端 Section | 2天 | 干旱面积趋势图 |
| 1.6 | ERS Feed Grains | collector 激活（API 已有）+ 前端 KPI 卡片 | 1天 | 库存消费比卡片 |
| 1.7 | ERS Livestock Outlook | collector 激活（API 已有）+ 前端预测线 | 1天 | 历史+预测对比图 |
| 1.8 | MARS | collector 激活（API 已有）+ 前端热力图 | 1天 | NDVI 距平热力图 |

**Phase 1 小计：~13 天，可并行执行**

### Phase 2: 🟡 Collector 补齐（Week 3）

| 序号 | 模块       | 工作内容                                       | 工期 |
| ---- | ---------- | ---------------------------------------------- | ---- |
| 2.1  | USDA WASDE | 新建 collector + DDL + API 路由 + 前端 Section | 4天  |

### Phase 3: 🔴 全新建设（Week 4-6）

| 序号 | 模块         | 工期 | 备注                           |
| ---- | ------------ | ---- | ------------------------------ |
| 3.1  | 汇率 BRL/ARS | 5天  | yfinance adapter，复用已有模式 |
| 3.2  | 海运运费     | 5天  | 视 SCFI 数据可得性而定         |
| 3.3  | 全球 GDP     | 3天  | World Bank API，无鉴权         |
| 3.4  | ASF 疫情     | 5天  | 爬虫类，复用 Scrapy 框架       |

---

### 📊 接入完成后产业链覆盖

| 产业链环节     | 当前     | 接入后     | 新增维度                              |
| -------------- | -------- | ---------- | ------------------------------------- |
| 上游-存栏/繁殖 | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | +ERS 畜牧展望预测                     |
| 上游-饲料/成本 | ⭐⭐     | ⭐⭐⭐⭐⭐ | +谷物期货 + ERS 供需 + WASDE 月度展望 |
| 上游-气候/牧草 | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | +牧草评级 + 干旱监测 + MARS           |
| 中游-屠宰/加工 | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | +冷库库存（供需缓冲）                 |
| 中游-贸易/物流 | ⭐⭐⭐   | ⭐⭐⭐⭐   | +海运运费（进口利润影响）             |
| 中游-金融/期货 | ⭐⭐     | ⭐⭐⭐⭐⭐ | +CFTC COT 资金面 + CME 期货日K        |
| 下游-消费/价格 | ⭐⭐⭐   | ⭐⭐⭐⭐   | +ERS 人均消费预测                     |
| 下游-需求因素  | ⭐⭐     | ⭐⭐⭐⭐   | +全球 GDP 弹性 + ASF 替代             |
| 宏观-汇率/政策 | ⭐       | ⭐⭐⭐⭐   | +5大币种日度汇率                      |

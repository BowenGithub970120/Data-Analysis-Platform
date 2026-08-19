# PRD: Cattle Global 菜单完善方案

> **文档类型**：简单 PRD（产品目标 + 用户故事 + 需求池 + UI 设计概要 + 待确认问题） **版本**：v1.0 **日期**：2026-07-14 **作者**：Alice（Product Manager）

---

## 1. 产品目标

### 核心目标

1. **将已采集的数据源全部展示到前端**
   - 当前 18 个后端 Collector 中，大部分数据通过国家 Tab 已有前端覆盖，但部分专题数据（如 CFTC COT、USDA WASDE 饲料部分、NASS 牧场/作物进度、牧场干旱指数等）仅在后端采集，前端展示不完整或缺少独立入口。

2. **优先接入低成本可复用的新数据源（MARS API 系列）**
   - USDA MARS API Key 已配置，可直接新增 6 个 P0/P1 级 Slug（Boxed Beef Cutout / Feeder Cattle / Hay Prices / Weekly Slaughter / Packer Margins / Feedlot Cost of Gain），接入成本极低。

3. **完善数据可视化体验**
   - 为现有国家 Tab 补充缺失的数据维度（如 CFTC 持仓、NASS 牧场状况、牧场气候数据），为气候分析 Tab 增强 ENSO 相关图表。

### 成功指标

| 指标                    | 当前值 | 目标值        |
| ----------------------- | ------ | ------------- |
| 已采集但无前端的数据源  | ~5 个  | 0             |
| MARS API 新数据源接入   | 0 个   | 6 个（P0/P1） |
| 国家 Tab 数据维度完整度 | ~70%   | ~90%          |
| 新增大屏/仪表盘页面     | 0      | 2-3 个        |

---

## 2. 现状分析

### 2.1 现有菜单结构

```
/market-analysis (市场分析)
├── overview            — 市场概览（隐藏）
├── data                — 数据中心
├── macro-analysis      — 宏观分析（牛肉进口、期货基差、套利等）
├── insight             — 智能洞察（时序预测/因子分析）
├── sktime              — 时序建模
├── beef-articles       — 牛肉文章列表
├── bi-visualization    — BI 可视化（DataEase iframe）
└── cattle-global       — 牛肉全球产业链分析 ★ 本次PRD目标
    ├── brazil          — 巴西（上游/中游/下游）
    ├── argentina       — 阿根廷（上游/中游/下游）
    ├── uruguay         — 乌拉圭
    ├── usa             — 美国
    ├── canada          — 加拿大
    ├── australia       — 澳大利亚
    ├── new_zealand     — 新西兰
    ├── europe          — 欧盟
    ├── uk              — 英国
    ├── climate         — 气候分析（ENSO / 牧场 / 谷物期货）
    └── global          — 全球供需平衡表（PS&D / 中国牛肉 / 成本收益）
```

### 2.2 后端数据源清单（18 个 Collector）

| #   | Collector               | 对应前端 Tab | 前端覆盖度                                     |
| --- | ----------------------- | ------------ | ---------------------------------------------- |
| 1   | ArgentinaCollector      | argentina    | ✅ 完整（上游/中游/下游）                      |
| 2   | BrazilCollector         | brazil       | ✅ 完整（上游/中游/下游）                      |
| 3   | USACollector            | usa          | ⚠️ 部分（缺 CFTC/NASS 牧场/屠宰细节）          |
| 4   | AustraliaCollector      | australia    | ✅ 完整                                        |
| 5   | CanadaCollector         | canada       | ✅ 完整                                        |
| 6   | EuropeCollector         | europe       | ✅ 完整                                        |
| 7   | NewZealandCollector     | new_zealand  | ✅ 完整                                        |
| 8   | UruguayCollector        | uruguay      | ✅ 完整                                        |
| 9   | UKCollector             | uk           | ✅ 完整                                        |
| 10  | ClimateCollector        | climate      | ⚠️ 部分（ENSO 等已展示，牧场气象细节不足）     |
| 11  | ComtradeCollector       | —            | ❌ 无独立前端（数据散落在各国家 Tab）          |
| 12  | FAOCollector            | —            | ❌ 无独立前端                                  |
| 13  | MLACollector            | australia    | ✅ 通过 Australia Tab                          |
| 14  | GrainFuturesCollector   | climate      | ✅ 通过 GrainFuturesSection                    |
| 15  | PastureWeatherCollector | climate      | ⚠️ 部分（PastureSection 已展示，但缺详细图表） |
| 16  | PasturePDSCollector     | climate      | ❌ 无前端（PDSI 干旱指数）                     |
| 17  | PastureSPEICollector    | climate      | ❌ 无前端（SPEI 标准化降水蒸散指数）           |
| 18  | PastureNDVICollector    | climate      | ❌ 无前端（NDVI 植被指数）                     |

### 2.3 已采集但前端展示不完整的数据维度

| 数据维度 | 后端 Adapter | 当前前端状态 |
| --- | --- | --- |
| CFTC COT 持仓报告 | `cftc_cot_adapter.py` | ❌ 无前端展示 |
| NASS 牧场状况（24州） | `nass_pasture_crop_adapter.py` | ❌ 无前端展示 |
| NASS 作物进度 | `nass_pasture_crop_adapter.py` | ❌ 无前端展示 |
| USDA WASDE 饲料供需 | `usda_wasde.py` | ⚠️ 数据已采集但仅在 macro-analysis 部分展示 |
| PDSI 干旱指数（18州） | `pasture_pdsi_adapter.py` | ❌ 无前端展示 |
| SPEI 干旱指数（8牧区） | `pasture_spei_adapter.py` | ❌ 无前端展示 |
| NDVI 植被指数（8牧区） | `pasture_ndvi_adapter.py` | ❌ 无前端展示 |
| USDA AMS LMPRS 市场价格 | `usda_price_collector.py` | ⚠️ 部分（USDAMarketPriceTable 已展示） |
| 牧场气象日度/月度 | `pasture_weather_adapter.py` | ⚠️ 仅 PastureSection 简要展示 |

### 2.4 待接入的数据源（基于报告可复用基础设施）

#### 🟢 零成本 — 已有框架直接覆盖（已实现）

| 编号 | 数据源                 | 状态      |
| ---- | ---------------------- | --------- |
| #3   | USDA WASDE             | ✅ 已实现 |
| #6   | ENSO 预测              | ✅ 已实现 |
| #12  | NASS Pasture Condition | ✅ 已实现 |
| #14  | CFTC COT               | ✅ 已实现 |

#### 🟡 极低成本 — 复用 MARS API（同一 Key，只需新增 Slug）

| 编号 | 数据源                        | Slug       | 优先级 |
| ---- | ----------------------------- | ---------- | ------ |
| #9   | AMS Daily Boxed Beef Cutout   | `ams_2454` | **P0** |
| #5   | AMS Feeder Cattle Weekly      | `ams_2907` | **P0** |
| #4   | AMS MARS 干草价格             | `ams_2885` | **P1** |
| #11  | AMS Weekly Slaughter Under FI | `ams_2449` | **P1** |
| #30  | AMS Packer Margins            | `ams_3235` | **P1** |
| #111 | AMS Feedlot Cost of Gain      | `ams_2494` | **P1** |

#### 🟡 低成本 — 复用 QuickStats API（Key 已有）

| 编号 | 数据源                   | 接入方式                       | 优先级 |
| ---- | ------------------------ | ------------------------------ | ------ |
| #10  | NASS Cold Storage        | QuickStats 新增 commodity_desc | **P1** |
| #7   | ERS Feed Grains Yearbook | `usa_adapter.py` ERS 框架已有  | **P2** |
| #15  | ERS Livestock Outlook    | ERS 框架已有，PDF 解析新增     | **P2** |
| #99  | NASS Cattle Inventory    | QuickStats 新增                | **P2** |

---

## 3. 用户故事

### 角色 A：牛肉产业链分析师

| ID | 场景 | 价值 |
| --- | --- | --- |
| US-01 | 作为分析师，我需要在 Cattle Global 中看到 **CFTC COT 持仓数据**，以便判断基金对活牛期货的多空倾向 | 了解市场情绪和资金流向 |
| US-02 | 作为分析师，我需要查看 **美国各州牧场状况（NASS Pasture Condition）**，以便评估牧草供应对育肥成本的影响 | 预判饲料成本变化 |
| US-03 | 作为分析师，我需要查看 **USDA Boxed Beef Cutout 每日价格**，以便跟踪美国牛肉批发市场价格走势 | 实时跟踪美国牛肉定价 |
| US-04 | 作为分析师，我需要在一个页面中对比 **多个牧区的干旱指数（PDSI/SPEI）和 NDVI 植被指数**，以便识别全球牧草供给风险 | 全球牧场健康度一览 |

### 角色 B：牛肉期货交易员

| ID | 场景 | 价值 |
| --- | --- | --- |
| US-05 | 作为交易员，我需要实时查看 **AMS Feeder Cattle 各州拍卖价格**，以便捕捉育肥牛区域价差套利机会 | 区域价差交易决策 |
| US-06 | 作为交易员，我需要查看 **Packer Margins（包装厂利润）和 Feedlot Cost of Gain**，以便预判屠宰厂采购意愿和活牛出栏节奏 | 供需节奏预判 |

### 角色 C：宏观研究员

| ID | 场景 | 价值 |
| --- | --- | --- |
| US-07 | 作为研究员，我需要查看 **NASS Cold Storage 冻肉库存趋势**，以便分析美国牛肉库存周期 | 库存周期研究 |
| US-08 | 作为研究员，我需要查看 **美国干旱监测（Drought Monitor）历史数据**，以便分析干旱与牛肉价格的滞后相关性 | 气候-价格关联研究 |

---

## 4. 需求池

### P0 — 必须完成（已采集但无前端 + 极低成本新数据源）

| ID | 需求 | 类型 | 说明 |
| --- | --- | --- | --- |
| **P0-01** | **美国 Tab 增强：CFTC COT 持仓图表** | 补前端 | 后端 `cftc_cot_adapter.py` 已有数据，新增 Live Cattle / Feeder Cattle 的 Managed Money / Producer 持仓趋势图 |
| **P0-02** | **美国 Tab 增强：NASS 牧场状况 + 作物进度** | 补前端 | 后端 `nass_pasture_crop_adapter.py` 已有数据，新增 24 州牧场状况热力图 + 玉米/大豆种植进度图 |
| **P0-03** | **气候 Tab 增强：PDSI 干旱指数** | 补前端 | 后端 `pasture_pdsi_adapter.py` 已有 18 州 PDSI 数据，新增美国牧区 PDSI 趋势图 |
| **P0-04** | **气候 Tab 增强：SPEI + NDVI 全球牧区** | 补前端 | 后端 `pasture_spei_adapter.py` + `pasture_ndvi_adapter.py` 已有 8 牧区数据，新增趋势图 |
| **P0-05** | **新数据源：AMS Daily Boxed Beef Cutout** (#9) | 新后端+前端 | MARS API `ams_2454`，复用已有 Key，新增 Choice/Select Cutout 日线图 |
| **P0-06** | **新数据源：AMS Feeder Cattle Weekly** (#5) | 新后端+前端 | MARS API `ams_2907`，新增各州各重量段拍卖价格图 |

### P1 — 应该完成（极低成本新数据源 + 增强现有页面）

| ID | 需求 | 类型 | 说明 |
| --- | --- | --- | --- |
| **P1-01** | **新数据源：AMS 干草价格** (#4) | 新后端+前端 | MARS API `ams_2885`，Alfalfa/Grass 分品质干草价格趋势 |
| **P1-02** | **新数据源：AMS Weekly Slaughter** (#11) | 新后端+前端 | MARS API `ams_2449`，周度屠宰量/胴体重趋势 |
| **P1-03** | **新数据源：AMS Packer Margins** (#30) | 新后端+前端 | MARS API `ams_3235`，包装厂利润趋势（cutout value - cattle cost） |
| **P1-04** | **新数据源：AMS Feedlot Cost of Gain** (#111) | 新后端+前端 | MARS API `ams_2494`，育肥场增重成本 + 保本价 |
| **P1-05** | **新数据源：NASS Cold Storage** (#10) | 新后端+前端 | QuickStats API，冻肉库存月度趋势 |
| **P1-06** | **美国 Tab 新增"饲料谷物"子页** | 前端聚合 | 整合 WASDE 饲料数据 + ERS Feed Grains + 谷物期货，提供美国饲料成本全景 |
| **P1-07** | **气候 Tab 新增"牧场健康仪表盘"** | 前端聚合 | 整合 PDSI + SPEI + NDVI + Pasture Weather，单一页面展示全球 8 牧区健康度 |

### P2 — 可以完成（低成本新数据源 + 体验优化）

| ID | 需求 | 类型 | 说明 |
| --- | --- | --- | --- |
| **P2-01** | **新数据源：ERS Feed Grains Yearbook** (#7) | 新后端+前端 | 复用 `usa_adapter.py` ERS 框架，新增玉米/高粱/大麦/燕麦饲料用量 |
| **P2-02** | **新数据源：ERS Livestock Outlook** (#15) | 新后端+前端 | PDF 解析，月度供需展望 |
| **P2-03** | **新数据源：NASS Cattle Inventory** (#99) | 新后端+前端 | QuickStats，全美牛存栏半年度 |
| **P2-04** | **新数据源：US Drought Monitor** (#22) | 新后端+前端 | CSV 直接下载，各州 D0-D4 干旱面积% |
| **P2-05** | **现有国家 Tab 增加数据更新时间戳** | 体验优化 | 每个国家 Tab 显示最近数据采集时间 |
| **P2-06** | **COMTRADE 贸易流桑基图** | 前端增强 | 全球牛肉贸易流向可视化（后端已有数据） |
| **P2-07** | **FAO 全球存栏/产量对比图** | 前端增强 | 各国牛肉产量/存栏量横向对比（后端已有数据） |

---

## 5. UI 设计概要

### 5.1 菜单结构调整

**建议保持现有 11 个 Tab 结构不变**，在以下 Tab 内部增加子内容：

```
cattle-global/
├── [不变] 9 个国家 Tab
│   └── usa → 新增子区块：CFTC持仓 / NASS牧场 / 饲料谷物
├── climate → 新增子区块：牧场健康仪表盘（PDSI+SPEI+NDVI 聚合）
└── global → [不变] 供需平衡表 + 中国牛肉
```

### 5.2 新增页面布局草图

#### P0-01/P0-02：美国 Tab 增强（USA Dashboard 新增区块）

```
┌─────────────────────────────────────────────────────┐
│  [现有] 美国上游/中游/下游区块                         │
├─────────────────────────────────────────────────────┤
│  🆕 CFTC 持仓分析                           [时间选择器] │
│  ┌──────────────────┐ ┌──────────────────┐          │
│  │ Live Cattle      │ │ Feeder Cattle    │          │
│  │ Managed Money vs │ │ Managed Money vs │          │
│  │ Producer 持仓    │ │ Producer 持仓    │          │
│  │ (堆叠面积图)     │ │ (堆叠面积图)     │          │
│  └──────────────────┘ └──────────────────┘          │
├─────────────────────────────────────────────────────┤
│  🆕 NASS 牧场状况                                   │
│  ┌──────────────────────────────────────┐           │
│  │ 24 州牧场状况热力图 (VeryPoor→Excellent)│          │
│  │ (热力图 / 堆叠柱状图)                  │          │
│  └──────────────────────────────────────┘           │
│  🆕 NASS 作物进度                                   │
│  ┌──────────────────────────────────────┐           │
│  │ 玉米/大豆 种植进度 + 优良率趋势        │          │
│  │ (双轴折线图)                          │          │
│  └──────────────────────────────────────┘           │
└─────────────────────────────────────────────────────┘
```

#### P0-03/P0-04：气候 Tab → 牧场健康仪表盘

```
┌─────────────────────────────────────────────────────┐
│  牧场健康仪表盘                            [牧区选择器] │
├─────────────────────────────────────────────────────┤
│  KPI 卡片行（8牧区概览）                              │
│  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐              │
│  │Texas │ │Nebr. │ │KS    │ │OK    │ ...          │
│  │PDSI  │ │PDSI  │ │PDSI  │ │PDSI  │              │
│  │ -2.1 │ │ -1.5 │ │ -0.8 │ │ -3.2 │              │
│  └──────┘ └──────┘ └──────┘ └──────┘              │
├─────────────────────────────────────────────────────┤
│  选定牧区详细视图                                    │
│  ┌──────────────────────────────────────┐           │
│  │ PDSI + SPEI 双指数趋势图 (折线图)     │           │
│  └──────────────────────────────────────┘           │
│  ┌──────────────────────────────────────┐           │
│  │ NDVI 植被指数趋势 (面积图)            │           │
│  └──────────────────────────────────────┘           │
│  ┌──────────────────────────────────────┐           │
│  │ 降水 + 气温 + 土壤湿度 (组合图)       │           │
│  └──────────────────────────────────────┘           │
└─────────────────────────────────────────────────────┘
```

#### P0-05/P0-06 + P1-01~04：美国 Tab → "市场深度数据"子页

```
┌─────────────────────────────────────────────────────┐
│  美国市场深度数据                          [日期范围]  │
├─────────────────────────────────────────────────────┤
│  ┌─────────────────────┐ ┌─────────────────────┐    │
│  │ Boxed Beef Cutout   │ │ Feeder Cattle       │    │
│  │ Choice/Select 日线   │ │ 各州各重量段拍卖价   │    │
│  │ (双线图)            │ │ (分组折线图)         │    │
│  └─────────────────────┘ └─────────────────────┘    │
│  ┌─────────────────────┐ ┌─────────────────────┐    │
│  │ Weekly Slaughter    │ │ Packer Margins      │    │
│  │ 屠宰量+胴体重        │ │ 利润分解瀑布图       │    │
│  │ (双轴图)            │ │ (瀑布图)            │    │
│  └─────────────────────┘ └─────────────────────┘    │
│  ┌─────────────────────┐ ┌─────────────────────┐    │
│  │ Hay Prices          │ │ Feedlot Cost of Gain│    │
│  │ Alfalfa/Grass 价格   │ │ 增重成本+保本价      │    │
│  │ (双线图)            │ │ (双线图)            │    │
│  └─────────────────────┘ └─────────────────────┘    │
│  ┌─────────────────────┐                            │
│  │ Cold Storage        │                            │
│  │ 冻肉库存月度趋势      │                            │
│  │ (柱状图)            │                            │
│  └─────────────────────┘                            │
└─────────────────────────────────────────────────────┘
```

### 5.3 统一视觉风格

- **复用现有 DESIGN.md 设计令牌**：
  - 主色：`var(--art-primary)` = oklch(0.70 0.23 260) ≈ #5B8DEF
  - 卡片：`var(--default-box-color)` + `border-radius: 12px`
  - 涨跌色：红涨（`var(--art-error)`）绿跌（`var(--art-success)`）
  - 数据字体：`JetBrains Mono` + `tabular-nums`
  - 图表色板：8 色 Chart Palette（蓝/绿/橙/紫/红/青/粉/靛）
- **组件复用**：
  - `BaseDashboard.vue` — 4 状态（loading/error/empty/data）统一渲染
  - `KpiCard.vue` — KPI 数值卡片
  - `EChartsWrapper.vue` — ECharts 封装
  - `EmptyState.vue` — 空状态占位
- **图表规范**：
  - 折线图：2px 线宽，圆点标记
  - 面积图：10% 透明度填充
  - 柱状图：8px 圆角，12px 间距
  - 所有图表支持暗色模式自动适配

---

## 6. 实施建议

### 6.1 分阶段实施计划

| 阶段        | 范围                                   | 预估工作量 | 依赖                 |
| ----------- | -------------------------------------- | ---------- | -------------------- |
| **Phase 1** | P0-01 ~ P0-04（补前端）                | 3-5 天     | 无（后端数据已就绪） |
| **Phase 2** | P0-05 ~ P0-06（MARS API 新后端+前端）  | 5-7 天     | MARS API Key 已配置  |
| **Phase 3** | P1-01 ~ P1-07（极低成本新源 + 聚合页） | 5-7 天     | Phase 2 MARS 框架    |
| **Phase 4** | P2-01 ~ P2-07（低成本新源 + 体验优化） | 5-10 天    | Phase 3              |

### 6.2 技术注意事项

1. **MARS API 新 Adapter**：参考现有 `usa_adapter.py` 的 HttpClient + CircuitBreaker 模式
2. **前端数据加载**：复用现有 Pinia store (`cattle-global.ts`) 的 `loadTabData` 机制
3. **图表组件**：复用 `EChartsWrapper.vue`，新增图表配置在各自 Section 组件内
4. **美国 Tab 数据量大**：考虑对 CFTC / NASS / MARS 系列使用独立 API 端点，避免单次请求过大

---

## 7. 待确认问题

| # | 问题 | 选项 | 影响 |
| --- | --- | --- | --- |
| Q1 | 美国 Tab 数据维度大幅增加后，是否需要将"美国"拆分为独立一级菜单？ | A) 保持现有 Tab 结构，内部增加子 Tab<br>B) 将美国拆分为 `/cattle-global/usa` 独立路由 | 影响路由设计和导航体验 |
| Q2 | MARS API 新数据源（P0-05/06, P1-01~04）是否需要独立的"美国市场深度"专题页面？ | A) 全部放在美国 Tab 内作为子区块<br>B) 新增一个独立 Tab "US Market Depth" | 影响页面组织和导航 |
| Q3 | 气候 Tab 的"牧场健康仪表盘"是替换现有内容还是作为子 Tab？ | A) 替换现有 PastureSection<br>B) 新增为气候 Tab 下的子 Tab | 影响现有用户体验 |
| Q4 | PDSI/SPEI/NDVI 数据是否需要支持 8 牧区对比视图（小多图）？ | A) 单牧区详细视图（默认）<br>B) 8 牧区小多图对比 + 单击进入详情 | 影响前端实现复杂度 |
| Q5 | NASS Cold Storage 数据应放在哪个 Tab？ | A) 美国 Tab 内<br>B) 全球 Tab 内（与其他国家库存数据并列） | 影响数据归属逻辑 |
| Q6 | 是否需要为 COMTRADE 和 FAO 数据新增独立的全球贸易分析页面？ | A) 是，新增独立 Tab<br>B) 否，数据融入各国家 Tab 的贸易区块 | 影响 P2 范围 |

---

> **下一步**：请确认以上待确认问题的选择，以及 Phase 1 是否可立即启动。

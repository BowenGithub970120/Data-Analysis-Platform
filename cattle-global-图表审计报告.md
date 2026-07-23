# cattle-global 菜单图表指标审计报告

> **审计范围**：`src/views/market-analysis/cattle-global/` 全部 Tab（巴西 / 阿根廷 / 通用 6 国 / 气候） **审计维度**：每张图的指标含义、单位合理性、图与图的边界（重复/拆分） **审计时间**：2026-07-10 **当前仓库**：`c:\Users\Scarcity\Desktop\Data-analysis`

---

## 0. 总体结论

| 维度 | 评分 | 说明 |
| --- | --- | --- |
| 气候 Tab | ⭐⭐⭐⭐⭐ | 5 段 20 张图全部"一图一指标"，单位标签精确，是 4 个 Tab 中最干净的范本 |
| 阿根廷 下游 | ⭐⭐⭐⭐⭐ | 6 张图职责清晰，ARS+USD / 屠钩/活体/零售/南共市/国际 分工明确 |
| 通用 6 国 下游 | ⭐⭐⭐⭐ | 按 (attribute, unit) 分组做得最好（值得作为范本） |
| 巴西 上游 / 中游 / 下游 | ⭐⭐⭐ | 整体合理，但 CEPEA Preços 双轴 8 线拥挤 |
| 阿根廷 中游 | ⭐⭐ | **3 个 P0/P1 问题**：B8 单位混合 / B6+B7a 重复 / B1c+B3 重复 |
| 通用 6 国 中游 | ⭐⭐⭐ | B5 单位硬编码，U2 上年对比 12 条线拥挤 |
| **整体** | ⭐⭐⭐ | **6 国 Tab 关键指标重复渲染是 P0 级 bug** |

---

## 1. Tab 总览

```
cattle-global
├── 巴西（专属 Dashboard：BrazilDashboard.vue）
│   ├── 上游  5 张
│   ├── 中游  8 张
│   └── 下游  6 张
├── 阿根廷（专属 Dashboard：ArgentinaDashboard.vue）
│   ├── 上游  5 张
│   ├── 中游 11 张
│   └── 下游  6 张
├── 通用 6 国（URU/USA/CAN/AUS/NZL/EU，统一 CountryDashboard.vue）
│   ├── 关键指标趋势  按 unit 分组
│   ├── 上游         3-5 张
│   ├── 中游         最多 29 张（按国家差异）
│   ├── 下游         6-11 张（按国家差异）
│   └── 出口快照     1-8 张
└── 气候（ClimateDashboard.vue）
    ├── ENSO 5 张 / 放大衰减 3 张 / 区域冲击 8 张 / 背景 2 张 / 高频 2 张
```

---

## 2. 巴西 Tab（[BrazilDashboard.vue](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/BrazilDashboard.vue)）

### 2.1 上游段（[BrazilUpstream.vue](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/brazil/BrazilUpstream.vue)）— 5 张 ✅

| #   | 标题                               | 指标          | 单位                | 评估 |
| --- | ---------------------------------- | ------------- | ------------------- | ---- |
| A1  | FAO 牛肉产业生产者价格 (USD/tonne) | 多国 USD 价格 | USD/tonne           | ✅   |
| A2  | FAO 牛肉产业生产者价格指数 (PPI)   | 多国 PPI      | PPI (2014-2016=100) | ✅   |
| A3  | 巴西牛肉相关品类出口金额           | 多品类堆积    | USD                 | ✅   |
| A4  | 巴西牛肉相关品类进口金额           | 多品类堆积    | USD                 | ✅   |
| A5  | 巴西牛肉贸易差额 (净出口)          | 净出口        | USD                 | ✅   |

**评价**：5 张图按 "国际基准 → 贸易" 逻辑递进，单位一致。

### 2.2 中游段（[BrazilMidstream.vue](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/brazil/BrazilMidstream.vue)）— 8 张

| #    | 标题                         | 指标       | 单位   | 评估    |
| ---- | ---------------------------- | ---------- | ------ | ------- |
| 图1a | 各州屠宰头数（堆积）— 季度   | 各州       | 头 / % | ✅      |
| 图1b | 各州胴体总重量（堆积）— 季度 | 各州       | kg / % | ✅      |
| 图1c | 各州屠宰场数（堆积）— 季度   | 各州       | 家 / % | ✅      |
| 图2  | 分品类屠宰量（累计）         | 4 品类累计 | 千头   | ✅      |
| 图3  | 分品类屠宰重量               | 4 品类多线 | 千吨   | ✅      |
| 图4  | 各品类屠宰均重               | 4 品类多线 | kg/头  | ✅      |
| 图5a | 全国屠宰总量趋势             | 全国       | 头     | ⚠️ 重复 |
| 图5b | 全国胴体总重量趋势           | 全国       | kg     | ⚠️ 重复 |

**⚠️ 图1a-c 与 图5a-b 数据冗余**

- 图1a 各州屠宰头数"求和"= 图5a 全国屠宰总量趋势
- 图1b 各州胴体总重量"求和"= 图5b 全国胴体总重量趋势
- 用户在两张图上看到完全相同的趋势曲线
- **建议**：
  - 方案 A：图1 标题加"（各州合计=全国趋势）"，移除图5a-b
  - 方案 B：图5 改为"年度趋势"（与图1 的高频季度/半年互补）

### 2.3 下游段（[BrazilDownstream.vue](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/brazil/BrazilDownstream.vue)）— 6 张

| # | 标题 | 指标 | 单位 | 评估 |
| --- | --- | --- | --- | --- |
| 图6 | CEPEA 活牛价格（Boi Gordo） | 单线日度 | BRL/arroba | ✅ |
| 图6b | IPEA 牛肉批发价指数 | 月度 | 指数 | ✅（已与图6拆开） |
| **CEPEA Preços** | **4 指标 BRL/USD 双轴** | **8 条线** | **BRL/arroba + USD/arroba** | **🔴 P1** |
| 犊牛 MS 体重 | CEPEA 犊牛 MS 体重 | kg | kg | ✅ |
| 图7 | IPEA 牛肉/活牛价比 | 价比 | 指数 | ✅ |
| 图8 | B3 活牛期货 | K线 + 成交量 | BRL/arroba | ✅ |

**🔴 P1 问题：CEPEA Preços BRL/USD 双轴 8 条线拥挤**（[BrazilDownstream.vue:155-166](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/brazil/BrazilDownstream.vue#L155-L166)）

- 当前：4 个产品 × 2 个币种 = 8 条线在同一张图
- 图例 8 行 + 双 Y 轴，可读性极差
- BRL 与 USD 同色系相近，肉眼难区分
- **建议**：拆为 2 张
  - 图 6c：CEPEA 4 指标（BRL/arroba 单轴）
  - 图 6d：CEPEA 4 指标（USD/arroba 单轴）

---

## 3. 阿根廷 Tab（[ArgentinaDashboard.vue](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/ArgentinaDashboard.vue)）

### 3.1 上游段（[ArgentinaUpstream.vue](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/argentina/ArgentinaUpstream.vue)）— 5 张 ✅

与巴西上游同结构，5 张图全部合理。

### 3.2 中游段（[ArgentinaMidstream.vue](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/argentina/ArgentinaMidstream.vue)）— 11 张

| #      | 标题                  | 指标       | 单位              | 评估               |
| ------ | --------------------- | ---------- | ----------------- | ------------------ |
| B1a    | 全国屠宰量（头）      | 总屠宰     | 头                | ✅                 |
| B1b    | 全国产量（千吨）      | 总产量     | 千吨              | ✅                 |
| B1c    | 全国胴体重（kg/头）   | 平均胴体重 | kg/头             | ✅                 |
| B2     | 屠宰量按性别年龄      | 6 类堆积   | 头 / %            | ✅                 |
| B3     | 平均胴体重历史        | IPCVA 源   | kg/头             | ⚠️ 重复            |
| B4     | 牛肉产量同比变化率    | YoY %      | %                 | ✅                 |
| B6     | 表观消费量 + 人均消费 | 双轴       | 千吨 + kg/人      | 🔴 重复            |
| B7a-1  | 行业结构：母牛占比    | 1 系列     | %                 | ✅                 |
| B7a-2  | 行业结构：人均消费    | 1 系列     | kg/人             | 🔴 重复            |
| B7b    | 出口价格与出口量      | 双轴       | USD/kg + 吨       | ✅                 |
| **B8** | **MAG月度价格指数**   | **7 系列** | **ARS/kg / 指数** | **🔴 P0 混合单位** |

#### 🔴 P0 问题：B8 "MAG月度价格指数" 混合单位（[ArgentinaMidstream.vue:425-445](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/argentina/ArgentinaMidstream.vue#L425-L445)）

- 当前 7 条线在同一张图：
  - **1 条 IGMAG**（价格指数，量级 100-10000，无量纲）
  - **6 条 cattle 类型**（Novillos/Novillitos/Vacas/Vaquillonas/Toros/MEJ，量级 1000-5000 ARS/kg）
- 单位 meta 写的是 `"ARS/kg / 指数"` —— 用户无法直接判断哪条线属于哪个单位
- IGMAG 是 **基期 100 的相对指数**，与 6 个 **绝对价格** 概念上完全不同
- **建议**：
  - 图 B8a：MAG 价格指数（IGMAG，1 系列，量纲：指数）
  - 图 B8b：分品类活牛价格（6 系列，量纲：ARS/kg）
  - 标题区分："IGMAG 综合指数" vs "分品类活牛价格"

#### 🔴 P1 问题：人均消费数据重复显示

- **B6**（[ArgentinaMidstream.vue:277-320](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/argentina/ArgentinaMidstream.vue#L277-L320)）：双轴图 `buildDualAxisLineChart(leftData, rightData, ...)`
  - 左轴：消费量(千吨) → 源 `ind['MERCADO INTERNO / Consumo Aparente (en miles de toneladas res c/hueso)']`
  - 右轴：人均(kg/人) → 源 `ind['MERCADO INTERNO / Consumo per Capita (Kg./Hab.)']`
- **B7a-2**（[ArgentinaMidstream.vue:355-382](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/argentina/ArgentinaMidstream.vue#L355-L382)）：独立图"行业结构：人均消费"
  - 数据源：`ind['MERCADO INTERNO / Consumo per Capita (Kg./Hab.)']` ← **与 B6 完全相同**
- **建议**：删除 B7a-2 独立图（保留 B6 双轴即可）
  - 或：删除 B6 中的"人均"右轴，把"消费量"放 B6 独立图，"人均"放 B7a-2

#### ⚠️ P2 问题：B3（IPCVA 胴体重）与 B1c（MAGyP 胴体重）同义不同源

- B1c 数据源：`ind['TRANSFORMACIÓN / Peso promedio Res']`（MAGyP）
- B3 数据源：`d.avgWeightData`（IPCVA）
- 两个机构都报"平均胴体重 kg/头"，趋势通常高度一致
- **建议**：标题加数据源标识，或合并为 1 图 2 系列

### 3.3 下游段（[ArgentinaDownstream.vue](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/argentina/ArgentinaDownstream.vue)）— 6 张 ✅

| #   | 标题                         | 指标           | 单位            | 评估                    |
| --- | ---------------------------- | -------------- | --------------- | ----------------------- |
| C1  | 公牛价 Novillos ARS+USD      | 双轴           | ARS/kg + USD/kg | ✅（不同币种双轴合理）  |
| C2  | 屠钩价格(日度)               | 5 类多线可切换 | ARS/kg          | ✅                      |
| C3  | 活体价格（按重量/产地/国际） | 3 视图切换     | ARS/kg / USD/kg | ✅（intl 视图已用双轴） |
| C4  | 零售部位价格(月度)           | 5 部位多线     | ARS/kg          | ✅                      |
| C5  | 南共市牛价对比               | 6 国多线       | USD/kg          | ✅                      |
| C6  | 国际牛价对比                 | 6 系列多线     | USD/kg          | ✅                      |

**评价**：阿根廷下游段是 4 个 Tab 中组织最干净的一段。

---

## 4. 通用 6 国 Tab（[CountryDashboard.vue](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/CountryDashboard.vue)）

适用国家：乌拉圭 / 美国 / 加拿大 / 澳大利亚 / 新西兰 / 欧盟

### 4.1 🔴 P0 严重问题：关键指标趋势在两处重复渲染

**涉及文件**：

- [SubTabContent.vue:17-29](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/charts/SubTabContent.vue#L17-L29) — 顶部独立"关键指标趋势"段
- [CountryDownstreamSection.vue:4-9](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/sections/CountryDownstreamSection.vue#L4-L9) — 下游段开头又渲染了同一个 `CountryKeyMetricTrend`

**结果**：6 国 Tab 中"关键指标趋势"（KPI sparkline 折线图）**在两个不同的段位显示两次**，完全相同的图表。

**修复建议**：

```diff
// CountryDownstreamSection.vue 第 4-9 行
-    <!-- 关键指标折线图（替代 KpiCards：直接展示后端时间序列） -->
-    <CountryKeyMetricTrend
-      v-if="keyMetricSeries.length > 0"
-      :country-id="countryId"
-      :series="keyMetricSeries"
-      :loading="loading"
-    />
```

### 4.2 上游段（[CountryUpstreamSection.vue](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/sections/CountryUpstreamSection.vue)）— 3-5 张 ✅

| 标题                         | 指标          | 单位   | 评估 |
| ---------------------------- | ------------- | ------ | ---- |
| 国际价格趋势（FAO 牛肉指数） | 面积折线      | 单单位 | ✅   |
| 进出口贸易流（USD）          | 出口+进口双线 | USD    | ✅   |
| 净出口额（USD）              | 净出口        | USD    | ✅   |
| 加拿大：饲料作物播种面积     | 多作物多线    | 英亩   | ✅   |
| 加拿大：油籽压榨量           | 多品种多线    | 吨     | ✅   |

### 4.3 中游段（[use-midstream-cards.ts](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/composables/use-midstream-cards.ts)）— 最多 29 张

**设计模式**：以 (attribute, unit) 为 key 分组 → 每组一张图。这是最值得推广的设计。

#### ✅ 基础 5 张（所有国家都有）

| K | 标题 | 指标 | 单位 | 评估 |
| --- | --- | --- | --- | --- |
| B1 | 屠宰量与产量 | 屠宰量 + 产量 双线 | 自动从 meta 读 | ✅ 近期已修 |
| B2 | 存栏趋势 | 1 系列面积 | meta | ✅ |
| B3 | 分类屠宰量 | 多类堆积 | meta | ✅ |
| B4 | 产量同比变化率 (YoY) | 1 系列 | % | ✅ 近期已改（之前重复，已修复） |
| B5 | 屠宰量/产量/存栏（动态） | 1/2/3 系列动态 | 强制 '头' | ⚠️ 单位硬编码 |

**B5 问题**（[use-midstream-cards.ts:187-208](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/composables/use-midstream-cards.ts#L187-L208)）

- 3 系列时用 `unit: '头'` 硬编码，但 3 系列可能是 "屠宰量(头) + 产量(吨) + 存栏(头)"，单位不统一
- **建议**：从 `dl[].unit` 取真实单位，或当 3 系列时强制 dual-axis

#### ✅ URU 专属（11 张）

| K   | 标题                              | 评估                |
| --- | --------------------------------- | ------------------- |
| U1  | 屠宰按牛只类型（5 类）            | ✅                  |
| U2  | 屠宰按物种（Bovinos，含上年对比） | ⚠️ 6+6=12 条线拥挤  |
| U3a | 屠宰按重量（活重 kg）             | ✅                  |
| U3b | 出肉率（%）                       | ✅（已与 U3a 拆开） |
| U4  | 屠宰按屠宰场 Top 15（月度堆叠）   | ✅                  |
| U6  | 屠宰按物种×重量                   | ✅                  |
| U7  | 屠宰序列（牛×屠宰场×月）          | ✅                  |
| U8  | 月度牛只体重（按牙齿）            | ✅                  |
| U9  | 周度屠宰（5 类）                  | ✅                  |
| U11 | 年度屠宰按部门（19 省 Top10）     | ✅                  |

#### ✅ USA 专属（8 张）

| K   | 标题                                         | 评估                            |
| --- | -------------------------------------------- | ------------------------------- |
| A1  | 批发价多线（Beef/Veal）                      | ✅                              |
| A2  | 冷库库存（Beef）                             | ✅                              |
| A3  | 育肥成本（High Plains）                      | ✅                              |
| A4  | 1月1日牛只存栏（按 attribute × unit 分组）   | ✅（按 (attribute, unit) 分组） |
| A5  | USA 奶业生产（按 dataItem × unit 分组）      | ✅                              |
| A6  | USA 奶业状况（按 (category, dataItem) 分组） | ✅                              |
| A7  | 育肥牛供给（按 attribute × unit 分组）       | ✅                              |
| A8  | USA 屠宰按年（按 attribute）                 | ✅                              |

#### ✅ CAN / AUS / NZ / EU 专属（10 张）

| K   | 标题                                  | 评估                          |
| --- | ------------------------------------- | ----------------------------- |
| CA1 | 农场产品价格（10 省平均）             | ✅                            |
| AU1 | 州肉品产量（Beef）                    | ✅                            |
| AU2 | 出口价格指数（多指标）                | ✅                            |
| AU3 | AUS 屠宰量 vs 肉产量（双轴）          | ✅                            |
| AU4 | AUS 屠宰按牛只类型（4 类）            | ✅                            |
| AU5 | AUS 屠宰按州（9 州）                  | ✅                            |
| NZ1 | 周度屠宰                              | ✅                            |
| NZ2 | NZL 周度屠宰                          | ✅                            |
| EU1 | EU 肉品产量（按 meat × unit 分组）    | ✅（按 (meat, unit) 分组）    |
| EU2 | EU 牛奶产量（按 product × unit 分组） | ✅（按 (product, unit) 分组） |
| EU3 | EU 牛存栏 v1（25 国·按年）            | ✅                            |

#### 4.3.1 U2 含上年对比拥挤（[use-midstream-cards.ts:229-251](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/composables/use-midstream-cards.ts#L229-L251)）

- 当前：当前年 N 类 + 上年 N 类 = 2N 条线
- 6 条线时图例 6 行；超过 10 条时已经无法看清
- **建议**：actions 槽加"显示上年对比"开关，默认关闭

### 4.4 下游段（[CountryDownstreamSection.vue](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/sections/CountryDownstreamSection.vue)）— 最多 11 张 ✅

**整体设计**：按 (attribute, unit) 分组 —— 这是**全菜单最优秀的段**，值得作为其他段的范本。

| 标题                                          | 国家      | 评估                         |
| --------------------------------------------- | --------- | ---------------------------- |
| **关键指标趋势 - {unit}**                     | 6 国      | **🔴 P0 重复渲染（见 4.1）** |
| PPI 肉牛价格指数（FAO Canada，2014-2016=100） | Canada    | ✅                           |
| PPI 肉牛价格（FAO Canada，{unit}）            | Canada    | ✅（按 unit 分组）           |
| 分类价格对比 ({unit})                         | 非 Canada | ✅（按 unit 分组）           |
| USA 奶业年度（{unit}）                        | USA       | ✅（按 unit 分组）           |
| USA 50 州奶用母牛存栏（按州堆叠）             | USA       | ✅                           |
| USA 奶品供给多指标                            | USA       | ✅                           |
| USA 奶业生产（{unit}）                        | USA       | ✅（按 unit 分组）           |
| USA 奶业状况：{category}/{dataItem}           | USA       | ✅（按组合分组）             |
| USA 各州肉类产量（按州堆叠）                  | USA       | ✅（当前仅澳洲有数据）       |

**Canada 拆分 3 张的范例值得推广**：

- 之前 Canada PPI 把指数/CAD/USD 全画在一张图（混乱）
- 现在：[CountryDownstreamSection.vue:11-31](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/sections/CountryDownstreamSection.vue#L11-L31) 拆为 3 张独立图：
  - "PPI 肉牛价格指数（2014-2016=100）" — 1 系列
  - "PPI 肉牛价格（CAD/吨）" — 1 系列
  - "PPI 肉牛价格（USD/吨）" — 1 系列
- 代码注释明确写道："删除"分类按头价值（多指标）"重复图（4 条线全画在一起，重复且难读）"
- 这是 Argentina B8 应该学习的范例

### 4.5 出口快照段（[CountryTradeSection.vue](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/sections/CountryTradeSection.vue)）— 1-8 张 ✅

| 标题                                        | 评估 |
| ------------------------------------------- | ---- |
| 进出口贸易流                                | ✅   |
| 出口目的国 Top 15（按国家动态标题）         | ✅   |
| 净出口额                                    | ✅   |
| 出口月度演变（牛/羊/其他）                  | ✅   |
| 出口按大洲（URU）                           | ✅   |
| 出口按产品（URU，月度堆叠）                 | ✅   |
| 出口商 Top 15（URU，月度堆叠）              | ✅   |
| 出口按品类（AUS UN Comtrade HS 码 × 26 年） | ✅   |

---

## 5. 气候 Tab（[ClimateDashboard.vue](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/ClimateDashboard.vue)）— 20 张 ✅

| 段 | 图数 | 标题 | 评估 |
| --- | --- | --- | --- |
| A ENSO | 5 | ONI / SOI / MEI / Niño各区SST月 / Niño各区SST周 | ✅ 全部独立 |
| B 放大衰减 | 3 | PDO / 太平洋暖池 / 西半球暖池面积 | ✅ 全部独立 |
| C 区域冲击 | 8 | IOD / AO+AAO / NAO / EA/WR / PNA+WP+EPNP / 大西洋SST / TNA+TSA / TNI | ✅ 全部独立；AO/AAO/TNA/TSA 是 dual-line，量纲一致，OK |
| D 背景趋势 | 2 | NASA 月度热力图 / 年均趋势（Jones+DN） | ✅ |
| E 高频监测 | 2 | MJO 经度×时间热力图 / OLR | ✅ |

**评价**：气候 Tab 是 4 个 Tab 中组织最干净的，5 段 20 张图全部"一图一指标"，单位标签精确，可作为菜单其他段的范本。

---

## 6. 问题清单（按优先级）

### 🔴 P0（必修，影响核心功能正确性）

| # | 问题 | 位置 | 修复建议 |
| --- | --- | --- | --- |
| P0-1 | 6 国 Tab 关键指标趋势重复渲染 | [SubTabContent.vue:17-29](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/charts/SubTabContent.vue#L17-L29) + [CountryDownstreamSection.vue:4-9](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/sections/CountryDownstreamSection.vue#L4-L9) | 从 CountryDownstreamSection 顶部删除 CountryKeyMetricTrend |
| P0-2 | Argentina B8 单位混合：IGMAG(指数) + 6 类 ARS/kg 放在同一张图 | [ArgentinaMidstream.vue:425-445](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/argentina/ArgentinaMidstream.vue#L425-L445) | 拆为 B8a (IGMAG 指数) + B8b (6 类 ARS/kg) |

### 🔴 P1（强烈建议修复）

| # | 问题 | 位置 | 修复建议 |
| --- | --- | --- | --- |
| P1-1 | Argentina 人均消费数据在 B6 + B7a-2 重复显示 | [ArgentinaMidstream.vue:277-320](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/argentina/ArgentinaMidstream.vue#L277-L320) + [ArgentinaMidstream.vue:355-382](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/argentina/ArgentinaMidstream.vue#L355-L382) | 删除 B7a-2 |
| P1-2 | Brazil CEPEA Preços BRL/USD 双轴 4×2=8 条线拥挤 | [BrazilDownstream.vue:155-166](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/brazil/BrazilDownstream.vue#L155-L166) | 拆为 BRL 单轴 + USD 单轴 2 张图 |

### ⚠️ P2（建议改进）

| # | 问题 | 位置 | 修复建议 |
| --- | --- | --- | --- |
| P2-1 | Argentina B1c（胴体重 MAGyP）与 B3（胴体重 IPCVA）数据来源不同 | [ArgentinaMidstream.vue:183-200](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/argentina/ArgentinaMidstream.vue#L183-L200) + [ArgentinaMidstream.vue:239-246](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/argentina/ArgentinaMidstream.vue#L239-L246) | 标题加数据源标识，或合并为 1 图 2 系列 |
| P2-2 | Brazil 中游 图1a-c（各州堆积）求和 = 图5a-b（全国趋势），数据冗余 | [BrazilMidstream.vue:9-115](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/brazil/BrazilMidstream.vue#L9-L115) | 标题加注"分州合计=全国趋势"，或移除图5 |
| P2-3 | Country 中游 B5 三系列时硬编码 unit='头'，可能与实际单位不符 | [use-midstream-cards.ts:187-208](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/composables/use-midstream-cards.ts#L187-L208) | 从 dl[].unit 读真实单位 |
| P2-4 | U2 含上年对比 6+6=12 条线拥挤 | [use-midstream-cards.ts:229-251](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/composables/use-midstream-cards.ts#L229-L251) | 加"显示上年对比"开关，默认关闭 |

### ℹ️ P3（小建议）

| # | 问题 | 位置 | 修复建议 |
| --- | --- | --- | --- |
| P3-1 | ChainSection 的 midstream / downstream 用了相同 icon（⛓） | [ChainSection.vue:66-75](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/charts/ChainSection.vue#L66-L75) | 改为不同 icon |
| P3-2 | KpiCards.vue 已声明 deprecated 但仍留在 components 目录 | [KpiCards.vue:58](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/charts/KpiCards.vue#L58) | 评估是否可移除（搜索引用） |

---

## 7. 设计亮点（值得推广）

| # | 优点 | 位置 |
| --- | --- | --- |
| 1 | Canada FAO PPI 拆 3 张独立图（指数 / CAD/吨 / USD/吨） | [CountryDownstreamSection.vue:11-31](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/sections/CountryDownstreamSection.vue#L11-L31) |
| 2 | Argentina B7a 拆 2 张（母牛占比 % / 人均消费 kg/人） | [ArgentinaMidstream.vue:65-79](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/argentina/ArgentinaMidstream.vue#L65-L79) |
| 3 | URU u3a/u3b 拆 2 张（活重 kg / 出肉率 %） | [use-midstream-cards.ts:253-287](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/composables/use-midstream-cards.ts#L253-L287) |
| 4 | USA / EU 奶业按 (dataItem, unit) / (meat, unit) / (product, unit) 分组 | [use-midstream-cards.ts:474-629](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/composables/use-midstream-cards.ts#L474-L629) |
| 5 | Country B1 屠宰量/产量 改为从 meta 读真实 unit（不再硬编码"万头"） | [use-midstream-cards.ts:91-114](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/composables/use-midstream-cards.ts#L91-L114) |
| 6 | Country B4 改为"产量同比变化率 (YoY)"，避免与 B1 产量数据重复 | [use-midstream-cards.ts:155-185](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/composables/use-midstream-cards.ts#L155-L185) |
| 7 | Argentina C3 三视图切换（按重量/按产地/国际） | [ArgentinaDownstream.vue:225-312](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/argentina/ArgentinaDownstream.vue#L225-L312) |
| 8 | B3 期货"同月连续合约"月份选择器，避免 12 张 K 线 | [BrazilDownstream.vue:111-126](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/brazil/BrazilDownstream.vue#L111-L126) |
| 9 | Country Inventory Explorer 三维度切换（总存栏/按畜种/按地区） | [CountryInventoryExplorer.vue:117-156](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/sections/CountryInventoryExplorer.vue#L117-L156) |
| 10 | 气候 5 段 20 图全部一图一指标 | [ClimateDashboard.vue:38-51](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/ClimateDashboard.vue#L38-L51) |

---

## 8. 修复工作量预估

| 优先级   | 问题数 | 单点工作量 | 总计    |
| -------- | ------ | ---------- | ------- |
| P0       | 2      | 1h / 0.5h  | 1.5h    |
| P1       | 2      | 0.5h / 1h  | 1.5h    |
| P2       | 4      | 0.5h-1h    | 3-4h    |
| P3       | 2      | 0.25h      | 0.5h    |
| **合计** | **10** | —          | **~7h** |

---

## 9. 建议的修复顺序

1. **P0-1**：删除 6 国下游段顶部 `CountryKeyMetricTrend` 重复渲染
2. **P0-2**：Argentina B8 拆为 IGMAG 指数 + 6 类价格 2 张图
3. **P1-1**：删除 Argentina B7a-2 重复的"人均消费"图
4. **P1-2**：Brazil CEPEA Preços 拆为 BRL/USD 2 张图
5. **P2-1 ~ P2-4**：数据源标识 + 重复图优化 + 单位硬编码修复
6. **P3-1 ~ P3-2**：icon 区分 + 清理废弃文件

---

_报告完_

# 牛肉全球 6 国 Tab 重构 PRD（v1）

> 文档版本：v1 · 日期：2026-07-08 · 编写：产品经理项目路径：`C:\Users\Scarcity\Desktop\Data-analysis` 菜单：`/market-analysis/cattle-global` 配套输入：`cattle_global_6国前端方案.md` + `cattle-global-6country-evaluation-2026-07-08.md`

---

## 1. 背景与目标

### 1.1 现状痛点

| # | 痛点 | 量化证据 |
| --- | --- | --- |
| 1 | 巴阿 Tab 已是巨石反例 | `ArgentinaDashboard.vue` 1462 行 = 上限的 5.8×；`BrazilDashboard.vue` 818 行 = 3.3× |
| 2 | 6 国方案与现有 5 国架构分叉 | 方案要求单文件 800-1500 行；现 `CountryDashboard.vue` 走 SubTabContent 4-Tab 模式 + `CountryAggregatedData` 契约 |
| 3 | 9 处指标缺漏（评估报告确认） | 🇺🇸 美国漏 6 个表 / 🇨🇦 缺屠宰 / 🇳🇿 缺价格 / 🇪🇺 缺存栏+价格 |
| 4 | 3 个超 1 万行大表性能风险 | `nass_cattle_data` 42.3 万行 / `euro_meat_prod` 25.7 万行 / `mla_report6_indicators_by_saleyard` 826 万行 |
| 5 | 图数虚高 22% | 方案 95 张 vs 评估实有 74 张，差 21 张需对齐 |

### 1.2 目标（3 个正交目标）

- **G1 — 架构统一**：6 国 tab 全部接入 SubTabContent 4-Tab + `CountryAggregatedData` 契约，与现有 5 国共用一套渲染层
- **G2 — 规模收敛**：每个国家 Dashboard.vue ≤ 250 行；超 1 万行表走"后端采样 + 顶层切片"，前端零全量渲染
- **G3 — 缺漏显式化**：9 处缺漏指标前端用 EmptyState 标记"待补"，不阻塞交付

---

## 2. 范围

### 2.1 包含（In-Scope）

- 6 国 tab 重构：🇺🇾 乌拉圭 / 🇺🇸 美国 / 🇨🇦 加拿大 / 🇦🇺 澳大利亚 / 🇳🇿 新西兰 / 🇪🇺 欧盟
- 9 处缺漏指标的 EmptyState 文案 + 数据占位
- 后端：8 页分页上限调整 + 顶层采样接口（覆盖 3 个超 1 万行表）
- 共享段组件抽取：`CountryUpstreamSection` / `CountryMidstreamSection` / `CountryDownstreamSection` / `CountryTradeSection`
- `echarts-builder.ts` 新增 `buildMapChart`（P0，美国 B3 / 加拿大 B1 必需）

### 2.2 不包含（Out-of-Scope）

- ❌ 巴阿 Tab 改动（保持现状）
- ❌ 加拿大 `statcan_slaughter` 表数据采集（仅前端 EmptyState）
- ❌ 欧盟 `euro_cattle_herds` / 欧盟价格表 / 新西兰价格表的数据采集
- ❌ `ArgentinaDashboard.vue` 重构（6 国架构可反哺，但本期不做）
- ❌ 4 个 P2 builder 函数（`buildHorizontalBarChart` / `buildGroupedBarChart` / `buildStackedBarChart` / `buildTreemapChart`）按需补

---

## 3. 用户故事

| # | 故事 |
| --- | --- |
| U1 | 作为 **牛肉分析师**，我希望 6 国 tab 与巴阿 tab 视觉一致、交互一致（4-Tab 切换），以便我跨国家对比时无需切换心智模型 |
| U2 | 作为 **行业研究员**，我希望 6 国数据缺漏指标明确显示"待补"状态，以便我清楚哪些数据可信、哪些不可信 |
| U3 | 作为 **高频访问用户**，我希望切换国家 tab 时首屏 ≤ 3 秒、滚动不卡顿，以便我能流畅翻阅 |
| U4 | 作为 **运维人员**，我希望每张超 1 万行的大表由后端预聚合返回 TopN 采样，以便前端不爆栈 |
| U5 | 作为 **新加入的开发**，我希望每个国家 Dashboard ≤ 250 行、且只编排段组件，以便我能 30 分钟内看懂一个国家 |

---

## 4. 需求池（P0 / P1 / P2）

| 优先级 | 编号 | 需求 | 验收口径 |
| --- | --- | --- | --- |
| P0 | R-01 | 6 国全部接入 SubTabContent 4-Tab 模式（概览/价格/生产/贸易） | CountryDashboard.vue 改造完成，巴阿 tab 行为不变 |
| P0 | R-02 | 每个国家 Dashboard.vue ≤ 250 行 | CI 校验文件行数，超限 fail |
| P0 | R-03 | 复用 `CountryAggregatedData` 类型契约 | TS 编译通过，无新增独立类型 |
| P0 | R-04 | 9 处缺漏指标前端 EmptyState 文案："指标待补 / 数据采集未完成" | 9 个空态卡片可正常展示，不报错 |
| P0 | R-05 | `usda_slaughter_pct_change` / `usda_slaughter_calves_commercial` / `usda_slaughter_hogs_fi` / `usda_slaughter_sheep_fi` / `usda_slaughter_red_meat_comm` / `usda_livestock_slaughter` 6 表接入美国 B 段 | country-aggregator.ts 字段补全 |
| P0 | R-06 | `buildMapChart` 落基础版（美国 B3 / 加拿大 B1 必需） | builder 文件 + geojson 引入 |
| P0 | R-07 | 3 个超 1 万行表后端采样接口：`nass_cattle_data` / `euro_meat_prod` / `mla_report6_indicators_by_saleyard` | 后端 API 返回 TopN 采样 + 聚合汇总 |
| P0 | R-08 | 分页上限调整至 8 页 | 后端通用分页组件 config 更新 |
| P1 | R-09 | 加拿大 🇨🇦 屠宰缺表 EmptyState | 字段路径 `slaughter` 显示空态 |
| P1 | R-10 | 欧盟 🇪🇺 存栏+价格缺表 EmptyState（2 处） | `euro_cattle_herds` / `euro_prices` 字段空态 |
| P1 | R-11 | 新西兰 🇳🇿 价格缺表 EmptyState | `nz_prices` 字段空态 |
| P1 | R-12 | 抽取 4 个共享段组件：`CountryUpstreamSection` / `CountryMidstreamSection` / `CountryDownstreamSection` / `CountryTradeSection` | 6 国复用，差异通过 props（countryId/source）注入 |
| P1 | R-13 | TopN 切片（目的国 Top20、出口商 Top20、成员国 Top10）由后端排序返回 | 前端仅消费 |
| P2 | R-14 | `buildHorizontalBarChart` 封装（乌拉圭 D3 等可复用） | 替换内联 ECharts 配置 |
| P2 | R-15 | `buildGroupedBarChart` 封装（欧盟 B4/B5/B6） | 同上 |
| P2 | R-16 | `buildStackedBarChart` 封装（仅乌拉圭 D2 月度） | 同上 |
| P2 | R-17 | `buildTreemapChart` 封装（仅乌拉圭 D5） | 同上 |
| P2 | R-18 | 6 国 tab 架构反哺阿根廷重构 | 文档标记，下期 |

---

## 5. 6 国指标需求矩阵

### 5.1 总图数核对

| 国家        | 方案图数 | 评估实有 | 差异    | 差异说明                                    |
| ----------- | -------- | -------- | ------- | ------------------------------------------- |
| 🇺🇾 乌拉圭   | 22       | 17       | -5      | A3-A5 Comtrade 乌拉圭库无数据，用 INAC 替代 |
| 🇺🇸 美国     | 29       | 24       | -5      | 6 表遗漏待补（含本期 R-05）                 |
| 🇨🇦 加拿大   | 14       | 11       | -3      | 1 重大缺（屠宰） + 2 跨库待验               |
| 🇦🇺 澳大利亚 | 14       | 12       | -2      | 2 跨库待验（mla_report2/4/8/9）             |
| 🇳🇿 新西兰   | 8        | 5        | -3      | 3 重大缺（价格/序列/Comtrade 验证）         |
| 🇪🇺 欧盟     | 8        | 5        | -3      | 2 重大缺（存栏+价格） + 1 跨库              |
| **合计**    | **95**   | **74**   | **-21** | 差 22%，交付按"实有 74 + 9 处空态"计算      |

> 状态列：✅ 已有（DB 已有+前端可渲染） / ⏳ 待补（DB 缺，前端 EmptyState） / 🔪 采样（>1 万行，后端预聚合） / 🔀 跨库（待验证数据源）

### 5.2 🇺🇾 乌拉圭（17 干净 + 5 数据调整）

| 链段 | 编号 | 标题 | 数据源 | DB 表 | 行数 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| 上游 | A1 | FAO 牛肉生产者价格 (USD/吨) | FAO | fao_prices | — | ✅ |
| 上游 | A2 | FAO 牛肉生产者价格指数 (PPI) | FAO | fao_prices | — | ✅ |
| 上游 | A3 | 乌拉圭牛肉相关品类出口金额 | INAC 替代 | inac_exportacion_evolucion | 24 | ✅（用 INAC 替代 Comtrade，方案已标注） |
| 上游 | A4 | 乌拉圭牛肉相关品类进口金额 | — | — | — | ⏳（无进口数据，空态） |
| 上游 | A5 | 乌拉圭牛肉贸易差额（净出口） | INAC 衍生 | inac_exportacion_evolucion | 24 | ✅（衍生=出口） |
| 中游 | B1 | 月度牛屠宰量按品类 | INAC | inac_faena_bovinos_mensual | 185 | ✅ |
| 中游 | B2 | 月度屠宰量按物种 | INAC | inac_faena_especie | 925 | ✅ |
| 中游 | B3 | 按牙龄月度屠宰 | INAC | inac_faena_edad | 140 | ✅ |
| 中游 | B4 | 月度体重按品类 | INAC | inac_faena_peso_categoria | 740 | ✅ |
| 中游 | B5 | 月度体重历史（全品类） | INAC | inac_monthly_weights_bovinos | 2,982 | ✅ |
| 中游 | B6 | 周度牛屠宰量 | INAC | inac_weekly_slaughter_bovinos | 1,126 | ✅ |
| 中游 | B7 | 周度羊屠宰量 | INAC | inac_weekly_slaughter_ovinos | 1,126 | ✅ |
| 中游 | B8 | 年度按省屠宰量 | INAC | inac_annual_slaughter_faenaxdpto | 4,104 | ✅ |
| 中游 | B9 | 周度体重出肉率明细 | INAC | inac_weekly_dressing_dcp3_bdd | 30,946 | 🔪 采样（最近 N 周） |
| 中游 | B10 | 月度屠宰序列（按屠宰场） | INAC | inac_monthly_slaughter_serie_faena | 8,347 | ✅ |
| 下游 | C1 | 乌拉圭牛价（品类×价格类型） | INAC | inac_precios | 2,371 | ✅ |
| 下游 | C2 | 乌拉圭价格同比变化 | INAC | inac_precios | 2,371 | ✅ |
| 出口 | D1 | 出口按目的国 | INAC | inac_exportacion_destino | 6,603 | 🔪 Top20 切片 |
| 出口 | D2 | 出口演变（牛/羊/其他） | INAC | inac_exportacion_evolucion | 24 | ✅ |
| 出口 | D3 | 出口按出口商 Top20 | INAC | inac_exportacion_exportador | 8,077 | 🔪 Top20 切片 |
| 出口 | D4 | 出口按大区 | INAC | inac_exportacion_mercados | 3,247 | ✅ |
| 出口 | D5 | 出口按产品 | INAC | inac_exportacion_producto | 524 | ✅ 树图 |

### 5.3 🇺🇸 美国（24 实有 + 6 遗漏待补 + 3 采样）

| 链段 | 编号 | 标题 | 数据源 | DB 表 | 行数 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| 上游 | A1-A5 | FAO + Comtrade 5 图 | FAO/Comtrade | fao_prices / comtrade_trade | — | ✅ |
| 中游 | B1 | NASS 全美牛数据 | USDA NASS | nass_cattle_data | 423,560 | 🔪 采样（多维 select 后端聚合） |
| 中游 | B2 | 牛存栏汇总 | USDA NASS | usda_cattle_all_inventory | — | ✅ |
| 中游 | B3 | 各州牛存栏 | USDA NASS | usda_cattle_inventory | — | ✅ 地图 |
| 中游 | B4-B9 | 犊牛/调入/销售/架子牛/小母牛/饲养 | USDA NASS | usda*cattle*\* | — | ✅ |
| 中游 | B10 | 肉类供应 | USDA NASS | usda_meat_supply | 28,097 | 🔪 采样 |
| 中游 | B11 | 肉类统计（冷库） | USDA NASS | usda_meat_stats | 73,554 | 🔪 采样 |
| 中游 | B12 | 屠宰汇总 | USDA NASS | usda_livestock_slaughter | 434 | ✅ |
| 中游 | B13 | 平均活体重/胴体重 | USDA NASS | usda*slaughter_avg*\* | — | ✅ |
| 中游 | B14 | 红肉产量 | USDA NASS | usda_slaughter_red_meat_prod | — | ✅ |
| 中游 | B15 | 周度牛肉产量 | USDA NASS | usda_weekly_meat_production | 1 | ⏳（仅 1 行，EmptyState 提示） |
| 中游 | B16-B21 | 乳业 6 图 | USDA NASS | usda*dairy*\* | — | ✅ |
| 中游 | **遗漏1** | 屠宰同比变化 | USDA NASS | usda_slaughter_pct_change | 23 | ⏳ R-05 补全 |
| 中游 | **遗漏2** | 犊牛商业屠宰 | USDA NASS | usda_slaughter_calves_commercial | 12 | ⏳ R-05 补全 |
| 中游 | **遗漏3** | 猪联邦检屠宰 | USDA NASS | usda_slaughter_hogs_fi | 55 | ⏳ R-05 补全 |
| 中游 | **遗漏4** | 羊联邦检屠宰 | USDA NASS | usda_slaughter_sheep_fi | 54 | ⏳ R-05 补全 |
| 中游 | **遗漏5** | 红肉商业产量 | USDA NASS | usda_slaughter_red_meat_comm | 23 | ⏳ R-05 补全 |
| 中游 | **遗漏6** | 牲畜屠宰汇总 | USDA NASS | usda_livestock_slaughter | 434 | ⏳（与 B12 重复，标注差异） |
| 下游 | C1 | 牲畜价格 | USDA NASS | usda_livestock_prices | 4,460 | ✅ |
| 下游 | C2 | 批发价格 | USDA NASS | usda_wholesale_prices | 7,013 | ✅ |
| 下游 | C3 | 养殖场数量 | USDA NASS | usda_cattle_operations | — | ✅ |

### 5.4 🇨🇦 加拿大（11 干净 + 1 重大缺 + 2 跨库待验）

| 链段 | 编号 | 标题 | 数据源 | DB 表 | 行数 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| 上游 | A1-A2 | FAO 2 图 | FAO | fao_prices | — | ✅ |
| 上游 | A3 | 无 Comtrade 数据 | — | — | — | ⏳（空态标注） |
| 中游 | B1 | 牛存栏（全国+各省） | StatCan | statcan_cattle_inventory | 23,645 | 🔀 跨库大表（按省分 select 走采样） |
| 中游 | B2 | 牛供需平衡 | StatCan | statcan_cattle_supply_disp | 1,456 | ✅ |
| 中游 | B3 | 农产品价格 | StatCan | statcan_farm_product_prices | 30,961 | 🔀 跨库大表 |
| 中游 | B4 | 每头牛价值 | StatCan | statcan_livestock_value_per_head | 880 | ✅ |
| 中游 | B5 | 作物播种面积 | StatCan | statcan_crop_acreage | 4,041 | ✅ |
| 中游 | B6 | 种子压榨 | StatCan | statcan_seed_crush | 108 | ✅ |
| 中游 | B7 | 猪统计 | StatCan | statcan_hog_stats | 5,291 | ✅ |
| 中游 | B8 | 猪胴体等级 | StatCan | statcan_hog_carcass_grades | 333 | ✅ |
| 中游 | B9 | 羊供需平衡 | StatCan | statcan_sheep_supply_disp | 399 | ✅ |
| 中游 | B10 | 温室运营 | StatCan | statcan_greenhouse_ops | 2,280 | ✅ |
| 中游 | B11 | 温室植物 | StatCan | statcan_greenhouse_plants | 10,901 | 🔪 采样 |
| **缺漏** | **A1-A2 屠宰** | 加拿大无 statcan_slaughter 表 | — | — | — | ⏳ R-09 空态 |

### 5.5 🇦🇺 澳大利亚（12 干净 + 2 跨库待验）

| 链段 | 编号 | 标题 | 数据源 | DB 表 | 行数 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| 上游 | A1-A5 | FAO + Comtrade 5 图 | FAO/Comtrade | fao_prices / comtrade_trade | — | ✅ |
| 中游 | B1 | 屠宰量（全国+各州） | ABS | aus_slaughter_v2 | 35,027 | 🔪 采样（按州分 select） |
| 中游 | B2 | 肉类产量（全国+各州） | ABS | aus_meat_prod_v2 | 30,778 | 🔪 采样 |
| 中游 | B3 | MLA 全球牛指标 | MLA | mla_report7_global_cattle | — | ✅ |
| 下游 | C1 | 出口价格指数 | ABS | aus_export_price_idx | 1,748 | ✅ |
| 下游 | C2 | MLA 指标（按指标） | MLA | mla_report5_indicators_by_indicator | — | ✅ |
| 下游 | C3 | MLA 指标（按交易市场） | MLA | mla_report6_indicators_by_saleyard | **8,260,000** | 🔪 采样（按 saleyard 切片） |
| 下游 | C4 | MLA 出口 | MLA | mla_report1_exports | — | ✅ |
| 下游 | C5 | MLA 屠宰产量 | MLA | mla_report3_slaughter_prod | — | ✅ |
| 下游 | C6 | MLA NLRS屠宰 | MLA | mla_report10_nlrs_slaughter | — | ✅ |
| **跨库** | **待验1** | mla_report2/4/8/9 库存/种群细分 | MLA | cattle_mla.db | — | 🔀 跨库待验 |
| **跨库** | **待验2** | MLA NLRS 历史时序 | MLA | cattle_mla.db | — | 🔀 跨库待验 |

### 5.6 🇳🇿 新西兰（5 干净 + 3 重大缺）

| 链段 | 编号 | 标题 | 数据源 | DB 表 | 行数 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| 上游 | A1-A5 | FAO + Comtrade 5 图 | FAO/Comtrade | fao_prices / comtrade_trade | — | ✅（A3-A5 数据完整性待验） |
| 中游 | B1 | 牲畜存栏（全国+各区） | Stats NZ | nz_livestock | 19,626 | 🔪 采样（按区） |
| 中游 | B2 | 周度屠宰量 | Stats NZ | nz_weekly_slaughter | 476 | ✅ |
| 下游 | C1 | 周度屠宰KPI | Stats NZ | nz_weekly_slaughter | 476 | ✅（与 B2 同源） |
| **缺漏** | **价格段** | 新西兰无价格表（原奶/羊/活牛） | — | — | — | ⏳ R-11 空态 |
| **缺漏** | **存栏历史** | B1 无月度/季度时序，仅年度截面 | — | — | — | ⏳（备注：业务重要，本期空态） |
| **缺漏** | **Comtrade 验证** | A3-A5 数据完整性待人工核对 | — | comtrade_trade | — | ⏳ 备注，不阻塞 |

### 5.7 🇪🇺 欧盟（5 干净 + 2 重大缺 + 1 跨库）

| 链段 | 编号 | 标题 | 数据源 | DB 表 | 行数 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| 上游 | A1-A2 | FAO 2 图 | FAO | fao_prices | — | ✅（无 EU27 独立条目，标注） |
| 中游 | B1 | 肉类产量（全成员国） | Eurostat | euro_meat_prod | 257,217 | 🔪 采样（27 国×月度聚合） |
| 中游 | B2 | 屠宰量（全成员国） | Eurostat | euro_slaughter | 44,488 | 🔪 采样（27 国×半年度） |
| 中游 | B3 | 乳制品（全成员国） | Eurostat | euro_milk | 9,418 | ✅ |
| 中游 | B4 | 牛肉产量 Top10 | Eurostat | euro_meat_prod | 257,217 | 🔪 采样 Top10 |
| 中游 | B5 | 屠宰量 Top10 | Eurostat | euro_slaughter | 44,488 | 🔪 采样 Top10 |
| 中游 | B6 | 乳制品 Top10 | Eurostat | euro_milk | 9,418 | 🔪 采样 Top10 |
| **缺漏** | **存栏** | 欧盟无牛存栏表（euro_cattle_herds 已移除） | — | — | — | ⏳ R-10 空态 |
| **缺漏** | **价格** | 欧盟无价格表 | — | — | — | ⏳ R-10 空态 |
| **跨库** | **FAO EU27** | FAO 无 EU27 独立条目 | — | — | — | 🔀 跨库（标注） |

---

## 6. UI 行为规范

### 6.1 4-Tab 模式

- **概览 Tab**：KPI 卡片（4-6 个）+ 上游国际基准 + 中游核心指标
- **价格 Tab**：下游价格 + 出口价格指数
- **生产 Tab**：中游屠宰/产量/存栏（含地图）
- **贸易 Tab**：Comtrade 出口/进口/差额 + 国别出口快照（仅乌拉圭有独立 D 段）

### 6.2 折叠分段

- 使用现有 `<ChainSection>` 组件（180 行，三色折叠）
- 链段内 `<ChartTableCard>` v-if 卸载，避免 ECharts 一次性创建 17 个实例

### 6.3 EmptyState 文案规范

| 场景 | 文案 | 图标 |
| --- | --- | --- |
| DB 无表（加拿大屠宰/欧盟存栏+价格/新西兰价格） | "指标待补 / 数据采集未完成" | 灰色文档图标 |
| 数据源未覆盖（加拿大 Comtrade） | "数据源未覆盖 / 当前 reporter 未收录" | 灰色地球图标 |
| 单行/无效（美国 B15 周度） | "数据量不足 / 历史样本少于 10 行" | 灰色折线图标 |
| 跨库待验 | "数据源跨库验证中 / 暂未展示" | 灰色齿轮图标 |

### 6.4 图表类型映射

| 业务场景          | 图表类型   | 复用 builder                    |
| ----------------- | ---------- | ------------------------------- |
| 时间序列多指标    | 多折线     | `buildMultiLineChart`           |
| 构成比例/堆积总量 | 堆积面积   | `buildStackedLineChart`         |
| 不同量纲同图      | 双Y轴折线  | `buildDualAxisLineChart`        |
| 净值/单指标       | 面积折线   | `buildAreaChart`                |
| 截面排名          | 横向柱状图 | `buildHorizontalBarChart`（P2） |
| 年度/成员国对比   | 分组柱状图 | `buildGroupedBarChart`（P2）    |
| 地理分布          | 地图       | `buildMapChart`（P0）           |
| 层级产品结构      | 树图       | `buildTreemapChart`（P2）       |
| 关键数值面板      | KpiCards   | `<KpiCards>` 组件               |

---

## 7. 后端契约

### 7.1 顶层采样接口

| 接口路径 | 入参 | 返回 | 覆盖表 |
| --- | --- | --- | --- |
| `GET /api/cattle-global/usa/nass-cattle-data/sample` | `select[]`, `region?`, `category?`, `topN=200` | `{ data: [...], total: number, sampleNote: string }` | nass_cattle_data（42.3 万行） |
| `GET /api/cattle-global/europe/meat-prod/sample` | `memberState?`, `year?`, `topN=20` | 同上 | euro_meat_prod（25.7 万行） |
| `GET /api/cattle-global/australia/mla-saleyard/sample` | `saleyard?`, `indicator?`, `topN=100` | 同上 | mla_report6_indicators_by_saleyard（826 万行） |
| `GET /api/cattle-global/uruguay/weekly-dressing/sample` | `week?`, `topN=104` | 同上 | inac_weekly_dressing_dcp3_bdd（3 万行） |

返回结构统一：

```ts
{
  data: Array<Record<string, any>>,  // 采样行
  total: number,                      // 全表总行数
  sampleNote: string,                 // "最近 N 周" / "Top20 成员国" / "按 X 维度切片"
  aggregated?: Record<string, any>    // 采样外的汇总值（按需）
}
```

### 7.2 分页上限调整

- 全局分页组件：每页默认 200 行，上限从 100 页调至 **8 页 = 1600 行**
- 配套前端：`Pagination` 组件 max-page 显式限制 8
- 后端中间件：拒绝 `page > 8` 的请求，返回 400

### 7.3 跨库过滤规则

| 库                   | 用途                                | 过滤字段                  |
| -------------------- | ----------------------------------- | ------------------------- |
| `cattle_fao.db`      | 全部 6 国 A1-A2                     | `area_code`（FAO 国家码） |
| `cattle_comtrade.db` | 🇺🇾🇺🇸🇦🇺🇳🇿 的 A3-A5（🇨🇦 缺，🇪🇺 标注） | `reporter_code`           |
| `cattle_mla.db`      | 🇦🇺 MLA 报告                         | `report_id`               |

跨库接口由 `country-aggregator.ts` 统一封装，**前端不感知跨库**。

### 7.4 9 处缺漏的字段路径

| 缺漏              | 字段路径                           | 占位值                |
| ----------------- | ---------------------------------- | --------------------- |
| 加拿大屠宰        | `data.midstream.slaughter`         | `null`                |
| 欧盟存栏          | `data.midstream.inventory`         | `null`                |
| 欧盟价格          | `data.downstream.prices`           | `null`                |
| 新西兰价格        | `data.downstream.prices`           | `null`                |
| 美国 6 表（R-05） | `data.midstream.slaughter.*`       | 接入后正常返回        |
| 美国 B15          | `data.midstream.production.weekly` | 0 行，EmptyState 提示 |

---

## 8. 验收标准

### 8.1 强制约束（CI 卡口）

| 编号 | 约束 | 校验方式 |
| --- | --- | --- |
| AC-01 | 每个国家 Dashboard.vue ≤ 250 行 | `wc -l` 校验，超限 fail |
| AC-02 | 6 国复用 `CountryAggregatedData` 类型，**不**为 6 国新建独立类型 | TS 编译，禁出现 `UruguayAggregatedData` 等 |
| AC-03 | 复用 `ChainSection` / `SubTabContent` / `KpiCards` | 6 国 import 路径一致 |
| AC-04 | 大表走采样接口，前端零全量 | `axios.get` 调用链 grep，禁止直接 `SELECT *` |
| AC-05 | 9 处缺漏必须有空态文案 | 9 个空态卡片 DOM 断言 |
| AC-06 | 巴阿 tab 文件零改动 | `git diff` 仅限 6 国目录 |

### 8.2 性能与质量

| 编号  | 标准                                          | 测量方式                           |
| ----- | --------------------------------------------- | ---------------------------------- |
| AC-07 | 国家切换 LCP < 3 秒                           | Lighthouse / Performance API       |
| AC-08 | 首屏 ECharts 实例数 ≤ 6（折叠段内 v-if 控制） | 手动 `chart.getInstanceByDom` 计数 |
| AC-09 | 95% 数据请求走采样接口或预聚合                | 接口调用清单审计                   |
| AC-10 | 6 国 tab 切换无白屏                           | 视觉回归测试                       |

### 8.3 业务完整性

| 编号  | 标准                                                                   |
| ----- | ---------------------------------------------------------------------- |
| AC-11 | 6 国全部接入 4-Tab 模式，巴阿行为不变                                  |
| AC-12 | 美国 6 个遗漏表（R-05）字段路径正确返回                                |
| AC-13 | 加拿大屠宰 / 欧盟存栏+价格 / 新西兰价格 / 美国 B15 共 9 处空态正确展示 |
| AC-14 | 3 个采样接口返回结构符合 §7.1 契约                                     |

---

## 9. 待确认问题

| # | 问题 | 阻塞项 | 建议 |
| --- | --- | --- | --- |
| Q1 | 美国 B12 与 usda_livestock_slaughter（434 行，遗漏 6）是否合并为同一图表？ | 否 | 保留双源，B12 显示 `usda_slaughter_cattle_commercial` + `usda_slaughter_cattle_fi`，遗漏 6 作为"汇总"独立卡片 |
| Q2 | 加拿大 B1（存栏 23,645 行）是否走采样？ | 否 | 走 select 切片，6 个省份 × 历史 = 600 行内 |
| Q3 | 欧盟 B1/B2 采样是否需保留 27 国下拉？ | 是 | 后端支持 `memberState` 参数，前端下拉切换 |
| Q4 | 跨库待验（mla_report2/4/8/9）是否本期补？ | 否 | 标 🔀，下期评估 |
| Q5 | 巴阿 tab 何时复用 6 国架构反哺？ | 否 | 文档标记 P2 R-18，下期 |
| Q6 | EmptyState 文案是否需要 i18n 英文版本？ | 否 | 暂中文，文案集中常量文件管理 |
| Q7 | 后端采样接口是否需要缓存层？ | 否 | MVP 直查 DB，下期加 Redis 缓存 |

---

> **字数约 2,300 字** · 6 国指标矩阵 5.2-5.7 是本 PRD 的核心交付物 **核心约束**：6 国 tab ≤ 250 行/不复用新类型/EmptyState 显式化/大表走采样 **架构方向**：接入 SubTabContent 4-Tab + CountryAggregatedData 契约，与现有 5 国共用渲染层

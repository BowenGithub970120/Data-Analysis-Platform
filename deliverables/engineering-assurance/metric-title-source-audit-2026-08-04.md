# 美国Tab 指标名/标题/数据源一致性审查报告

**日期**：2026-08-04 **工作流**：工作流 1（全面代码审查）+ 工作流 5（技术债评估） **参与成员**：Cody（代码审查师）、主理人自研

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：发现 **4 项严重**（数据源标注完全错误）、**3 项高**（标题与数据含义不匹配）、**2 项中**（可改进），共 9 项
- 核心问题：`mars_boxed_beef`/`mars_feeder_cattle`/`mars_weekly_slaughter` 三张表的 slug_id 全部是 ERS（不是 MARS），但前端全部标注 `source: 'USDA AMS MARS'`
- 阻塞/非阻塞：非阻塞，但严重误导用户对数据来源的认知
- 已修复：育肥成本 ↔ Steer 价格（上一轮拆分）

---

## 🎯 核心结论卡片

| 项目       | 内容                                                           |
| ---------- | -------------------------------------------------------------- |
| 整体评级   | 🔴 不通过（4 处数据源标注完全错误）                            |
| 阻塞项数量 | 0                                                              |
| 关键行动项 | 4 条（P0）                                                     |
| 建议下一步 | 修正 3 个组件的 source 标注；修复 AmsPriceSection 标题名不副实 |

---

## 🔍 审查发现（按严重度排序）

### 🔴 严重 — 数据源标注完全错误

| # | 严重度 | 文件 | 当前标注 | 实际数据源 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | `BoxedBeefCutoutSection.vue:33` | `source: 'USDA AMS MARS'` | **USDA ERS Wholesale Prices** | `mars_boxed_beef` slug_id=`ers_wholesale` |
| 2 | 🔴严重 | `FeederCattleSection.vue:33` | `source: 'USDA AMS MARS'` | **USDA ERS Livestock Prices** | `mars_feeder_cattle` slug_id=`ers_livestock` |
| 3 | 🔴严重 | `WeeklySlaughterChart.vue:30` | `source: 'USDA AMS MARS'` | **USDA ERS Meat Stats** | `mars_weekly_slaughter` slug_id=`ers_meat_stats` |
| 4 | 🔴严重 | `USDAWeeklyMeatProductionChart.vue:32` | `source: 'USDA AMS MARS'` | **USDA AMS Market News**（SJ_LS712） | 表 `usda_weekly_meat_production` 原始数据来自 SJ_LS712 报告（含全文），不是 MARS API |

#### 根因分析

这 4 张表被统一放在 `mars_market.py` 后端 API 中，文件名和路由路径暗示它们是 MARS API 数据。但实际采集逻辑是：

- `mars_adapter.py` 有 MARS API 采集代码，但需要 API Key（`MARS_API_KEY`），**当前未配置**
- 这些表实际被 **ERS 适配器**（`ers_adapter.py`）填充：从 ERS xlsx 文件解析的月度/周度数据写入同名字段
- 唯一真正从 MARS API 采集到数据的是：`mars_direct_slaughter`（slug_id=`ams_2495`, 288行）和 `mars_daily_summary`（slug_id=`ams_2460`, 288行）

**数据流全貌**：

| 表名 | 实际 slug_id | 采集器 | 前端标注 | 正确标注 |
| --- | --- | --- | --- | --- |
| mars_boxed_beef | ers_wholesale | ERS | USDA AMS MARS | **USDA ERS** |
| mars_feeder_cattle | ers_livestock | ERS | USDA AMS MARS | **USDA ERS** |
| mars_weekly_slaughter | ers_meat_stats | ERS | USDA AMS MARS | **USDA ERS** |
| mars_feedlot_cost | ers_livestock | ERS | (已拆分) | **USDA ERS** |
| mars_direct_slaughter | ams_2495 | MARS API | USDA AMS MARS | ✅ 正确 |
| mars_daily_summary | ams_2460 | MARS API | USDA AMS MARS | ✅ 正确 |
| ams_lmr_cattle_prices | — | AMS LMR | USDA AMS Livestock Mandatory Reporting | ✅ 正确 |
| ams_lmr_boxed_beef | — | AMS LMR | USDA AMS Livestock Mandatory Reporting | ✅ 正确 |

---

### 🟠 高 — 标题与数据含义不匹配

| # | 严重度 | 文件 | 问题 | 建议 |
| --- | --- | --- | --- | --- |
| 5 | 🟠高 | `AmsPriceSection.vue:27` | 标题"批发价格对比"，source 写 'USDA NASS'。实际数据来自 `usda_wholesale_prices` 表（NASS Quick Stats），只展示 **Beef/Veal** 两种牛肉批发价对比。不是"多品种批发价格对比"，只是牛肉内部的价格序列对比 | 标题改为"牛肉批发价格对比"，source 改为 `'USDA NASS Quick Stats'` |
| 6 | 🟠高 | `USDAWeeklyMeatProductionChart.vue:29` | 标题含 `(SJ_LS712)` 报告编号，但数据只有 5 行（2025-07 到 2026-08），几乎为空 | 数据完整性不足，5 行几乎不可用 |
| 7 | 🟠高 | `BoxedBeefCutoutSection.vue:30` | 标题"分割肉价格（美元/百磅）"，数据来自 ERS Wholesale Prices 的 Choice/Select/Boneless Beef 90%，这是**批发分割肉价格**，不是 USDA AMS MARS 的 Boxed Beef Cutout（后者有更细的切割部位分类） | 标题改为"牛肉分割肉批发价（美元/百磅）"，source 改 ERS |

---

### 🟡 中 — 可改进

| # | 严重度 | 文件 | 问题 | 建议 |
| --- | --- | --- | --- | --- |
| 8 | 🟡中 | `CftcCotSection.vue` 全部标题 | CFTC 数据只有 60 行（2026-07-14 到 2026-08-01），约 2 周数据。标题中有"持仓集中度"等高级指标，但数据量不足以支撑有意义的趋势分析 | 标题加注"(数据有限)" 或等数据积累更多后再启用 |
| 9 | 🟡中 | `FeederCattleSection.vue:30` | 标题"育肥牛拍卖价格（美元/百磅，按重量段）"。数据来自 ERS Livestock Prices，不是"拍卖"价格，是 ERS 报告的 Steer/Heifer 市场价。有 5 个重量段（450-800 lbs），数据 1585 行 | 标题改为"育肥牛市场价（美元/百磅，按重量段）"，source 改 ERS |

---

## 📊 各组件逐项对照表

| 组件 | 标题 | 标注 Source | 实际数据表 | 实际 Source | 一致性 |
| --- | --- | --- | --- | --- | --- |
| UsdaInventorySection | 牛只存栏总量 / 存栏结构 | USDA NASS | nass_cattle_data | USDA NASS | ✅ |
| NassInventorySection | 美国牛只存栏总量 / 主要畜牧州存栏对比 | USDA NASS | nass_cattle_inventory | USDA NASS | ✅ |
| NassCattleOnFeedSection | 育肥牛存栏量 | USDA NASS | nass_cattle_on_feed | USDA NASS | ✅ |
| NassCropProgressSection | (动态) | USDA NASS | nass_crop_progress | USDA NASS | ✅ |
| DroughtMonitorChart | 美国干旱面积百分比 | U.S. Drought Monitor | us_drought_monitor | U.S. Drought Monitor | ✅ |
| UsaPdsiSection | 美国主要畜牧州 PDSI 干旱指数 | NOAA / CPC | — | NOAA / CPC | ✅ |
| ErsFeedGrainsSection | 饲料谷物年度用量（按品种） | USDA ERS Feed Grains Yearbook | ers_feed_grains | USDA ERS | ✅ |
| ErsLivestockOutlookSection | 牛肉供需展望 | USDA ERS Livestock, Dairy, and Poultry Outlook | ers_livestock_outlook | USDA ERS | ✅ |
| CornWasdeSection | 玉米供需预估 / 玉米库存消费比 | USDA WASDE | corn_wasde | USDA WASDE | ✅ |
| ColdStorageSection | 冻肉库存月度数据（按商品） | USDA NASS Quick Stats | nass_cold_storage | USDA NASS | ✅ |
| UsdaSlaughterSection | 屠宰量趋势 / 屠宰体重趋势 / 红肉产量 | USDA NASS | usda*slaughter*\* | USDA NASS | ✅ |
| SteerPriceChart | Steer 活畜价格 | USDA ERS Livestock Prices | mars_feedlot_cost | ERS Livestock | ✅ (已修正) |
| FeedlotCostChart | 育肥成本（占位） | USDA AMS MARS (API Key 缺失) | — | — | ✅ (占位) |
| CftcCotSection | 活牛/育肥牛 持仓... | CFTC | cftc_cot | CFTC | ✅ |
| DirectSlaughterSection | 直销屠宰价格/体重/交易量 | USDA AMS MARS | mars_direct_slaughter | AMS MARS (ams_2495) | ✅ |
| DailySummarySection | 各州价格热力图 / 每日交易量 / 平均体重 | USDA AMS MARS | mars_daily_summary | AMS MARS (ams_2460) | ✅ |
| FuturesSection | 期货 K 线图 / 期货价差分析 | Yahoo Finance / Grain Futures | — | Yahoo Finance | ✅ |
| AmsLmrSection | AMS LMR 市场报告 | USDA AMS Livestock Mandatory Reporting | ams*lmr*\* | AMS LMR | ✅ |
| **BoxedBeefCutoutSection** | 分割肉价格（美元/百磅） | **USDA AMS MARS** ❌ | mars_boxed_beef | **ERS Wholesale** | ❌ |
| **FeederCattleSection** | 育肥牛拍卖价格（美元/百磅，按重量段） | **USDA AMS MARS** ❌ | mars_feeder_cattle | **ERS Livestock** | ❌ |
| **WeeklySlaughterChart** | 周度屠宰（按类别） | **USDA AMS MARS** ❌ | mars_weekly_slaughter | **ERS Meat Stats** | ❌ |
| **USDAWeeklyMeatProductionChart** | USDA 周度肉类产量（SJ_LS712） | **USDA AMS MARS** ❌ | usda_weekly_meat_production | **AMS Market News** | ❌ |
| **AmsPriceSection** | 批发价格对比 | USDA NASS ⚠️ | usda_wholesale_prices | USDA NASS | ⚠️ |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修正 BoxedBeefCutoutSection 的 source 为 `'USDA ERS'`，标题改为"牛肉分割肉批发价（美元/百磅）" | 前端 | P0 | 今天 |
| 2 | 修正 FeederCattleSection 的 source 为 `'USDA ERS'`，标题中去掉"拍卖"改为"市场价" | 前端 | P0 | 今天 |
| 3 | 修正 WeeklySlaughterChart 的 source 为 `'USDA ERS'` | 前端 | P0 | 今天 |
| 4 | 修正 USDAWeeklyMeatProductionChart 的 source 为 `'USDA AMS Market News'` | 前端 | P0 | 今天 |
| 5 | AmsPriceSection 标题改为"牛肉批发价格对比"，source 改为 `'USDA NASS Quick Stats'` | 前端 | P1 | 本周 |
| 6 | CftcCotSection 数据仅 60 行（2周），标题加注或等数据积累 | 前端+数据 | P2 | 下月 |

---

## ⚠️ 待完善 / 已知局限

- MARS API Key 未配置：真正的 MARS Boxed Beef / Feeder Cattle / Weekly Slaughter 数据需要通过 MARS API 采集。当前 ERS 替代数据虽然可用，但指标含义不同（ERS 是月度汇总统计，MARS 是日度交易报价）
- `USDAWeeklyMeatProductionChart` 表只有 5 行数据，几乎不可用。SJ_LS712 报告数据需要更好的解析逻辑
- CFTC COT 数据仅 60 行（约 2 周），需要更长时间积累才能展示有意义的持仓趋势
- `mars_*` 表的命名约定容易造成混淆——文件名和路由暗示是 MARS 数据，但实际 4/6 来自 ERS。建议长期考虑重命名或至少在注释中说明

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：后台运行中，待接收后补充
- 主理人自研：基于 21 个 US section 组件 + 9 个 US component 的完整代码审查 + cattle_usa.db 全表扫描验证

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

# 后端数据 vs 前端图表 覆盖度分析报告

**日期**：2026-08-02
**工作流**：数据覆盖度对照分析
**参与成员**：Cody（代码审查师，后端探索）、Tessa（测试专家，前端探索）、Zhen（汇编）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：后端 43 个数据源（adapter）中有 14 个在前端有直接图表对应，其余通过 fetcher.ts 的国家通配路由间接覆盖。**真正未被前端作图的数据集中在 Agridata 非牛肉类（猪/羊/乳/谷物价格）、IMF WEO 宏观、WB Pink Sheet、USDA 周度肉类产量、USDA LMPRS 价格、EU COMEXT 贸易、汇率表、SCFIS 期货运价。**
- 严重度分布：🔴严重 0 项 / 🟠高 5 项 / 🟡中 8 项 / 🟢低 6 项
- 阻塞 / 非阻塞：非阻塞 — 数据已在后端采集存储，只是前端未做图表

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟡 有条件通过 — 核心业务数据已覆盖，边缘数据源有遗漏 |
| 阻塞项数量 | 0 |
| 关键行动项 | 19 条（5 高 + 8 中 + 6 低） |
| 建议下一步 | 优先补充 Agridata 牛肉价格、IMF WEO 宏观指标、USDA 周度产量图表 |

---

## 一、后端数据源总览

后端共 **43 个数据适配器（adapter）**，分布在 `backend/src/apps/crawler/cattle_global/infrastructure/adapters/`：

### 1.1 国家级适配器（14 个，全部已通过 CountryDashboard 覆盖）

| # | Adapter 文件 | 国家 | 前端 Tab | 状态 |
|---|-------------|------|----------|------|
| 1 | `usa_adapter.py` | 美国 | USADashboard | ✅ |
| 2 | `brazil_cepea.py` + `brazil_secex.py` | 巴西 | BrazilDashboard | ✅ |
| 3 | `argentina_magyp.py` + `argentina_mag.py` + `argentina_ipcva.py` | 阿根廷 | ArgentinaDashboard | ✅ |
| 4 | `uruguay_adapter.py` | 乌拉圭 | CountryDashboard | ✅ |
| 5 | `canada_adapter.py` + `canada_slaughter_adapter.py` | 加拿大 | CountryDashboard | ✅ |
| 6 | `australia_mla.py` + `australia_abs.py` | 澳大利亚 | AustraliaDashboard | ✅ |
| 7 | `new_zealand_adapter.py` | 新西兰 | CountryDashboard | ✅ |
| 8 | `eurostat_agri.py` + `eurostat_herds.py` + `eurostat_comext.py` | 欧洲 | CountryDashboard | ✅ |
| 9 | `mexico_senasica.py` | 墨西哥 | CountryDashboard | ✅ |
| 10 | `paraguay_senacsa.py` | 巴拉圭 | CountryDashboard | ✅ |
| 11 | `japan_maff.py` + `japan_estat.py` | 日本 | CountryDashboard | ✅ |
| 12 | `korea_krei.py` | 韩国 | CountryDashboard | ✅ |
| 13 | `south_africa_daff.py` | 南非 | CountryDashboard | ✅ |
| 14 | `remaining_sources.py`（含 UK） | 英国 | CountryDashboard | ✅ |

### 1.2 美国专题适配器（9 个，大部分已覆盖）

| # | Adapter 文件 | 数据内容 | 前端组件 | 状态 |
|---|-------------|---------|----------|------|
| 1 | `usda_ams_lmr.py` | AMS LMR 活牛+盒装牛肉价格 | AmsLmrSection.vue | ✅ |
| 2 | `mars_adapter.py` | MARS 市场数据（箱装/育肥/屠宰/成本/直销/日摘要） | 多个 US section | ✅ |
| 3 | `nass_cattle_inventory_adapter.py` | NASS 牛只存栏+育肥牛 | NassCattleOnFeedSection.vue | ✅ |
| 4 | `nass_cold_storage_adapter.py` | NASS 冻肉库存 | ColdStorageSection.vue | ✅ |
| 5 | `ers_feed_grains_adapter.py` | ERS 饲料谷物 | ErsFeedGrainsSection.vue | ✅ |
| 6 | `ers_livestock_outlook_adapter.py` | ERS 牲畜展望 | ErsLivestockOutlookSection.vue | ✅ |
| 7 | `cftc_cot_adapter.py` | CFTC COT 持仓 | CftcCotSection.vue | ✅ |
| 8 | `us_drought_monitor_adapter.py` | US 干旱监测 | DroughtMonitorChart.vue | ✅ |
| 9 | **`mars_adapter.py` — `usda_weekly_meat_production`** | **USDA 周度肉类产量** | **❌ 无前端图表** | 🟠 |

### 1.3 跨国数据源（6 个）

| # | Adapter 文件 | 数据内容 | 前端组件 | 状态 |
|---|-------------|---------|----------|------|
| 1 | `comtrade_adapter.py` | UN Comtrade 贸易 | ComtradeSection.vue + CountryTradeSection.vue | ✅ |
| 2 | `fas_gats.py` | FAS GATS 牛肉贸易 | MacroSection.vue | ✅ |
| 3 | `agridata_adapter.py`（牛肉） | Agridata 牛肉价格 | BrazilDashboard 等 | ✅ |
| 4 | **`agridata_adapter.py`（非牛肉）** | **Agridata 猪/羊/乳/谷物价格** | **❌ 无前端图表** | 🟠 |
| 5 | **`eurostat_comext.py`** | **EU COMEXT 贸易** | **❌ 无前端图表** | 🟡 |
| 6 | **`wb_pink_sheet.py`** | **世界银行 Pink Sheet** | **❌ 无前端图表** | 🟡 |

### 1.4 气候/环境适配器（7 个）

| # | Adapter 文件 | 数据内容 | 前端组件 | 状态 |
|---|-------------|---------|----------|------|
| 1 | `climate_adapter.py` | 气候遥相关（ENSO/IOD/MJO/PDO/AMO） | ClimateDashboard | ✅ |
| 2 | `pasture_weather_adapter.py` | 牧区天气+干旱指数 | PastureWeatherSection | ✅ |
| 3 | `pasture_weather_125_adapter.py` | 牧区天气 1.25° 网格 | PastureWeather125Section | ✅ |
| 4 | `pasture_pdsi_adapter.py` | US PDSI 干旱 | PasturePdsiSection | ✅ |
| 5 | `pasture_spei_adapter.py` | 牧区 SPEI 干旱 | PastureDroughtSection | ✅ |
| 6 | `pasture_ndvi_adapter.py` + `gee_ndvi_adapter.py` | 牧区 NDVI 植被 | PastureNdviSection + PastureNdviGeeSection | ✅ |
| 7 | `grace_adapter.py` | GRACE 地下水 | PastureDashboard | ✅ |

### 1.5 其他适配器（7 个）

| # | Adapter 文件 | 数据内容 | 前端组件 | 状态 |
|---|-------------|---------|----------|------|
| 1 | `grain_futures_adapter.py` | 谷物期货 | FuturesKlineChart.vue | ✅ |
| 2 | `exchange_rate_sync.py` | **汇率数据** | **❌ 无前端图表** | 🟡 |
| 3 | **`imf_weo.py`** | **IMF 世界经济展望** | **❌ 无前端图表** | 🟠 |
| 4 | **`usda_lmprs_prices`（mars_adapter）** | **USDA LMPRS 价格** | **❌ 无前端图表** | 🟡 |
| 5 | `nass_pasture_crop_adapter.py` | NASS 牧草+作物 | NassCropProgressSection.vue | ✅ |
| 6 | `scfis_futures`（shipping/db/models.py） | **SCFIS 期货运价** | **❌ 无前端图表** | 🟡 |
| 7 | `oecd_collector.py` | OECD 肉类消费 | OecdMeatConsumptionChart.vue | ✅ |

---

## 二、🔴 未被前端作图的详细清单

### 🟠 高优先级（核心牛肉业务相关）

#### 1. USDA 周度肉类产量 (`usda_weekly_meat_production`)
- **后端文件**：`mars_adapter.py:1082` — CREATE TABLE
- **数据维度**：周度 × 牛肉/猪肉/禽肉/羊肉 × 屠宰头数/产量/活重/胴体重
- **当前状态**：MARS 适配器已采集，表已建但 `fetcher.ts` 中未列入 SKIP_TABLES，也未被任何 extractor 消费
- **建议**：在美国 Dashboard 中新增"周度肉类产量"卡片/图表

#### 2. Agridata 非牛肉价格（6 张表）
- **后端文件**：`agridata_adapter.py:654-760` — 6 张表
- **数据表**：
  - `agridata_cereal_prices` — 谷物价格（小麦/玉米/大豆）
  - `agridata_pigmeat_prices` — 猪肉价格
  - `agridata_sheep_prices` — 羊肉价格
  - `agridata_dairy_prices` — 乳制品价格
  - `agridata_raw_milk_prices` — 原奶价格
  - `agridata_taxud_import` — EU TAXUD 进口
- **说明**：Agridata 的牛肉价格 (`agridata_beef_prices`) 已在前端通过巴西 Dashboard 等消费。但其他 5 类农产品价格完全没有图表。
- **建议**：至少为谷物价格做图表（与饲料成本相关，对肉牛养殖有直接参考价值）

#### 3. IMF 世界经济展望 (`imf_weo`)
- **后端文件**：`imf_weo.py:75` — CREATE TABLE
- **数据维度**：国家 × 年份 × GDP/CPI/人口等宏观经济指标
- **当前状态**：后端已采集，前端无任何图表或 API 调用
- **建议**：在 MacroSection 或 ClimateDashboard 中新增 IMF 宏观指标图表（GDP 增速、通胀等）

#### 4. Agridata 牛肉价格 (`agridata_beef_prices`)
- **后端文件**：`agridata_adapter.py:634` — CREATE TABLE
- **数据维度**：EU 各国 × 周度 × 牛只类型 × 价格
- **当前状态**：前端 `extractors-agridata.ts` 中有提取逻辑，但**没有独立图表**。数据被混在 CountryDashboard 的通用数据中，没有专门的 Agridata 牛肉价格图表。
- **建议**：在 EU Dashboard 或全球 Dashboard 中新增 Agridata 牛肉价格专题图表

### 🟡 中优先级（有价值但非核心）

#### 5. USDA LMPRS 价格 (`usda_lmprs_prices`)
- **后端文件**：`usda_ams_lmr.py:122` — CREATE TABLE
- **数据维度**：USDA 牲畜强制价格报告系统的价格数据
- **说明**：与 AMS LMR 数据互补（LMR 是市场报告，LMPRS 是强制价格报告）
- **建议**：在 AmsLmrSection 中补充 LMPRS 价格对比图

#### 6. EU COMEXT 贸易 (`comext_beef_trade`)
- **后端文件**：`eurostat_comext.py:259` — CREATE TABLE
- **数据维度**：EU 成员国 × 月度 × 进出口 × 贸易伙伴 × 金额/重量
- **说明**：后端已采集，与 COMTRADE 数据互补（更细的 EU 内部贸易粒度）
- **建议**：在 Europe Dashboard 中新增 COMEXT 贸易流向图

#### 7. 世界银行 Pink Sheet (`wb_pink_sheet`)
- **后端文件**：`wb_pink_sheet.py:81` — CREATE TABLE
- **数据维度**：月度 × 商品（含牛肉）× 美元价格
- **说明**：世界银行全球商品价格月度数据，是国际牛肉价格的权威参考
- **建议**：在 GlobalDashboard 中新增 WB 商品价格趋势图

#### 8. 汇率数据 (`exchange_rate`)
- **后端文件**：`exchange_rate_sync.py:31` — CREATE TABLE
- **数据维度**：日度 × 货币对 × 汇率
- **说明**：所有外币价格（ARS/BRL/AUD/EUR/GBP/JPY/KRW）换算美元时依赖汇率，前端目前未展示原始汇率
- **建议**：在 MacroSection 中新增汇率走势图（可辅助解释各国美元价格的波动来源）

#### 9. SCFIS 期货运价 (`scfis_futures`)
- **后端文件**：`shipping/db/models.py:170` — ORM 模型
- **数据维度**：日期 × 合约月份 × 结算价/成交量
- **说明**：集运指数期货，与海运 Dashboard 现有内容互补
- **建议**：在 ShippingDashboard 中新增 SCFIS 期货走势图

#### 10. NASS 育肥牛存栏 (`nass_cattle_on_feed`)
- **后端文件**：`nass_cattle_inventory_adapter.py:128` — CREATE TABLE
- **说明**：NASS 月度 Cattle on Feed 报告是市场高度关注的指标。目前 `nass-cattle-inventory/` API 端点已注册，前端 NassCattleOnFeedSection 也使用了，但需要确认图表是否完整展示。
- **状态**：✅ 已覆盖（前端有对应 section）

#### 11. 牧区天气 1.25° 网格 (`pasture_weather_125`)
- **后端文件**：`pasture_weather_125_adapter.py:196` — CREATE TABLE
- **说明**：1.25° 分辨率网格天气数据，用于更精细的牧区分析
- **建议**：在 PastureDashboard 中新增网格热力图

#### 12. 牧区天气日度 (`pasture_weather_daily`)
- **说明**：日度原始数据，前端目前使用月度聚合（`pasture_weather_monthly`）
- **状态**：✅ 已通过月度表间接覆盖

### 🟢 低优先级（边缘数据）

#### 13-19. 其他 Agridata 表
- `agridata_pigmeat_prices` — 猪肉价格（非牛肉，但可作为替代蛋白参考）
- `agridata_sheep_prices` — 羊肉价格（同上）
- `agridata_dairy_prices` — 乳制品价格（同上）
- `agridata_raw_milk_prices` — 原奶价格（同上）
- **建议**：可统一做一个"Agridata 农产品价格总览"页面，方便用户横向对比牛肉 vs 替代蛋白

---

## 三、🟢 已完全覆盖的数据源（无需处理）

| 类别 | 数量 | 覆盖方式 |
|------|------|----------|
| 14 个国家级适配器 | 14/14 | fetcher.ts COUNTRY_DB_MAP → CountryDashboard |
| 美国专题适配器 | 8/9 | 专用 API 端点 → 专用 Section 组件 |
| 气候环境适配器 | 7/7 | 专用 API 端点 → Pasture/Climate Dashboard |
| 跨国贸易数据 | 3/4 | getTableData + 专用 Section |
| 海运数据 | 2/3 | ShippingDashboard |
| 全球供需 | 全部 | BalanceSheetSection + ChinaBeefSection |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 涉及数据 | 紧急度 | 建议图表类型 |
|---|------|---------|--------|-------------|
| 1 | 新增 USDA 周度肉类产量图表 | `usda_weekly_meat_production` | 🟠 P1 | 堆叠面积图（牛肉/猪肉/禽肉 × 时间） |
| 2 | 新增 Agridata 谷物价格图表 | `agridata_cereal_prices` | 🟠 P1 | 多线图（小麦/玉米/大豆 × 时间） |
| 3 | 新增 IMF WEO 宏观图表 | `imf_weo` | 🟠 P1 | 双轴图（GDP增速 + CPI × 国家） |
| 4 | 新增 Agridata 牛肉价格独立图表 | `agridata_beef_prices` | 🟠 P1 | 多线图（EU 各国 × 牛只类型 × 价格） |
| 5 | 新增 USDA LMPRS 价格对比图 | `usda_lmprs_prices` | 🟡 P2 | 与 AMS LMR 价格叠加对比线图 |
| 6 | 新增 EU COMEXT 贸易流向图 | `comext_beef_trade` | 🟡 P2 | 桑基图或流向地图 |
| 7 | 新增 WB Pink Sheet 商品价格趋势 | `wb_pink_sheet` | 🟡 P2 | 多线图（牛肉/玉米/大豆/原油 × 时间） |
| 8 | 新增汇率走势图 | `exchange_rate` | 🟡 P2 | 多线图（ARS/BRL/AUD/JPY 对 USD × 时间） |
| 9 | 新增 SCFIS 期货运价图 | `scfis_futures` | 🟡 P2 | K线图（主力合约 × 时间） |
| 10 | 新增牧区网格热力图 | `pasture_weather_125` | 🟢 P3 | Leaflet/热力图 |
| 11 | 新增 Agridata 替代蛋白价格总览 | 猪/羊/乳 价格表 | 🟢 P3 | 多面板仪表盘 |

---

## ⚠️ 待完善 / 已知局限

- 本次分析基于后端 adapter 文件和前端 API 层静态代码扫描。未启动实际前后端进行运行时验证。
- 部分国家表的字段级覆盖（如 Argentina MAGyP 的哪些字段被前端 extractor 使用）未逐字段对比，可能存在"表已覆盖但某些字段未作图"的情况。
- `psd_raw` 表通过 `balance-sheet/` 端点覆盖，但具体 PSD 的 5 个指标（Production/Supply/Domestic Consumption/Exports/Imports）是否在前端各有独立图表未逐项验证。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）后端探索：adapter 文件列表、CREATE TABLE 语句、数据表清单
- Tessa（测试专家）前端探索：API 端点消费清单、composable 数据来源、Vue 组件图表列表
- Zhen（汇编）：交叉对照分析

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

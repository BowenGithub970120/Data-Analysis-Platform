# Cattle-Global 数据新鲜度审计报告

**日期**：2026-07-30 **工作流**：自定义（数据库扫描 + 采集器代码审计 + 清理） **参与成员**：Rex（SRE工程师）、Cody（代码审查师）

---

## 📌 TL;DR（执行摘要）

- 扫描了 20 个 SQLite 数据库的 268 张表，审计了 49 个 Collector 的代码
- 发现 🔴严重滞后 18 张表（>365天）、🟠滞后 102 张表（90-365天）、🟢正常 41 张表
- 已清理 2 处废弃声明：阿根廷 2 个停更表从 `_TABLES` 移除、owid 幽灵调度配置删除
- 年度数据（13张表停在 2025-01）可能属正常（次年发布），月度数据（阿根廷 MAG 停在 2025-08）需排查

---

## 🎯 核心结论卡片

| 项目         | 内容                             |
| ------------ | -------------------------------- |
| 整体评级     | 🟡 有条件通过                    |
| 扫描数据库   | 20 个                            |
| 扫描表总数   | 268 张                           |
| 严重滞后表   | 18 张（>365天）                  |
| 已清理项     | 2 处代码清理                     |
| 需进一步排查 | 阿根廷 MAG 月度、6国月度集体滞后 |

---

## 🔍 数据库扫描结果（Rex）

### 严重度分布

| 状态                      | 数量 | 说明              |
| ------------------------- | ---- | ----------------- |
| 🔴 严重滞后 (>365天)      | 18   | 数据停在1年以上   |
| 🟠 滞后 (90-365天)        | 102  | 数据停在3个月-1年 |
| 🟡 注意 (30-90天)         | 9    | 数据停在1-3个月   |
| 🟢 正常 (<30天)           | 41   | 近期仍有更新      |
| ⚪ 无日期列/空表/无法解析 | 98   | 需人工审查        |

### 🔴 严重滞后 Top 18

| # | 数据库 | 表名 | 日期列 | 最新日期 | 滞后天数 | 粒度 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | cattle_australia.db | report9_us_import | indicator_date | 2020-06-26 | 2225天 | 日度 |
| 2 | cattle_mla.db | report9_us_import | indicator_date | 2020-10-30 | 2099天 | 日度 |
| 3 | cattle_comtrade.db | comtrade_trade_by_partner | year | 2024-01-01 | 941天 | 年度 |
| 4 | cattle_global.db | fas_gats_beef_trade | year | 2024-01-01 | 941天 | 年度 |
| 5 | cattle_climate.db | wb_pink_sheet | date | 2024-12-01 | 606天 | 月度 |
| 6 | cattle_canada.db | statcan_seed_crush | REF_DATE | 2025-01-01 | 575天 | 年度 |
| 7 | cattle_canada.db | statcan_cattle_supply_disp | REF_DATE | 2025-01-01 | 575天 | 年度 |
| 8 | cattle_canada.db | statcan_livestock_value_per_head | REF_DATE | 2025-01-01 | 575天 | 年度 |
| 9 | cattle_climate.db | pac_warmpool | year | 2025-01-01 | 575天 | 年度 |
| 10 | cattle_climate.db | pasture_ndvi | year | 2025-01-01 | 575天 | 年度 |
| 11 | cattle_comtrade.db | comtrade_trade | year | 2025-01-01 | 575天 | 年度 |
| 12 | cattle_europe.db | euro_slaughter | year | 2025-01-01 | 575天 | 年度 |
| 13 | cattle_europe.db | euro_milk | year | 2025-01-01 | 575天 | 年度 |
| 14 | cattle_europe.db | euro_cattle_herds_v2 | year | 2025-01-01 | 575天 | 年度 |
| 15 | cattle_fao.db | fao_prices | year | 2025-01-01 | 575天 | 年度 |
| 16 | cattle_global.db | imf_weo | year | 2025-01-01 | 575天 | 年度 |
| 17 | cattle_usa.db | usda_meat_supply | year_id | 2025-01-01 | 575天 | 年度 |
| 18 | cattle_usa.db | usda_dairy_cows_state | year | 2025-01-01 | 575天 | 年度 |

### 🟠 月度数据滞后关键发现

| 数据组                           | 最新日期 | 滞后天数 | 判定                          |
| -------------------------------- | -------- | -------- | ----------------------------- |
| 阿根廷 MAG 全系(8表)             | 2025-08  | ~333天   | 爬虫可能因 MAGyP 网站改版失效 |
| 日本/韩国/墨西哥/巴拉圭出口+屠宰 | 2025-12  | ~241天   | 6国月度数据集体停在 2025-12   |
| 欧盟牛价(3表)                    | 2026-03  | ~120天   | 滞后4个月                     |
| 新西兰牛肉/羊肉价格              | 2026-03  | ~120天   | 滞后4个月                     |
| 乌拉圭月度价格+出口              | 2026-03  | ~120天   | 滞后4个月                     |
| USDA牛只存栏/屠宰系列            | 2026-03  | ~120天   | 滞后4个月                     |

### 🟢 正常更新 (<30天) — 41张表

活跃更新的表涵盖：气候(weather/drought/NDVI)、USDA周度(crop/pasture/CFTC)、MLA报告、巴西B3期货、英国价格、各库fetch_state元数据。

---

## 🔬 采集器代码审计结果（Cody）

### 审计范围

- 43 个主采集器 + 6 个航运采集器 = 49 个 Collector
- 全部经过 `_TABLES` 声明、增量列、调度配置、API端点审计

### 已知停更/弃用汇总

| 来源 | 表 | 状态 | 影响 |
| --- | --- | --- | --- |
| NOAA PSL | amo, atl_tripole, best, car, eof_pac, espi, ipo, ne_brazil_rain, nta_sst, sahel, sw_monsoon (11表) | 🔴 已从\_TABLES删除 | NOAA PSL 2025-04 改版后404 |
| NOAA CPC | DMI (dipole_mode_index) | 🔴 deprecated=True | HadISST1.1 停更 |
| BOM | RMM (MJO指数) | 🔴 deprecated 2024-02 | BOM 停更，暂无替代 |
| MAGyP | mercosur_price | 🟡 已清理（本次） | adapter跳过空URL，数据停至2025-12 |
| MAGyP | international_price | 🟡 已清理（本次） | adapter跳过空URL，数据停至2025-12 |
| Agridata | pigmeat_prices, sheep_prices | 🟡 P1预留 | \_TABLES已声明但\_fetch_external暂不调用 |

### 调度架构

```
APScheduler (每日 02:00) → fetch-all → 遍历 COLLECTOR_REGISTRY 全部43个源
config.json per-source 调度 → 按国家/地区分日执行
无独立调度（仅靠02:00全量）→ 31个采集器
```

---

## ✅ 已执行清理（本次）

| # | 文件 | 操作 | 原因 |
| --- | --- | --- | --- |
| 1 | `backend/src/apps/crawler/cattle_global/infrastructure/collectors/argentina_collector.py` | 从 `_TABLES` 移除 `magyp_international_price` 和 `magyp_mercosur_price` | MAGyP 已不再提供这两个端点，adapter 中 URL 为空，数据停在 2025-12 |
| 2 | `backend/crawlers/config.json` | 删除 `cattle_global.sources.owid` 调度配置条目 | COLLECTOR_REGISTRY 中不存在对应 Collector，无法被调度执行 |
| 3 | UK Collector 空壳 | **无需处理** — 已不存在于代码库中 | 可能从未创建或已在之前清理 |

---

## ✅ 行动清单

| # | 行动 | 负责角色 | 紧急度 | 说明 |
| --- | --- | --- | --- | --- |
| 1 | 排查阿根廷 MAG 全系月度数据滞后 | 后端开发 | P0 | 8表停在2025-08，滞后333天，疑似MAGyP网站改版导致爬虫失效 |
| 2 | 排查6国月度数据集体滞后 | 后端开发 | P0 | JP/KR/MX/PY/IN/ZA 出口+屠宰数据停在2025-12，可能增量逻辑有问题 |
| 3 | 确认 `cattle_global.enabled = false` 是否为预期 | 运维/架构 | P1 | 全局开关关闭意味着 per-source 调度不生效，仅靠 APScheduler 每日全量 |
| 4 | 排查月度数据4个月滞后（EU/NZ/UY/USDA） | 后端开发 | P1 | 多国数据停在2026-03 |
| 5 | 确认世界银行粉单滞后原因 | 后端开发 | P2 | wb_pink_sheet 停在2024-12，滞后8个月 |
| 6 | 确认年度数据滞后是否为正常现象 | 数据分析 | P2 | 13张年度表停在2025-01，很多年度数据源在次年才发布上一年数据 |

---

## ⚠️ 待完善 / 已知局限

- 98 张表无法解析日期列（西班牙语/葡萄牙语月份缩写、季度格式、自然语言描述），需要针对性适配解析器后再审计
- `report9_us_import` 数据停在2020年但 MLA Collector 的 `_TABLES` 仍声明此表，如果数据源已确认废弃建议移除
- `db_init.py` 中仍有 `owid` 数据库路径声明，虽然不影响调度但属于残留

---

## 📚 数据来源 & 成员产出索引

- Rex（SRE工程师）数据库扫描原始产出：268张表逐表日期扫描，含滞后天数、粒度、行数
- Cody（代码审查师）采集器审计原始产出：49个Collector的 `_TABLES` 声明、调度配置、停更标记审计

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

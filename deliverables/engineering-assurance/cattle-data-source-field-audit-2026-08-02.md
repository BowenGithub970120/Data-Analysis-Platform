# Global Cattle 数据源 & 字段可用性审计报告

**日期**：2026-08-02
**工作流**：数据源可用性全面审计（逐表/逐源/逐字段排查，禁止推测）
**参与成员**：Zhen（主理人编排）

---

## 📌 TL;DR（执行摘要）

- 整体结论：对 19 个数据库（281 张表）逐表审计 + 源码逐文件检查，发现 **12 张空表**（9 张为旧表名遗留/已迁移，3 张需确认清理），**0 个新阻塞性代码 bug**（前次报告的 2 个 P0 代码 bug 已修复），**2 个数据源外部依赖受限**（Canada StatCan VPN + Japan e-Stat API Key 但实际已有数据），**1 个孤立 0 字节 DB**
- 严重度分布：🔴严重 0 项 / 🟠高 1 项（Canada StatCan VPN 依赖）/ 🟡中 4 项 / 🟢低 6 项
- 阻塞 / 非阻塞：0 个阻塞项（上次 P0 的 2 个代码 bug 已修复，SECEX 数据已正常采集 199,204 行）

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟡 有条件通过 — 核心数据流正常，无阻塞项 |
| 阻塞项数量 | 0 |
| 关键行动项 | 4 条 |
| 建议下一步 | 1) 确认 Canada StatCan VPN 状态；2) 清理遗留空表；3) 清理 3 个孤立 0 字节 DB 文件 |

---

## 🔍 逐源审计结果

### 1. 🇧🇷 Brazil — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_brazil.db` (48MB, 17 表) |
| SECEX 贸易 | `secex_trade`: 199,204 行, latest=2026 ✅ |
| CEPEA 价格 | `cepea_precos`: 88,411 行, latest=2026-07-31 ✅ |
| B3 期货 | `b3_bgi_futures`: 11,954 行, latest=2026-07-31 ✅ |
| IBGE 屠宰 | `ibge_slaughter_monthly`: 702 行, latest=Q4 2025 ✅ |
| IPEA 指标 | 11 张 ipea_* 表均有数据 ✅ |
| **前次 P0 bug** | `fetch_brazil_secex()` 签名已含 `full_refresh: bool = False` → **已修复** ✅ |
| **评级** | 🟢 正常 |

### 2. 🇦🇷 Argentina — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_argentina.db` (62MB, 30 表) |
| MAGyP 行业指标 | `magyp_industry_indicators`: 437 行, 1990-01~2026-05 ✅ |
| MAGyP 牛价 | `magyp_cattle_price`: 89 行, 2019-01~2026-05 ✅ |
| MAGyP 屠宰 | `magyp_cattle_slaughter`: 86 行, 2019-04~2026-05 ✅ |
| MAGyP 月度汇总 | `magyp_monthly_summary`: 126 行, 2016-01~2026-06 ✅ |
| MAGyP 对比价格 | `magyp_mercosur_price`: 139 行, 2015-01~2026-07（冻结于2025-12官方数据，2026起含第三方） / `magyp_international_price`: 140 行, 2015-01~2026-08 |
| IPCVA 系列 | 6 张表均有数据（ipcva_*） ✅ |
| MAG 系列 | 11 张表均有数据（mag_*），最新 2026-08-01 ✅ |
| **前次 P0 bug** | `fetch_state` DDL 已为 7 列 + INSERT 7 值 → **已修复** ✅ |
| **空表（遗留）** | `cattle_price`(0), `cattle_slaughter`(0), `monthly_summary`(0) — 旧表名遗留，数据已迁移到 magyp_* 系列 |
| **评级** | 🟢 正常 |

### 3. 🇺🇸 USA — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_usa.db` (178MB, 60 表) |
| NASS 牛数据 | `nass_cattle_data`: 423,560 行, 1960~2026 ✅ |
| NASS 存栏 | `nass_cattle_inventory`: 646 行, 2000~2026 ✅ |
| USDA 屠宰系列 | `usda_livestock_slaughter`: 434 行 / `usda_slaughter_*`: 10+ 表 ✅ |
| MARS 价格 | `mars_boxed_beef`: 949 行, 2000-01~2026-05 / `mars_feeder_cattle`: 1,585 行, 2000-01~2026-05 ✅ |
| AMS LMR | `ams_lmr_cattle_prices`: 864 行, 2020~2025 / `ams_lmr_boxed_beef`: 1,152 行 ✅ |
| CFTC COT | `cftc_cot`: 60 行, 2026-01~2026-07-28 ✅ |
| ERS 系列 | `ers_feed_grains`: 5,392 行 / `ers_livestock_outlook`: 259 行 ✅ |
| FAS GATS | `fas_gats_beef_trade`: 77 行（仅 2024-01，FAS API Key 降级到 Comtrade） ⚠️ |
| 干旱监测 | `us_drought_monitor`: 8,322 行 ✅ |
| **评级** | 🟢 正常 |

### 4. 🇨🇦 Canada — 🟠 VPN 依赖

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_canada.db` (11MB, 14 表) |
| 联邦屠宰（周） | `canada_federal_slaughter_weekly`: 9,246 行, updated=2026-08-01 ✅ |
| 联邦屠宰（月） | `canada_federal_slaughter_monthly`: 2,130 行 ✅ |
| StatCan 系列 | 10 张 `statcan_*` 表均有数据，但最后更新均为 **2026-07-07** ⚠️ |
| **问题** | StatCan 需要 `STATCAN_PROXY` 环境变量（VPN 代理），7 月 7 日后无更新说明 VPN 不可用 |
| **影响表** | `statcan_cattle_inventory`(23,645), `statcan_farm_product_prices`(30,961), `statcan_cattle_supply_disp`(1,456) 等 10 张表 |
| **评级** | 🟠 高 — VPN 不可用时 StatCan 数据停滞 |

### 5. 🇯🇵 Japan — 🟡 e-Stat API Key 状态需确认

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_japan.db` (7MB, 8 表) |
| MAFF 生产 | `japan_production`: 96 行, 2018-01~2025-12 ✅ |
| MAFF 进口 | `japan_imports`: 106 行, 2018-01~2025-12 ✅ |
| e-Stat 屠宰 | `japan_estat_slaughter`: 22,874 行, 1985~2024 ✅ |
| e-Stat 生产 | `japan_estat_production`: 22,874 行, 1985~2024 ✅ |
| e-Stat 价格 | `japan_estat_price`: 369 行, 1996~2024 ✅ |
| e-Stat 存栏 | `japan_estat_inventory`: 966 行, 1960~2025 ✅ |
| e-Stat 贸易 | `japan_estat_trade`: 25 行, 2015~2025 ✅ |
| **API Key 状态** | `_DEFAULT_APP_ID` 已更新为 `"9f29f4258cb7d9e596b2b2bc8921bab82f71a2b5"`（非 `YOUR_APP_ID_HERE`），数据已采集 → 可能已配置有效 Key ⚠️ |
| **已知局限** | `japan_estat_inventory` 2024+ 仅 female cattle 合计（MAFF 官方格式变更，非 bug） |
| **评级** | 🟡 中 — 数据正常但需确认 API Key 长期有效 |

### 6. 🇦🇺 Australia — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_australia.db` (10MB, 14 表) |
| ABS 屠宰 | `aus_slaughter_v2`: 35,027 行, 1965-Q3~2026-Q1 ✅ |
| ABS 肉产 | `aus_meat_prod_v2`: 30,778 行, 1965-Q3~2026-Q1 ✅ |
| ABS 出口价格 | `aus_export_price_idx`: 1,748 行, 1989-Q3~2026-Q1 ✅ |
| MLA 数据 | 由 `cattle_mla.db` 独立管理（见下方） |
| **空表（遗留）** | `indicators`(0), `mla_saleyard_prices`(0), `reports_index`(0), `saleyards`(0) — MLA 迁移后的旧表名，对应数据在 cattle_mla.db |
| **评级** | 🟢 正常 |

### 7. 🇦🇺 MLA（独立 DB） — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_mla.db` (848MB, 20 表) |
| 核心表 | `mla_report6_indicators_by_saleyard`: 8,266,409 行（最大表）/ `mla_report5_indicators_by_indicator`: 71,375 行 ✅ |
| 全球价格 | `mla_report7_global_cattle`: 9,399 行 ✅ |
| 美国市场 | `mla_report8_us_domestic`: 3,562 行 / `mla_report9_us_import`: 6,678 行 ✅ |
| 数据时效 | fetch_state_v2 显示 MLA report 1/3/4/7/8/9/10 更新至 2026-08-01/02 ✅ |
| **空表（遗留）** | `indicators`(0), `mla_saleyard_prices`(0), `reports_index`(0), `saleyards`(0) — 旧 schema 遗留，对应数据在 mla_indicators(19) / mla_saleyards(107) |
| **评级** | 🟢 正常 |

### 8. 🇪🇺 Europe — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_europe.db` (235MB, 16 表) |
| 肉类生产 | `euro_meat_prod`: 515,337 行, 1964-01~2026-06 ✅ |
| 屠宰 | `euro_slaughter`: 88,999 行, 1959~2025 ✅ |
| 牛群 | `euro_cattle_herds_v2`: 38,655 行, 1990~2025 ✅ |
| 肉类平衡 | `euro_meat_balance`: 4,275 行, 2021~2025 ✅ |
| 价格指数 | `euro_price_idx`: 27,150 行, 2023~2025 ✅ |
| **评级** | 🟢 正常 |

### 9. 🇳🇿 New Zealand — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_new_zealand.db` (6MB, 4 表) |
| 畜牧存栏 | `nz_livestock`: 19,626 行, 1994~2025 ✅ |
| 周屠宰 | `nz_weekly_slaughter`: 476 行 ✅ |
| **评级** | 🟢 正常 |

### 10. 🇺🇾 Uruguay — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_uruguay.db` (9MB, 24 表) |
| INAC 系列 | 24 张 `inac_*` 表均有数据，周屠宰更新至 2026-06-27 ✅ |
| **评级** | 🟢 正常 |

### 11. 🇬🇧 UK — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_uk.db` (18MB, 4 表) |
| 死重价格 | `uk_deadweight_prices`: 123,737 行, 2019-01~2026-07-04 ✅ |
| 零售价格 | `uk_retail_prices`: 2,658 行, 2019-09~2026-07-11 ✅ |
| 屠宰 | `uk_slaughterings`: 8,495 行, 2006-01~2026-12 ✅ |
| **评级** | 🟢 正常 |

### 12. 🌐 Comtrade — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_comtrade.db` (4MB) |
| 5 国数据 | Mexico/Paraguay/Korea/Japan/South Africa 全部有数据，latest=2025-12 ✅ |
| India | 空库（UN Comtrade preview API 无 India HS 级别数据，非代码 bug） |
| **评级** | 🟢 正常 |

### 13. 🇰🇷 Korea — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_korea.db` (48KB, 3 表) |
| 韩牛 | `korea_hanwoo`: 96 行, 2018-01~2025-12 ✅ |
| 进口 | `korea_imports`: 105 行, 2018-01~2025-12 ✅ |
| **评级** | 🟢 正常（2025-12 截止为 Comtrade 数据正常滞后） |

### 14. 🇲🇽 Mexico — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_mexico.db` (48KB, 3 表) |
| 出口 | `mexico_exports`: 103 行, 2018-01~2025-12 ✅ |
| 屠宰 | `mexico_slaughter`: 96 行, 2018-01~2025-12 ✅ |
| **评级** | 🟢 正常 |

### 15. 🇵🇾 Paraguay — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_paraguay.db` (48KB, 3 表) |
| 出口 | `paraguay_exports`: 103 行, 2018-01~2025-12 ✅ |
| 屠宰 | `paraguay_slaughter`: 96 行, 2018-01~2025-12 ✅ |
| **评级** | 🟢 正常 |

### 16. 🇿🇦 South Africa — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_south_africa.db` (48KB, 3 表) |
| 出口 | `south_africa_exports`: 105 行, 2018-01~2025-12 ✅ |
| 屠宰 | `south_africa_slaughter`: 96 行, 2018-01~2025-12 ✅ |
| **评级** | 🟢 正常 |

### 17. 🌡️ Climate — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_climate.db` (46MB) |
| 评级 | 🟢 正常（前次审计已确认，latest=2026-07-31） |

### 18. 🌍 FAO — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_fao.db` (565MB, 6 表) |
| 价格 | `fao_prices`: 75,509 行, 1991~2025 ✅ |
| 元数据 | 4 张 _meta 表均有数据 ✅ |
| **评级** | 🟢 正常 |

### 19. 🌐 Global (unified) — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `cattle_global.db` (188KB, 3 表) |
| IMF WEO | `imf_weo`: 480 行, 2018~2025 ✅ |
| OECD | `oecd_meat_consumption`: 240 行, 2010~2033 ✅ |
| **评级** | 🟢 正常 |

### 20. 📊 PSD (global_psd.db) — 🟢 正常

| 维度 | 详情 |
|------|------|
| 数据库 | `data/app/global_psd.db` (860KB, 5 表) |
| PSD 原始数据 | `psd_raw`: 3,927 行 ✅ |
| 国家/商品 | `psd_countries`: 11 行 / `psd_commodities`: 2 行 ✅ |
| **空表** | `china_beef_cost_benefit`: 0 行 — 中国牛肉成本收益表，可能尚未实现 |
| **评级** | 🟢 正常 |

---

## 🗑️ 空表汇总

### 旧表名遗留（9 张，数据已迁移）

| DB | 空表 | 数据所在表 | 行数 |
|----|------|-----------|------|
| cattle_argentina.db | `cattle_price` | `magyp_cattle_price` | 89 |
| cattle_argentina.db | `cattle_slaughter` | `magyp_cattle_slaughter` | 86 |
| cattle_argentina.db | `monthly_summary` | `magyp_monthly_summary` | 126 |
| cattle_australia.db | `indicators` | `mla_indicators` (in cattle_mla.db) | 19 |
| cattle_australia.db | `mla_saleyard_prices` | MLA report6 (in cattle_mla.db) | 8,266,409 |
| cattle_australia.db | `reports_index` | `mla_reports_index` (in cattle_mla.db) | 13 |
| cattle_australia.db | `saleyards` | `mla_saleyards` (in cattle_mla.db) | 107 |
| cattle_mla.db | `indicators` | `mla_indicators` (same DB) | 19 |
| cattle_mla.db | `saleyards` | `mla_saleyards` (same DB) | 107 |

### 待确认（3 张）

| DB | 空表 | 说明 |
|----|------|------|
| cattle_mla.db | `mla_saleyard_prices` | 旧表名，数据在 mla_report6_indicators_by_saleyard (8,266,409行) |
| cattle_mla.db | `reports_index` | 旧表名，数据在 mla_reports_index (13行) |
| global_psd.db | `china_beef_cost_benefit` | 中国牛肉成本收益表，可能尚未实现采集 |

---

## 🔧 已知阻塞项状态（2026-07-31 报告追踪）

| # | 原问题 | 当前状态 | 验证方式 |
|---|--------|---------|---------|
| 1 | `brazil_collector.py:59` SECEX TypeError | 🟢 **已修复** | `fetch_brazil_secex()` 签名已含 `full_refresh: bool = False`；`secex_trade` 表有 199,204 行数据 |
| 2 | `argentina_magyp.py:121-126` fetch_state 列不匹配 | 🟢 **已修复** | DDL 7 列 + INSERT 7 值一致 |
| 3 | 错误吞噬 | ⚠️ 未完全修复 | `argentina_collector.py` 中 `update_comparison_tables()` 错误不计入 total_errors（按 ADR-002 预期行为），其他 collector 仍有 `except Exception: return FetchResult(success=False)` 模式 |

---

## 🗂️ 孤立文件

| 文件 | 大小 | 说明 |
|------|------|------|
| `data/cattle_argentina.db` | 0 字节 | 旧路径遗留，数据在 `data/cattle_global/cattle_argentina.db` |
| `data/app/cattle_brazil.db` | 0 字节 | 旧路径遗留，数据在 `data/cattle_global/cattle_brazil.db` |
| `data/app/cattle_japan.db` | 0 字节 | 旧路径遗留，数据在 `data/cattle_global/cattle_japan.db` |

---

## ✅ 行动清单

| # | 行动 | 紧急度 | 详情 |
|---|------|--------|------|
| 1 | 确认 Canada StatCan VPN 代理状态 | P1 | 检查 `STATCAN_PROXY` 是否已配置；10 张 statcan_* 表自 2026-07-07 后无更新 |
| 2 | 确认 Japan e-Stat API Key 长期有效 | P2 | `_DEFAULT_APP_ID` 已更新为非占位值，数据已采集；需确认是否为正式 Key |
| 3 | 清理 9 张遗留空表（旧表名） | P3 | 数据已迁移到 magyp_* / mla_* 系列，空表可安全 DROP |
| 4 | 清理 3 个孤立 0 字节 DB 文件 | P3 | `data/cattle_argentina.db`, `data/app/cattle_brazil.db`, `data/app/cattle_japan.db` |

---

## ⚠️ 待完善 / 已知局限

- 未实际运行 fetch-all 验证（基于 DB 静态审计 + 源码静态分析）
- `china_beef_cost_benefit` 空表需确认是否为计划中功能还是废弃
- `mla_saleyard_prices` / `reports_index` 空表需确认是否可以安全 DROP（同名新表已存在）
- Korea/Mexico/Paraguay/South Africa 的 Comtrade 数据截止 2025-12 为正常滞后（官方数据发布周期 6-8 个月）

---

## 📚 数据来源

- 数据库逐表审计：`_cattle_db_audit.py` 扫描 19 个 SQLite DB、281 张表
- 源码静态分析：逐 collector/adapter 文件检查注册表、DDL、错误处理
- 前次报告对比：`cattle-fetch-all-test-2026-07-31.md` + `data-source-reachability-audit-2026-08-01.md`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

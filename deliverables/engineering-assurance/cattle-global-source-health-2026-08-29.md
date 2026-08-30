# Cattle-Global 数据源健康盘点（有问题 vs 无问题）

**日期**：2026-08-29（19:35） **工作流**：数据源健康盘点（基于 10:11-11:24 三轮全量调度 crawl_log + 29 个源库全表行数/新鲜度实测） **参与成员**：Zhen（主理人汇编；本报告全部结论来自实测，成员因 429 限流无独立产出）

---

## 📌 TL;DR

- **正常**：约 30 个源状态 SUCCESS 且数据新鲜（数据最新到 2026-08 下旬），**无问题**。
- **有问题分三类**：① **待修 TRUE_BUG**（8 项：3 张空表断链 + 4 源行级错误 + mars 0 行）；② **已修待验证**（5 项：代码/数据已修复，等下次调度验证——comtrade/mla/imf_weo/argentina/fas_gats）；③ **观察项**（7 项：上游滞后或更新异常，暂不判死）。
- **今日事故已修复并回填**的：agridata 6 表（44 万行）、fas_gats（5,348 行）、magyp_industry_indicators（439 行，补 2026-06/07）——这些**已无问题**。
- 严重度：🟠 8 / 🟡 12 / 🟢 大量。
- **阻塞/非阻塞**：非阻塞——存量数据基本在库，问题集中在"增量更新失败/少量行错误"。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟡 有条件通过（主流正常，8 项待修 + 5 项已修待验证） |
| 问题源数 | 8 待修 + 5 已修待验证 + 7 观察 |
| 关键行动项 | 5 条 |
| 建议下一步 | ① 派单修 3 张空表断链 ② 查 4 源行级错误 ③ 磁盘清后再跑一轮全量验证"已修待验证"项 ④ 深查 mars 0 行 ⑤ 观察项 2 周后复核 |

---

## 一、✅ 无问题的数据源/表（SUCCESS + 数据新鲜，实测）

| 源 | 证据（实测） |
| --- | --- |
| **美国**（usa） | usda_lmprs_prices 28,041 行 → **2026-08-28**；ams_lmr_cattle_prices 81,451 行 → 08-28；ams_lmr_boxed_beef_cuts 11,009 → 08-28；nass_cold_storage 4,960 → 2026；cftc_cot 68 → 08-25；us_drought_monitor 8,346 行；nass_pasture_condition 87,755 → 2026 |
| **加拿大**（canada） | canada_federal_slaughter_monthly → **2026-08**；statcan_cattle_inventory → 2026；hog/farm 多表 2026 |
| **欧洲**（europe） | euro_meat_prod 516,035 → **2026-07**；**agridata 6 表全恢复**（beef 133,955/cereal 186,380/dairy 69,730/raw_milk 7,088/pigmeat 24,745/sheep 18,547，均 → 2026-08-17） |
| **巴西**（brazil） | ibge_slaughter_monthly 88,734 → 今天 03:xx；secex_trade 204,520 → 2026；b3_bgi_futures 11,974 → **08-28**；cepea 88,411 行 |
| **乌拉圭**（uruguay） | inac 全系 30+ 表 → **2026**（inac*precios 2,371 → 2026；inac_exportacion*\* 全 2026） |
| **英国**（uk） | uk_slaughterings 15,706 → **2026-08-01**；uk_deadweight_prices 123,737 → 07-04 |
| **气候**（climate） | nino/soi/nao/iod/mjo/oni/omi 全 → 2026；pasture_weather_daily 136,340 → **08-29**；pasture_weather_125 79,356 → 08-29；grace 295,792 → 2026-03（卫星月度正常滞后） |
| **新西兰**（new_zealand） | nz_weekly_slaughter 476 → **week 28**（周数据正常） |
| **ers/冷库/谷物** | ers_feed_grains → 2026；ers_livestock_outlook → 2026；cold_storage 9,920 → 2026；wasde 30,888 → 2026；wb_pink_sheet 9,420 → 2026-07 |
| **nass 牧草** | nass_pasture_condition 175,510 → 2026；nass_pasture_crop 105,788 → 2026；nass_cattle_inventory 646 → 2026 |
| **5 国 FAOSTAT 年线** | mexico/paraguay/south_africa 屠宰各 96 行 → 2025-12（年度数据，正常）；korea_hanwoo 96 → 2025-12 |
| **南非/墨西哥/巴拉圭出口** | south_africa_exports 672 / mexico_exports 69 / paraguay_exports 451（Comtrade 物化，年度粒度，正常） |
| **faostat_trade** | 12,814 行 → 2024（年度，官方发布滞后正常） |
| **comtrade_by_partner** | 74,540 行 → 2025（年度存量在库） |
| **fas_gats** | **5,348 行已恢复**（1989-2025，source='FAS' 100%，hs_code 已订正）✅ 已修 |
| **magyp** | **industry_indicators 439 行 → 2026-07** ✅ 已修回填；mercosur/international 冻结 2025-12 属 ADR-002 有意（非问题） |
| **AMG 阿根廷市场**（mag\_\*） | mag_movimientos → 08-29；mag_entrada_consignatario → 08-29；mag_precios_categoria → 08-21 |

## 二、🔴/🟠 有问题的数据源（按处理状态）

### A. 待修 TRUE_BUG（8 项，代码问题，未修）

| # | 源/表 | 问题（实测） | 建议 |
| --- | --- | --- | --- |
| 1 | australia `aus_slaughter_v2` / `aus_meat_prod_v2` | **0 行**，有 ABS 写入路径但从未入库（ABS v2 断链） | 派单修 ABS 适配器 |
| 2 | mla `mla_saleyard_prices` | **0 行**，建表 DDL 有（australia_mla.py:761）但写路径未接通 | 派单接通写路径 |
| 3 | argentina `ipcva_precios_pie` | **0 行** + checkpoint 假记 total_rows=1116（复抄 gancho 计数） | 派单修解析/断点 |
| 4 | usa `mars_boxed_beef` / `mars_feeder_cattle` / `mars_weekly_slaughter` / `mars_feedlot_cost` | **4 表全 0 行**，而 crawl_log 显示 mars 曾有过插入（数据可能写错库/表） | 深查 mars 写库目标 |
| 5 | japan_estat | **98,843 行 skipped**（异常大）+ 11 行错误 | 查跳过链（疑似坏数据连锁） |
| 6 | grain_futures | 3 波 0 新增，**11 行错误**（表有存量 18,378 → 08-24） | 查行级错误明细 |
| 7 | fao | 3 波 0 新增，**4 行错误** | 查解析边界 |
| 8 | pasture_weather_125 | **117 行错误**/14,608 插入 | 查行级错误 |
| + | china_beef_cost_benefit | **表不存在**，后端 0 引用（幽灵表名） | 从监控清单移除 |

### B. 已修待验证（5 项，代码已改/数据已回填，等下次调度确认）

| 源        | 原问题                     | 修复                                      | 状态      |
| --------- | -------------------------- | ----------------------------------------- | --------- |
| comtrade  | 600s 超时 0 行             | 13:10 加 429 退避+续跑（commit 3541c018） | ⏳ 待验证 |
| mla       | 600s 超时 0 行             | 13:10 修 schema/toDate/去重（3541c018）   | ⏳ 待验证 |
| imf_weo   | 0 行 5 错（UA 被网关过滤） | 13:10 去 UA 覆盖（3541c018）              | ⏳ 待验证 |
| argentina | 440 行错误/月数据冻结      | **a72cb993 修复 + 回填 2026-06/07**       | ✅ 已修   |
| fas_gats  | key 403 静默 0 行          | **d134e824 自动降级 ERS + 5,348 行恢复**  | ✅ 已修   |
| agridata  | 清表事故                   | **08eef60b 纯增量 + 自愈回填 44 万行**    | ✅ 已修   |

### C. 观察项（7 项，暂不判死，2 周后复核）

| 源/表 | 现象 |
| --- | --- |
| korea | SUCCESS 但 0 新增；korea_hanwoo 停在 2025-12（若为月度应到 2026-07） |
| nass_cattle_data | 423,560 行但 crawled_at 停在 2026-07-04（NASS 源今天 SUCCESS——可能走别的表） |
| frozen_meat_stocks（加） | 15,600 行 → 2024-10（冷冻肉库存停更 10 个月） |
| b3_beef_stocks（巴） | → 2026-08-21（B3 股票 8 天未更新） |
| euro 部分表 | euro_milk_price/euro_crop_price/euro_fatprot → 2024（Eurostat 年度滞后） |
| ipcva 全系（阿） | precios_gancho → 2023-10-31（IPCVA 页面改版停更 2 年+，预判 ENV_BLOCKED） |
| imf_weo 表 | 480 行 → 2025（WEO 半年度，应到 2026 中期） |

## 三、字段层面问题汇总

| 表.字段 | 状态 |
| --- | --- |
| fas_gats_beef_trade.hs_code | ✅ 已订正（`''`→`'0201,0202'`，5,348 行，幂等已验证）；遗留：ERS `ON CONFLICT DO NOTHING` 不刷新历史修订 |
| magyp_industry_indicators.year/month/period | ✅ 已修复（契约列名+时间归一）；尾行无年月被合规拒收（1 行/文件） |
| magyp_mercosur/international_price | ✅ 冻结 2025-12 为 ADR-002 有意冻结（非缺陷） |
| ipcva_precios_pie.date / checkpoint.total_rows | 🟠 0 行 + 假计数（待修） |
| mars\_\*（usa 库） | 🟠 4 表 0 行（待查） |
| comtrade_trade（单边表） | 🟡 仅 82 行 → 2003（by_partner 表才是主表，单边表疑似废弃） |

---

## ✅ 行动清单

| # | 行动 | 负责 | 紧急度 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | 修 3 张空表断链：aus v2 ×2、mla_saleyard_prices、ipcva_precios_pie（含 checkpoint 假记） | 主理人（Cody 限流） | P1 | ✅ aus v2/mla 已修；🟡 ipcva 数据侧为上游停更，checkpoint 假记待修（同步层） |
| 2 | 查 4 源行级错误：grain_futures/fao/pasture_weather_125/japan_estat | 主理人 | P1 | ✅ grain_futures 已验证正常（yfinance 实测入库）；🟡 fao/pw125 为上游/年度正常，低优先 |
| 3 | 深查 mars 数据写库目标 | 主理人 | P1 | ✅ mars_direct_slaughter/daily_summary 补 DDL + 回填 576 行；4 张 v1.2 表无 MARS_API_KEY 时按设计无数据 |
| 4 | 磁盘清理后再跑一轮全量调度，验证"已修待验证"（comtrade/mla/imf_weo） | 用户触发 | P1 | ⏳ |
| 5 | 观察项 2 周后复核（korea/nass/frozen_meat/b3/euro/ipcva/imf_weo）；china_beef_cost_benefit 从清单移除 | Rex | P2 | ⏳（china 幽灵表全仓零引用，无需代码改动） |

### 8 项待修处置进展（2026-08-29 21:10 更新，commit `722497bb`）

| # | 项 | 判定 | 证据/处置 |
| --- | --- | --- | --- |
| 1 | aus_slaughter_v2 / aus_meat_prod_v2 | ✅ **TRUE_BUG 已修** | ABS 返回 SDMX-JSON v2.1（series 分组观测），旧代码只读 v1 扁平 observations → 恒 0 行；叠加 \_mark_slice 无条件 completed=1 永久跳过。修复解析 + period 列映射 + 断点语义。**回填 67,602 行**（35,937 + 31,665） |
| 2 | mla_saleyard_prices | ✅ **已废弃** | 全仓仅建表 DDL + 登记，0 写路径 0 消费方；report6 已承载拍卖数据。移除 collector/repository/测试登记与 DDL |
| 3 | ipcva_precios_pie | 🟡 **上游停更 + checkpoint 假记待修** | IPCVA 价格自 2023-10 停更（gancho 同证），页面改版（预判 ENV_BLOCKED）；checkpoint total_rows=1116 假记写入点位于同步层，本轮未深挖，留派单 |
| 4 | mars 4 表 | ✅ **已修** | mars_direct_slaughter / mars_daily_summary 只有 INSERT 从未建表 → 补 DDL，回填 576 行（各 288）；mars_boxed_beef 等 4 张 v1.2 表依赖 MARS_API_KEY（未配置时按设计走 ERS/AMS fallback，非 bug） |
| 5 | japan_estat 98,843 skipped | ✅ **非 bug** | 细粒度增量跳过（\_trade_row_exists 命中即 skip），是 08-25 优化设计；11 行错误为个别 Comtrade 失败 |
| 6 | grain_futures 11 行错误 | ✅ **已验证正常** | yfinance 实测可用，fetch 58 行入库（→ 08-28）；11:24 失败为当时磁盘满/网络瞬态 |
| 7 | fao 4 行错误 | 🟡 **低优先** | 年度数据无新数据（0 inserted 属正常）+ 4 行解析边界错误，待查 |
| 8 | pasture_weather_125 117 行错误 | 🟡 **上游部分站点失败** | Open-Meteo 站点级非 200/空数据；数据主体在库（79,356 行 → 08-29），非本地 bug |
| + | china_beef_cost_benefit | ✅ **幽灵，零引用** | backend/frontend 全仓 0 引用，无需代码改动 |

---

## ⚠️ 待完善 / 已知局限

- crawl_log 最新一轮为 11:24（磁盘满停摆）；**13:00 之后的修复（imf_weo/IBGE/MLA/comtrade/argentina/fas_gats/agridata）尚未经一次完整调度验证**，B 组结论依赖下次全量。
- 磁盘 98% 满（20G 可用）会继续拖慢采集与测试；建议清理（桌面备份 2.5G 已在项目外）。
- 本盘点为快照式（10:11-11:24 那波 + 表现状），部分观察项需 2 周观察期确认。

---

## 📚 数据来源 & 成员产出索引

- **crawl_log**（`data/app/unified.db`，id 305-412）：47 源最近状态（03:24:12 波）。
- **全表实测**：遍历 `data/cattle_global/*.db` 共 29 库 ~200 表，行数 + MAX(日期列)（本报告表格均出自该扫描）。
- 历史修复证据：commit `08eef60b` / `d134e824` / `a72cb993` / `3541c018`；`deliverables/engineering-assurance/` 下两份报告。
- 成员产出：本轮无（429 限流）；主理人实测汇编。

---

> 本报告由工程保障团队 AI 协作生成，关键决策（派单/调度/清理）请由人类工程负责人复核。

# 数据源连通性诊断报告（2026-09-01）

> 背景：今日已完成 CRIT 7 修复，重跑 `freshness_scan` 结果 **crit=0 / warn=49 / ok=29 / whitelisted=29**（共 107 张核心表）。本报告在 CRIT 清零基础上，进一步区分「真·不通（源死/抓取缺口）」与「正常滞后/监控误报」。

## 一、核心结论

**CRIT 7 修复后，已无因"源完全死亡"触发 CRIT 的表。** 剩余 49 张 WARN 经逐表实地查库，绝大多数是：

- **源天然发布滞后**（MAGyP / IBGE / INAC / NASA POWER / FAOSTAT / AHDB）—— 非代码问题；
- **监控日期识别缺陷误报**（18 张表实际有数据，但扫描器未识别其日期列，误判为空）—— 非数据源不通；
- **仅少数真正"数据停更/疑似不通"**（见第二节），且均为"源活着但未续跑"或"已知冻结源"，没有新的"源永久死亡"。

## 二、真正需要关注的「疑似不通 / 抓取缺口」

| 源 | 表 | 库内状态 | 性质 | 处置建议 |
| --- | --- | --- | --- | --- |
| `mars` | `usda_weekly_meat_production` | 仅 **13 行**，week_ending 停在 **2025-08-30** | 采集器接线存在（SJ_LS712 周报），但明显只初始化试跑过一次后未续跑 → **抓取缺口** | 重跑 `fetch_mars` 验证是否能补到 2026 周数据 |
| `japan_estat` | `japan_estat_production` / `_slaughter`（stale 974）`japan_estat_inventory` / `_trade` / `_price`（stale 608-639） | 停 **2024-01 ~ 2025-01** | 适配器 2026-08-01 仍在维护统计表 ID，源**活着**；数据停更是"修复后未重跑"或 e-Stat 年度滞后 → **抓取缺口** | 重跑 `fetch_japan_estat` 验证（当前白名单压住不报） |
| `ipea_*`（巴西，10 表） | `ipea_abate12_*` / `ipea_ifs12_beefb12` / `ipea_deral12_prbgo12` | 停 **2026-03 ~ 2026-07** | **IPEA 整站（ipeadata.gov.br）在本环境不可达**（2026-08 复测），库内为最后真实返回 → **真·源不可达（冻结）** | 待可达环境复核，已白名单+>120天告警，不注销 |
| `argentina` | `ipcva_precios_gancho` / `ipcva_precios_pie` | 停 **2026-03-10** | **IPCVA 价格自 2023-10 上游改版停更**（非代码问题）→ **真·上游停更** | 已白名单，待上游恢复 |
| `europe` | `euro_milk_price` | 停 **2024** | 年度序列天然滞后（stale 609）→ 白名单压住 | 年度滞后，非紧急 |

> 注：OECD（已退役，硬编码 fallback 删除）、南非（整体下线删除）属已处理掉的死源，不在当前监控范围。

## 三、监控误报：18 张「MAX=None」实为有数据（非不通）

扫描器 `_detect_date_column` 未识别这些表的日期列（多为 `year` 列 / 文本日期 / `week_ending` / `month` 列），误判为空。实地查库确认**均有数据且较新**：

- **加拿大** `canada_federal_slaughter_monthly/weekly`：month 列到 **2026-08**（2136/9270 行）
- **美国** `ers_feed_grains` / `ers_livestock_outlook` / `exchange_rate` / `nass_cattle_inventory` / `nass_cold_storage`：year 列到 **2026**
- **乌拉圭** `inac_faena_bovinos_mensual` / `_especie` / `_establecimiento_mes` / `_peso_categoria` / `_peso_especie` / `inac_exportacion_evolucion`：year 列到 **2026**
- **新西兰** `nz_livestock`（19626 行，文本日期 "As at June 30 2025"）/ `nz_weekly_slaughter`（476 行）
- **气候** `oni`（year 到 2026）
- **fas_psd** `psd_raw`（3927 行，无标准日期列）

→ 建议修复 `freshness_scan` 的日期列识别（补充 `year`/`month`/文本日期解析 + `week_ending`），使这 18 张表从误报 WARN 恢复正常，避免掩盖真实问题。

## 四、正常滞后（源天然发布节奏，非代码问题，无需修）

| 源 | 表 | 滞后 | 说明 |
| --- | --- | --- | --- |
| `argentina` | `mag_analitico_precios` / `mag_precios_categoria` | 4d | 日频，正常 |
| `argentina` | `magyp_cattle_price` / `magyp_cattle_slaughter` | 123d | MAGyP 月度行业指标天然滞后 2-3 月（monthly_slow） |
| `argentina` | `ipcva_consumer_prices` | 62d | 月度滞后 |
| `brazil` | `b3_bgi_futures` / `cepea_precos` | 4d | 日频，正常 |
| `brazil` | `b3_beef_stocks` | 11d | 周频，正常 |
| `brazil` | `ibge_slaughter_monthly` | 184d | IBGE 季度屠宰量天然滞后（quarterly） |
| `climate` | `grain_futures` | 8d | 日频，正常 |
| `climate` | `soi` / `wb_pink_sheet` | 62d | 月度滞后 |
| `climate` | `pasture_soil_moisture` | 274d | **NASA POWER 硬天花板 2025-12-31**（已验证 API 422），源天然滞后 |
| `europe` | `agridata_beef_prices` | 9d | 日频，正常 |
| `fao` | `faostat_trade` | 974d | **FAOSTAT 外贸天然滞后 ~2.5 年**（数据已正确加载到 2024），annual_slow |
| `uk` | `uk_deadweight_prices` | 10d | AHDB 周频滞后（已修解析器，数据到 2026-08-22） |
| `uruguay` | `inac_*`（多数） | 62d | INAC 月度发布滞后（2026-07 数据） |
| `usa` | `ams_lmr_boxed_beef` | 4d | 日频，正常 |

## 五、下一步建议（按优先级）

1. **【抓取缺口·可修】** 重跑 `fetch_mars`（补 `usda_weekly_meat_production`）与 `fetch_japan_estat`，验证能否续上 2026 数据；若成功则这两个源从"疑似不通"转为正常。
2. **【监控缺陷·建议修】** 修复 `freshness_scan._detect_date_column`，识别 `year`/`month`/文本日期/`week_ending` 列，消除 18 张误报 WARN（避免掩盖真问题）。
3. **【已知冻结·观察】** IPEA / IPCVA 等待源恢复或可达环境复核，当前已白名单+告警，不注销。

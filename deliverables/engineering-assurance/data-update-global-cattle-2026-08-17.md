# Global Cattle 数据更新跟踪报告

**日期**：2026-08-17 **工作流**：数据源更新跟踪（运营执行，非标准 1-5 工作流） **执行方式**：主理人直接编排（等价于 system/crawler-console → 获取全部） **触发入口**：`POST /api/v1/cattle-global/fetch-all`（job_id=`49c4f898835c`）

---

## 📌 TL;DR（执行摘要）

- 已从爬虫控制台入口启动 global cattle 全量数据更新，任务已跑完：**43 个源中 37 成功、6 失败**。
- 6 个失败源：`brazil`（600s 超时）、`uruguay`、`grain_futures`、`mars`、`agridata`、`ams_lmr`（后 5 个均返回无错误信息的"External fetch failed"）。
- 实际写入新数据的源仅 6 个（`climate` +44340、`nass_pasture_condition` +4915、`nass_pasture_crop` +2929、`pasture_weather_125` +1000、`argentina` +94、`pasture_weather` +80）。
- 🔴 **数据新鲜度扫描揭示：大量源的数据长期停滞，并非"已最新"**——`korea`/`mexico`/`paraguay`/`south_africa` 核心表全部停在 **2025-12-01**（8.5 个月未前进）；`japan` 的 imports/production 同样停在 2025-12-01；`japan_estat` 停在 2024-01~2025-01；美国源里 `ams_lmr_boxed_beef`、`mars_direct/daily_slaughter` 停在 2025-12。这些源本次都报了"采集成功"，但数据源早已停发/采集失效。
- 🔴 缺口：`japan_estat` 是已注册的第 44 个采集器，但不在 `_SOURCE_META` 里，**"获取全部"从不覆盖它**。
- 🟠 性能缺陷：fetch-all 实际**全局串行**（同时只跑 1 个源），全程约 30 分钟。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🔴 不通过（6 源失败 + 至少 5 国数据停滞 8 个月+ + 1 源遗漏） |
| 触发范围 | 43 个 enabled 源（另有 japan_estat 被遗漏，共 44 个注册采集器） |
| 失败项 | 6 个源 |
| 新增数据 | 6 个源（累计 +49358 行） |
| 数据停滞源 | korea / mexico / paraguay / south_africa / japan（月度数据停 2025-12）+ 美国部分月度表 |
| 关键行动项 | 7 条（见下方行动清单） |
| 建议下一步 | ①重跑 brazil ②排查停滞源根因 ③补录 japan_estat ④修并发 |

---

## 🔍 逐源核对结果（43 源全覆盖 + 1 遗漏）

状态图例：✅ 成功且有新数据 ／ ⚪ 成功但 0 新行 ／ ❌ 失败 ／ ⛔ 未纳入更新范围

| # | 数据源 | 国家/区域 | 结果 | 本次写入行数 | 说明 |
| --- | --- | --- | --- | --- | --- |
| 1 | argentina | Argentina | ✅ | +94 | 正常增量 |
| 2 | brazil | Brazil | ❌ | — | **External fetch timed out after 600 seconds** |
| 3 | usa | United States | ⚪ | 0 | 已最新 |
| 4 | australia | Australia | ⚪ | 0 | 已最新 |
| 5 | canada | Canada | ⚪ | 0 | 已最新 |
| 6 | europe | Europe | ⚪ | 0 | 已最新 |
| 7 | new_zealand | New Zealand | ⚪ | 0 | 已最新 |
| 8 | uruguay | Uruguay | ❌ | — | **External fetch failed（无错误信息）** |
| 9 | climate | Global | ✅ | +44340 | MJO/气候指标批量更新 |
| 10 | comtrade | Global | ⚪ | 0 | 已最新（注：India 级 HS 数据历史为空） |
| 11 | fao | Global | ⚪ | 0 | 已最新 |
| 12 | mla | Australia | ⚪ | 0 | 已最新 |
| 13 | grain_futures | Global | ❌ | — | **External fetch failed（无错误信息）** |
| 14 | pasture_weather | Global | ✅ | +80 | 正常增量 |
| 15 | pasture_pdsi | Global | ⚪ | 0 | 已最新 |
| 16 | pasture_spei | Global | ⚪ | 0 | 已最新 |
| 17 | pasture_ndvi | Global | ⚪ | 0 | 已最新 |
| 18 | cold_storage | United States | ⚪ | 0 | 已最新 |
| 19 | ers_feed_grains | United States | ⚪ | 0 | 已最新 |
| 20 | ers_livestock_outlook | United States | ⚪ | 0 | 已最新（PDF 源） |
| 21 | nass_cattle_inventory | United States | ⚪ | 0 | 已最新 |
| 22 | us_drought | United States | ⚪ | 0 | 已最新 |
| 23 | mars | United States | ❌ | — | **External fetch failed（无错误信息）** |
| 24 | oecd | Global | ⚪ | 0 | 已最新（年度数据） |
| 25 | cftc_cot | United States | ⚪ | 0 | 已最新 |
| 26 | nass_pasture_crop | United States | ✅ | +2929 | 正常增量 |
| 27 | agridata | Europe | ❌ | — | **External fetch failed（无错误信息）** |
| 28 | ams_lmr | United States | ❌ | — | **External fetch failed（无错误信息）** |
| 29 | wb_pink_sheet | Global | ⚪ | 0 | 已最新（月度商品价格） |
| 30 | imf_weo | Global | ⚪ | 0 | 已最新（半年度） |
| 31 | fas_gats | Global | ⚪ | 0 | 已最新 |
| 32 | fas_psd | Global | ⚪ | 0 | 已最新 |
| 33 | mexico | Mexico | ⚪ | 0 | 已最新 |
| 34 | paraguay | Paraguay | ⚪ | 0 | 已最新 |
| 35 | japan | Japan | ⚪ | 0 | 已最新（MAFF） |
| 36 | korea | South Korea | ⚪ | 0 | 已最新 |
| 37 | south_africa | South Africa | ⚪ | 0 | 已最新 |
| 38 | uk | United Kingdom | ⚪ | 0 | 已最新 |
| 39 | wasde | United States | ⚪ | 0 | 已最新（月度 WASDE） |
| 40 | nass_pasture_condition | United States | ✅ | +4915 | 正常增量 |
| 41 | pasture_weather_125 | Global | ✅ | +1000 | 正常增量 |
| 42 | gee_ndvi | Global | ⚪ | 0 | 已最新 |
| 43 | grace | Global | ⚪ | 0 | 已最新 |
| 44 | **japan_estat** | Japan | ⛔ | — | **未纳入 fetch-all 范围（见下方缺口说明）** |

---

## 🏗️ 两个结构性发现

### 发现 1（🔴）：`japan_estat` 从未被"获取全部"覆盖

- `COLLECTOR_REGISTRY` / `ALL_SOURCES` 共 **44** 个采集器（`collectors/__init__.py`），包含 `japan_estat` 与 `pasture_weather_125`。
- `fetch_all()` 的数据源清单来自 `_SOURCE_META`（`infrastructure/repositories/_base_repositories.py:45-265`），该字典**只有 43 个条目**，缺少 `japan_estat`。
- 后果：点击"获取全部"时 `japan_estat`（日本 e-Stat 存栏）被静默跳过，永远不会被更新。它是唯一被遗漏的注册采集器。
- 佐证：`GET /sources` 返回 43 个源，`japan_estat` 不在其中（`japan` 在）。

### 发现 2（🟠）：fetch-all 实际全局串行，无并发

- `domain/services.py:142` 的 `_get_semaphore()` 用 `meta.get("db_path", "unknown")` 取锁键，但 `_SOURCE_META` 里**根本没有 `db_path` 字段**，于是 43 个源全部落到同一个 `"unknown"` 锁上 → 严格串行（同时只有 1 个源在跑）。
- 观察佐证：整个采集期间 `job status` 的 `running` 数恒为 1，全程耗时约 30 分钟。
- 代码注释声称"按 source_type 的信号量（API=2, CSV/XLSX=5）"，与实际实现不符——疑似并发控制被改坏/半成品。

---

## ✅ 完整性交叉验证（回应"确定没有遗漏了吗"）

对四份清单做集合运算比对（真实运行数据，非推断）：

| 清单                  | 数量 | 说明                                     |
| --------------------- | ---- | ---------------------------------------- |
| `COLLECTOR_REGISTRY`  | 44   | 注册的采集器（代码层权威来源）           |
| `_SOURCE_META`        | 43   | fetch-all 的数据源清单（缺 japan_estat） |
| `job status` 实际执行 | 43   | 与 `_SOURCE_META` 完全一致               |
| `GET /sources` 返回   | 43   | 与 `_SOURCE_META` 完全一致               |

集合差集结果：

| 比对            | 差集            | 结论                             |
| --------------- | --------------- | -------------------------------- |
| registry − meta | `{japan_estat}` | 🔴 唯一遗漏的注册采集器          |
| meta − registry | `∅`             | 无"有 meta 但未注册"的源         |
| meta − job      | `∅`             | ✅ 43 个源**全部**被触发，无漏跑 |
| job − meta      | `∅`             | 无多余源被跑                     |
| meta − /sources | `∅`             | 状态接口与清单一致               |
| /sources − job  | `∅`             | 一致                             |

**数据源层面结论：确定无遗漏。** 除 `japan_estat`（代码注册但未进 `_SOURCE_META`）外，43 个源 100% 被"获取全部"触发并回传状态，不重不漏。

**字段/表层面结论：43 源无一空源。** 每源 `table_count` 分布为 3~60 张（最少 `imf_weo`/`oecd`=3，`korea`/`mexico`/`paraguay`/`south_africa`/`comtrade`=4，无 `table_count==0` 的源）。

> ⚠️ 口径限制（诚实声明）：`table_count` / `total_rows` 是**按源 DB 聚合**的（如 11 个美国源共享 `cattle_usa.db`，均显示 60 表 / 717998 行；`climate` 及 6 个 pasture/grace/gee/wasde/wb 源共享 climate 库，均显示 44 表 / 491445 行）。因此"每源独立采集了哪些表、每张表是否该有数据"的**源级字段逐表核对**尚未做——这需要比对每个 collector 的 `_TABLES` 声明与实际落库表，是更下一层的验证，如有需要可继续。

---

## 🔬 数据源更新真相（数据新鲜度扫描）

> **回应质疑**：上一版只核对了"数据库写库状态"（last_fetched / rows_inserted），把"采集成功但 0 新行"误判为"已最新"。本扫描直接读取每个源 DB 数据表的**最新数据日期**，这才是"上游数据源是否真正更新"的证据。

扫描方法：对 20 个源 DB 的全部数据表，识别日期列（fecha/date/period/month/year/week/ref_date 等，含西语命名），取每张表的 `MAX(日期)`。

### 🔴 确定停滞（月度源，数据停在 2025-12 或更早）

| 数据源 | 核心表 | 最新数据日期 | 停滞时长（至 08-17） | 判断 |
| --- | --- | --- | --- | --- |
| korea | korea_hanwoo / korea_imports | **2025-12-01** | ~8.5 个月 | 月度源明显停滞 |
| mexico | mexico_slaughter / mexico_exports | **2025-12-01** | ~8.5 个月 | 月度源明显停滞 |
| paraguay | paraguay_slaughter / paraguay_exports | **2025-12-01** | ~8.5 个月 | 月度源明显停滞 |
| south_africa | south_africa_slaughter / south_africa_exports | **2025-12-01** | ~8.5 个月 | 月度源明显停滞 |
| japan | japan_imports / japan_production | **2025-12-01** | ~8.5 个月 | 月度源明显停滞 |
| japan_estat | japan_estat_slaughter/production/inventory/trade | 2024-01 ~ 2025-01 | ~19 个月 | 严重停滞（且本就不在 fetch-all 范围） |

> **关键指纹**：korea / mexico / paraguay / south_africa / japan 的核心表**完全同构**——同停在 2025-12-01、行数高度一致（96/103/105），是同一套"6 国模板采集器"的典型特征，说明上游数据源已停发，或采集器 URL/解析早已失效。这些源每次 fetch-all 都报"成功"，实则 8 个月没有新数据。

### 🟠 疑似停滞（美国源局部月度表停 3~8 个月）

| 表                                                                | 最新日期   | 停滞    |
| ----------------------------------------------------------------- | ---------- | ------- |
| ams_lmr_boxed_beef                                                | 2025-12-01 | ~8.5 月 |
| mars_direct_slaughter / mars_daily_summary                        | 2025-12-01 | ~8.5 月 |
| fas_gats_beef_trade                                               | 2025-01-01 | ~19 月  |
| mars_boxed_beef / feeder_cattle / weekly_slaughter / feedlot_cost | 2026-05-01 | ~3.5 月 |

### 🟡 年度/低频源（停在 2024-2025 属正常发布节奏，需人工确认）

comtrade（2025）、fao*prices（2025）、imf_weo（2025）、oecd（含 2033 预测）、europe 的 euro*\* 年度表（2024-2025）、canada statcan 年度表（2025/2026）、brazil secex（2026 年度）。

### ✅ 正常高频更新（数据确实前进到 2026-07/08）

argentina（mag_movimientos/entrada 到 **08-17 当日**）、australia（08-02~08-11）、climate（pasture_weather_daily 08-17、gee_ndvi 08-09）、uk（07-04~07-11）、brazil（b3_beef_stocks 08-03、b3_bgi_futures 07-31）、uruguay（inac_weekly 08-02）、usa 高频表（cftc_cot 08-04、nass_pasture_condition 08-09、us_drought 08-10、ams_lmr_cattle_prices/usda_lmprs 08-14）。

### 结论

**"采集成功" ≠ "数据源已更新"。** 本次 37 个"成功"源中，有 5 个国家级源（korea/mexico/paraguay/south_africa/japan）的月度数据已停滞 8.5 个月，另有美国源若干月度表停滞 3~19 个月。这些才是"数据源更新"维度的真实缺口，比"6 个失败源"更严重。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | **排查 5 国数据停滞**（korea/mexico/paraguay/south_africa/japan 月度数据停 2025-12）：逐一核对上游源 URL 是否停发/采集器是否失效 | 开发 | P0 | 立即 |
| 2 | 单独重跑 `brazil`（`POST /fetch/brazil` fullRefresh），并查 600s 超时根因（6 个子源逐个定位） | 开发 | P0 | 立即 |
| 3 | 排查 5 个"External fetch failed 无错误信息"源（uruguay / grain_futures / mars / agridata / ams_lmr）：失败时 `error_message` 为空是缺陷，应补日志 | 开发 | P0 | 立即 |
| 4 | 排查美国源局部停滞表（ams*lmr_boxed_beef、mars*\*、fas_gats_beef_trade 停 2025） | 开发 | P1 | 本周 |
| 5 | 把 `japan_estat` 补进 `_SOURCE_META`，纳入 fetch-all 范围（或明确标注"无下游消费者、有意排除"并留档） | 开发 | P1 | 本周 |
| 6 | 修复 `_get_semaphore` 的并发键（用真实 db_path 或恢复 source_type 信号量），恢复并行采集 | 开发 | P1 | 本周 |
| 7 | 增加**数据新鲜度监控**：对每个源记录核心表 `MAX(日期)`，停滞超阈值告警（而非只看"采集成功"） | 开发/SRE | P1 | 下周 |

---

## ⚠️ 待完善 / 已知局限

- **失败详情缺失**：5 个源仅返回"External fetch failed"、`error_message` 为空，真实根因（HTTP 状态码/解析错误）未落库，需看后端进程 stdout 或重跑单源复现。
- **行数口径**：`GET /sources` 的 `total_rows` 是按源 DB 聚合（如多个美国源共享 `cattle_usa.db`，显示同一数值），本报告"本次写入行数"以 job status 的 `rows_inserted` 为准。
- **"0 新行"≠失败**：31 个 ⚪ 源是"采集成功但无增量"，多为月度/季度/年度发布节奏（如 oecd、imf_weo、wasde），不构成故障，但建议后续按月观察是否有源长期 0 增量（可能已停更）。
- **健康接口**：`GET /sources/health` 在路由层被 `/sources/{source_name}` 遮蔽返回 404，本报告未采信健康分，改以 job status + 逐源 last_fetched 为准。

---

## 📚 数据来源 & 产出索引

- 基线快照：`GET /api/v1/cattle-global/sources`（采集前，2026-08-17 08:45）
- 任务结果：`GET /api/v1/cattle-global/fetch-all/status/49c4f898835c`（completed，43/37/6）
- 终态快照：`GET /api/v1/cattle-global/sources`（采集后，2026-08-17 09:16）
- 单源健康：`GET /api/v1/cattle-global/sources/{name}/health`（6 个失败源，均 unknown 无日志）
- 代码依据：`domain/services.py:142`、`infrastructure/repositories/_base_repositories.py:45-265`、`infrastructure/collectors/__init__.py`
- 临时产物：`%TEMP%/cg_track_out/{baseline_sources,final_sources,job_final}.json`、`%TEMP%/cg_fetch_track.py`、`%TEMP%/cg_analyze.py`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。

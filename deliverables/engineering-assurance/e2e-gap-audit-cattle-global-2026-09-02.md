# cattle_global 端到端缺口审计（2026-09-02）

> 方法：静态扫描 + 库表实测。**前端消费判定** = 表名 token 是否出现在 `src/`（TS/Vue）；后端消费判定 = 是否出现在 `backend/**/*.py`。库表侧对 18 个 `cattle_*.db` 逐表 `EXISTS` + `MAX(rowid)` 估算行数。统计口径：242 张有数据表 → 被前端数据模块/组件引用 **152**；仅配置层引用 **49**；前端零引用 **41**。 **已知误报**：`mars_*`（走专用 `mars-market` API，非表名直引）、`climate-base.ts` 系列（启发式未识别该数据模块）并非真缺口，已在下文逐条人工核实并标注。

---

## 一、确定缺口：前端已有结构、但没有数据可画（P0）

### 1. 韩国 Tab —— 整个国家面板无本国数据

| 项 | 事实 |
| --- | --- |
| `cattle_korea.db` | **20 KB，仅 `_fetch_state`(2) + `crawl_checkpoint`(2)，无任何数据表** |
| collector 声明 | `korea_collector.py:21` `_TABLES = ["korea_hanwoo", "korea_imports"]` —— 两张表**都没落地** |
| 前端依赖 | `extractors-core.ts:644 / 1774 / 1800 / 1885` 只读 `korea_hanwoo`，**无回退分支** |
| 前端依赖 | `trade-dimension-meta.ts:62` 声明 `korea_imports` 贸易维度 |

`fetchCountryTables` 是 `getSourceTables(dbName)` 动态拉全部表 → 韩国拿到空集 → **S2 养殖 / S3 屠宰 / S4 消费 / S5 出口全部空图**。对照日本：同为国别小表，日本有 `japan_estat_*`（e-Stat 采集器落地）作主源、`japan_production` 作回退，因此有图。

### 2. 墨西哥 / 巴拉圭 —— S5 出口空（S1/S2/S4 亦无本国数据）

| 库                   | 实际数据表               | 缺失                          |
| -------------------- | ------------------------ | ----------------------------- |
| `cattle_mexico.db`   | `mexico_slaughter`(96)   | `mexico_exports` **不存在**   |
| `cattle_paraguay.db` | `paraguay_slaughter`(96) | `paraguay_exports` **不存在** |

`trade-dimension-meta.ts:46 / 54` 已为这两张表声明好维度元数据，**只差采集落地**。当前两国只有 96 行屠宰数据撑住 S3。

### 3. 加拿大 —— 4 张有数据表前端零引用

`cattle_beef_trade` / `cattle_supply_balance` / `cattle_farm_meat_prod` / `frozen_meat_stocks` → 全 `src/` 检索**零命中**（专用 `canada_router.py` 端点已存在，前端未接）。另：`canada_federal_slaughter_weekly` 有数据，但前端只消费 **monthly** 版（`extractors-core.ts:484/1200`、`extractors-extended.ts:1669`），周度版无图。

### 4. 美国 FeedlotCostChart 仍是占位

`USAFeedComposite.vue:67` 以 `<FeedlotCostChart :data="null" ... />` 挂载，组件自述"育肥成本**占位**组件"。 `mars_feedlot_cost` 表有数据 → **图表未接数据**。（同批 `mars_direct_slaughter` / `mars_daily_summary` / `mars_feeder_cattle` 已由 `USALiveCattleComposite` 挂载 `DirectSlaughterSection` / `DailySummarySection` / `FeederCattleSection` 正常出图，非缺口。）

---

## 二、次优先缺口：有数据 + 后端有 API，前端未消费（P1）

| 库 | 表 | 后端引用 |
| --- | --- | --- |
| `cattle_fao.db` | `faostat_trade` | `faostat_adapter.py`, `check_cattle_governance.py` |
| `cattle_europe.db` | `euro_meat_balance` | `eurostat_agri.py`, `europe_collector.py` |
| `cattle_usa.db` | `ams_lmr_boxed_beef` / `_cuts` / `ams_lmr_cattle_prices` / `ams_lmr_sections` | `ams_lmr.py`, `usda_ams_lmr.py` |
| `cattle_usa.db` | `usda_lmprs_prices` | `usda_market_price.py` |
| `cattle_usa.db` | `us_drought_monitor` | `us_drought.py` |
| `cattle_usa.db` | `exchange_rate` | `exchange_rate.py` |
| `cattle_climate.db` | `grace_tws` / `romi_daily` / `omi_daily` / `wasde_data` | `climate_adapter.py`, `wasde_handler.py` |

> 非牛肉口径、无需补图：`agridata_pigmeat_prices`、`agridata_sheep_prices`、`statcan_hog_*`、`statcan_sheep_supply_disp`、FAO 4 张字典表（`_areacodes/_elements/_flags/_itemcodes`）、`_meta_*`、`_downloaded_files`、`mag_meta`。IPEA 7 张 `ipea_abate12_*`：上游整站不可达已冻结（既有结论，不动）。

---

## 三、数据完整性问题（影响监控可信度）

`_fetch_state` 存在**列错位**：同一张表里两种写入口径并存，出现 `source_name` 存日期、`last_date` 存源名。

```
cattle_korea.db  row1: ('korea_krei','2026-08-17 08:55:51','2024-01-01','korea_krei',None,0,...)
                 row2: ('2025-12-01','2026-08-02 18:41:06','korea_krei',None,None,0,...)
                        ^source_name 是日期        ^last_date 是源名
```

在 `cattle_korea / mexico / paraguay / japan` 四库中均复现，且 `row_count` 恒为 0（与 `mexico_slaughter` 实际 96 行矛盾）→ **该表的 row_count 与列语义均不可信**，依赖它的新鲜度判断需重新核验。

---

## 四、覆盖度总览（242 张有数据表）

| 库                 | 有数据表 | 已出图 | 未出图 |     行数估算 |
| ------------------ | -------: | -----: | -----: | -----------: |
| cattle_argentina   |       26 |     22 |      4 |       ~49 万 |
| cattle_australia   |        3 |      3 |      0 |        ~7 万 |
| cattle_brazil      |       16 |      9 |      7 |       ~79 万 |
| cattle_canada      |       15 |      7 |      8 |       ~66 万 |
| cattle_climate     |       40 |     22 |     18 |      ~166 万 |
| cattle_comtrade    |        2 |      2 |      0 |       ~18 万 |
| cattle_europe      |       17 |     10 |      7 |      ~350 万 |
| cattle_fao         |        6 |      1 |      5 |       ~15 万 |
| cattle_global      |        1 |      1 |      0 |        ~2 千 |
| cattle_japan       |        5 |      5 |      0 |      ~303 万 |
| **cattle_korea**   |    **0** |  **0** |  **—** | **无数据表** |
| cattle_mexico      |        1 |      1 |      0 |           97 |
| cattle_mla         |       17 |     10 |      7 |      ~147 万 |
| cattle_new_zealand |        2 |      2 |      0 |        ~2 万 |
| cattle_paraguay    |        1 |      1 |      0 |           96 |
| cattle_uk          |        3 |      3 |      0 |       ~19 万 |
| cattle_uruguay     |       28 |     27 |      1 |      ~155 万 |
| cattle_usa         |       59 |     26 |     33 |      ~356 万 |

---

## 五、建议处置顺序

1. **P0-a 韩国**：先定位 `korea_collector` 为何 0 落地（`_fetch_state` 显示 2026-08-17 有抓取动作但无表产出），修采集 → 出图；或决策"韩国降级为纯 COMTRADE/FAOSTAT 视图"并明确标注。
2. **P0-b 墨/巴 S5**：补 `mexico_exports` / `paraguay_exports` 采集（维度元数据已就绪，改动量最小）。
3. **P0-c 加拿大 4 表**：`cattle_beef_trade`（S5）、`cattle_supply_balance` / `cattle_farm_meat_prod`（S3/S4）、`frozen_meat_stocks`（S4 库存）——后端端点已有，补 extractor + 卡片即可。
4. **P1 美国育肥成本图**：`FeedlotCostChart` 接 `mars_feedlot_cost` 真实数据。
5. **P2 `_fetch_state` 列错位**：统一写入口径并回填，恢复新鲜度监控可信度。

---

> 本报告由工程保障团队 AI 协作生成；"已出图/未出图"为静态 token 匹配的保守口径，落地前请对目标表逐一人工复核（已知 `mars_*`、`climate-base` 系列为误报）。

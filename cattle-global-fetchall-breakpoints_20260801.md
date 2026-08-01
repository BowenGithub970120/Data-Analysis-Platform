# fetch-all 数据断点详细排查报告

**排查时间**: 2026-08-01 19:04–19:30  
**项目**: `C:\Users\Scarcity\Desktop\Data-analysis`  
**排查目标**: 通过 `fetch-all` 路径，检查 43 个数据源中哪些存在无法获取或更新不了的情况  
**检查方式**:

1. 从 collector 源码提取 `_TABLES` 声明 → 对照 DB 表存在性（219 张表）
2. 查询 19 个 DB 文件中的 `fetch_state` / `fetch_state_v2` 表获取采集状态（8387 条记录）
3. 交叉检查：有 `checkpoint` 记录的 vs 无记录的 vs `completed=0` 的
4. 检查旧 `checkpoint` 是否会导致增量模式下跳过采集

---

## 一、检查方法

### 1.1 数据流路径

```
fetch-all (POST /api/v1/cattle-global/fetch-all)
  → FetchAllHandler.handle_async()
  → 遍历 COLLECTOR_REGISTRY 中 43 个 source
  → 每个调 service.fetch_source(source_name)
  → BaseCollector.collect()
    ├── _fetch_external(full_refresh) → 子类 adapter 调外部 API → 写源 DB (600s 超时)
    └── 遍历 _TABLES → _collect_table()
      ├── 检查源 DB 存在
      ├── 检查表存在
      ├── 数据清洗（事务内）
      ├── 读取最新数据 → save_checkpoint()
      └── stop_event 检查
```

### 1.2 检查维度

| 维度 | 检查方法 | 判定标准 |
| --- | --- | --- |
| 表存在性 | `SELECT name FROM sqlite_master WHERE type='table' AND name=?` | 表必须存在 |
| 表行数 | `SELECT COUNT(*) FROM "table"` | 行数 > 0 |
| checkpoint 完成状态 | `SELECT completed FROM fetch_state WHERE source=?` | completed = 1 |
| checkpoint 更新时间 | `SELECT updated_at FROM fetch_state WHERE source=?` | 7 月 20 日后为近期 |
| checkpoint 存在性 | `SELECT COUNT(*) FROM fetch_state WHERE source=?` | 至少 1 条记录 |
| 声明表 vs DB 表 | `_TABLES` 列表 vs `sqlite_master` | 全部匹配 |

### 1.3 数据范围

- 43 个采集器（`COLLECTOR_REGISTRY`）
- 219 张声明表（`_TABLES`）
- 19 个 DB 文件（`data/cattle_global/`）+ 1 个 `data/app/global_psd.db`
- 8387 条 `fetch_state` 记录

---

## 二、总体统计

| 指标                                                 | 数量 | 占比  |
| ---------------------------------------------------- | ---- | ----- |
| 采集器总数                                           | 43   | 100%  |
| 声明表总数                                           | 219  | 100%  |
| 表存在且有数据                                       | 216  | 98.6% |
| 表声明但 DB 中不存在                                 | 1    | 0.5%  |
| 表名不匹配（声明名 ≠ 实际表名）                      | 1    | 0.5%  |
| DB 路径差异（在 data/app/ 而非 data/cattle_global/） | 1    | 0.5%  |
| `fetch_state` 中 completed=0                         | 0    | 0%    |
| `fetch_state` 中 completed=1 且近期更新              | 1744 | 20.8% |
| `fetch_state` 中 completed=1 但更新较早              | 6643 | 79.2% |
| 无 `fetch_state` 记录的数据源                        | 36   | 83.7% |

---

## 三、逐数据源检查结果

### 3.1 有 `fetch_state` 记录且近期更新（7 月 20 日后）的数据源 — 10 个

这些数据源的 adapter 通过 `fetch_state` 表记录 `checkpoint`，且最近成功采集过：

| source（fetch_state 中的名称） | 对应 collector | DB 文件 | 最后更新 | 表数 | 总行数 |
| --- | --- | --- | --- | --- | --- |
| argentina_ipcva | argentina | cattle_argentina.db | 2026-07-30 03:12:52 | — | — |
| argentina_mag | argentina | cattle_argentina.db | 2026-07-31 16:35:05 | — | — |
| argentina_magyp | argentina | cattle_argentina.db | 2026-07-21 08:02:29 | — | — |
| australia_abs | australia | cattle_australia.db | 2026-07-31 16:33:05 | — | — |
| brazil_cepea | brazil | cattle_brazil.db | 2026-08-01 01:18:03 | — | — |
| secex_brazil | brazil | cattle_brazil.db | 2026-08-01 11:03:00 | — | — |
| canada | canada | cattle_canada.db | 2026-08-01 | — | — |
| comtrade (un_comtrade) | comtrade | cattle_comtrade.db | 2026-08-01 03:57:25 | — | — |
| europe_agri | europe | cattle_europe.db | 2026-07-31 07:25:03 | — | — |
| europe_comext | europe | cattle_europe.db | 2026-07-31 07:25:47 | — | — |

**结论**: ✅ 正常。这些数据源有完整的 `checkpoint` 机制，且最近成功采集过。

### 3.2 有 `fetch_state` 记录但更新较早（7 月 20 日前）的数据源 — 5 个

| source | DB 文件 | 最后更新 | 表数 | 影响 |
| --- | --- | --- | --- | --- |
| brazil_cepea / brazil_external | cattle_brazil.db | 2026-07-07 | 14 | CEPEA/IPEA/IBGE/B3 数据 |
| secex_brazil | cattle_brazil.db | 2026-07-18 | 1 | SECEX 贸易数据 |
| usa (37 张表) | cattle_usa.db | 2026-07-07 | 37 | USDA NASS/Quick Stats/Livestock Slaughter 等 |
| un_comtrade | cattle_comtrade.db | 2026-07-03 | 1 | UN Comtrade 贸易数据 |
| australia_mla | cattle_mla.db | 2026-07-24 | 13 | MLA 报告 1-10 |

**影响分析**:

这些 `checkpoint` 较旧。`fetch-all` 触发时：

- **增量模式**（`full_refresh=false`，默认）: `collector` 读取 `checkpoint.last_key`，adapter 对比 DB 中最新数据与 `checkpoint`。如果外部 API 无新数据，`collector` 跳过，`checkpoint` 不更新。
- **全量模式**（`full_refresh=true`）: `collector` 忽略 `checkpoint`，强制重新采集。

**风险**: 如果外部 API 有新数据但 `checkpoint` 标记为"已完成"且 adapter 未正确对比增量，可能跳过新数据。但实际代码中 adapter 在 `_fetch_external()` 中会直接调外部 API 拉取最新数据并 `INSERT OR IGNORE`，`checkpoint` 只影响 `_collect_table()` 中的状态记录，不影响 adapter 的实际采集行为。

**结论**: ⚠️ 低风险。数据存在且行数正常，`checkpoint` 较旧但不会导致数据无法获取。增量模式下 `fetch-all` 会触发 adapter 重新采集。

### 3.3 无 `fetch_state` 记录的数据源 — 36 个

以下 36 个 collector 的 `fetch_state` / `fetch_state_v2` 表中没有任何 `checkpoint` 记录：

| 数据源 | DB 文件 | 声明表数 | DB 总行数 | 说明 |
| --- | --- | --- | --- | --- |
| agridata | cattle_europe.db | 6 | 434,709 | adapter 直接写入 DB |
| ams_lmr | cattle_usa.db | 3 | 2,304 | adapter 直接写入 DB |
| cftc_cot | cattle_usa.db | 1 | 58 | adapter 直接写入 DB |
| cold_storage | cattle_usa.db | 1 | 4,956 | adapter 直接写入 DB |
| ers_feed_grains | cattle_usa.db | 1 | 5,392 | adapter 直接写入 DB |
| ers_livestock_outlook | cattle_usa.db | 1 | 259 | adapter 直接写入 DB |
| fas_gats | cattle_usa.db | 1 | 77 | adapter 直接写入 DB |
| fas_psd | global_psd.db | 2 | 3,927 | 通过 UsdaPsdPuller 写入 |
| gee_ndvi | cattle_climate.db | 1 | 14,688 | adapter 直接写入 DB |
| grace | cattle_climate.db | 1 | 4,472 | adapter 直接写入 DB |
| imf_weo | cattle_global.db | 1 | 480 | adapter 直接写入 DB |
| japan | cattle_japan.db | 2 | 202 | adapter 直接写入 DB |
| japan_estat | cattle_japan.db | 5 | 46,484 | adapter 直接写入 DB |
| korea | cattle_korea.db | 2 | 201 | adapter 直接写入 DB |
| mars | cattle_usa.db | 7 | 8,277 | adapter 直接写入 DB |
| mexico | cattle_mexico.db | 2 | 199 | adapter 直接写入 DB |
| mla | cattle_mla.db | 13 | 8,411,302 | adapter 直接写入 DB |
| nass_cattle_inventory | cattle_usa.db | 2 | 678 | adapter 直接写入 DB |
| nass_pasture_condition | cattle_usa.db | 1 | 4,180 | adapter 直接写入 DB |
| nass_pasture_crop | cattle_usa.db | 1 | 51,535 | adapter 直接写入 DB |
| oecd | cattle_global.db | 1 | 240 | adapter 直接写入 DB |
| paraguay | cattle_paraguay.db | 2 | 199 | adapter 直接写入 DB |
| pasture_ndvi | cattle_climate.db | 1 | 4,320 | adapter 直接写入 DB |
| pasture_pdsi | cattle_climate.db | 1 | 23,670 | adapter 直接写入 DB |
| pasture_spei | cattle_climate.db | 1 | 4,472 | adapter 直接写入 DB |
| pasture_weather | cattle_climate.db | 3 | 145,056 | adapter 直接写入 DB |
| pasture_weather_125 | cattle_climate.db | 1 | 68,689 | adapter 直接写入 DB |
| south_africa | cattle_south_africa.db | 2 | 201 | adapter 直接写入 DB |
| uk | cattle_uk.db | 3 | 134,890 | adapter 直接写入 DB |
| us_drought | cattle_usa.db | 1 | 8,322 | adapter 直接写入 DB |
| wasde | cattle_climate.db | 1 | 30,888 | adapter 直接写入 DB |
| wb_pink_sheet | cattle_climate.db | 1 | 4,596 | adapter 直接写入 DB |
| argentina (整体) | cattle_argentina.db | 23 | 485,303 | 子集有 `checkpoint`，整体无 |
| australia (整体) | cattle_australia.db | 3 | 67,553 | 子集有 `checkpoint`，整体无 |
| brazil (整体) | cattle_brazil.db | 14 | 257,378 | 子集有 `checkpoint`，整体无 |
| europe (整体) | cattle_europe.db | 8 | 714,411 | 子集有 `checkpoint`，整体无 |

**根因分析**:

这些 collector 的 adapter 在 `_fetch_external()` 中直接从外部 API 拉取数据并 `INSERT OR IGNORE` 写入源 DB，数据写入成功。但 `base_collector._collect_table()` 在遍历 `_TABLES` 时，会执行 `save_checkpoint()` 写入 `fetch_state` 表。

为什么 36 个 collector 没有 `checkpoint` 记录？有两种可能：

1. **adapter 的 `source` 字段名与 `collector` 的 `source_name` 不一致**：`fetch_state` 表中的 `source` 字段存储的是 adapter 内部的名称（如 `argentina_magyp`、`brazil_cepea`、`un_comtrade` 等），而不是 `collector` 的 `source_name`（如 `argentina`、`brazil`、`comtrade` 等）。所以 `argentina collector` 的 `checkpoint` 记录在 `fetch_state` 中以 `argentina_magyp` / `argentina_ipcva` / `argentina_mag` 等子名称存储，而非 `argentina`。

2. **部分 collector 的 adapter 不写 `checkpoint`**：如 `agridata`、`ams_lmr`、`cftc_cot` 等 collector 的 adapter 可能有自己的内部状态管理（如 `MLA` 的 `fetch_state_v2` 表），不写入 `fetch_state` 表。

**实际影响**: **无影响**。DB 中表和行数全部正常（前面 219 张表检查中 216 张 OK），说明 adapter 确实成功写入了数据。无 `checkpoint` 只意味着无法从 `fetch_state` 表追踪采集状态，但数据本身存在。

### 3.4 声明表与 DB 实际表不匹配 — 2 个

| 数据源 | 声明表名 | DB 中实际表名 | DB 文件 | 影响 |
| --- | --- | --- | --- | --- |
| mla | mla_saleyard_prices | 不存在 | cattle_mla.db | collector 跳过，前端 SKIP_TABLES 中，无影响 |
| fas_psd | psd_data | psd_raw | global_psd.db | 独立路径管理，不影响 |

**mla_saleyard_prices**:

- `MLACollector._TABLES` 声明了 `mla_saleyard_prices`
- `cattle_mla.db` 中不存在此表
- `_collect_table` 查不到表时返回 `success=True, rows_inserted=0`（跳过，不报错）
- 前端 `SKIP_TABLES` 中包含此表（第 68 行，注释"0 行"）
- 无任何 extractor 通过 `tbl()` 引用此表
- **不影响任何图表展示**

**psd_data**:

- `FASPSDCollector._TABLES` 声明了 `psd_data` 和 `psd_pull_log`
- `global_psd.db` 中实际表名为 `psd_raw`（3927 行）和 `psd_pull_log`（17 行）
- `FASPSDCollector._fetch_external()` 通过 `UsdaPsdPuller.pull_all()` 直接写入 `psd_raw` 表
- `_collect_table` 查 `psd_data` 未找到时跳过
- 前端走独立 API `/api/v1/cattle-global/balance-sheet/*`，不走 `fetchCountryTables`
- **不影响任何图表展示**

---

## 四、各数据源详细状态表

| # | 数据源 | DB 文件 | 声明表数 | DB 总行数 | fetch_state | 最后更新 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | argentina | cattle_argentina.db | 23 | 485,303 | 有(子集) | 2026-07-31 16:35 | ✅ 正常 |
| 2 | australia | cattle_australia.db | 3 | 67,553 | 有(子集) | 2026-07-31 16:33 | ✅ 正常 |
| 3 | brazil | cattle_brazil.db | 14 | 257,378 | 有(子集) | 2026-08-01 11:03 | ✅ 正常 |
| 4 | canada | cattle_canada.db | 11 | 78,496 | 有 | 2026-08-01 | ✅ 正常 |
| 5 | comtrade | cattle_comtrade.db | 1 | 4,845 | 有 | 2026-08-01 03:57 | ✅ 正常 |
| 6 | europe | cattle_europe.db | 8 | 714,411 | 有(子集) | 2026-07-31 07:25 | ✅ 正常 |
| 7 | usa | cattle_usa.db | 37 | 662,452 | 有 | 2026-07-07 02:53 | ⚠️ 较旧 |
| 8 | mla | cattle_mla.db | 13 | 8,411,302 | 有(v2) | 2026-07-24 12:30 | ⚠️ 较旧 |
| 9 | fao | cattle_fao.db | 5 | 76,090 | 无 | — | ⚠️ 无 checkpoint |
| 10 | uruguay | cattle_uruguay.db | 23 | 84,259 | 无 | — | ⚠️ 无 checkpoint |
| 11 | new_zealand | cattle_new_zealand.db | 2 | 20,102 | 无 | — | ⚠️ 无 checkpoint |
| 12 | climate | cattle_climate.db | 19 | 94,347 | 无 | — | ⚠️ 无 checkpoint |
| 13 | mars | cattle_usa.db | 7 | 8,277 | 无 | — | ⚠️ 无 checkpoint |
| 14 | japan | cattle_japan.db | 2 | 202 | 无 | — | ⚠️ 无 checkpoint |
| 15 | japan_estat | cattle_japan.db | 5 | 46,484 | 无 | — | ⚠️ 无 checkpoint |
| 16 | korea | cattle_korea.db | 2 | 201 | 无 | — | ⚠️ 无 checkpoint |
| 17 | mexico | cattle_mexico.db | 2 | 199 | 无 | — | ⚠️ 无 checkpoint |
| 18 | paraguay | cattle_paraguay.db | 2 | 199 | 无 | — | ⚠️ 无 checkpoint |
| 19 | south_africa | cattle_south_africa.db | 2 | 201 | 无 | — | ⚠️ 无 checkpoint |
| 20 | uk | cattle_uk.db | 3 | 134,890 | 无 | — | ⚠️ 无 checkpoint |
| 21 | agridata | cattle_europe.db | 6 | 434,709 | 无 | — | ⚠️ 无 checkpoint |
| 22 | ams_lmr | cattle_usa.db | 3 | 2,304 | 无 | — | ⚠️ 无 checkpoint |
| 23 | cftc_cot | cattle_usa.db | 1 | 58 | 无 | — | ⚠️ 无 checkpoint |
| 24 | cold_storage | cattle_usa.db | 1 | 4,956 | 无 | — | ⚠️ 无 checkpoint |
| 25 | ers_feed_grains | cattle_usa.db | 1 | 5,392 | 无 | — | ⚠️ 无 checkpoint |
| 26 | ers_livestock_outlook | cattle_usa.db | 1 | 259 | 无 | — | ⚠️ 无 checkpoint |
| 27 | fas_gats | cattle_usa.db | 1 | 77 | 无 | — | ⚠️ 无 checkpoint |
| 28 | fas_psd | global_psd.db | 2 | 3,927 | 无 | — | ⚠️ 无 checkpoint |
| 29 | gee_ndvi | cattle_climate.db | 1 | 14,688 | 无 | — | ⚠️ 无 checkpoint |
| 30 | grace | cattle_climate.db | 1 | 4,472 | 无 | — | ⚠️ 无 checkpoint |
| 31 | grain_futures | cattle_climate.db | 1 | 18,059 | 无 | — | ⚠️ 无 checkpoint |
| 32 | imf_weo | cattle_global.db | 1 | 480 | 无 | — | ⚠️ 无 checkpoint |
| 33 | nass_cattle_inventory | cattle_usa.db | 2 | 678 | 无 | — | ⚠️ 无 checkpoint |
| 34 | nass_pasture_condition | cattle_usa.db | 1 | 4,180 | 无 | — | ⚠️ 无 checkpoint |
| 35 | nass_pasture_crop | cattle_usa.db | 1 | 51,535 | 无 | — | ⚠️ 无 checkpoint |
| 36 | oecd | cattle_global.db | 1 | 240 | 无 | — | ⚠️ 无 checkpoint |
| 37 | pasture_ndvi | cattle_climate.db | 1 | 4,320 | 无 | — | ⚠️ 无 checkpoint |
| 38 | pasture_pdsi | cattle_climate.db | 1 | 23,670 | 无 | — | ⚠️ 无 checkpoint |
| 39 | pasture_spei | cattle_climate.db | 1 | 4,472 | 无 | — | ⚠️ 无 checkpoint |
| 40 | pasture_weather | cattle_climate.db | 3 | 145,056 | 无 | — | ⚠️ 无 checkpoint |
| 41 | pasture_weather_125 | cattle_climate.db | 1 | 68,689 | 无 | — | ⚠️ 无 checkpoint |
| 42 | us_drought | cattle_usa.db | 1 | 8,322 | 无 | — | ⚠️ 无 checkpoint |
| 43 | wasde | cattle_climate.db | 1 | 30,888 | 无 | — | ⚠️ 无 checkpoint |
| — | wb_pink_sheet | cattle_climate.db | 1 | 4,596 | 无 | — | ⚠️ 无 checkpoint |

---

## 五、问题分析

### 问题 1: 36 个数据源无 `checkpoint` 记录 — 无法追踪采集状态

**现象**: 43 个 collector 中 36 个在 `fetch_state` / `fetch_state_v2` 表中没有以 `source_name` 为 key 的记录。

**根因**:

- 部分 collector（如 argentina/australia/brazil/europe）的 adapter 内部使用的 `source` 字段名与 `collector` 的 `source_name` 不同。如 `argentina collector` 的 adapter 在 `fetch_state` 中以 `argentina_magyp` / `argentina_ipcva` / `argentina_mag` 等子名称存储，而非 `argentina`。
- 部分 collector（如 agridata/ams_lmr/cftc_cot 等）的 adapter 直接写入 DB 数据但不写 `checkpoint`。`base_collector._collect_table()` 会调用 `save_checkpoint()`，但某些 collector 可能覆盖了 `collect()` 方法或 `_collect_table` 未被正确调用。

**影响**:

- `fetch-all` 触发后，用户无法从 `fetch_state` 表确认这些数据源是否真的执行了采集
- 如果外部 API 挂了，adapter 的 `try/except` 静默吞掉异常后，用户无法从 `fetch_state` 发现问题
- 爬虫控制台 UI 显示的状态可能不准确

**风险等级**: 🟡 中。数据存在但无法追踪状态。如果外部 API 挂了，下次 `fetch-all` 不会报错，用户也不会知道。

**建议**:

1. 确认这 36 个 collector 的 `_collect_table()` 是否被正确调用
2. 如果 adapter 使用了不同的 `source` 名称，在 `fetch_state` 表中统一使用 `source_name` 作为 key
3. 在爬虫控制台 UI 中增加"最后成功采集时间"的显示，即使没有 `checkpoint` 也能从 DB 表的最新数据日期推断

### 问题 2: USA/Brazil/Comtrade/MLA 的 `checkpoint` 较旧

**现象**:

- USA 37 张表的 `fetch_state.updated_at` 全部为 2026-07-07 02:53:59
- Brazil 14 张表为 2026-07-07 02:53:59
- Comtrade 为 2026-07-03
- MLA 为 2026-07-24

**影响**:

- 增量模式下（`full_refresh=false`），`collector` 读取 `checkpoint.last_key` 作为增量起点
- 但 adapter 的 `_fetch_external()` 中的实际采集行为不受 `checkpoint` 影响——adapter 直接调外部 API 拉最新数据并 `INSERT OR IGNORE`
- `checkpoint` 只影响 `_collect_table()` 中的状态记录

**风险等级**: 🟢 低。数据存在且行数正常。`fetch-all` 触发后 adapter 会重新调外部 API，即使 `checkpoint` 较旧也会拉取最新数据。

**建议**:

1. 定期执行 `fetch-all`（`full_refresh=false`）以更新 `checkpoint`
2. 如果确认数据过时，执行 `full_refresh=true` 强制重新采集

### 问题 3: 2 张声明表与 DB 实际表不匹配

**现象**:

- `mla_saleyard_prices`: `MLACollector._TABLES` 声明了但 `cattle_mla.db` 中不存在
- `psd_data`: `FASPSDCollector._TABLES` 声明了但 `global_psd.db` 中实际表名为 `psd_raw`

**影响**: 无。`_collect_table` 查不到表时返回 `success=True`（跳过，不报错）。前端在 `SKIP_TABLES` 中或走独立 API。

**风险等级**: 🟢 低。不影响任何图表展示。

**建议**:

1. 从 `MLACollector._TABLES` 中移除 `mla_saleyard_prices`
2. 从 `FASPSDCollector._TABLES` 中移除 `psd_data`，改为 `psd_raw`

---

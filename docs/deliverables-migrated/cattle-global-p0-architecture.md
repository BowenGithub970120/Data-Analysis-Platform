# Cattle-Global P0 数据增强 — 架构设计文档

> **版本**：v1.0 **日期**：2026-07-17 **基于**：`deliverables/cattle-global-enhancement-plan.md` + 现有架构探索报告 **范围**：P0 阶段 7 个项目（供给端根基）

---

## 0. 执行摘要

P0 7 个项目按"后端先就绪 → 后端新建 → 前端激活"分三批：

| 批次        | 项目     | 后端工作                       | 前端工作                   |
| ----------- | -------- | ------------------------------ | -------------------------- |
| **Batch A** | P0-4/5/7 | 零（已有 adapter+collector）   | 激活前端 + 新建子页        |
| **Batch B** | P0-3     | 补齐 collector（adapter 已有） | Global Tab 新建 WASDE 子页 |
| **Batch C** | P0-1/2/6 | 新建 adapter+collector         | Climate/Pasture Tab 升级   |

**核心设计原则**：

- 所有前端组件 ≤ 250 行，图表逻辑抽 composable，数据处理抽 utils
- 后端 adapter 函数式模式（`async def fetch_xxx(source_db_path) -> dict`），collector 继承 BaseCollector
- DDD 分层铁律：api → application(Handler) → infrastructure(Collector/Adapter)
- 不新建 Tab，只在现有 Tab 内增加子页/子区块

---

## 1. 系统架构图

```
┌─────────────────────────────────────────────────────────────────────┐
│                          前端 (Vue 3 + Pinia + ECharts)              │
│                                                                     │
│  Climate Tab           Pasture Tab         USA Tab       Global Tab │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌─────────┐ │
│  │牧场健康仪表盘│  │ 牧场气象125点 │  │ 期货市场子页 │  │ WASDE   │ │
│  │(NDVI+GRACE+  │  │ 交互式地图   │  │ (K线+价差)   │  │ 供需    │ │
│  │ PDSI+SPEI)   │  │ +点位详情    │  │ 饲料/畜牧    │  │ 预期差  │ │
│  │ 地下水子页   │  │              │  │ 牧草/干旱    │  │         │ │
│  └──────────────┘  └──────────────┘  └──────────────┘  └─────────┘ │
│                                                                     │
│  composables/                          utils/                       │
│  ┌──────────────────────┐  ┌──────────────────────────────┐        │
│  │ usePastureHealth.ts  │  │ cattle-global/               │        │
│  │ useGeeNdvi.ts        │  │   chartOptions.ts            │        │
│  │ useGraceWater.ts     │  │   wasdeData.ts               │        │
│  │ useFuturesCharts.ts  │  │   pastureMapData.ts          │        │
│  │ useWeatherMap.ts     │  │   futuresFormatter.ts        │        │
│  └──────────────────────┘  └──────────────────────────────┘        │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      API Layer (FastAPI Router)                      │
│                                                                     │
│  /api/v1/cattle-global/data/                                        │
│    ├── /gee_ndvi/{region}        → GeeNdviHandler                   │
│    ├── /grace/{region}           → GraceHandler                     │
│    ├── /pasture_weather/detail   → PastureWeatherHandler            │
│    ├── /wasde/{commodity}        → WasdeHandler                     │
│    ├── /futures/{symbol}         → FuturesHandler (已有)            │
│    ├── /nass_pasture/{state}     → NassPastureHandler               │
│    └── /ers_feed/{metric}        → ErsFeedHandler (已有)            │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    Application Layer (Handler)                       │
│                                                                     │
│  handlers/                                                          │
│    ├── gee_ndvi_handler.py        (新建)                            │
│    ├── grace_handler.py           (新建)                            │
│    ├── wasde_handler.py           (新建)                            │
│    ├── futures_handler.py         (已有 — 增强)                     │
│    ├── pasture_weather_handler.py (已有 — 增强)                     │
│    ├── nass_pasture_handler.py    (新建)                            │
│    └── ers_feed_handler.py        (已有)                            │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                 Infrastructure Layer (Collector + Adapter)           │
│                                                                     │
│  collectors/                    adapters/                           │
│    ├── gee_ndvi_collector.py    ├── pasture_gee_ndvi.py  (新建)     │
│    ├── grace_collector.py       ├── grace_adapter.py     (新建)     │
│    ├── wasde_collector.py       ├── pasture_weather_adapter.py(升级)│
│    ├── grain_futures_collector  ├── grain_futures_adapter.py(已有)  │
│    ├── nass_pasture_collector   ├── nass_pasture_crop_adapter(已有) │
│    ├── ers_feed_collector       ├── us_drought_monitor_adapter(已有)│
│    └── pasture_weather_collector├── usda_wasde.py         (已有)    │
│                                 └── ers_feed_grains_adapter(已有)   │
│                                 └── ers_livestock_outlook_adapter(已有)
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                           Databases (SQLite)                         │
│                                                                     │
│  cattle_climate.db                    cattle_usa.db                 │
│    ├── gee_ndvi (新建)                  ├── grain_futures (已有)    │
│    ├── grace_tws (新建)                 ├── cftc_cot (已有)         │
│    ├── pasture_weather_125 (新建)       ├── nass_pasture_crop (已有)│
│    ├── pasture_weather_daily (已有)     ├── us_drought_monitor (已有)│
│    ├── pasture_weather_monthly (已有)   ├── ers_feed_grains (已有)  │
│    ├── pasture_spei (已有)             ├── ers_livestock_outlook    │
│    ├── pasture_pdsi (已有)             └── nass_cold_storage (已有) │
│    ├── pasture_ndvi (已有)                                          │
│    └── wasde (新建)                   cattle_global.db              │
│                                          └── wasde (备选)           │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2. 数据流图

```
                            ┌─────────────┐
                            │  External   │
                            │  API/File   │
                            └──────┬──────┘
                                   │
                    ┌──────────────┼──────────────┐
                    │              │              │
                    ▼              ▼              ▼
            ┌──────────┐  ┌──────────┐  ┌──────────────┐
            │  GEE API │  │ Open-    │  │ USDA WASDE   │
            │  MODIS   │  │ Meteo    │  │ (CSV/PDF)    │
            └────┬─────┘  └────┬─────┘  └──────┬───────┘
                 │             │               │
                 ▼             ▼               ▼
        ┌────────────┐ ┌────────────┐ ┌────────────┐
        │gee_ndvi    │ │pasture_    │ │usda_wasde  │
        │adapter.py  │ │weather     │ │.py (已有)  │
        │(新建)      │ │adapter.py  │ │            │
        │            │ │(升级)      │ │            │
        └─────┬──────┘ └─────┬──────┘ └─────┬──────┘
              │              │              │
    ┌─────────┼──────────────┼──────────────┼─────────┐
    │         ▼              ▼              ▼         │
    │  ┌──────────────────────────────────────────┐  │
    │  │         BaseCollector.collect()           │  │
    │  │  _fetch_external() → _collect_table()    │  │
    │  │  → _clean_source_table() → checkpoint    │  │
    │  └──────────────────────────────────────────┘  │
    │         │              │              │         │
    │         ▼              ▼              ▼         │
    │  ┌──────────────────────────────────────────┐  │
    │  │           Source SQLite DBs               │  │
    │  │  cattle_climate.db / cattle_usa.db        │  │
    │  └──────────────────────────────────────────┘  │
    └───────────────────────────────────────────────┘
              │              │              │
              ▼              ▼              ▼
    ┌──────────────────────────────────────────────┐
    │              Handler (Query)                  │
    │   sqlite3 直连 → dict → ApiResponse[T]       │
    └──────────────────────────────────────────────┘
              │
              ▼
    ┌──────────────────────────────────────────────┐
    │              Frontend (Vue)                   │
    │   API call → Store/Pinia → composable → 图表  │
    └──────────────────────────────────────────────┘
```

---

## 3. 逐项设计

---

### 3.1 P0-4: 谷物/活畜期货前端激活（Batch A — 零后端）

**后端状态**：✅ 全部就绪

- `grain_futures_adapter.py` — 11 品种（ZC/ZS/ZM/ZL/ZW/KE/ZO/LE/GF/HE/DC），yfinance → `cattle_climate.db/grain_futures`
- `grain_futures_collector.py` — COLLECTOR_REGISTRY 已注册
- `futures_handler.py` — 已有 Handler
- API: `GET /api/v1/cattle-global/data/grain_futures/grain_futures`

**前端工作**：

| 文件 | 类型 | 行数上限 | 说明 |
| --- | --- | --- | --- |
| `src/views/.../us/FuturesSection.vue` | 新建 | 200 | USA Tab "期货市场"子页入口 |
| `src/views/.../us/FuturesKlineChart.vue` | 新建 | 150 | K线图（ECharts candlestick） |
| `src/views/.../us/FuturesSpreadChart.vue` | 新建 | 120 | 价差分析图（活牛-育肥牛/玉米-豆粕） |
| `src/views/.../composables/useFuturesCharts.ts` | 新建 | 250 | K线+价差+持仓量图表逻辑 |
| `src/utils/cattle-global/futuresFormatter.ts` | 新建 | 100 | 期货数据格式化（OHLC→ECharts candlestick） |
| `src/store/modules/cattle-global.ts` | 修改 | +20行 | 新增 futuresData state |
| `src/views/.../USADashboard.vue` | 修改 | +10行 | 注册 FuturesSection |

---

### 3.2 P0-5: NASS牧草 + 干旱DM前端激活（Batch A — 零后端）

**后端状态**：✅ 全部就绪

- `nass_pasture_crop_adapter.py` → `cattle_climate.db/nass_crop_progress`
- `us_drought_monitor_adapter.py` → `cattle_usa.db/us_drought_monitor`

**前端工作**：

| 文件 | 类型 | 行数上限 | 说明 |
| --- | --- | --- | --- |
| `src/views/.../us/NassPastureSection.vue` | 新建 | 180 | NASS牧草评级 + 种植进度 |
| `src/views/.../us/DroughtMonitorSection.vue` | 新建 | 200 | 美国干旱监测（D0-D4面积堆叠+地图） |
| `src/views/.../composables/useNassCropData.ts` | 已有 | 增强 | 补充牧草评级图表逻辑 |
| `src/views/.../composables/useDroughtData.ts` | 新建 | 200 | 干旱数据图表逻辑 |
| `src/views/.../USADashboard.vue` | 修改 | +10行 | 注册两个新Section |

---

### 3.3 P0-7: ERS饲料+畜牧前端激活（Batch A — 零后端）

**后端状态**：✅ 全部就绪

- `ers_feed_grains_adapter.py` → `cattle_usa.db/ers_feed_grains` (5,392行)
- `ers_livestock_outlook_adapter.py` → `cattle_usa.db/ers_livestock_outlook` (259行)
- `ers_feed_grains_handler.py` 已有

**前端工作**：

| 文件 | 类型 | 行数上限 | 说明 |
| --- | --- | --- | --- |
| `src/views/.../us/ErsFeedGrainsSection.vue` | 新建 | 200 | 饲料谷物供需（玉米/高粱/大麦/燕麦） |
| `src/views/.../us/ErsLivestockSection.vue` | 新建 | 150 | 畜牧展望预测 |
| `src/views/.../composables/useErsFeedData.ts` | 新建 | 180 | 饲料数据图表逻辑 |
| `src/views/.../USADashboard.vue` | 修改 | +10行 | 注册两个新Section |

---

### 3.4 P0-3: USDA WASDE 月度供需报告（Batch B — 补齐Collector）

**后端状态**：⚠️ adapter 已有 (`usda_wasde.py`)，缺 collector

**后端新建文件**：

| 文件 | 行数上限 | 说明 |
| --- | --- | --- |
| `infrastructure/collectors/wasde_collector.py` | 60 | `source_name="wasde"`, `_TABLES=["wasde_beef","wasde_corn","wasde_soybean","wasde_wheat"]` |
| `application/handlers/wasde_handler.py` | 120 | `get_wasde_data()`, `get_wasde_stock_to_use()` 查询 |
| `api/wasde.py` | 60 | `GET /data/wasde/{commodity}`, `GET /data/wasde/stock-to-use` |

**修改文件**：

| 文件 | 改动 | 说明 |
| --- | --- | --- |
| `api/router.py` | +3行 | `router.include_router(wasde_router, prefix="/wasde")` |
| `infrastructure/collectors/__init__.py` | +1行 | 注册 `wasde` 到 COLLECTOR_REGISTRY |
| `domain/services.py` | +1行 | ALL_SOURCES 加 `"wasde"` |

**前端新建文件**：

| 文件                                          | 类型 | 行数上限 | 说明                           |
| --------------------------------------------- | ---- | -------- | ------------------------------ |
| `src/views/.../global/WasdeSection.vue`       | 新建 | 220      | WASDE 供需平衡表 + 库存消费比  |
| `src/views/.../global/WasdeSurpriseChart.vue` | 新建 | 180      | WASDE 预期差分析（发布日标注） |
| `src/views/.../composables/useWasdeData.ts`   | 新建 | 200      | WASDE 数据处理 + 预期差计算    |
| `src/utils/cattle-global/wasdeData.ts`        | 新建 | 150      | WASDE CSV 字段映射 + 单位转换  |
| `src/views/.../GlobalDashboard.vue`           | 修改 | +15行    | 注册 WasdeSection              |

---

### 3.5 P0-1: GEE NDVI/EVI 真实植被指数（Batch C — 全新建设）

**数据源**：Google Earth Engine MODIS MOD13Q1 (250m, 16天) **获取方式**：`earthengine-api` Python 库，或直接下载 GeoTIFF **写入DB**：`cattle_climate.db / gee_ndvi`

**后端新建文件**：

| 文件 | 行数上限 | 说明 |
| --- | --- | --- |
| `infrastructure/adapters/pasture_gee_ndvi.py` | 150 | `fetch_gee_ndvi(source_db_path)` — 下载 MODIS NDVI/EVI，8牧区 + 125点 |
| `infrastructure/collectors/gee_ndvi_collector.py` | 40 | `source_name="gee_ndvi"`, `_TABLES=["gee_ndvi"]` |
| `application/handlers/gee_ndvi_handler.py` | 100 | `get_ndvi_series()`, `get_ndvi_anomaly()` |
| `api/gee_ndvi.py` | 50 | `GET /data/gee_ndvi/{region}` |

**修改文件**：

| 文件                                    | 改动 | 说明                                            |
| --------------------------------------- | ---- | ----------------------------------------------- |
| `api/router.py`                         | +3行 | 注册 gee_ndvi_router                            |
| `infrastructure/collectors/__init__.py` | +1行 | 注册 collector                                  |
| `domain/services.py`                    | +1行 | ALL_SOURCES                                     |
| `settings.DB_PATHS`                     | +1行 | `"gee_ndvi": "database/data/cattle_climate.db"` |

**前端新建文件**：

| 文件 | 类型 | 行数上限 | 说明 |
| --- | --- | --- | --- |
| `src/views/.../climate/PastureHealthDashboard.vue` | 新建 | 250 | 牧场健康仪表盘入口 |
| `src/views/.../climate/NdviMapChart.vue` | 新建 | 200 | NDVI 地图热力图 |
| `src/views/.../climate/NdviTrendChart.vue` | 新建 | 150 | NDVI 时序 + 距平 |
| `src/views/.../composables/useGeeNdvi.ts` | 新建 | 200 | NDVI 数据处理 + 地图数据转换 |
| `src/utils/cattle-global/ndviColorScale.ts` | 新建 | 60 | NDVI 颜色映射 (0→棕色, 0.5→黄色, 1→绿色) |
| `src/views/.../ClimateDashboard.vue` | 修改 | +10行 | 注册牧场健康子页 |

**关键技术点**：

- GEE API 有配额限制（免费层级 3,000 请求/天），需做本地缓存
- 125 个牧区点的 MODIS 数据量约 125点 × 16天 × 20年 ≈ 57,000 条记录
- adapter 需实现增量采集（只拉最新 16 天数据）

---

### 3.6 P0-2: 牧场气象 8→125点 + 15分钟预报（Batch C — 升级）

**数据源**：Open-Meteo Forecast API（免费，16天预报 + 历史） **获取方式**：HTTP API → JSON **写入DB**：`cattle_climate.db / pasture_weather_125_daily`, `pasture_weather_125_hourly`

**125点定义**：从 8 个牧区中心点扩展到 125 个关键牧场点位，覆盖：

- 巴西：25 点（Cerrado + Pantanal + 南部草原）
- 阿根廷：20 点（Pampas + Chaco + Patagonia）
- 澳大利亚：25 点（QLD + NSW + VIC + WA）
- 美国：25 点（Central Plains + Corn Belt + Southeast）
- 乌拉圭/巴拉圭：10 点
- 欧洲：10 点（法国 + 爱尔兰 + 德国）
- 新西兰：10 点

**后端新建文件**：

| 文件 | 行数上限 | 说明 |
| --- | --- | --- |
| `infrastructure/adapters/pasture_weather_125.py` | 250 | 125 点坐标定义 + 批量 API 调用 + THI 计算 |
| `infrastructure/collectors/pasture_weather_125_collector.py` | 50 | `source_name="pasture_weather_125"` |

**修改文件**：

| 文件 | 改动 | 说明 |
| --- | --- | --- |
| `infrastructure/adapters/pasture_weather_adapter.py` | 保持不变 | 保留旧版 8 点适配器（向后兼容） |
| `infrastructure/collectors/__init__.py` | +1行 | 注册新 collector |
| `domain/services.py` | +1行 | ALL_SOURCES |
| `settings.DB_PATHS` | +1行 | DB 路径 |

**前端新建文件**：

| 文件 | 类型 | 行数上限 | 说明 |
| --- | --- | --- | --- |
| `src/views/.../pasture/PastureWeatherMap.vue` | 新建 | 250 | 交互式地图（ECharts scatter + GeoJSON） |
| `src/views/.../pasture/WeatherPointDetail.vue` | 新建 | 180 | 单点气象详情卡片 |
| `src/views/.../composables/useWeatherMap.ts` | 新建 | 220 | 地图数据处理 + 点位交互逻辑 |
| `src/utils/cattle-global/pastureMapData.ts` | 新建 | 150 | 125点坐标 → ECharts geo 数据 |
| `src/views/.../PastureDashboard.vue` | 修改 | +15行 | 集成新组件 |

---

### 3.7 P0-6: NASA GRACE 地下水储量（Batch C — 全新建设）

**数据源**：NASA GRACE Tellus / JPL Mascon (月频, 2002至今) **获取方式**：NetCDF 下载 → xarray/h5py 解析 **写入DB**：`cattle_climate.db / grace_tws`

**后端新建文件**：

| 文件 | 行数上限 | 说明 |
| --- | --- | --- |
| `infrastructure/adapters/grace_adapter.py` | 120 | `fetch_grace_tws(source_db_path)` — 下载 NetCDF，解析 TWS 异常，8牧区提取 |
| `infrastructure/collectors/grace_collector.py` | 40 | `source_name="grace"`, `_TABLES=["grace_tws"]` |
| `application/handlers/grace_handler.py` | 80 | `get_tws_series()`, `get_tws_anomaly()` |
| `api/grace.py` | 50 | `GET /data/grace/{region}` |

**修改文件**：

| 文件                                    | 改动 | 说明              |
| --------------------------------------- | ---- | ----------------- |
| `api/router.py`                         | +3行 | 注册 grace_router |
| `infrastructure/collectors/__init__.py` | +1行 | 注册 collector    |
| `domain/services.py`                    | +1行 | ALL_SOURCES       |

**前端新建文件**：

| 文件                                               | 类型 | 行数上限 | 说明                     |
| -------------------------------------------------- | ---- | -------- | ------------------------ |
| `src/views/.../climate/GraceWaterSection.vue`      | 新建 | 200      | 地下水时序 + 地图热力图  |
| `src/views/.../climate/PastureHealthDashboard.vue` | 增强 | 见 P0-1  | 牧场健康仪表盘集成 GRACE |
| `src/views/.../composables/useGraceWater.ts`       | 新建 | 150      | 地下水数据处理           |
| `src/views/.../ClimateDashboard.vue`               | 修改 | +5行     | 注册地下水子页           |

**关键技术点**：

- GRACE NetCDF 文件约 50MB/月，需下载后本地缓存
- 数据是 0.5°×0.5° 网格，需要按牧区边界提取均值
- TWS (Terrestrial Water Storage) 异常值单位为 cm 等效水柱高

---

## 4. 前端组件树（防巨石设计）

```
src/views/market-analysis/cattle-global/
├── index.vue (267行) [不变]
│
├── USADashboard.vue (48行→~70行) [修改]
│   ├── 🆕 FuturesSection.vue (200行)
│   │   ├── FuturesKlineChart.vue (150行)
│   │   └── FuturesSpreadChart.vue (120行)
│   ├── 🆕 NassPastureSection.vue (180行)
│   ├── 🆕 DroughtMonitorSection.vue (200行)
│   ├── 🆕 ErsFeedGrainsSection.vue (200行)
│   └── 🆕 ErsLivestockSection.vue (150行)
│
├── ClimateDashboard.vue (186行→~210行) [修改]
│   ├── 🆕 PastureHealthDashboard.vue (250行)
│   │   ├── NdviMapChart.vue (200行)
│   │   ├── NdviTrendChart.vue (150行)
│   │   └── GraceWaterSection.vue (200行)
│   └── (现有 climate/ 子组件保持不变)
│
├── PastureDashboard.vue (104行→~130行) [修改]
│   └── 🆕 PastureWeatherMap.vue (250行)
│       └── WeatherPointDetail.vue (180行)
│
├── GlobalDashboard.vue (126行→~150行) [修改]
│   └── 🆕 WasdeSection.vue (220行)
│       └── WasdeSurpriseChart.vue (180行)
│
├── composables/
│   ├── useFuturesCharts.ts      (250行) [新建]
│   ├── useGeeNdvi.ts            (200行) [新建]
│   ├── useGraceWater.ts         (150行) [新建]
│   ├── useWeatherMap.ts         (220行) [新建]
│   ├── useWasdeData.ts          (200行) [新建]
│   ├── useDroughtData.ts        (200行) [新建]
│   ├── useErsFeedData.ts        (180行) [新建]
│   ├── useNassCropData.ts       (已有) [增强]
│   └── ... (现有 composables 不变)
│
└── utils/cattle-global/
    ├── futuresFormatter.ts      (100行) [新建]
    ├── ndviColorScale.ts        (60行)  [新建]
    ├── pastureMapData.ts        (150行) [新建]
    ├── wasdeData.ts             (150行) [新建]
    └── color-sanitize.ts        (已有)  [不变]
```

**组件行数约束**：所有新建组件 ≤ 250 行，composables ≤ 250 行，utils ≤ 150 行。

---

## 5. 依赖包清单

```bash
# Python (新增)
pip install earthengine-api    # GEE NDVI (P0-1)
pip install xarray h5py netCDF4  # GRACE NetCDF 解析 (P0-6)
pip install aiohttp            # 已有
pip install pandas             # 已有
pip install yfinance           # 已有

# 前端 (新增)
npm install echarts            # 已有
npm install @vueuse/core       # 已有 (useFetch 等)
npm install dayjs              # 已有

# 无需新增前端包 — ECharts geo/map 组件已包含在 echarts 中
```

---

## 6. 共享知识（跨文件约定）

### 6.1 后端约定

1. **Adapter 签名**：所有 adapter 函数遵循 `async def fetch_xxx(source_db_path: str) -> dict`
2. **Collector 模式**：`source_name` 字符串 → `_TABLES` 列表 → `_fetch_external()` 调用 adapter
3. **Handler 模式**：sqlite3 直连 `source_db_path`，返回 `dict[str, Any]`
4. **ApiResponse 包装**：所有 API 端点返回 `ApiResponse[dict[str, Any]]`
5. **DB 路径**：通过 `settings.DB_PATHS[source_name]` 获取，不在 adapter 中硬编码
6. **COLLECTOR_REGISTRY**：在 `infrastructure/collectors/__init__.py` 中注册

### 6.2 前端约定

1. **Composable 模式**：`useXxx.ts` 导出 `{ chartOption, loading, error, refresh }`
2. **图表初始化**：ECharts init 前检查 DOM 尺寸 `el.clientWidth > 0 && el.clientHeight > 0`
3. **ResizeObserver**：每个图表组件挂载后注册 ResizeObserver
4. **数据获取**：通过 Pinia store action，不在组件内直接调 API
5. **类型安全**：所有 composable 返回值用 TypeScript 接口定义
6. **颜色令牌**：使用 `--art-*` CSS 变量，不硬编码色值
7. **涨跌色**：红涨绿跌，`--art-error` / `--art-success`

### 6.3 数据格式约定

| 数据项   | 时间列            | 数值列                         | 特殊处理         |
| -------- | ----------------- | ------------------------------ | ---------------- |
| GEE NDVI | date (YYYY-MM-DD) | ndvi, evi                      | 16天周期，需插值 |
| GRACE    | date (YYYY-MM-01) | tws_anomaly_cm                 | 月频，无插值     |
| WASDE    | report_date       | 多个供需字段                   | 发布日标注       |
| 期货     | date              | open, high, low, close, volume | OHLC 标准        |
| 牧场气象 | date / datetime   | temp, precip, humidity, thi    | 日频 + 小时频    |

---

## 7. 任务列表（有序，含依赖）

### Batch A: 前端激活（后端零改动）— 预计 4 个任务

| ID     | 任务                        | 依赖     | 预计文件数                      |
| ------ | --------------------------- | -------- | ------------------------------- |
| **A1** | P0-4: 谷物/活畜期货前端激活 | 无       | 6 (4新建+1修改+1新建utils)      |
| **A2** | P0-5: NASS牧草+干旱前端激活 | 无       | 5 (3新建+1修改+1新建composable) |
| **A3** | P0-7: ERS饲料+畜牧前端激活  | 无       | 5 (3新建+1修改+1新建composable) |
| **A4** | Batch A 集成验证            | A1+A2+A3 | 运行 vue-tsc + vitest           |

### Batch B: WASDE Collector 补齐 — 预计 2 个任务

| ID     | 任务                                  | 依赖 | 预计文件数                 |
| ------ | ------------------------------------- | ---- | -------------------------- |
| **B1** | P0-3: WASDE Collector + Handler + API | 无   | 6 (3新建+3修改)            |
| **B2** | P0-3: WASDE 前端                      | B1   | 5 (3新建+1修改+1新建utils) |

### Batch C: 全新数据源接入 — 预计 5 个任务

| ID | 任务 | 依赖 | 预计文件数 |
| --- | --- | --- | --- |
| **C1** | P0-1: GEE NDVI Adapter + Collector + Handler + API | 无 | 7 (4新建+3修改) |
| **C2** | P0-6: GRACE Adapter + Collector + Handler + API | 无 | 7 (4新建+3修改) |
| **C3** | P0-2: 牧场气象125点 Adapter + Collector | 无 | 4 (2新建+2修改) |
| **C4** | P0-1+P0-2+P0-6: 前端 Climate/Pasture Tab 升级 | C1+C2+C3 | 11 (8新建+3修改+2新建utils) |
| **C5** | Batch C 集成验证 | C4 | 运行 pytest + vue-tsc + vitest |

### 最终验证

| ID     | 任务                | 依赖       |
| ------ | ------------------- | ---------- |
| **V1** | 全量后端测试        | 所有 Batch |
| **V2** | 全量前端测试 + 构建 | 所有 Batch |
| **V3** | DDD 分层合规检查    | V1+V2      |

---

## 8. 风险与注意事项

| 风险                       | 影响               | 缓解                                         |
| -------------------------- | ------------------ | -------------------------------------------- |
| GEE API 配额不足           | P0-1 数据获取中断  | 本地缓存 + 增量采集（只拉最新16天）          |
| GRACE NetCDF 文件大        | P0-6 下载慢        | 按牧区提取后丢弃原始文件                     |
| Open-Meteo 125点批量调用   | P0-2 API 限流      | 分批次调用（每批25点，间隔2秒）              |
| WASDE CSV 格式不稳定       | P0-3 解析失败      | 先验证 CSV 列名，不匹配时告警而非崩溃        |
| 前端组件数量激增           | 导航复杂度上升     | 在现有 Tab 内用子页/Tab 组织，不新建顶层 Tab |
| cattle_climate.db 当前为空 | 新表写入前需先建表 | adapter 中 `_ensure_tables()` 模式           |

---

> **文档结束** | 下一步：按任务列表顺序逐项实现，Batch A → Batch B → Batch C

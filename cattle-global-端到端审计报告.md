# cattle-global 端到端架构审计报告

> **审计范围**：从爬虫控制台 → 数据库 → API → 前端 utils → 视图，全链路 **审计维度**：架构双轨 / 死代码 / 空文件 / 冗余路径 / 不一致 / 命名规范 **审计时间**：2026-07-10 **当前仓库**：`c:\Users\Scarcity\Desktop\Data-analysis`

---

## 0. 总体结论

| 层级 | 健康度 | 主要问题 |
| --- | --- | --- |
| 1️⃣ 爬虫控制台 | ⭐⭐ | **DDD 新架构 与 老 subprocess manager 双轨并存**，Feature Flag 切换容易出岔 |
| 2️⃣ 数据库 / 文件 | ⭐ | **15+ 个 0 字节空 DB**、3 个目录重复存、4 个 \_backup 目录、5 个 .bak 文件 |
| 3️⃣ 后端 API | ⭐⭐⭐ | 端点设计合理，但 DDD 适配器 16 个文件命名混乱、OECD/OWID 状态不一致 |
| 4️⃣ 前端 utils | ⭐⭐⭐ | country-aggregator 已拆 6 文件基本合理；OWID 残留痕迹 + 老的 2 GB 路径不在项目内 |
| 5️⃣ 视图层 | ⭐⭐⭐⭐ | 上一轮已修 P0/P1 重复渲染，本轮发现一些可清理点 |
| **整体** | ⭐⭐ | **最大的问题是：架构演进期遗留了大量"考古层"** |

---

## 1. 完整数据流图（4 层 7 段）

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ 1️⃣ 爬虫采集                                                                      │
│ ┌────────────────────────────────────┐    ┌────────────────────────────────┐ │
│ │ A. 老架构（subprocess）              │    │ B. 新架构（DDD）                  │ │
│ │ cattle_global_manager.py            │    │ cattle_global/                  │ │
│ │ └─ 调用 C:/Users/Scarcity/Desktop/  │    │   ├─ application/               │ │
│ │     cattle_global/src/              │    │   ├─ domain/                    │ │
│ │     ├─ run_all.py                   │    │   └─ infrastructure/            │ │
│ │     ├─ argentina/download_series.py │    │     ├─ collectors/13 个          │ │
│ │     ├─ brazil/fetch_trade.py        │    │     ├─ adapters/16 个            │ │
│ │     ├─ ...                          │    │     └─ repositories/            │ │
│ │     └─（项目外！）                    │    │                                │ │
│ └────────────────────────────────────┘    └────────────────────────────────┘ │
│              │                                          │                    │
│              │  Feature Flag: CATTLE_GLOBAL_USE_DDD_MODE                    │
│              │  ┌──────────────────┐                                          │
│              └──┤  (默认 false)    ├──────── 老模式走 subprocess               │
│                 └──────────────────┘                                          │
│                                                                              │
│ ┌──────────────────────────────────────────────────────────────────────┐     │
│ │ 共享：13 数据源  + 4 仓储 (DataSource/FetchTask/Checkpoint/Query)  + 1 checkpoint ORM  │
│ └──────────────────────────────────────────────────────────────────────┘     │
└──────────────────────────────────┬───────────────────────────────────────────┘
                                   │ 写
                                   ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ 2️⃣ 数据库 / 存储                                                                 │
│ ┌──────────────────────────────────────────────────────────────────────┐     │
│ │ A. 主目录（DDD 模式）       data/cattle_global/cattle_*.db  ✅  真实数据  │     │
│ │    - 12 个有数据 (1.8MB - 902MB)                                          │     │
│ │    -  8 个 0 字节空文件 ❌                                                 │     │
│ │ B. data/ 顶层                cattle_*.db                              ❌  │     │
│ │ C. database/data/            cattle_*.db                              ❌  │     │
│ │ D. _backup_20260707_0048     6 个旧 DB                                ❌  │     │
│ │ E. _backup_20260707_0627     4 个旧 DB                                ❌  │     │
│ │ F. _backup_20260707_0640     8 个旧 DB                                ❌  │     │
│ │ G. _backup_20260707_0717     1 个旧 DB                                ❌  │     │
│ │ H. .db.bak_* 散落            4 个 .bak 文件                            ❌  │     │
│ └──────────────────────────────────────────────────────────────────────┘     │
└──────────────────────────────────┬───────────────────────────────────────────┘
                                   │ 读
                                   ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ 3️⃣ 后端 API（FastAPI）                                                          │
│ ┌──────────────────────────────────────────────────────────────────────┐     │
│ │ /api/v1/cattle-global/*  (DDD 模式)                                    │     │
│ │   ├─ /sources                  (状态)                                    │     │
│ │   ├─ /sources/{name}           (状态)                                    │     │
│ │   ├─ /data/{src}/{tbl}         (查询)                                    │     │
│ │   ├─ /schema/{src}/{tbl}       (表结构)                                  │     │
│ │   ├─ /tables                   (表列表)                                  │     │
│ │   ├─ /stats                    (统计)                                    │     │
│ │   ├─ /fetch/{src}              (采集)                                    │     │
│ │   ├─ /fetch-all                (批量)                                    │     │
│ │   ├─ /stop/{src}               (停止)                                    │     │
│ │   ├─ /ws/progress              (WebSocket)                               │     │
│ │   ├─ /usa/nass-cattle-data/sample      (采样)                            │     │
│ │   ├─ /europe/meat-prod/sample          (采样)                            │     │
│ │   ├─ /australia/mla-saleyard/sample    (采样)                            │     │
│ │   ├─ /uruguay/weekly-dressing/sample   (采样)                            │     │
│ │   └─ /usa/inventory/refresh, /clean    (USA 库存清理)                     │     │
│ └──────────────────────────────────────────────────────────────────────┘     │
└──────────────────────────────────┬───────────────────────────────────────────┘
                                   │ HTTP
                                   ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ 4️⃣ 前端 API 封装（TypeScript）                                                    │
│ src/api/market/cattle-global.ts                                                  │
│   - createRawApi + DEPRECATED_SOURCES (oecd/owid)                              │
│   - getSources / getSourceTables / getTableData / getTableSchema /             │
│     fetchSource / fetchAllSources / sampleUsaNassCattleData / ...              │
└──────────────────────────────────┬───────────────────────────────────────────┘
                                   │ 调
                                   ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ 5️⃣ 前端 utils（数据加工）                                                         │
│ src/utils/cattle-global/                                                          │
│   ├─ fetcher.ts                     fetchCountryTables / fetchCrossSourceData  │
│   ├─ extractors-core.ts             15 个 extract 函数                          │
│   ├─ extractors-extended.ts         35 个 extended extract                     │
│   ├─ brazil-aggregator.ts           巴西专属                                     │
│   ├─ argentina-data.ts / -labels.ts 阿根廷专属                                  │
│   ├─ country-aggregator.ts          barrel re-export (4 066 行拆分)            │
│   ├─ country-aggregator-midstream.ts midstream 专用                            │
│   ├─ climate-aggregator.ts          气候聚合                                     │
│   ├─ data-cleaner.ts                24 处已知数据质量修复                        │
│   ├─ comtrade-item-dict.ts / fao-item-dict.ts / midstream-labels.ts            │
│   ├─ schema-analyzer.ts             表结构分析（纯函数）                          │
│   ├─ echarts-builder.ts             ECharts Option 构造器                       │
│   ├─ echarts-builder-map.ts         地图 Option                                  │
│   ├─ date-filter.ts                 按日期范围过滤                                │
│   ├─ formatters.ts                  数值格式化                                    │
│   └─ helpers.ts                     通用纯函数（num/sortByDate/normDate/yoy/...）│
└──────────────────────────────────┬───────────────────────────────────────────┘
                                   │ 调
                                   ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ 6️⃣ 视图层（Vue）                                                                │
│ src/views/market-analysis/cattle-global/                                          │
│   ├─ index.vue (主路由)                                                          │
│   ├─ components/BrazilDashboard.vue      components/ArgentinaDashboard.vue       │
│   ├─ components/CountryDashboard.vue     components/ClimateDashboard.vue         │
│   ├─ components/brazil/{Up,Down}stream.vue                                       │
│   ├─ components/argentina/{Up,Mid,Down}stream.vue                                │
│   ├─ components/climate/{Enso,Amplifier,Regional,Background,Monitor}Section.vue  │
│   ├─ components/sections/{CountryUpstream,CountryMidstream,...}Section.vue       │
│   ├─ components/charts/{KpiCards,ChainSection,SubTabContent}.vue                 │
│   └─ composables/use-midstream-cards.ts                                          │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 爬虫控制台（最严重的混乱区）

### 2.1 🔴 P0：双架构并存

| 维度 | 老架构 | 新架构（DDD） |
| --- | --- | --- |
| 入口 | [cattle_global_manager.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/infrastructure/cattle_global_manager.py) | [cattle_global/](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/) |
| 模式 | subprocess + 老 .py 脚本 | DDD 分层 + DDD 适配器 |
| CWD | `C:/Users/Scarcity/Desktop/cattle_global/src`（**项目外**） | 项目内 |
| 状态管理 | dict 状态 + deque 日志 | ORM 持久化 |
| 切换 | `os.environ.get("CATTLE_GLOBAL_USE_DDD_MODE", "false")` | 同上 |

**问题**：

- [cattle_global_manager.py:46](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/infrastructure/cattle_global_manager.py#L46) 的 `_CATTLE_GLOBAL_CWD` 硬编码指向 **项目外的路径** `C:/Users/Scarcity/Desktop/cattle_global/src`
- 该路径下确有老脚本（run_all.py, argentina/download_series.py, ...），但脱离 git 仓库
- 老 manager 仍被 [domain/services.py:472-522](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/domain/services.py#L472-L522) 多个方法调用
- 切换开关 `CATTLE_GLOBAL_USE_DDD_MODE` 默认 **false**，意味着默认走老模式

**建议**：

1. 删除 [cattle_global_manager.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/infrastructure/cattle_global_manager.py) 老 manager（DDD 已完整覆盖）
2. 移除 [domain/services.py:472-522](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/domain/services.py#L472-L522) 老 manager 的代理调用
3. 删除项目外的老脚本依赖

### 2.2 🟠 P1：DDD 适配器命名混乱

[adapters/](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/infrastructure/adapters/) 下 16 个文件：

| 文件 | source | 命名风格 |
| --- | --- | --- |
| `argentina_ipcva.py` | argentina | ✅ 正常 |
| `argentina_magyp.py` | argentina | ✅ |
| `argentina_senasa.py` | argentina | ✅ |
| `australia_abs.py` | australia | ✅ |
| `australia_mla.py` | australia | ✅ |
| `brazil_cepea.py` | brazil | ✅ |
| `brazil_secex.py` | brazil | ✅ |
| `canada_adapter.py` | canada | ❌ `canada_adapter.py` 不符合 `{country}_{source}.py` 规范（NAMING_CONVENTION.md 自己也说） |
| `climate_adapter.py` | climate | ❌ 同上 |
| `comtrade_adapter.py` | comtrade | ❌ 同上 |
| `eurostat_agri.py` | europe | ⚠️ 拆 3 个文件（agri/comext/herds） |
| `eurostat_comext.py` | europe | ⚠️ 同上 |
| `eurostat_herds.py` | europe | ⚠️ 同上 |
| `new_zealand_adapter.py` | new_zealand | ❌ 缺前缀 |
| `remaining_sources.py` | fao/oecd/owid | ⚠️ 4 源塞一个文件 |
| `uruguay_adapter.py` | uruguay | ❌ 缺前缀 |
| `usa_adapter.py` | usa | ❌ 缺前缀 |
| `usda_wasde.py` | usa | ⚠️ 第二个 usa 源 |

**对比 [NAMING_CONVENTION.md](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/infrastructure/NAMING_CONVENTION.md)** —— 自己写的规范被 5 个文件违反。

**建议**：

- 重命名：canada_adapter → canada_statcan
- 重命名：climate_adapter → climate_noaa
- 重命名：comtrade_adapter → comtrade_un
- 重命名：new_zealand_adapter → new_zealand_statsnz
- 重命名：uruguay_adapter → uruguay_inac
- 重命名：usa_adapter → usa_usda
- 拆分 remaining_sources.py（fao / oecd / owid）

### 2.3 🟠 P1：OECD 状态 3 处不一致

| 位置 | 状态描述 |
| --- | --- |
| [oecd_collector.py:27](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/infrastructure/collectors/oecd_collector.py#L27) | `_TABLES: list[str] = []` + 注释"deprecated" |
| [router.py:167](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/api/router.py#L167) | 注释"oecd 数据源已移除" |
| [\_base_repositories.py:106](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/infrastructure/repositories/_base_repositories.py#L106) | `"oecd": { "country": "OECD", ... }`（**仍在 \_SOURCE_META**） |
| [config.py:318-319](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/core/config.py#L318-L319) | `DB_PATH_OECD` 仍存在 |
| [cattle-global.ts:135-138](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/api/market/cattle-global.ts#L135-L138) | `DEPRECATED_SOURCES = new Set(['oecd', 'owid'])`（前端标记） |
| [collectors/**init**.py:35](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/infrastructure/collectors/__init__.py#L35) | `"oecd": OECDCollector,`（**仍在注册**） |

**问题**：

- 6 处描述自相矛盾：deprecated / 已移除 / 仍在 / 仍注册
- 实际结果：oecd 请求不会失败（DB_PATH_OECD 仍指向 `cattle_oecd.db`），但 DB 已被删除（0 字节），所有查询返回空

**建议**：

- 决策：彻底删 vs 保留占位
- 推荐彻底删（COLLECTOR_REGISTRY 移除 oecd；\_SOURCE_META 移除；config 移除 DB_PATH_OECD）
- 前端 DEPRECATED_SOURCES 也移除 oecd（既然后端已不返回）

### 2.4 🟡 P2：application/queries.py 死代码

[queries.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/application/queries.py) 定义了 6 个 dataclass，但 router.py 中实际只用了：

- ✅ GetSourceStatusQuery
- ✅ GetAllStatusQuery
- ✅ QueryDataQuery
- ❌ GetTableSchemaQuery（**handler 用的是 handle_get_schema，但 QueryDataQuery 的 handler 兼容**）
- ❌ ListTablesQuery（router 有 `/tables` 端点，但 handler 不存在或缺失）
- ❌ GetStatsQuery（**完全没有 handler 也没有 router 调用**）

[router.py:349](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/api/router.py#L349) 有 `/tables` 端点但未引用 `ListTablesQuery` 或其 handler（**死端点**）。

[router.py:14](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/api/router.py#L14) 文档列了 `/stats` 端点，**但 router.py 内无对应 handler**。

### 2.5 🟠 P1：usa_inventory_clean.py 与 sample_usa_nass.py 职责重叠

| 文件 | 端点 | 职责 |
| --- | --- | --- |
| [sample_usa_nass.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/api/sample_usa_nass.py) | `GET /usa/nass-cattle-data/sample` | 读 `nass_cattle_data` 表数据 |
| [usa_inventory_clean.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/api/usa_inventory_clean.py) | `POST /usa/inventory/refresh`、`GET /usa/inventory/clean` | 清理 `usda_cattle_inventory` 数据 |

**问题**：

- 前缀都在 `/usa` 下，命名风格不同（snake_case vs dotted）
- 一个读 nass_cattle_data，一个改 usda_cattle_inventory
- 实际是两个不同表的不同功能，但前端调用时容易混淆

---

## 3. 数据库 / 文件层（最严重的冗余）

### 3.1 🔴 P0：3 个目录 + 4 个 backup 目录 + 4 个 .bak 文件

#### A. 真实数据（DDD 模式主目录）

`data/cattle_global/cattle_*.db` 中有数据的：

| 文件                  | 大小   | 最后修改       |
| --------------------- | ------ | -------------- |
| cattle_argentina.db   | 1.8 MB | 2026/7/8 22:04 |
| cattle_australia.db   | 9.7 MB | 2026/7/5 13:51 |
| cattle_brazil.db      | 9.8 MB | 2026/7/7 10:53 |
| cattle_canada.db      | 9.7 MB | 2026/7/9 19:19 |
| cattle_climate.db     | 23 MB  | 2026/7/7 12:49 |
| cattle_comtrade.db    | 2.6 MB | 2026/7/9 20:42 |
| cattle_europe.db      | 53 MB  | 2026/7/9 8:40  |
| cattle_fao.db         | 593 MB | 2026/7/7 10:53 |
| cattle_mla.db         | 903 MB | 2026/7/7 6:40  |
| cattle_new_zealand.db | 6 MB   | 2026/7/7 10:53 |
| cattle_uruguay.db     | 9.4 MB | 2026/7/7 11:08 |
| cattle_usa.db         | 195 MB | 2026/7/7 11:38 |

#### B. 🔴 0 字节空 DB（同一目录下 8 个）

| 文件                    | 大小 |
| ----------------------- | ---- |
| australia.db            | 0    |
| canada.db               | 0    |
| cattle_china_imports.db | 0    |
| cattle_global.db        | 0    |
| europe.db               | 0    |
| new_zealand.db          | 0    |
| uruguay.db              | 0    |
| usa.db                  | 0    |

#### C. 🔴 data/ 顶层 3 个空 DB

| 文件                   | 大小 |
| ---------------------- | ---- |
| data/cattle_europe.db  | 0    |
| data/cattle_mla.db     | 0    |
| data/cattle_uruguay.db | 0    |

#### D. 🔴 database/data/ 6 个空 DB + 1 个几乎空

| 文件                                | 大小                              |
| ----------------------------------- | --------------------------------- |
| database/data/cattle_brazil.db      | 0                                 |
| database/data/cattle_cepea.db       | 0                                 |
| database/data/cattle_climate.db     | 0                                 |
| database/data/cattle_comtrade.db    | 0                                 |
| database/data/cattle_fao.db         | 0                                 |
| database/data/cattle_new_zealand.db | 0                                 |
| **database/data/cattle_global.db**  | 12 KB（只有 crawl_checkpoint 表） |

#### E. 4 个 \_backup_YYYYMMDD 目录（每个都含完整旧 DB 集）

| 目录                                      | 含 DB 数 | 状态              |
| ----------------------------------------- | -------- | ----------------- |
| data/cattle_global/\_backup_20260707_0048 | 6        | 旧版（0048 时点） |
| data/cattle_global/\_backup_20260707_0627 | 4        | 旧版              |
| data/cattle_global/\_backup_20260707_0640 | 8        | 旧版              |
| data/cattle_global/\_backup_20260707_0717 | 1        | 旧版              |

#### F. 散落 .db.bak\_\*（命名风格不统一）

| 文件                                                 | 大小   |
| ---------------------------------------------------- | ------ |
| cattle_argentina.db.bak_20260708                     | 1.8 MB |
| cattle_climate.db.bak_pre_climatefix_20260707_121208 | 23 MB  |
| cattle_comtrade.db.bak_comtrade                      | 1.4 MB |
| cattle_uruguay.db.bak_uruguay_cols                   | 9.4 MB |

**累计冗余**：

- **17 个 0 字节空文件**（8+3+6）
- **23 个备份 DB**（6+4+8+1+4）
- **总计 40+ 个冗余 DB 文件**

**建议清理**：

```bash
# 1. 删除 0 字节文件
find data/cattle_global -maxdepth 1 -name "*.db" -size 0 -delete
find data/ -maxdepth 1 -name "cattle_*.db" -size 0 -delete
find database/data/ -maxdepth 1 -name "cattle_*.db" -size 0 -delete

# 2. 删除 _backup 目录（已确认数据迁移到 cattle_*.db）
rm -rf data/cattle_global/_backup_*

# 3. 删除散落 .bak（确认已有正式版后）
rm data/cattle_global/*.db.bak_*

# 4. database/data/cattle_global.db 仅 12KB，只有 crawl_checkpoint
#    考虑：让 ORM 把它迁移到 backend 统一管理的位置
```

### 3.2 🟠 P1：cattle_global.db 只有 checkpoint 表（设计不完整）

[**init**.py:1-7](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/db/models/cattle_global/__init__.py#L1-L7) 注释说"仅保留 checkpoint 领域基础设施表"。

**实际情况**：

- DDD 重构本意是把 14 个 DB 统一到 cattle_global.db
- 实际只保留了 checkpoint 一张表
- 业务数据还在各自的 cattle\_\*.db 中（[SqlDataQueryRepository](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/infrastructure/repositories/_base_repositories.py) 用 sqlite3 直连源 DB）

**结论**：注释"统一到 cattle_global.db" 是未完成的迁移，文档与现实脱节。

### 3.3 🟡 P2：db/models/cattle_global/ 与 db/models/market/ 结构不一致

```
backend/db/models/
├─ market/product.py               (业务模型)
├─ alert.py / backtest.py / ...
├─ cattle_global/
│   ├─ __init__.py
│   └─ checkpoint.py               (只 1 个)
```

**问题**：cattle_global/ 应该是 14 个 ORM 模型（重构前），但 ORM 已弃用。其他 db 仍保留 ORM（cattle_global 改为 sqlite3 直连是单向决策）。 **建议**：在 `cattle_global/__init__.py` 头部加 `# NOTE: 业务数据 ORM 已废弃，统一走 sqlite3 直连` 显眼说明。

---

## 4. 后端 API 层

### 4.1 🟠 P1：4 个 sample 路由命名风格不统一

| 文件                       | 端点路径                          | 命名             |
| -------------------------- | --------------------------------- | ---------------- |
| sample_usa_nass.py         | `/usa/nass-cattle-data/sample`    | nass_cattle_data |
| sample_europe_meat.py      | `/europe/meat-prod/sample`        | meat_prod        |
| sample_australia_mla.py    | `/australia/mla-saleyard/sample`  | mla_saleyard     |
| sample_uruguay_dressing.py | `/uruguay/weekly-dressing/sample` | weekly_dressing  |

**问题**：

- 同一类功能，文件命名与端点命名都没规律
- 3 个文件结构几乎相同（30-60 行），可合并为 1 个 sample_data.py

**建议**：

```python
# 合并为 sample_data.py
# 内部函数：sample_nass / sample_meat / sample_mla / sample_dressing
# 端点：/sample/{country}/{dataset}
```

### 4.2 🟡 P2：usa_inventory_clean.py 接口是命令式（破坏 RESTful）

- `POST /usa/inventory/refresh` - 应改为 `POST /usa/inventory/refresh-task` 或类似
- `GET /usa/inventory/clean` - GET 不应有副作用；应改为 POST `/usa/inventory/clean-task` 或查询 `/usa/inventory/clean-status`

### 4.3 🟡 P2：cattle_global 端点文档与实际不一致

[router.py:6-17](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/api/router.py#L6-L17) 文档列了：

- `/sources` ✅ 存在
- `/sources/{name}` ✅
- `/fetch/{name}` ✅
- `/fetch-all` ✅
- `/stop/{name}` ✅
- `/data/{source}/{table}` ✅
- `/schema/{source}/{table}` ✅
- `/tables` ✅
- **`/stats` ❌ 端点未实现（只 import 了 GetStatsQuery）**
- `/sources/health` ❌ 端点未实现
- `/sources/{name}/health` ❌ 端点未实现
- `/ws/progress` ⚠️ 文档说 WebSocket，代码里有 `_broadcast_ws` 但未注册 @router.websocket 端点

### 4.4 🟠 P1：/sources 与 /sources/{name} 端点重复

- `/sources` 返回所有源的简化状态
- `/sources/{name}` 返回单个源的完整状态

前端 `getSources()` 调用 `/sources`，`getSourceTables()` 调用 `/sources/{name}`。 **问题**：获取所有源时，已经在 `/sources` 返回的 tables 数组中带了表名；`getSourceTables()` 是冗余调用（前端有重复网络请求）。

### 4.5 🟡 P2：application/handlers.py 可能缺 handler

[handlers.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/application/handlers.py) 应包含：

- FetchSourceHandler ✅
- FetchAllHandler ✅
- StopSourceHandler ✅
- GetSourceStatusHandler ✅
- GetAllStatusHandler ✅
- QueryDataHandler ✅
- GetTableSchemaHandler ❓（router.py:344 调 `handler.handle_get_schema`）→ handler 必须有这个方法
- ListTablesHandler ❌（无）
- GetStatsHandler ❌（无）

---

## 5. 前端 utils 层

### 5.1 🟠 P1：OWID 数据流"已删除但仍残留"

| 位置 | 状态 |
| --- | --- |
| [fetcher.ts:379](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/utils/cattle-global/fetcher.ts#L379) | `activeFilters = filters.filter((f) => !DEPRECATED_SOURCES.has(f.sourceDb))` — 前端主动过滤掉 owid |
| [fetcher.ts:46](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/utils/cattle-global/fetcher.ts#L46) | `CROSS_SOURCE_FILTERS.brazil` 仍配 `owid` 源（虽会被过滤） |
| [fetcher.ts:140-198](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/utils/cattle-global/fetcher.ts#L140-L198) | `COUNTRY_META_MAP` 6 国 inventory/production 仍标 source = "OWID" |
| [extractors-core.ts:34](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/utils/cattle-global/extractors-core.ts#L34) | 注释 "OWID_DEPRECATED: 2026-07-08 已删除" |

**问题**：

- 标记了 DEPRECATED，但 CROSS_SOURCE_FILTERS 仍配置
- COUNTRY_META_MAP 显示标签仍写"OWID"
- 应该是"未删除"则是好的（保留降级），但代码自相矛盾让人困惑

**建议**：

- 决策保留降级：把 DEPRECATED_SOURCES 改名为 FALLBACK_SOURCES，在 CROSS_SOURCE_FILTERS 中明示"OWID 数据已迁至 FAO，使用 owid=fallback to fao"
- 或彻底删除：清空 CROSS_SOURCE_FILTERS 的 owid 配置，COUNTRY_META_MAP 改 source="FAO"

### 5.2 🟡 P2：country-aggregator.ts 是 6 文件的 barrel re-export

[country-aggregator.ts:1-15](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/utils/cattle-global/country-aggregator.ts#L1-L15) 注释：原始 4065 行 → 拆 6 文件 → 仅保留 aggregateCountryData 入口。

**问题**：

- 拆得不错
- 但 4 个 Dashboard（Brazil/Argentina/Country/Climate）都 import 这个文件（间接导入 helpers/fetcher/extractors-\* 全套）
- 实际每个 Dashboard 只需要一部分，bundle 优化可以更细

**建议**：

- 按需 import：每个 Dashboard 只 import 需要的 extract 函数
- barrel 文件应保持，但用 re-export 让用户能拆开

### 5.3 🟠 P1：data-cleaner.ts 有 24 处手写清洗规则（应考虑迁移到 backend）

[helpers.ts / data-cleaner.ts](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/utils/cattle-global/data-cleaner.ts) 在前端用 24 个函数清洗数据。

**问题**：

- 前端清洗意味着每次 fetch 都要跑一遍（性能问题）
- 应在 ingest 阶段（DDD adapter 写 DB 时）就清洗
- 24 条规则是已知问题，DB schema 应一次性修好

**建议**：

- 数据源 schema 修复：在 adapter 写 DB 时把 TEXT→REAL 转换、日期格式统一
- data-cleaner.ts 改为"前端兜底"（schema 修了就不再走清洗）

### 5.4 🟡 P2：echarts-builder.ts 体积过大

[echarts-builder.ts](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/utils/cattle-global/echarts-builder.ts) v2.4 合并了 8 个 Brazil Dashboard 专用函数 + 多个 build 函数（multiLine, dualLine, areaChart, candlestickChart, monthlyHeatmap, globalBar, b3Continuous, dualAxisLine, dualAxisMultiLine, ...）。

**问题**：

- 1 个文件 1000+ 行
- 应按图表类型拆分（line / bar / heatmap / candlestick）

---

## 6. 视图层

### 6.1 上一轮已修：6 国 tab 关键指标趋势重复（不在本轮范围）

### 6.2 🟡 P2：ChainSection 的 midstream/downstream icon 仍是同一个（上一轮 P3，未修）

### 6.3 🟡 P2：KpiCards.vue 仍标 deprecated

[charts/KpiCards.vue:58](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/charts/KpiCards.vue#L58) 注释 `@deprecated - replaced by CountryKeyMetricTrend`。

**建议**：评估是否所有引用都迁移后删除该文件。

---

## 7. 临时 / 杂项文件

### 7.1 🟠 P1：data/cattle_global/\*.py 是孤立脚本

| 文件 | 状态 |
| --- | --- |
| [audit_all_dbs.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/audit_all_dbs.py) | 独立审计脚本，未被任何 backend 代码 import |
| [audit_report_2026-07-07.md](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/audit_report_2026-07-07.md) | 报告归档 |
| [backfill_fetch_state.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/backfill_fetch_state.py) | 一次性脚本 |
| [cleanup_comtrade.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/cleanup_comtrade.py) | 一次性脚本 |
| [fix_db_issues.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/fix_db_issues.py) | 一次性脚本 |
| [fix_db_round2.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/fix_db_round2.py) | 一次性脚本 |
| [full_audit.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/full_audit.py) | 独立审计脚本 |
| [migrate_uruguay_columns.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/migrate_uruguay_columns.py) | 一次性迁移 |
| [test_data_sources.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/test_data_sources.py) | 一次性测试 |
| [test_e2e_pipeline.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/test_e2e_pipeline.py) | 一次性测试 |

**问题**：

- 这些脚本应该放到 `scripts/` 目录或 git 归档
- 与真正的 DB 数据混在同一目录，容易误操作

**建议**：

- 移到 `scripts/cattle-global-legacy/` 目录
- 或加 README 说明"一次性脚本，仅 2026-07-07 数据库迁移使用"

### 7.2 🟡 P2：\_table_index.json 是手动维护的

[\_table_index.json](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/_table_index.json) 230 行手工维护的"每源表名清单"。

**问题**：

- 实际 DB 已经有 \_meta_table_info 表记录表信息
- 这个 JSON 是冗余的
- 修改 DB schema 时这个 JSON 容易忘更新

**建议**：删除或明确说明是 schema 缓存。

---

## 8. 项目外的老脚本（最严重的隐藏问题）

[C:/Users/Scarcity/Desktop/cattle_global/src/](file:///C:/Users/Scarcity/Desktop/cattle_global/src) 包含：

```
argentina/  australia/  brazil/  canada/  china_imports/  china_wholesale/
climate/  common/  comtrade/  europe/  eurostat/  feed/  futures/
import/  new_zealand/  oecd/  owid/  scrape/  uruguay/  usa/
__pycache__/ .env run_all.py scheduler.ps1 _run_with_project_db.py
run_all.log (9KB) cattle_europe_1783355966.db (45MB)
```

**问题**：

- **不在 git 仓库**（项目外）
- 老 manager 仍调用这里
- 这些脚本可能是老版本的"前 DDD 时代"代码
- 是否有备份？能否迁移进来？

**建议**：

- 短期：在 README 中明示"老脚本路径"
- 长期：迁移进项目或彻底删除老架构

---

## 9. 问题清单（按 P0/P1/P2/P3）

### 🔴 P0（必修，影响架构正确性）

| # | 问题 | 位置 | 建议 |
| --- | --- | --- | --- |
| P0-1 | **爬虫双架构并存**，老 manager 硬编码项目外路径 | [cattle_global_manager.py:46](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/infrastructure/cattle_global_manager.py#L46) | 删老 manager，DDD 完全覆盖 |
| P0-2 | **17 个 0 字节空 DB + 23 个备份 DB** | [data/cattle_global/](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/) | 见 §3.1 清理脚本 |
| P0-3 | **OECD 状态 6 处不一致** | [\_base_repositories.py:106](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/infrastructure/repositories/_base_repositories.py#L106) 等 | 统一决策：彻底删除 OECD |

### 🟠 P1（强烈建议修复）

| # | 问题 | 位置 | 建议 |
| --- | --- | --- | --- |
| P1-1 | DDD 适配器 5 个文件违反自己的命名规范 | [adapters/](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/infrastructure/adapters/) | 重命名 5 个 `*_adapter.py` 文件 |
| P1-2 | 4 个 sample 路由 3 个文件结构相同 | [api/sample\_\*.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/api/) | 合并为 sample_data.py |
| P1-3 | 前端 24 处手写清洗应迁到 ingest | [data-cleaner.ts](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/utils/cattle-global/data-cleaner.ts) | 移到 adapter 写 DB 时 |
| P1-4 | OWID 标记 deprecated 但 CROSS_SOURCE_FILTERS/COUNTRY_META_MAP 仍引用 | [fetcher.ts](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/utils/cattle-global/fetcher.ts) | 彻底删除或保留降级 |
| P1-5 | usa_inventory_clean 端点是命令式 | [usa_inventory_clean.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/api/usa_inventory_clean.py) | 改为 POST |
| P1-6 | `/sources` 与 `/sources/{name}` 端点重复 | [cattle-global.ts:155-206](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/api/market/cattle-global.ts#L155-L206) | 合并 |
| P1-7 | data/cattle_global/ 含 10 个孤立脚本 | [data/cattle_global/\*.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/) | 移到 scripts/legacy/ |
| P1-8 | database/data/ 6 个空 DB | [database/data/cattle\_\*.db](file:///c:/Users/Scarcity/Desktop/Data-analysis/database/data/) | 删除 |

### 🟡 P2（建议改进）

| # | 问题 | 位置 |
| --- | --- | --- |
| P2-1 | application/queries.py 死查询 (GetStats/ListTables) | [queries.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/application/queries.py) |
| P2-2 | router.py 文档列了 3 个未实现端点（/stats, /sources/health, /ws/progress） | [router.py:14-17](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/api/router.py#L14-L17) |
| P2-3 | handlers.py 缺 ListTables/GetStats handler | [handlers.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/application/handlers.py) |
| P2-4 | db/models/cattle_global/ 只有 1 个文件（注释与现实不符） | [**init**.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/db/models/cattle_global/__init__.py) |
| P2-5 | \_table_index.json 手工维护，应删 | [\_table_index.json](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/_table_index.json) |
| P2-6 | echarts-builder.ts 1000+ 行，应按图表类型拆 | [echarts-builder.ts](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/utils/cattle-global/echarts-builder.ts) |
| P2-7 | country-aggregator.ts bundle 不友好 | [country-aggregator.ts](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/utils/cattle-global/country-aggregator.ts) |
| P2-8 | ChainSection midstream/downstream icon 重复 | [ChainSection.vue:66-75](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/charts/ChainSection.vue#L66-L75) |
| P2-9 | KpiCards.vue 已 deprecated 仍在 | [KpiCards.vue:58](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/cattle-global/components/charts/KpiCards.vue#L58) |
| P2-10 | cattle_global.db 只存 checkpoint，"统一 DB"未完成 | [**init**.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/db/models/cattle_global/__init__.py) |

### ℹ️ P3（小建议）

| # | 问题 | 位置 |
| --- | --- | --- |
| P3-1 | 命名规范文档与实际不符 | [NAMING_CONVENTION.md](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global/infrastructure/NAMING_CONVENTION.md) |
| P3-2 | 4 个 \_backup 目录命名不规律 | [data/cattle*global/\_backup*\*/](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/) |
| P3-3 | .db.bak\_\* 命名风格不统一 | [data/cattle*global/\*.db.bak*\*](file:///c:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/) |

---

## 10. 数据流图（实际使用）

```
[前端 UI]
   │
   ▼
[src/api/market/cattle-global.ts]
   │
   ▼ HTTP /api/v1/cattle-global/*
[backend FastAPI]
   │
   ▼
[DDD 模式（默认 false）]
   │  Feature Flag CATTLE_GLOBAL_USE_DDD_MODE
   │  ┌──────────────────┐
   ├──┤ false → 老 manager  → subprocess → C:/Users/Scarcity/Desktop/cattle_global/src/
   │  │                       → 写 data/cattle_global/cattle_*.db
   │  └──────────────────┘
   │  ┌──────────────────┐
   └──┤ true →  DDD collectors → 读/写 data/cattle_global/cattle_*.db
      └──────────────────┘
   │
   ▼
[SQLite: data/cattle_global/cattle_*.db]
   │
   ▼ 直连查询（DDD 模式）
[SqlDataQueryRepository]
   │
   ▼
[HTTP 响应 → 前端]
```

---

## 11. 推荐的清理顺序

1. **Day 1（2h）**：
   - 删 17 个 0 字节 DB + 4 个 \_backup 目录 + 4 个 .bak 文件
   - 删 database/data/ 下 6 个 0 字节空 DB
   - 删 data/cattle_global/ 10 个孤立 .py 脚本（移到 scripts/legacy/）

2. **Day 2（4h）**：
   - 决策 OECD：彻底删（移除 6 处不一致引用）
   - 决策 OWID 前端：彻底删（清 CROSS_SOURCE_FILTERS + COUNTRY_META_MAP）
   - 删 application/queries.py 死查询 + router.py 未实现端点
   - 重命名 5 个违反命名规范的 adapter 文件

3. **Day 3（6h）**：
   - 删老 cattle_global_manager.py（DDD 已完整）
   - 删项目外老脚本依赖
   - 4 个 sample 路由合并为 sample_data.py
   - usa_inventory_clean 端点改 RESTful

4. **Day 4（4h）**：
   - data-cleaner.ts 24 条规则迁移到 backend ingest
   - echarts-builder.ts 按图表类型拆 4 文件
   - /sources 与 /sources/{name} 端点合并

5. **Day 5（2h）**：
   - 处理 P2-8 / P2-9 / P2-10
   - 文档同步（NAMING_CONVENTION.md / db/models/cattle_global/**init**.py）

**总计：~18h**

---

_报告完_

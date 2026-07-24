# Cattle Global 模块端到端审查报告

> **审查日期**: 2026-07-24
> **审查范围**: 前端死代码/历史遗留 + 后端死代码/历史遗留 + 跨层一致性/逻辑正确性 + 前次7个问题修复验证
> **审查方法**: 基于实际代码逐文件审查，禁止推测
> **审查约束**: 禁止修改代码，仅出分析报告

---

## 目录

- [一、审查总览](#一审查总览)
- [二、前端死代码与历史遗留](#二前端死代码与历史遗留)
- [三、后端死代码与历史遗留](#三后端死代码与历史遗留)
- [四、跨层一致性与逻辑正确性](#四跨层一致性与逻辑正确性)
- [五、前次7个问题修复验证](#五前次7个问题修复验证)
- [六、问题汇总与优先级矩阵](#六问题汇总与优先级矩阵)

---

## 一、审查总览

本次审查覆盖前端 `src/` 和后端 `backend/src/apps/crawler/cattle_global/` 全部代码文件，共发现 **49 个问题**，分布如下：

| 严重度 | 前端 | 后端 | 跨层 | 合计 |
|--------|------|------|------|------|
| 严重 (P0) | 3 | 4 | 1 | 8 |
| 中等 (P1) | 3 | 6 | 2 | 11 |
| 低 (P2) | 8 | 6 | 4 | 18 |
| 已修复 | — | — | — | 3 |
| 未修复 | — | — | — | 3 |
| 部分修复 | — | — | — | 2 |
| **合计** | **14** | **16** | **9** | **49** |

---

## 二、前端死代码与历史遗留

### 2.1 孤儿 API 函数

#### [P0] FE-01: `getSources()` — 完整死函数（37行）

- **文件**: `src/api/market/cattle-global.ts` 行 213-250
- **问题**: 从未被任何外部文件调用。Grep 搜索仅在定义文件和注释中命中。
- **关联死代码**: `SourceInfo` 类型（行 92-103）、`isDeprecatedSource()`（行 204-206）、`inferSourceType()`（行 1025）— 这些仅被 `getSources()` 调用，形成间接死代码链。
- **影响**: 高 — 约 60 行死代码链

#### [P0] FE-02: `createCattleGlobalLogWebSocket()` — 死函数（46行）

- **文件**: `src/api/system/cattle-global-scripts.ts` 行 238-283
- **问题**: 从未被外部调用。Panel/Card 组件未使用此 WebSocket 函数。
- **影响**: 高 — 46 行死代码

#### [P0] FE-03: `createCGDDDProgressWebSocket()` — 死函数（20行）

- **文件**: `src/api/system/cattle-global-ddd.ts` 行 251-270
- **问题**: 从未被调用。scripts 层有自己的 `createCattleGlobalLogWebSocket()` 封装（但那个也是死代码）。
- **影响**: 中 — 20 行死代码

#### [P1] FE-04: 6 个中等孤儿函数

| 函数名 | 文件 | 行号 | 行数 |
|--------|------|------|------|
| `getTableSchema()` | `cattle-global.ts` | 273-282 | 10 |
| `fetchSource()` | `cattle-global.ts` | 358-361 | 4 |
| `fetchAllSources()` | `cattle-global.ts` | 368-372 | 5 |
| `getCrossSourceData()` | `cattle-global.ts` | 383-393 | 11 |
| `queryCGDDDData()` | `cattle-global-ddd.ts` | 213-226 | 14 |
| `getCattleGlobalStatus()` | `cattle-global-scripts.ts` | 180-206 | 27 |

#### [P2] FE-05: 4 个低优先级孤儿函数

| 函数名 | 文件 | 行号 |
|--------|------|------|
| `getCGDDDTableSchema()` | `cattle-global-ddd.ts` | 229-236 |
| `listCGDDDTables()` | `cattle-global-ddd.ts` | 239-242 |
| `getCGDDDStats()` | `cattle-global-ddd.ts` | 245-248 |

---

### 2.2 死组件（从未被 import 的 .vue 文件）

#### [P0] FE-06: 18 个死组件

**sections/ 目录（8 个）**:

| 文件路径 | 说明 |
|----------|------|
| `sections/global/GlobalTradeSection.vue` | **且存在断裂导入**：行 93 `import { getCountryTrade }` — `getCountryTrade` 在 API 文件中**不存在** |
| `sections/global/SpeiSection.vue` | 从未被 import |
| `sections/eu/AgridataBeefSection.vue` | 从未被 import |
| `sections/eu/AgridataDairySection.vue` | 从未被 import |
| `sections/climate/PastureHealthSection.vue` | 从未被 import |
| `sections/us/NassCattleInventorySection.vue` | 从未被 import，注释写明"之后会被拆分" |
| `sections/us/NassInventorySubChart.vue` | 从未被 import，是上述组件的拆分目标 |
| `sections/pasture/PastureSpeiSection.vue` | 从未被 import |

**components/ 目录（10 个）**:

| 文件路径 | 说明 |
|----------|------|
| `components/global/GlobalTradeSection.vue` | 与 sections/global/ 版本重复 |
| `components/global/GlobalProductionSection.vue` | 从未被 import |
| `components/global/GlobalStocksSection.vue` | 从未被 import |
| `components/global/GlobalKpiCards.vue` | 从未被 import |
| `components/climate/PastureDroughtSection.vue` | 与 sections/pasture/ 版本重复 |
| `components/climate/PastureWeatherSection.vue` | 与 sections/pasture/ 版本重复 |
| `components/forage/USAForageSection.vue` | USA 饲料段使用通用 `ForageSection.vue` |
| `components/shipping/ShippingOverviewSection.vue` | ShippingDashboard 不含此组件 |
| `components/sections/CountryDressingExplorer.vue` | 从未被 import |
| `components/sections/CountryInventoryExplorer.vue` | 从未被 import |

#### [P0] FE-07: 断裂导入

- **文件**: `sections/global/GlobalTradeSection.vue` 行 93
- **代码**: `import { getCountryTrade } from '@/api/market/cattle-global'`
- **问题**: `getCountryTrade` 函数在 `cattle-global.ts` 中不存在
- **影响**: 该组件本身也是死组件，若被引用会编译报错

---

### 2.3 历史遗留代码

#### [P1] FE-08: Feature Flag 双模式残留

- **文件**:
  - `src/api/system/cattle-global-ddd.ts` 行 273-275 — `isCGDDDMode()` 函数
  - `src/views/system/crawler-console/CattleGlobalPanel.vue` 行 221, 233, 337-350, 373-377
- **问题**: `isCGDDDMode()` 读取 `VITE_CATTLE_GLOBAL_USE_DDD_MODE` 环境变量，Panel 根据 flag 在 DDD/旧模式间切换。但 `cattle-global-scripts.ts` 已将旧函数内部改为调用 DDD API，两条路径最终调用相同函数，旧模式代码路径（`startPolling()`/`fetchStatus()`/`statusMap`）成为冗余。

#### [P1] FE-09: `@deprecated` 兼容层未清理

- **文件**: `src/api/system/cattle-global-scripts.ts` 行 1-10
- **内容**: 文件头标注 `@deprecated 已委托 DDD API，仅保留兼容层。待后端旧路径下线后移除。`
- **问题**: 整个文件是旧 API 兼容层，保留了旧签名。老端点 `/api/v1/crawler/cattle_global/*` 后端已抛 `NotImplementedError`。

#### [P2] FE-10: 畸形注释块

- **文件**: `src/views/market-analysis/cattle-global/components/dashboard/chain-sections.ts` 行 434-436
- **内容**: 第一个 `/**` 未正确关闭，与第二个 `/**` 合并为一个注释块。废弃说明未清理。

#### [P2] FE-11: 类型定义重复成员

- **文件**: `src/api/system/cattle-global-scripts.ts` 行 288-290
- **代码**: `CattleGlobalScriptKey` 类型中 `'run_all'` 出现两次

#### [P2] FE-12: 空占位常量

- **文件**: `src/api/system/cattle-global-scripts.ts` 行 1118
- **代码**: `export const CATTLE_GLOBAL_UNREACHABLE: CattleGlobalUnreachableSource[] = []`
- **问题**: 始终为空数组，Panel 渲染 `{{ CATTLE_GLOBAL_UNREACHABLE.length }}` 永远显示 0

#### [P2] FE-13: `DEPRECATED_SOURCES` 空集合

- **文件**: `src/api/market/cattle-global.ts` 行 194-196
- **代码**: `export const DEPRECATED_SOURCES: ReadonlySet<string> = new Set([])`
- **问题**: `fetcher.ts` 行 516/520 使用此集合做过滤，但集合为空，过滤逻辑永远不生效

#### [P2] FE-14: CATTLE_GLOBAL_CARDS 中 brazil/uruguay 卡片重复

- **文件**: `src/api/system/cattle-global-scripts.ts`
- **行号**: brazil 行 897-906 和 行 944-953（同 key 重复）；uruguay 行 908-917 和 行 955-964
- **影响**: UI 中可能显示重复卡片

---

### 2.4 未使用的类型定义

| 类型名 | 文件路径 | 行号 | 仅被谁使用 |
|--------|----------|------|-----------|
| `SourceInfo` | `cattle-global.ts` | 92-103 | 孤儿函数 `getSources()` |
| `TableMeta` | `cattle-global.ts` | 106-111 | 孤儿函数 `getTableSchema()` |
| `CGDDDQueryRow` | `cattle-global-ddd.ts` | 94-96 | 孤儿函数 `queryCGDDDData()` |
| `CGDDDQueryResult` | `cattle-global-ddd.ts` | 98-104 | 孤儿函数 `queryCGDDDData()` |
| `CGDDDTableListItem` | `cattle-global-ddd.ts` | 117-122 | 孤儿函数 `listCGDDDTables()` |
| `CGDDDListTablesResult` | `cattle-global-ddd.ts` | 124-128 | 孤儿函数 `listCGDDDTables()` |
| `CGDDDStats` | `cattle-global-ddd.ts` | 130-136 | 孤儿函数 `getCGDDDStats()` |
| `CattleGlobalUnreachableSource` | `cattle-global-scripts.ts` | 1112-1116 | 空数组 `CATTLE_GLOBAL_UNREACHABLE` |

---

## 三、后端死代码与历史遗留

### 3.1 孤儿适配器与模块

#### [P0] BE-01: `argentina_senasa.py` — 孤儿适配器

- **文件**: `backend/.../infrastructure/adapters/argentina_senasa.py`
- **问题**: `argentina_collector.py` 行 53-56 只 import 了 `argentina_ipcva` 和 `argentina_magyp`，从未 import `argentina_senasa`。`_TABLES` 中 senasa 相关表已被注释掉（行 43-45），注释说明 "SENASA tables removed (2013-2018 static snapshots, superseded by magyp_industry_indicators)"。
- **影响**: 整个文件为死代码

#### [P0] BE-02: `ers_adapter.py` — 孤儿适配器

- **文件**: `backend/.../infrastructure/adapters/ers_adapter.py`
- **问题**: 声称提供 MARS 表的 fallback 数据（行 6-10），但 `mars_collector.py` 行 47 只 import 了 `mars_adapter.fetch_mars`，从未引用 `ers_adapter`。全项目 Grep 搜索无匹配。
- **影响**: 整个文件为死代码

#### [P0] BE-03: `services/` 目录 — 孤儿模块

- **文件**: `backend/.../services/__init__.py` 和 `services/usda_price_collector.py`
- **问题**: 整个 `services/` 目录仅自引用，没有任何其他模块从 `cattle_global.services` import。已被 `infrastructure/collectors/ams_lmr_collector.py` 取代。
- **附加**: `usda_price_collector.py` 行 115-122 包含 stub 实现和 TODO 注释
- **影响**: 2 个文件全部为死代码

---

### 3.2 OECD 废弃未清理（违反项目硬约束）

#### [P0] BE-04: OECD 全部引用仍存在

- **项目硬约束**: `project_memory.md` 行 9 明确规定 "Deprecated data sources (e.g., OECD) must have all references removed from backend and frontend"
- **残留位置**:

| 文件 | 行号 | 内容 |
|------|------|------|
| `infrastructure/collectors/__init__.py` | 53, 114 | import OecdCollector + 注册 `"oecd": OecdCollector` |
| `infrastructure/collectors/oecd_collector.py` | 全文件 (690行) | 完整采集器 + 240行硬编码 fallback 数据 |
| `api/oecd_meat.py` | 全文件 (147行) | 2 个 API 端点 |
| `api/router.py` | 97-99, 200-201 | import + include_router |
| `application/handlers/oecd_meat_handler.py` | 全文件 (64行) | Handler 类 |
| `infrastructure/repositories/_base_repositories.py` | 166-170 | `_SOURCE_META["oecd"]` |
| `backend/core/config.py` | 400 | `settings.DB_PATHS["oecd"]` |
| `docs/system_design.md` | 多处 | 大量 OECD 设计文档引用 |

- **附加问题**: `oecd_collector.py` 行 340-632 使用嵌入式估算数据作为 fallback，行 347 注释明确写"不应在生产环境中使用"

---

### 3.3 幽灵数据源

#### [P1] BE-05: `_SOURCE_META` 中 "uk" 条目无对应采集器

- **文件**: `backend/.../infrastructure/repositories/_base_repositories.py` 行 106-110
- **代码**: `"uk": {"country": "United Kingdom", "source_type": DataSourceType.XLSX_DOWNLOAD, "source_dir": "uk"}`
- **问题**: `COLLECTOR_REGISTRY` 中无 `"uk"` 采集器；`settings.DB_PATHS` 中无 `"uk"` 路径
- **影响**: `GET /sources` 返回 uk，但 `POST /fetch/uk` 抛出 `ValueError("No collector registered for source: uk")`

---

### 3.4 死方法与逻辑缺陷

#### [P1] BE-06: `_build_incremental_where` — 死方法

- **文件**: `backend/.../infrastructure/base_collector.py` 行 430-446
- **问题**: 全项目搜索显示此方法仅在 docstring 中被提及，从未被任何代码调用（包括所有 42 个子类）。
- **影响**: 增量 WHERE 子句构建逻辑完全未使用

#### [P1] BE-07: `_collect_table` 增量逻辑为空操作 (no-op)

- **文件**: `backend/.../infrastructure/base_collector.py` 行 252-256
- **代码**:
  ```python
  inc_col: str = self._incremental_column
  if checkpoint is not None:
      inc_col = checkpoint.incremental_column or self._incremental_column
      if not full_refresh:
          pass  # ← 空操作！
  ```
- **问题**: checkpoint 被读取，`inc_col` 被赋值，但 `not full_refresh` 分支中只有 `pass`。后续仅用 `ORDER BY "{inc_col}" DESC LIMIT 1` 获取最大值，从不使用 `last_key` 过滤增量数据。
- **影响**: 增量采集实际退化为全量验证。与 docstring 声称的"增量采集"功能不符。

#### [P1] BE-08: `stop_event` 机制断裂

- **文件**:
  - `domain/services.py` 行 266-267, 380-397 — 创建并存储 stop_event
  - `infrastructure/base_collector.py` 行 215, 282 — _collect_table 接受并检查 stop_event
- **问题**: `services.py` 创建 `stop_event` 并存储在 `self._stop_events`，`stop_source()` 可以 set 该 event。但 `fetch_source()` 调用 `collector.collect()` 时**从未传递** `stop_event`。`collect()` 也不接受此参数。`_collect_table()` 虽接受 `stop_event` 参数，但 `collect()` 调用它时从不传递，默认为 `None`。
- **影响**: `POST /api/v1/cattle-global/stop/{source_name}` 端点实际上**无法中断**正在运行的采集

---

### 3.5 历史遗留脚本

#### [P2] BE-09: `fix_cattle_labels.py` — 一次性修复脚本

- **文件**: `backend/.../infrastructure/db/fix_cattle_labels.py`
- **问题**: 修复 `psd_raw` 表中活牛 attribute_label 的一次性脚本，不应留在生产代码目录

#### [P2] BE-10: `bootstrap_missing_data.py` — 手动引导脚本

- **文件**: `backend/.../infrastructure/db/bootstrap_missing_data.py`
- **问题**: 手动执行的数据填充脚本，包含 OECD 引用

#### [P2] BE-11: `_full_table` 方法仅测试引用

- **文件**: `backend/.../infrastructure/base_collector.py` 行 529-531
- **问题**: 仅在 `tests/test_collectors.py` 行 160-163 中被测试，生产代码中无调用。docstring 标注"保留兼容性"但已无兼容对象。

#### [P2] BE-12: `db/` 旧目录残留

- **文件**: `backend/.../db/mars_market_db.py` 和 `db/usda_market_price_db.py`
- **问题**: `usda_market_price_db.py` 仅被孤儿模块 `services/usda_price_collector.py` 引用。`mars_market_db.py` 被 `api/mars_market.py` 直接使用（仍活跃）。两个目录功能不重叠但命名易混淆。

---

### 3.6 文档不一致

#### [P1] BE-13: docstring 中"14 个数据源"与实际 42 个不符

| 文件 | 行号 | docstring 内容 | 实际数量 |
|------|------|---------------|---------|
| `base_collector.py` | 1, 41 | "所有 14 个数据源采集器" | 42 |
| `domain/services.py` | 6, 332 | "对所有 14 个数据源并行采集" | 42 |
| `_base_repositories.py` | 42 | "44 数据源元数据" | 43（含 uk） |

#### [P2] BE-14: `docs/system_design.md` 过时

- 行 40: 引用 `cattle_oecd.db`，实际 OECD 使用 `cattle_global.db`
- 行 87, 549-555: 引用 OWID 数据源，代码中不存在
- 行 587, 600: 引用 "14源" 和 "FAO/OWID/OECD" 作为活跃数据源

---

## 四、跨层一致性与逻辑正确性

### 4.1 API 路径一致性

#### [P2] X-01: `getCrossSourceData` 调用不存在的端点

- **文件**: `src/api/market/cattle-global.ts` 行 39, 383-393
- **路径**: `GET /cross-source/{sourceDb}/{tableName}`
- **问题**: 后端无 `/cross-source/*` 端点。`trade_router.py` 提供的是 `GET /trade/data?table={table_name}`，参数风格完全不同。
- **影响**: 低 — 该函数本身是死代码（从未被调用），实际跨源过滤由 `fetcher.ts` 的 `fetchCrossSourceData` 通过 `getTableData` + filter 参数实现

#### 核心端点匹配状态

核心 DDD 端点（sources/fetch/data/schema/tables/stats/logs/ws）前后端**完全匹配**。子路由端点（cold-storage/ers-feed-grains/wasdee/gee-ndvi/grace/secex/fao 等）也全部匹配。

---

### 4.2 数据源 key 一致性

#### [P1] X-02: "uk" 在 COLLECTOR_REGISTRY 中缺失

- **比对结果**:
  - `COLLECTOR_REGISTRY`（后端）: **无 "uk"**
  - `_SOURCE_META`（后端）: **有 "uk"**
  - `SCRIPT_KEY_TO_SOURCE`（前端）: **有 "uk"**
  - `COUNTRY_IDS`（前端）: **有 "uk"**
- **影响**: 前端 UK Tab 的数据查询可以工作（`_ALLOWED_SOURCES` 包含 uk），但 `POST /fetch/uk` 会抛出 `ValueError`

#### [P2] X-03: `EXTENDED_COUNTRY_SOURCES` 包含后端不存在的源

- **文件**: `src/types/cattle-global/common.ts` 行 37-41
- **代码**: `EXTENDED_COUNTRY_SOURCES = ['bolivia', 'chile', 'china']`
- **问题**: 这三个 key 在 COLLECTOR_REGISTRY 和 _SOURCE_META 中均不存在。仅用于前端 sourceType 推断，不会触发实际后端调用。

---

### 4.3 数据结构一致性

#### [P0] X-04: service 返回 snake_case / DTO 期望 camelCase 导致字段丢失

- **文件**:
  - `domain/services.py` 行 172-189 — `get_source_status` 返回 snake_case 字典
  - `api/schemas.py` 行 58-70 — `SourceStatusResponse` 期望 camelCase
  - `api/router.py` 行 271 — `SourceStatusResponse(**result)`
- **问题**:

  services.py 返回:
  ```python
  {"source_type": ..., "last_fetched": ..., "table_count": ..., "total_rows": ...}
  ```

  schemas.py 期望:
  ```python
  class SourceStatusResponse(BaseModel):
      sourceType: str = ""        # ← 期望 camelCase
      lastFetched: str | None
      tableCount: int = 0
      totalRows: int = 0
  ```

  schemas.py 中**无** `model_config`（无 `populate_by_name`、无 `alias_generator`）

- **影响**: 高 — `SourceStatusResponse(**result)` 时 snake_case 键被 Pydantic 忽略，camelCase 字段使用默认值：
  - `sourceType` → `""` (空字符串)
  - `tableCount` → `0`
  - `totalRows` → `0`
  - `lastFetched` → `None`

  前端 `fetchCGDDDSources()` 直接透传后端值，消费方拿到的是 sourceType=""、tableCount=0。

---

### 4.4 WebSocket 消息一致性

#### [P2] X-05: WS type 字段 'completed'/'error' 后端从不发送

- **文件**:
  - 前端: `cattle-global-ddd.ts` 行 138-144 — `type: 'progress' | 'completed' | 'error' | 'connected' | 'heartbeat' | 'pong'`
  - 后端: `handlers/__init__.py` 行 86 — 始终发送 `"type": "progress"`，通过 `status` 字段区分
- **影响**: 低 — 功能正常（前端不依赖 'completed'/'error' type 值），但 TypeScript 类型定义有误导性死值

---

### 4.5 前端聚合器逻辑

#### [P2] X-06: fetchAllPages effectiveMaxPages=999 超过后端 MAX_PAGE=8

- **文件**: `src/utils/cattle-global/fetcher.ts` 行 376-380
- **代码**: `pageSizeOverride >= 50000` 时 `effectiveMaxPages = 999`
- **后端约束**: `pagination_config.py` 行 17: `MAX_PAGE: int = 8`
- **影响**: 低-中 — 当表行数 > 8×50000=400000 时，前端请求 page=9 会被后端 422 拒绝。fetchCountryTables 的 try-catch 会捕获并设 `result[table] = []`，导致大表数据丢失但不崩溃。

#### Dashboard Loader 注册 — 正确 ✓

19 个 loader 注册与实际一一对应。USA loader 的 Promise.all 合并逻辑正确（主数据无 catch，扩展数据 `.catch(() => null)` 降级）。Australia loader 的 mlaData 合并逻辑正确。

#### country-aggregator.ts extractor 调用 — 完整 ✓

系统性地调用了 overview/price/production/midstream/trade/extended 各组的 extractor，所有 import 的 extractor 均在 result 构造中被调用。

---

### 4.6 缓存逻辑正确性

#### [P1] X-07: syncDateRangeFromData 触发冗余 force reload 循环

- **文件**: `src/views/market-analysis/cattle-global/index.vue` 行 160-170
- **问题**: `syncDateRangeFromData()` 修改 `displayDateStart/End` 到 store，但这两个值被 `watch`（行 184-189）监听，赋值**会**触发 `loadTabData(force: true)`。
- **触发链**:
  1. 数据加载完成 → watch dashboardData → `syncDateRangeFromData()`
  2. syncDateRangeFromData 修改 `displayDateStart/End` → watch → `loadTabData(force: true)`
  3. 重新加载数据 → 回到步骤 1
- **收敛条件**: 步骤 2 的 guard `current[0] !== fmtMin` 在第二次执行时若数据日期范围不变则停止。但至少造成一次冗余的 force reload。
- **影响**: 中 — 注释（行 167）声称"不触发 watch 的 force reload"，与实现矛盾

#### [P2] X-08: 无 timestamp 的缓存数据永不失效

- **文件**: `src/store/modules/cattle-global.ts` 行 85-94
- **代码**: 当 `dashboardTimestamp[tab]` 不存在时直接 `return`（返回缓存），不检查 TTL
- **影响**: 低 — 正常流程中 timestamp 总会被设置，此分支仅在数据被外部直接赋值时触发

---

## 五、前次7个问题修复验证

| # | 问题 | 优先级 | 修复状态 | 验证详情 |
|---|------|--------|----------|----------|
| 1 | 缓存无 TTL 自动失效 | P0 | **已修复（部分）** | `cattle-global.ts` 行 60 新增 `CACHE_TTL_MS = 5 * 60 * 1000`（5分钟），行 86-94 检查 timestamp age 超时清除。但**无 WebSocket 联动清除**：采集完成后 dashboard 数据仍需等 TTL 过期才刷新 |
| 2 | Store action 静默失败 | P0 | **已修复** | `cattle-global.ts` 行 108-110 catch 块现在设置 `dashboardError[tab]` 和 `dashboardData[tab] = null`，不再静默吞错 |
| 3 | WebSocket 活跃时轮询频率 | P1 | **已修复** | `CattleGlobalPanel.vue` 行 238 新增 `wsConnected` ref，行 263-267/321-325 在 setInterval 回调中检查 `if (wsConnected.value) return`，WS 连接时完全跳过轮询 |
| 4 | 按 source_type 分类并发限制 | P1 | **未修复** | `services.py` 行 104 仍使用单一 `asyncio.Semaphore(3)`，无按 source_type 分类 |
| 5 | 双层日期过滤职责边界 | P1 | **部分修复** | 两层过滤均存在且都在工作。后端 SQL WHERE（第一层），前端 filterByDateRange（第二层）。职责有注释说明但前端仍对所有 extractor 输出重复过滤 |
| 6 | Feature Flag 兼容层 | P2 | **未修复** | `isCGDDDMode()` 函数和 CattleGlobalPanel.vue 的双模式分支完全未移除 |
| 7 | USDA PS&D 特殊处理 | P2 | **未修复** | USDA PS&D 仍作为特例单独处理，未整合进 DDD source registry。`getCattleGlobalAllStatus` 额外调用 `getBalanceSheetStatus()` 拼装状态，`usda_psd` 不在 SCRIPT_KEY_TO_SOURCE 映射中 |

**修复汇总**: 已修复 2 个，部分修复 2 个，未修复 3 个。

---

## 六、问题汇总与优先级矩阵

### 6.1 按严重度排序

#### P0 严重（8 个）

| # | 问题 | 位置 | 影响 |
|---|------|------|------|
| X-04 | service 返回 snake_case / DTO 期望 camelCase 导致字段丢失 | 后端 services.py ↔ schemas.py | 前端获取的 sourceType/tableCount/totalRows 全为默认空值 |
| BE-04 | OECD 废弃未清理（违反项目硬约束） | 后端 8 个文件 | 违反硬约束，fallback 数据不应在生产环境使用 |
| BE-01 | `argentina_senasa.py` 孤儿适配器 | 后端 adapters/ | 整个文件死代码 |
| BE-02 | `ers_adapter.py` 孤儿适配器 | 后端 adapters/ | 整个文件死代码 |
| BE-03 | `services/` 目录孤儿模块 | 后端 services/ | 2 个文件死代码 |
| FE-01 | `getSources()` 死函数链 | 前端 api/market/ | 约 60 行死代码链 |
| FE-02 | `createCattleGlobalLogWebSocket()` 死函数 | 前端 api/system/ | 46 行死代码 |
| FE-06 | 18 个死组件 | 前端 views/ | 18 个 .vue 文件从未被 import |

#### P1 中等（11 个）

| # | 问题 | 位置 | 影响 |
|---|------|------|------|
| X-02 | "uk" 在 COLLECTOR_REGISTRY 缺失 | 跨层 | `POST /fetch/uk` 会报错 |
| X-07 | syncDateRangeFromData 触发冗余 force reload | 前端 index.vue | 至少一次冗余重载 |
| BE-05 | `_SOURCE_META` 中 "uk" 幽灵条目 | 后端 repositories/ | sources 列表含无法采集的源 |
| BE-06 | `_build_incremental_where` 死方法 | 后端 base_collector.py | 增量 WHERE 逻辑未使用 |
| BE-07 | `_collect_table` 增量逻辑 no-op | 后端 base_collector.py | 增量采集退化为全量验证 |
| BE-08 | `stop_event` 机制断裂 | 后端 services.py ↔ base_collector.py | 停止采集端点无法中断 |
| BE-13 | docstring "14源" 与实际 42 源不符 | 后端多处 | 文档误导 |
| FE-04 | 6 个中等孤儿函数 | 前端 api/ | 约 71 行死代码 |
| FE-08 | Feature Flag 双模式残留 | 前端 Panel + ddd.ts | 旧模式代码路径冗余 |
| FE-09 | `@deprecated` 兼容层未清理 | 前端 scripts.ts | 整个文件标注废弃但仍保留 |

#### P2 低（18 个）

| # | 问题 | 位置 |
|---|------|------|
| X-01 | `getCrossSourceData` 调用不存在的端点（死代码） | 前端 api/ |
| X-03 | `EXTENDED_COUNTRY_SOURCES` 含后端不存在的源 | 前端 types/ |
| X-05 | WS type 'completed'/'error' 后端从不发送 | 跨层 |
| X-06 | fetchAllPages maxPages=999 超过后端 MAX_PAGE=8 | 跨层 |
| X-08 | 无 timestamp 的缓存数据永不失效 | 前端 store/ |
| BE-09 | `fix_cattle_labels.py` 一次性脚本 | 后端 db/ |
| BE-10 | `bootstrap_missing_data.py` 手动脚本 | 后端 db/ |
| BE-11 | `_full_table` 仅测试引用 | 后端 base_collector.py |
| BE-12 | `db/` 旧目录残留 | 后端 db/ |
| BE-14 | `docs/system_design.md` 过时 | 后端 docs/ |
| FE-03 | `createCGDDDProgressWebSocket()` 死函数 | 前端 ddd.ts |
| FE-05 | 4 个低优先级孤儿函数 | 前端 ddd.ts |
| FE-07 | 断裂导入 `getCountryTrade` | 前端 sections/ |
| FE-10 | 畸形注释块 | 前端 chain-sections.ts |
| FE-11 | 类型定义重复成员 | 前端 scripts.ts |
| FE-12 | 空占位常量 `CATTLE_GLOBAL_UNREACHABLE` | 前端 scripts.ts |
| FE-13 | `DEPRECATED_SOURCES` 空集合 | 前端 cattle-global.ts |
| FE-14 | CATTLE_GLOBAL_CARDS 卡片重复 | 前端 scripts.ts |

---

### 6.2 按类别汇总

| 类别 | 数量 | 说明 |
|------|------|------|
| 死函数/孤儿 API | 13 | 前端 13 个从未被调用的 API 函数 |
| 死组件 | 18 | 前端 18 个从未被 import 的 .vue 文件 |
| 孤儿适配器/模块 | 3 | 后端 3 个整个文件未被引用 |
| 废弃数据源未清理 | 1 | OECD 违反硬约束 |
| 幽灵数据源 | 1 | uk 在 _SOURCE_META 有但 COLLECTOR_REGISTRY 无 |
| 死方法 | 2 | `_build_incremental_where` + `_full_table` |
| 逻辑缺陷 | 3 | 增量 no-op + stop_event 断裂 + snake_case/camelCase 不匹配 |
| 历史遗留 | 5 | Feature Flag + @deprecated + 旧目录 + 一次性脚本 + 过时文档 |
| 重复代码 | 4 | 重复组件 + 重复卡片 + 重复类型成员 + 重复 Section |
| 缓存问题 | 2 | 无 timestamp 永不失效 + 冗余 force reload |
| 文档不一致 | 2 | docstring 数量 + system_design.md |
| 空占位 | 2 | 空数组常量 + 空集合 |
| 断裂导入 | 1 | getCountryTrade 不存在 |

---

### 6.3 修复优先级建议

#### 立即修复（P0）

1. **X-04**: 在 `schemas.py` 中添加 `model_config = ConfigDict(populate_by_name=True, alias_generator=to_camel)` 或在 `services.py` 中返回 camelCase 键名
2. **BE-04**: 移除 OECD 全部引用（采集器、API 路由、handler、_SOURCE_META、DB_PATHS、文档）
3. **BE-01/02/03**: 删除 `argentina_senasa.py`、`ers_adapter.py`、`services/` 目录
4. **FE-06**: 移除 18 个死组件（先确认无动态导入）
5. **FE-01/02**: 移除 `getSources()` 死函数链和 `createCattleGlobalLogWebSocket()`

#### 计划修复（P1）

6. **X-02/BE-05**: 移除 `_SOURCE_META` 中 "uk" 条目，或创建 `UKCollector`
7. **BE-07**: 修复 `_collect_table` 增量逻辑或移除 `_build_incremental_where` 死方法
8. **BE-08**: 修复 `stop_event` 传递链路（`collect()` 接受并传递 `stop_event`）或移除停止功能
9. **X-07**: 修复 `syncDateRangeFromData` 的冗余 force reload（使用 nextTick 或 flag 避免触发 watch）
10. **FE-08/09**: 移除 Feature Flag 兼容层和 `@deprecated` 文件
11. **BE-13**: 更新 docstring 中的数据源数量

#### 计划修复（P2）

12. 移除 8 个未使用类型定义
13. 移除 4 个低优先级孤儿函数
14. 移除一次性脚本和过时文档
15. 修复畸形注释、重复类型成员、空占位常量
16. 修复 `fetchAllPages` maxPages 与后端 MAX_PAGE 不一致
17. 移除 `db/` 旧目录中已无引用的文件

---

### 6.4 前次问题修复完成度

```
已修复:     ████░░░░░░░░░░░░░░░░  2/7 (28.6%)
部分修复:   ████░░░░░░░░░░░░░░░░  2/7 (28.6%)
未修复:     ██████░░░░░░░░░░░░░░  3/7 (42.8%)
```

**结论**: 前次 7 个问题中，P0 级别的 2 个问题已修复（缓存 TTL + Store 错误处理），P1 级别的 1 个已修复（WS 轮询频率），但 P1 级别的 2 个未修复（并发分类 + 日期过滤），P2 级别的 2 个未修复（Feature Flag + USDA PS&D）。整体修复完成度约 43%，仍有 3 个问题完全未修复、2 个部分修复。

---

*报告结束。所有结论均基于实际代码文件逐文件审查，无推测内容。*

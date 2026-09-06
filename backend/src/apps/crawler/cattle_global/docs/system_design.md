# MLA Statistics API v2 升级 — 系统架构设计

> 作者：高见远（Gao）· 架构师  
> 日期：2025-07-14  
> 项目：cattle-global / MLA 数据采集适配器 v1 → v2

---

## Part A: 系统设计

### 1. 实现方案概述

将 `australia_mla.py` 从旧版 year-shard 采集模式全面升级为 v2 API 的日期范围 + 分页采集模式。核心思路是：**用 `fromDate`/`toDate` 时间窗口替代 year 分片作为增量单位**，对每个 report 按各自必填参数循环发起请求，逐页拉取直到无更多数据，通过新版 `fetch_state_v2` 表记录每个 `(report_id, from_date, to_date)` 窗口的完成状态，实现首次全量（2015-01-01 ~ today）+ 后续增量（last_data_date+1day ~ today）的采集策略。对外接口签名和返回格式不变，MLACollector 无需任何改动。

### 2. 架构设计

#### 2.1 核心技术决策

| 决策点 | 选择 | 理由 |
| --- | --- | --- |
| 分片策略 | 日期范围替代 year 分片 | v2 API 要求 `fromDate`/`toDate`，不再接受 `year` |
| 增量机制 | `fetch_state_v2` 表（新 schema） | 旧 `fetch_state` 的 `slice_key` 设计不适用于日期范围 |
| 分页策略 | 基于 `total number rows` 响应字段判断 | API 每页固定 100 行，page 递增直到返回行数 < 100 |
| HTTP 客户端 | `aiohttp`（现有依赖） | 保持与现有代码一致 |
| 数据库 | `sqlite3`（现有依赖） | 保持与现有代码一致 |

#### 2.2 新旧架构对比

```
旧架构（v1）:
  for year in [2015..now]:
    for shard in [state/category/indicator/...]:
      GET /statistics/api/report/{id}?year=...&state=...  ← 403
      → 写入 mla_report* 表
      → 标记 fetch_state(source, report_id, year_shard)

新架构（v2）:
  for report in REPORTS:
    确定 fromDate/toDate（增量窗口）
    for each 必填参数组合:
      page=1 → GET /report/{id}?fromDate=...&toDate=...&page=1  ← 200 ✓
      判断 total number rows → 翻页
      → 写入 mla_report* 表（表结构不变）
      → 标记 fetch_state_v2(source, report_id, from_date, to_date)
```

#### 2.3 核心函数/类设计

新版 `australia_mla.py` 保持模块级函数风格（与现有代码一致），不引入类：

| 函数 | 职责 | 变化 |
| --- | --- | --- |
| `fetch_australia_mla(source_db_path)` | 入口函数，签名不变 | 内部逻辑全量重写 |
| `_init_db(conn)` | 创建 `fetch_state_v2` + 业务表 | 新增 |
| `_migrate_fetch_state(conn)` | 旧 fetch_state → 重命名为 fetch_state_v1_backup | 新增 |
| `_resolve_date_window(report_id, conn)` | 确定本次采集的 fromDate/toDate | 新增 |
| `_iter_report_params(report_id)` | 生成必填参数组合的迭代器 | 新增（替代 `_get_shards`） |
| `_build_params_v2(report_id, extra_params)` | 构建 v2 API 参数 | 新增（替代 `_build_params`） |
| `_fetch_report_pages(session, report_id, params, conn, table_name)` | 分页拉取单个参数组合的全部数据 | 新增（核心） |
| `_ensure_table_dynamic(conn, table_name, cols, sample)` | 动态建表 | 不变（保留） |
| `_batch_insert(conn, table, cols, rows)` | 批量写入 | 不变（保留） |
| `_ensure_mla_tables(conn)` | 创建元数据表 | 不变（保留） |

#### 2.4 数据流图

```mermaid
flowchart TD
    A[MLACollector._fetch_external] --> B[fetch_australia_mla(source_db_path)]
    B --> C[_init_db: 创建 fetch_state_v2 + 迁移旧表]
    C --> D{遍历 10 个 REPORTS}

    D --> E[report 1,3,4,5,7,8,9,10: 日期范围]
    D --> F[report 2: year×stateID]
    D --> G[report 6: indicatorID 逐个]

    E --> H[_resolve_date_window: 确定 fromDate/toDate]
    F --> H
    G --> H

    H --> I{检查 fetch_state_v2: 已完成?}
    I -->|是| D
    I -->|否| J[_iter_report_params: 生成参数组合]

    J --> K[_fetch_report_pages: 分页循环]
    K --> L[GET /report/{id}?params&page=N]
    L --> M{HTTP 200?}
    M -->|否| N[completed=0, 记录警告]
    M -->|是| O{data 非空?}
    O -->|否| N
    O -->|是| P[_insert_report_data: 写入 mla_report*]
    P --> Q{total number rows > page*100?}
    Q -->|是| L
    Q -->|否| R[标记 fetch_state_v2 completed=1]
    R --> D

    D -->|完成| S[返回 {inserted, skipped, errors}]
    S --> T[MLACollector 返回 FetchResult]
```

### 3. 文件列表

| # | 文件路径 | 操作 | 说明 |
| --- | --- | --- | --- |
| 1 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/australia_mla.py` | **重写** | 主要适配器，约 350 行 |
| 2 | `backend/src/apps/crawler/cattle_global/docs/system_design.md` | **新增** | 本设计文档 |
| 3 | `backend/src/apps/crawler/cattle_global/docs/sequence-diagram.mermaid` | **新增** | 时序图 |
| 4 | `backend/src/apps/crawler/cattle_global/docs/class-diagram.mermaid` | **新增** | 类图 |

> `__init__.py` 中的 import 路径不变，无需修改。

### 4. 数据结构与接口

#### 4.1 fetch_state_v2 表（已确认）

```sql
CREATE TABLE IF NOT EXISTS fetch_state_v2 (
    source TEXT NOT NULL DEFAULT 'australia_mla',
    report_id INTEGER NOT NULL,
    from_date TEXT,
    to_date TEXT,
    completed INTEGER DEFAULT 0,
    row_count INTEGER DEFAULT 0,
    last_data_date TEXT,
    updated_at TEXT,
    PRIMARY KEY (source, report_id, from_date, to_date)
)
```

- `from_date` / `to_date` 可为 NULL（report2 用 year 参数，不需要日期窗口）
- `last_data_date`：记录返回数据中最新日期，供下次增量计算 `fromDate = last_data_date + 1day`

#### 4.2 旧 fetch_state 迁移策略

```
1. ALTER TABLE fetch_state RENAME TO fetch_state_v1_backup
2. CREATE TABLE fetch_state_v2 (...)
3. 正常采集流程（使用 fetch_state_v2）
4. 采集全部完成后，可选: DROP TABLE fetch_state_v1_backup
```

不删除旧表数据，保留作为审计轨迹。迁移函数 `_migrate_fetch_state()` 幂等（检查 fetch_state_v2 是否已存在）。

#### 4.3 REPORTS 配置（v2 版）

```python
REPORTS_V2 = [
    {"id": 1,  "name": "report1_exports",              "desc": "红肉出口",        "param_mode": "date_range"},
    {"id": 2,  "name": "report2_herd",                  "desc": "畜群存栏",        "param_mode": "year_state"},
    {"id": 3,  "name": "report3_slaughter_prod",        "desc": "屠宰与产量",      "param_mode": "date_range"},
    {"id": 4,  "name": "report4_yardings",              "desc": "交易市场到货",    "param_mode": "date_range_category"},
    {"id": 5,  "name": "report5_indicators_by_indicator","desc": "指标价格-按指标", "param_mode": "date_range_indicator"},
    {"id": 6,  "name": "report6_indicators_by_saleyard", "desc": "指标价格-按市场", "param_mode": "indicator_saleyard"},
    {"id": 7,  "name": "report7_global_cattle",         "desc": "全球牛价",        "param_mode": "date_range_country"},
    {"id": 8,  "name": "report8_us_domestic",           "desc": "美国国内牛价",    "param_mode": "date_range"},
    {"id": 9,  "name": "report9_us_import",             "desc": "美国进口肉价",    "param_mode": "date_range"},
    {"id": 10, "name": "report10_nlrs_slaughter",       "desc": "NLRS屠宰",        "param_mode": "date_range_state_species"},
]
```

> 表名对齐 `MLACollector._TABLES` 中的名称（`report4_yardings`, `report5_indicators_by_indicator`, `report6_indicators_by_saleyard`, `report7_global_cattle`）。

#### 4.4 参数模式与迭代逻辑

```mermaid
classDiagram
    class ReportConfig {
        +int id
        +str name
        +str desc
        +str param_mode
    }

    class ParamIterator {
        <<function>>
        +iter_params(report_id, conn) Iterator~dict~
    }

    class DateWindowResolver {
        <<function>>
        +resolve_window(report_id, conn) tuple~str,str~
    }

    class FetchStateV2 {
        +str source
        +int report_id
        +str from_date
        +str to_date
        +int completed
        +int row_count
        +str last_data_date
        +str updated_at
    }

    class PageFetcher {
        <<function>>
        +fetch_report_pages(session, report_id, params, conn, table_name) int
    }

    ReportConfig --> ParamIterator : drives
    ParamIterator --> FetchStateV2 : reads
    DateWindowResolver --> FetchStateV2 : reads/writes
    PageFetcher --> FetchStateV2 : writes
```

**param_mode 与迭代逻辑对应**：

| param_mode | 必填参数 | 迭代维度 | 是否用日期窗口 |
| --- | --- | --- | --- |
| `date_range` | fromDate, toDate | 无（直接请求） | ✅ |
| `date_range_category` | category, fromDate, toDate | category ∈ [Cattle,Sheep,Goats,Pigs] | ✅ |
| `date_range_indicator` | indicatorID, fromDate, toDate | indicatorID ∈ 1..N | ✅ |
| `date_range_country` | countryID, fromDate, toDate | countryID ∈ [AUS,USA] | ✅ |
| `date_range_state_species` | stateID, species, fromDate, toDate | stateID×species | ✅ |
| `year_state` | year, stateID | year∈[2015..now] × stateID∈STATES | ❌（用 year） |
| `indicator_saleyard` | indicatorID | indicatorID ∈ 1..N + 可选 saleyardID | ✅ |

### 5. 采集流程（时序图）

```mermaid
sequenceDiagram
    participant MC as MLACollector
    participant FA as fetch_australia_mla
    participant DB as SQLite (cattle_australia.db)
    participant API as MLA API v2

    MC->>FA: fetch_australia_mla(source_db_path)
    FA->>DB: _init_db(): 迁移 fetch_state → fetch_state_v1_backup
    FA->>DB: CREATE TABLE IF NOT EXISTS fetch_state_v2
    FA->>DB: _ensure_mla_tables()

    loop 每个 report ∈ REPORTS_V2
        FA->>FA: _resolve_date_window(report_id)
        alt 首次采集（fetch_state_v2 无记录）
            FA->>FA: fromDate = '2015-01-01', toDate = today
        else 增量采集
            FA->>DB: SELECT MAX(last_data_date) FROM fetch_state_v2 WHERE report_id=?
            FA->>FA: fromDate = last_data_date + 1day, toDate = today
        end

        FA->>DB: SELECT completed FROM fetch_state_v2 WHERE (report_id, from_date, to_date)
        alt 已完成
            FA->>FA: skip, continue
        end

        loop 每个参数组合（_iter_report_params）
            FA->>FA: _build_params_v2(report_id, extra_params)

            loop 分页（page=1,2,3...）
                FA->>API: GET /report/{id}?fromDate=...&toDate=...&page=N
                API-->>FA: {"message":"Data returned","total number rows":250,"data":[...]}

                alt HTTP != 200
                    FA->>FA: logger.warning, errors++
                    FA->>DB: INSERT fetch_state_v2 completed=0
                    FA->>FA: break (不阻塞其他 report)
                else data 为空
                    FA->>FA: logger.warning
                    FA->>DB: INSERT fetch_state_v2 completed=0
                    FA->>FA: break
                else 正常数据
                    FA->>DB: _ensure_table_dynamic(mla_report*)
                    FA->>DB: _batch_insert(mla_report*, rows)
                    FA->>FA: inserted += count

                    alt total number rows > page*100
                        FA->>FA: page++, await sleep(DELAY)
                    else 最后一页
                        FA->>DB: INSERT fetch_state_v2 completed=1, row_count, last_data_date
                        FA->>FA: break pagination
                    end
                end
            end

            FA->>FA: await asyncio.sleep(DELAY)
        end
    end

    FA-->>MC: {"inserted": N, "skipped": 0, "errors": E}
```

### 6. Anything UNCLEAR

1. **report2 的 year 参数范围**：v2 API 是否仍然接受 2015 年作为起始？假设与 v1 一致（2015 ~ 当前年份）。
2. **report6 的 indicator 范围**：旧代码用 1-50 遍历 indicator，新 API 的 indicatorID 范围是否相同？假设继续用 1-50，可通过 API 返回空数据自然停止。
3. **saleyardID 的来源**：report4 和 report6 支持可选 saleyardID 参数，是否需要从 `saleyards` 表动态获取？假设：report6 首次按 indicator 逐个拉取（不用 saleyardID），后续增量可按需细化。
4. **report2 是否仍用 v1 端点**：PRD 说 report2 仍用 `year` 参数，但端点是否也变为 `/report/2`？假设是，参数用 v2 命名（`stateID` 而非 `state`）。
5. **旧 `fetch_state` 中的 5300 条记录**：全部标记为 v1 遗留，不迁移到 v2，因为新旧分片维度完全不同（year_shard vs date_range）。

---

## Part B: 任务分解

### 7. Required Packages

无需新增依赖。现有依赖已满足：

```
- aiohttp (现有): HTTP 异步客户端
- sqlite3 (内置): 数据库
- asyncio (内置): 异步框架
- logging (内置): 日志
- datetime (内置): 日期处理
```

### 8. Task List

#### T01: 项目基础设施 — 常量定义 + 配置 + DB 初始化

**Task ID**: T01  
**Task Name**: 新版常量定义、REPORTS_V2 配置、fetch_state_v2 建表与迁移逻辑  
**Source Files**:

- `backend/src/apps/crawler/cattle_global/infrastructure/adapters/australia_mla.py`（重写文件头部 + 常量 + 初始化函数）

**具体内容**:

1. 更新模块 docstring，描述 v2 API 变更
2. 更新 `BASE_URL` 常量（端点路径从 `/statistics/api/report/` → `/report/`）
3. 定义 `REPORTS_V2` 列表（含 param_mode）
4. 定义 `STATES`, `CATEGORIES`, `START_DATE`（'2015-01-01'）, `PAGE_SIZE`（100）, `MAX_PAGES`（安全上限 500）
5. 实现 `_init_db(conn)`：创建 `fetch_state_v2` 表 + 调用 `_ensure_mla_tables()`
6. 实现 `_migrate_fetch_state(conn)`：`ALTER TABLE fetch_state RENAME TO fetch_state_v1_backup`（幂等检查）
7. 保留 `_ensure_mla_tables()`, `_ensure_table_dynamic()`, `_batch_insert()` 不变

**Dependencies**: 无  
**Priority**: P0

---

#### T02: 数据层 — 日期窗口解析 + 参数迭代器 + 参数构建

**Task ID**: T02  
**Task Name**: 增量日期窗口计算、参数组合迭代、v2 API 参数构建  
**Source Files**:

- `backend/src/apps/crawler/cattle_global/infrastructure/adapters/australia_mla.py`（新增 3 个核心函数）

**具体内容**:

1. 实现 `_resolve_date_window(report_id, conn) -> tuple[str, str]`：
   - 查询 `fetch_state_v2` 中该 report 的 `MAX(last_data_date)`
   - 无记录 → `('2015-01-01', date.today().isoformat())`
   - 有记录 → `(last_data_date + 1day, date.today().isoformat())`
   - 若 fromDate >= toDate → 返回 (None, None) 表示无需采集
2. 实现 `_iter_report_params(report_id, conn) -> Iterator[dict]`：
   - 根据 `param_mode` 返回参数组合迭代器
   - `date_range` → `[{}]`（仅一个空组合，日期由外层注入）
   - `date_range_category` → `[{"category": c} for c in CATEGORIES]`
   - `date_range_indicator` → `[{"indicatorID": i} for i in range(1, 51)]`
   - `date_range_country` → `[{"countryID": c} for c in ["AUS", "USA"]]`
   - `date_range_state_species` → `[{"stateID": s, "species": sp} for s in STATES for sp in ["Cattle", "Sheep"]]`
   - `year_state` → `[{"year": y, "stateID": s} for y in range(2015, now+1) for s in STATES]`
   - `indicator_saleyard` → `[{"indicatorID": i} for i in range(1, 51)]`（不含 saleyardID）
3. 实现 `_build_params_v2(report_id, date_from, date_to, extra_params) -> dict`：
   - 合并 fromDate/toDate + extra_params
   - report2 特殊处理：用 `year` + `stateID`，不加 fromDate/toDate

**Dependencies**: T01  
**Priority**: P0

---

#### T03: 核心采集逻辑 — 分页拉取 + 数据写入 + 错误处理

**Task ID**: T03  
**Task Name**: 分页循环、HTTP 请求、响应解析、数据写入、fetch_state_v2 状态更新  
**Source Files**:

- `backend/src/apps/crawler/cattle_global/infrastructure/adapters/australia_mla.py`（新增 `_fetch_report_pages` + `_insert_report_data` 微调）

**具体内容**:

1. 实现 `_fetch_report_pages(session, report_id, params, conn, table_name) -> tuple[int, int]`：
   - 循环 page=1..MAX_PAGES
   - `params["page"] = page`
   - `GET {BASE_URL}/report/{report_id}?{params}`
   - HTTP 非 200 → `completed=0`，返回 `(0, 1)`
   - 解析 JSON → `{"message": ..., "total number rows": N, "data": [...]}`
   - data 为空 → `completed=0`，返回 `(0, 1)`
   - 调用 `_insert_report_data(conn, table_name, data)` 写入
   - 提取 `last_data_date` = data 中最大日期值（遍历查找）
   - `total number rows > page * 100` → page++，sleep(DELAY)
   - 最后一页 → `INSERT INTO fetch_state_v2 completed=1`，返回 `(inserted, 0)`
   - 异常捕获 → logger.error，`completed=0`，errors++
2. 保留 `_insert_report_data(conn, table, rows)` 逻辑不变（调用 `_ensure_table_dynamic` + `_batch_insert`）
3. `last_data_date` 提取逻辑：遍历 data 行，查找日期字段（尝试 `date`, `Date`, `period`, `Period` 等键名），取最大值

**Dependencies**: T02  
**Priority**: P0

---

#### T04: 主流程编排 — fetch_australia_mla 入口函数重写

**Task ID**: T04  
**Task Name**: 主入口函数重写，串联所有子函数，保持对外接口兼容  
**Source Files**:

- `backend/src/apps/crawler/cattle_global/infrastructure/adapters/australia_mla.py`（重写 `fetch_australia_mla` 函数）

**具体内容**:

1. 重写 `fetch_australia_mla(source_db_path: str) -> dict`：
   - 签名不变
   - `conn = sqlite3.connect(source_db_path)` + WAL/Synchronous pragma
   - 调用 `_migrate_fetch_state(conn)`（迁移旧表）
   - 调用 `_init_db(conn)`（建新表）
   - `async with aiohttp.ClientSession(timeout=...) as session:`
   - `for report in REPORTS_V2:` 主循环
     - 调用 `_resolve_date_window(report_id, conn)`
     - 若窗口为 None → continue
     - 检查 `fetch_state_v2` 是否已完成 → 跳过
     - `for extra_params in _iter_report_params(report_id, conn):`
       - `params = _build_params_v2(report_id, from_date, to_date, extra_params)`
       - `inserted, errors = await _fetch_report_pages(...)`
       - 汇总统计
       - `await asyncio.sleep(DELAY)`
   - `finally: conn.close()`
   - 返回 `{"inserted": total, "skipped": 0, "errors": total_errors}`
2. 异常处理：任何未捕获异常记录 logger.error，不 crash，errors 计数递增

**Dependencies**: T03  
**Priority**: P0

---

#### T05: 集成验证 — 端到端测试 + 日志审查 + 文档

**Task ID**: T05  
**Task Name**: 集成测试、日志验证、文档完善  
**Source Files**:

- `backend/src/apps/crawler/cattle_global/infrastructure/adapters/australia_mla.py`（可能微调）
- `backend/src/apps/crawler/cattle_global/docs/system_design.md`（补充实际运行结果）

**具体内容**:

1. 手动运行一次采集，验证：
   - `fetch_state_v2` 正确记录每个 report 的完成状态
   - `mla_report*` 表有新数据写入
   - report6 和 report2 正常启用并有数据
   - HTTP 错误场景下 completed=0
2. 检查日志输出：每个 report 的 inserted/errors 统计清晰
3. 验证 MLACollector 调用链路正常（无需修改）
4. 更新 `__init__.py` 中 docstring 描述（如需要）

**Dependencies**: T04  
**Priority**: P1

---

### 9. Shared Knowledge

跨文件约定与常量：

```python
# 全局常量
SOURCE = "australia_mla"
BASE_URL = "https://api-mlastatistics.mla.com.au"
DELAY = 1.5  # 请求间隔秒数
MAX_RETRIES = 3
START_DATE = "2015-01-01"
PAGE_SIZE = 100
MAX_PAGES = 500  # 安全上限，防止无限循环

# 澳大利亚州列表（v2 用 stateID 参数名，值不变）
STATES = ["NSW", "SA", "VIC", "QLD", "WA", "TAS"]

# 品类列表
CATEGORIES = ["Cattle", "Sheep", "Goats", "Pigs"]

# API 响应格式约定
# - 成功: {"message": "Data returned", "total number rows": N, "data": [...]}
# - data 中字段名与旧 API 一致，无需映射
# - 分页: page 参数从 1 开始，每页默认 100 行

# 数据库约定
# - 连接使用 WAL 模式 + synchronous=OFF（性能优化）
# - 所有 INSERT 使用 INSERT OR IGNORE（去重）
# - 动态建表基于首行数据推断列类型（int/float → REAL，其他 → TEXT）

# 错误处理约定
# - HTTP 非 200 → completed=0，不标记完成，记录 warning
# - 空数据 → completed=0，不标记完成，记录 warning
# - 异常 → completed=0，记录 error，不阻塞其他 report
# - 不重试（与旧代码行为一致）

# 增量策略
# - 首次: fromDate = 2015-01-01, toDate = today
# - 后续: fromDate = last_data_date + 1 day, toDate = today
# - 若 fromDate >= toDate → 跳过该 report
```

### 10. Task Dependency Graph

```mermaid
graph TD
    T01["T01: 常量定义 + DB 初始化"]
    T02["T02: 日期窗口 + 参数迭代器"]
    T03["T03: 分页拉取 + 数据写入"]
    T04["T04: 主流程编排"]
    T05["T05: 集成验证"]

    T01 --> T02
    T02 --> T03
    T03 --> T04
    T04 --> T05
```

---

### 11. 待明确事项（架构层面）

| # | 问题 | 影响 | 建议 |
| --- | --- | --- | --- |
| 1 | report2 v2 API 是否仍接受 `year` 参数？还是也改用 `fromDate`/`toDate`？ | 决定 report2 的参数构建逻辑 | PRD 说 report2 用 `year, stateID`，按此实现 |
| 2 | report6 的 indicatorID 范围（v2 是否仍是 1-50？） | 决定 indicator 迭代次数 | 硬编码 1-50，API 返回空数据自然终止 |
| 3 | `last_data_date` 字段名在 v2 响应中是什么？（`date`? `Date`? `period`?） | 影响增量日期提取逻辑 | 遍历 data 中常见日期字段名，取最大值；如无法确定，用 `toDate` 作为 fallback |
| 4 | report4 和 report6 的 `saleyardID` 是否需要从 `saleyards` 表动态获取？ | 影响参数组合数量 | 首次不传 saleyardID（获取全部），后续增量可细化 |
| 5 | `fromDate`/`toDate` 格式：`YYYY-MM-DD` 还是 `DD/MM/YYYY`？ | 影响参数格式化 | 假设 `YYYY-MM-DD`（ISO 格式），与 SQLite 日期一致 |

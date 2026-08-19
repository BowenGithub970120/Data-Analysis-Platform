# 加拿大联邦屠宰数据源接入 — 系统架构设计与任务分解

> 范围：接入 AAFC 官方屠宰真实数据，替换 "Total disposition" 代理指标，支持按品类分组展示技术栈：后端 Python 3.12+ / aiohttp + sqlite3；前端 Vue 3 + TypeScript + ECharts 配套图：`docs/class-diagram-slaughter.mermaid`（类/类型关系）、`docs/sequence-diagram-slaughter.mermaid`（调用时序）

---

## Part A: 系统架构设计

### 1. 实现方案（Implementation Approach）

#### 1.1 核心挑战与选型

| 难点 | 方案 |
| --- | --- |
| AAFC CSV 公开访问，无需 VPN | 直接 `aiohttp` GET，无代理配置。与现有 StatCan adapter（需要 `STATCAN_PROXY`）完全独立 |
| CSV 列名含法英双语 + 空格 | 沿用现有 `canada_adapter.py` 的 `_normalize_key()` 函数风格，映射为 snake_case |
| 品类过滤（仅 Cattle/Calves） | Python 层过滤 `MjrCmdtyEn == "Cattle"` 或 `"Calves"`，排除猪羊鸡等无关品类 |
| 周度→月度聚合 | 按 `EndDt` 所在月份归属（简单方案），`SUM(NumHd)` 聚合 |
| 增量采集 | 新建 adapter 中实现 `fetch_state` 检查，记录 `last_end_dt` 作为增量 key |
| 现有 `_TABLES` 列表注册 | 在 `canada_collector.py` 的 `_TABLES` 中添加两张新表名即可，基类 `BaseCollector` 自动遍历 |
| 前端 slaughterProduction 替换 | 修改 `extractors-core.ts` 中 `case 'canada'` 分支，从 `canada_federal_slaughter_monthly` 读数据 |
| 品类堆叠柱状图 | 新增 `extractCanSlaughterByCategory`，返回 `CategoryBreakdownItem[]`，前端复用现有堆叠组件 |

#### 1.2 架构模式

沿用现有分层架构，无新依赖、无新增框架：

```
┌─ 采集层 (Adapter) ─────────────────────────────────────┐
│  canada_slaughter_adapter.py                             │
│  ┌─ download_weekly_csv()  → 下载 AAFC CSV              │
│  └─ aggregate_monthly()    → 周→月聚合                   │
├─ 调度层 (Collector) ────────────────────────────────────┤
│  canada_collector.py  [修改]                             │
│  ┌─ _TABLES 新增两张表名                                │
│  └─ _fetch_external() 调用 adapter                      │
├─ 数据层 (SQLite) ───────────────────────────────────────┤
│  cattle_canada.db                                        │
│  ┌─ canada_federal_slaughter_weekly   (原始周度)        │
│  └─ canada_federal_slaughter_monthly  (月度聚合)        │
├─ 提取层 (Extractor) ────────────────────────────────────┤
│  extractors-core.ts  [修改]                              │
│  ┌─ extractSlaughterProduction('canada') → 读月度表     │
│  └─ extractCanSlaughterByCategory()     → 品类分解      │
├─ 展示层 (UI) ───────────────────────────────────────────┤
│  CountryOverview / CountryExtended                       │
│  ┌─ slaughterProduction 折线/面积图                     │
│  └─ canadaSlaughterByCategory 堆叠柱状图                │
└──────────────────────────────────────────────────────────┘
```

#### 1.3 关键技术决策

1. **新建独立 adapter**：AAFC CSV 与 StatCan ZIP 下载方式、数据格式、网络要求完全不同，新建 `canada_slaughter_adapter.py` 更清晰
2. **保留周度原始表**：PRD 建议保留，未来可按周展示。周度表为 raw data，月度表为聚合视图
3. **月度聚合规则**：跨月周按 `EndDt_DtFin` 所在月份归属。例如：2025-05-28 ~ 2025-06-03 归属 6 月
4. **增量逻辑**：检查 `fetch_state` 表中 `source='canada' AND dataset='slaughter'` 的 `last_end_dt`，只下载/处理新周
5. **品类枚举映射**：Steers→阉牛, Heifers→小母牛, Cows→母牛, Bulls→公牛, Calves→犊牛

---

### 2. 文件列表（File List）

| 状态 | 文件路径 | 说明 |
| --- | --- | --- |
| 🆕 新建 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/canada_slaughter_adapter.py` | AAFC CSV 下载 + 过滤 + 写入周度表 + 月度聚合 |
| ✏️ 修改 | `backend/src/apps/crawler/cattle_global/infrastructure/collectors/canada_collector.py` | `_TABLES` 新增两张表；`_fetch_external()` 调用 slaughter adapter |
| ✏️ 修改 | `src/utils/cattle-global/extractors-core.ts` | `extractSlaughterProduction` case 'canada' 改为读 `canada_federal_slaughter_monthly`；新增 `extractCanSlaughterByCategory` |
| ✏️ 修改 | `src/types/cattle-global/country.ts` | `CountryExtended` 新增 `canadaSlaughterByCategory: CategoryBreakdownItem[]` |
| ✏️ 修改 | `src/utils/cattle-global/extractors-extended.ts` | 新增 `extractCanSlaughterByCategory` 函数实现 |
| ✏️ 修改 | `src/utils/cattle-global/fetcher.ts` | `COUNTRY_META_MAP` canada.slaughter 更新 source/frequency |
| ✏️ 修改 | `src/utils/cattle-global/country-aggregator.ts` | 调用 `extractCanSlaughterByCategory`，写入 `extended.canadaSlaughterByCategory` |
| 🆕 新建 | `docs/system_design_slaughter.md` | 本文档 |
| 🆕 新建 | `docs/class-diagram-slaughter.mermaid` | 类型/类关系图 |
| 🆕 新建 | `docs/sequence-diagram-slaughter.mermaid` | 调用时序图 |

---

### 3. 数据结构与接口（Data Structures & Interfaces）

#### 3.1 后端 Python — Adapter 函数签名

```python
# canada_slaughter_adapter.py

AAFC_CSV_URL = "https://od-do.agr.gc.ca/WeeklyRedMeatSlaughter_AbattageAnimauxViandeRougeHebdomadaire.csv"

# 品类过滤白名单
CATTLE_CATEGORIES = {"Cattle", "Calves"}

# 品类 → 中文标签映射
CATEGORY_LABELS_CN: dict[str, str] = {
    "Steers": "阉牛",
    "Heifers": "小母牛",
    "Cows": "母牛",
    "Bulls": "公牛",
    "Calves": "犊牛",
}

async def fetch_slaughter_csv(source_db_path: str, full_refresh: bool = False) -> dict:
    """下载 AAFC Weekly Red Meat Slaughter CSV → 过滤牛类 → 写入周度表 → 聚合写入月度表。

    Args:
        source_db_path: 源 DB 路径（cattle_canada.db）
        full_refresh: 是否全量刷新（忽略增量 checkpoint）

    Returns:
        {"inserted_weekly": int, "inserted_monthly": int, "errors": int}
    """

def _filter_cattle_rows(reader: csv.DictReader) -> list[dict]:
    """过滤：只保留 MjrCmdtyEn == 'Cattle' 或 'Calves' 的行。"""

def _normalize_row(row: dict) -> dict:
    """清理列名 + 类型转换。EndDt→end_dt, MjrCmdtyEn→commodity_en, NumHd→head_count。"""

def _ensure_weekly_table(conn: sqlite3.Connection) -> None:
    """确保 canada_federal_slaughter_weekly 表存在。"""

def _ensure_monthly_table(conn: sqlite3.Connection) -> None:
    """确保 canada_federal_slaughter_monthly 表存在。"""

def _aggregate_monthly(conn: sqlite3.Connection) -> int:
    """从周度表聚合生成月度数据，INSERT OR REPLACE 写入月度表。"""
```

#### 3.2 数据库 DDL

```sql
-- 周度原始表（联邦检验口径，~95%覆盖率）
CREATE TABLE IF NOT EXISTS canada_federal_slaughter_weekly (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    end_dt TEXT NOT NULL,             -- YYYY-MM-DD, 周结束日期
    commodity_en TEXT NOT NULL,       -- Cattle / Calves
    commodity_fr TEXT,                -- Bovins / Veaux
    category_en TEXT NOT NULL,        -- Steers / Heifers / Cows / Bulls / Calves
    category_fr TEXT,                 -- 法语分类
    head_count INTEGER NOT NULL,      -- 屠宰头数
    UNIQUE(end_dt, commodity_en, category_en)
);

-- 月度聚合表
CREATE TABLE IF NOT EXISTS canada_federal_slaughter_monthly (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    month TEXT NOT NULL,              -- YYYY-MM
    commodity_en TEXT NOT NULL,       -- Cattle / Calves
    category_en TEXT NOT NULL,        -- Steers / Heifers / Cows / Bulls / Calves
    head_count INTEGER NOT NULL,      -- 月度总头数
    week_count INTEGER DEFAULT 0,     -- 该月包含的周数
    UNIQUE(month, commodity_en, category_en)
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_slaughter_weekly_end_dt ON canada_federal_slaughter_weekly(end_dt);
CREATE INDEX IF NOT EXISTS idx_slaughter_weekly_commodity ON canada_federal_slaughter_weekly(commodity_en);
CREATE INDEX IF NOT EXISTS idx_slaughter_monthly_month ON canada_federal_slaughter_monthly(month);
CREATE INDEX IF NOT EXISTS idx_slaughter_monthly_commodity ON canada_federal_slaughter_monthly(commodity_en);
```

#### 3.3 前端 TypeScript — 类型定义

```ts
// src/types/cattle-global/country.ts

// 已有类型 CategoryBreakdownItem 可直接复用:
// export interface CategoryBreakdownItem {
//   date: string
//   category: string
//   head: number
// }

// CountryExtended 新增字段:
// canadaSlaughterByCategory: CategoryBreakdownItem[]
```

#### 3.4 采集器 Collector 修改

```python
# canada_collector.py — _TABLES 列表新增:
_TABLES: list[str] = [
    # ... 现有 9 张表 ...
    "canada_federal_slaughter_weekly",
    "canada_federal_slaughter_monthly",
]

# _fetch_external() 方法新增调用:
async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
    # ... 现有 StatCan 调用 ...

    # AAFC Slaughter (无需 VPN)
    try:
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.canada_slaughter_adapter import (
            fetch_slaughter_csv,
        )
        result = await fetch_slaughter_csv(self._source_db_path, full_refresh=full_refresh)
        total_inserted += result["inserted_weekly"] + result["inserted_monthly"]
        total_errors += result["errors"]
    except Exception as e:
        logger.exception("AAFC Slaughter fetch failed: %s", e)
        total_errors += 1
```

---

### 4. 程序调用流程（Program Call Flow）

#### 4.1 采集流程（后端）

```
canada_collector.collect()
  └─ _fetch_external()
       ├─ [原有] fetch_canada(source_db_path) → StatCan CSV
       └─ [新增] fetch_slaughter_csv(source_db_path)
            ├─ aiohttp GET AAFC_CSV_URL
            ├─ csv.DictReader 解析
            ├─ 过滤: MjrCmdtyEn ∈ {Cattle, Calves}
            ├─ _normalize_row() 清理
            ├─ _ensure_weekly_table() → 写入周度表
            ├─ _aggregate_monthly() → 聚合写入月度表
            └─ 更新 fetch_state(source='canada', dataset='slaughter')
  └─ [基类] 遍历 _TABLES → _collect_table()
       ├─ canada_federal_slaughter_weekly  → 验证+checkpoint
       └─ canada_federal_slaughter_monthly → 验证+checkpoint
```

#### 4.2 前端数据流

```
用户打开 Canada Tab
  └─ fetcher.getCountryOverview('canada')
       └─ fetchCountryTables('canada') → 拉取所有表（含新表）
       └─ aggregateCountryData('canada', tables)
            ├─ extractSlaughterProduction('canada', tables)
            │    └─ case 'canada':
            │         └─ 读 canada_federal_slaughter_monthly
            │              ├─ Cattle 总屠宰 = SUM(head_count) WHERE commodity_en='Cattle'
            │              └─ 按 month 聚合为 ProductionItem[]
            └─ [P1] extractCanSlaughterByCategory('canada', tables)
                 └─ 读 canada_federal_slaughter_monthly
                      └─ 按 (month, category_en) 分组 → CategoryBreakdownItem[]
  └─ CountryOverviewSection 渲染
       ├─ slaughterProduction → 折线图（月度总屠宰）
       └─ [P1] canadaSlaughterByCategory → 品类堆叠柱状图
```

---

### 5. 任务分解（Task Decomposition）

#### 5.1 所需依赖包

| 语言       | 包名               | 用途                            |
| ---------- | ------------------ | ------------------------------- |
| Python     | `aiohttp` (已有)   | HTTP 下载 CSV                   |
| Python     | `csv` (标准库)     | CSV 解析                        |
| Python     | `sqlite3` (标准库) | 数据库操作                      |
| TypeScript | 无新依赖           | 复用现有 ECharts + Element Plus |

#### 5.2 任务列表

| Task ID | 任务名称 | 源文件 | 依赖 | 优先级 |
| --- | --- | --- | --- | --- |
| **T01** | **后端：Slaughter Adapter + Collector 注册** | `canada_slaughter_adapter.py` (新建), `canada_collector.py` (修改) | 无 | **P0** |
| **T02** | **前端：extractors-core.ts 修正 + fetcher 元数据更新** | `extractors-core.ts` (修改), `fetcher.ts` (修改) | T01 | **P0** |
| **T03** | **前端：品类堆叠柱状图 extractor + 类型定义** | `extractors-extended.ts` (修改), `country.ts` (修改) | T01 | **P1** |
| **T04** | **前端：聚合器集成 + UI 图表标题/标注更新** | `country-aggregator.ts` (修改), `CountryOverviewSection.vue` (修改) | T02, T03 | **P0/P1** |
| **T05** | **数据初始化 + 偏差分析 + 屠宰率** | 数据脚本 (新建), 验证文档 | T01, T02 | **P0/P2** |

#### 5.3 任务详情

##### T01: 后端 Slaughter Adapter + Collector 注册 [P0]

**文件**：

- 🆕 `backend/src/apps/crawler/cattle_global/infrastructure/adapters/canada_slaughter_adapter.py`
- ✏️ `backend/src/apps/crawler/cattle_global/infrastructure/collectors/canada_collector.py`

**内容**：

1. 新建 adapter，实现 `fetch_slaughter_csv(source_db_path, full_refresh)`
2. CSV 下载（aiohttp，无需 proxy）、CSV 解析、Cattle/Calves 过滤
3. 周度表建表 + INSERT OR IGNORE（`UNIQUE(end_dt, commodity_en, category_en)` 去重）
4. 月度聚合：`INSERT OR REPLACE INTO canada_federal_slaughter_monthly SELECT strftime('%Y-%m', end_dt) AS month, commodity_en, category_en, SUM(head_count), COUNT(DISTINCT end_dt) FROM canada_federal_slaughter_weekly GROUP BY month, commodity_en, category_en`
5. `fetch_state` 增量逻辑：记录 `last_end_dt`
6. 修改 `canada_collector.py`：`_TABLES` 添加两张表，`_fetch_external()` 调用新 adapter

##### T02: 前端 extractors-core.ts 修正 + fetcher 元数据 [P0]

**文件**：

- ✏️ `src/utils/cattle-global/extractors-core.ts`
- ✏️ `src/utils/cattle-global/fetcher.ts`

**内容**：

1. `extractSlaughterProduction` case 'canada'：改为读 `canada_federal_slaughter_monthly`，`Cattle` 品类按 month 聚合总头数
2. `extractStackedSlaughter` case 'canada'：改为读 `canada_federal_slaughter_monthly` 按 supply/disposition 不再适用，暂时保持现有行为或更新为按品类
3. `COUNTRY_META_MAP.canada.slaughter`：source 改为 `"AAFC Federal Slaughter"`，frequency 改为 `"周度→月度聚合"`

##### T03: 前端品类堆叠柱状图 extractor + 类型 [P1]

**文件**：

- ✏️ `src/utils/cattle-global/extractors-extended.ts`
- ✏️ `src/types/cattle-global/country.ts`

**内容**：

1. 新增 `extractCanSlaughterByCategory(countryId, tables): CategoryBreakdownItem[]`
   - 读 `canada_federal_slaughter_monthly`，按 `(month, category_en)` 分组
   - 仅返回 `commodity_en='Cattle'` 的数据（不含 Calves）
   - category 映射：Steers→阉牛, Heifers→小母牛, Cows→母牛, Bulls→公牛
2. `CountryExtended` 新增 `canadaSlaughterByCategory: CategoryBreakdownItem[]`（已有类型 `CategoryBreakdownItem` 直接复用）

##### T04: 前端聚合器集成 + UI 更新 [P0/P1]

**文件**：

- ✏️ `src/utils/cattle-global/country-aggregator.ts`
- ✏️ `src/views/market-analysis/cattle-global/components/sections/CountryOverviewSection.vue`（或相应 Section）

**内容**：

1. 聚合器中调用 `extractCanSlaughterByCategory('canada', tables)`，写入 `extended.canadaSlaughterByCategory`
2. 图表标题/标注更新：`slaughterProduction` 卡片标题从 "≈ 屠宰量（Total disposition）" 改为 "联邦屠宰量（AAFC 周度×月度）"
3. 新增品类堆叠柱状图卡片（P1）：`canadaSlaughterByCategory` → 5 类牛堆叠柱状图
4. 口径说明文案更新

##### T05: 数据初始化 + 偏差分析 + 屠宰率 [P0/P2]

**文件**：

- 🆕 `scripts/init_canada_slaughter.py`（或通过 collector 首次全量采集）
- 🆕 `docs/canada-slaughter-audit.md`（偏差分析报告）

**内容**：

1. **P0**: 执行 `full_refresh=True` 全量初始化，拉取 1997-至今全部数据
2. **P0**: 验证前端图表数据正确显示
3. **P2**: 新旧偏差分析——对比 `Total disposition` 代理指标 vs AAFC 联邦屠宰，量化差异
4. **P2**: 屠宰率计算——结合 `statcan_cattle_supply_disp` 的 supply 数据，计算联邦屠宰率

---

### 6. 任务依赖图

```mermaid
graph TD
    T01[T01: 后端 Adapter + Collector] --> T02[T02: 前端 extractors-core + fetcher]
    T01 --> T03[T03: 品类 extractor + 类型]
    T02 --> T04[T04: 聚合器集成 + UI]
    T03 --> T04
    T01 --> T05[T05: 数据初始化 + 偏差分析]
    T02 --> T05
```

---

### 7. 共享知识（Shared Knowledge）

#### 7.1 日期格式

- 周度表 `end_dt`：ISO 8601 日期格式 `YYYY-MM-DD`
- 月度表 `month`：`YYYY-MM`
- 前端 `normDate()`：统一标准化为 `YYYY-MM-DD`（月度补充 `-01`）

#### 7.2 品类枚举

| AAFC 英文 | 中文标签 | 所属 commodity |
| --------- | -------- | -------------- |
| Steers    | 阉牛     | Cattle         |
| Heifers   | 小母牛   | Cattle         |
| Cows      | 母牛     | Cattle         |
| Bulls     | 公牛     | Cattle         |
| Calves    | 犊牛     | Calves         |

#### 7.3 口径标注文案

```
数据口径：加拿大联邦检验屠宰（AAFC），覆盖约 95% 全国屠宰量
频率：周度原始数据 → 月度聚合
跨月周归属：按 EndDt 所在月份
```

#### 7.4 增量采集 Key

- `fetch_state` 记录：`source='canada', dataset='slaughter', slice_key='full'`
- `last_key` 字段存储最新 `end_dt`（如 `2025-07-26`）
- 增量逻辑：只下载 CSV 中 `end_dt > last_key` 的新行

#### 7.5 CSV 列映射

| CSV 原始列名            | 规范化后     | 类型              |
| ----------------------- | ------------ | ----------------- |
| EndDt_DtFin             | end_dt       | TEXT (YYYY-MM-DD) |
| MjrCmdtyEn_PrdtPrncplAn | commodity_en | TEXT              |
| MjCmdtyFr_PrdtPrncplFr  | commodity_fr | TEXT              |
| CtgryEn_CtgrieAn        | category_en  | TEXT              |
| CtgryFr_CtgrieFr        | category_fr  | TEXT              |
| NumHd_NmbTetes          | head_count   | INTEGER           |

#### 7.6 前端表名映射

- 在 `tables` dict 中，表名 key 为 `canada_federal_slaughter_weekly` 和 `canada_federal_slaughter_monthly`（无需前缀，与 `cattle_canada.db` 中的表名一致）

---

### 8. 待明确事项（Anything UNCLEAR）

| # | 问题 | 当前假设 |
| --- | --- | --- |
| 1 | AAFC CSV 文件大小？首次全量加载耗时？ | 假设 CSV < 50MB，aiohttp 直连可在 30s 内完成 |
| 2 | CSV 列 `NumHd_NmbTetes` 是否包含 null/空值？ | 假设全部为有效整数，null 行跳过 |
| 3 | Calves 数据是否需要在前端独立展示？ | P0 只处理 Cattle；Calves 可在 P1 堆叠图中作为第 6 类 |
| 4 | `extractStackedSlaughter` case 'canada' 当前用 supply/disposition，是否也需要替换？ | 建议改为按 Cattle 品类的堆叠（与 P1 堆叠柱状图数据源一致） |
| 5 | 前端品类堆叠柱状图放在哪个 Section？ | 建议放在 `CountryOverviewSection` 的 `production.stacked` 卡片位置 |
| 6 | 周度原始表是否需要在 API 层暴露给前端？ | P0 不暴露，仅月度表供前端使用；P2 可考虑周度折线图 |

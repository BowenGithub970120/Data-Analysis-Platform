# Agridata API 集成 EU Tab 全流程方案

> 版本: v1.0 | 日期: 2026-07-20 | 作者: 齐活林 (Qi)

---

## 一、产品目标

**一句话**: 将 Agridata API 的牛肉/猪肉/羊肉/牛奶周度价格数据接入 cattle_europe.db，填补 EU Tab "无价格数据" 的空白，并在爬虫控制台提供可视化管理。

**具体目标**:

1. EU Tab 的 S2 养殖段和 S3 屠宰段能展示 Agridata 牛肉胴体周度价格趋势图
2. 爬虫控制台 > CattleGlobalPanel 新增 "Agridata" 采集卡片，支持手动触发 + 定时调度
3. 新增 5 张表到 `cattle_europe.db`，与现有 Eurostat 数据共存
4. 采集器遵循现有 `BaseCollector` 架构，注册到 `COLLECTOR_REGISTRY`
5. 前端通过 `CountryUpstreamSection` 现有图表组件渲染，最小化 UI 改动

---

## 二、数据源分析

### 2.1 Agridata API 可用端点

| 端点                           | 频率 | 数据内容                              | 优先级 |
| ------------------------------ | ---- | ------------------------------------- | ------ |
| `/api/beef/prices`             | 周度 | 牛肉胴体价格 (€/100Kg)，按类别/成员国 | **P0** |
| `/api/pigmeat/prices`          | 周度 | 猪肉胴体价格 (€/100Kg)，按等级        | P1     |
| `/api/sheepAndGoat/prices`     | 周度 | 羊肉价格 (€/100Kg)，按类别            | P1     |
| `/api/rawMilk/prices`          | 月度 | 原奶价格 (€/100Kg)                    | P2     |
| `/api/dairy/prices`            | 周度 | 乳制品价格 (€/100Kg)                  | P2     |
| `/api/taxud/weeklyData/import` | 周度 | 海关进口数据                          | P2     |
| `/api/taxud/weeklyData/export` | 周度 | 海关出口数据                          | P2     |

### 2.2 API 参数格式

```
Base URL: https://api.tech.ec.europa.eu/agrifood
方法: GET
日期格式: dd/mm/yyyy
参数:
  - memberStateCodes[]: "EU", "DE", "FR", "IT", "ES", "NL", "PL", "IE", ...
  - categories[]: 从 /api/beef/categories 获取
  - beginDate: "01/01/2010"
  - endDate: "01/07/2026"
```

### 2.3 与现有 Eurostat 数据的互补关系

| 维度         | Eurostat (现有)          | Agridata (新增)                |
| ------------ | ------------------------ | ------------------------------ |
| 牛肉产量     | ✅ euro_meat_prod (月度) | ❌                             |
| 屠宰量       | ✅ euro_slaughter (年度) | ❌                             |
| 存栏量       | ✅ euro_cattle_herds_v2  | ❌                             |
| **牛肉价格** | ❌                       | ✅ beef/prices (周度)          |
| **猪肉价格** | ❌                       | ✅ pigmeat/prices (周度)       |
| **羊肉价格** | ❌                       | ✅ sheepAndGoat/prices (周度)  |
| 牛奶价格     | ✅ euro_milk_price       | ✅ rawMilk/prices (补充)       |
| 贸易         | ✅ comext_beef_trade     | ✅ taxud/weeklyData (更细粒度) |

---

## 三、数据库设计

### 3.1 共用 `cattle_europe.db`

不新建独立 DB，所有新表直接写入现有 `data/cattle_global/cattle_europe.db`。

### 3.2 新增表结构

```sql
-- P0: 牛肉周度价格
CREATE TABLE IF NOT EXISTS agridata_beef_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_state_code TEXT NOT NULL,      -- "EU", "DE", "FR"...
    member_state_name TEXT,
    begin_date TEXT NOT NULL,              -- "01/01/2025"
    end_date TEXT,
    price REAL,                            -- €/100Kg
    unit TEXT DEFAULT '€/100Kg',
    week_number INTEGER,
    year INTEGER,
    category TEXT,                         -- "Adult male indicative price", "Bulls"...
    product_code TEXT,
    fetched_at TEXT DEFAULT (datetime('now'))
);

-- P1: 猪肉周度价格
CREATE TABLE IF NOT EXISTS agridata_pigmeat_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_state_code TEXT NOT NULL,
    member_state_name TEXT,
    begin_date TEXT NOT NULL,
    end_date TEXT,
    price REAL,
    unit TEXT DEFAULT '€/100Kg',
    week_number INTEGER,
    year INTEGER,
    pig_class TEXT,                        -- "S", "E", "R", "Piglet"
    fetched_at TEXT DEFAULT (datetime('now'))
);

-- P1: 羊肉周度价格
CREATE TABLE IF NOT EXISTS agridata_sheep_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_state_code TEXT NOT NULL,
    member_state_name TEXT,
    begin_date TEXT NOT NULL,
    end_date TEXT,
    price REAL,
    unit TEXT DEFAULT '€/100Kg',
    week_number INTEGER,
    year INTEGER,
    category TEXT,                         -- "EU_L", "EU_H"
    market_name TEXT,
    fetched_at TEXT DEFAULT (datetime('now'))
);

-- P2: 原奶月度价格
CREATE TABLE IF NOT EXISTS agridata_milk_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_state_code TEXT NOT NULL,
    member_state_name TEXT,
    begin_date TEXT NOT NULL,
    end_date TEXT,
    month INTEGER,
    month_name TEXT,
    year INTEGER,
    price REAL,
    unit TEXT DEFAULT '€/100Kg',
    product TEXT,                          -- "Raw Milk", "Organic raw milk"
    fetched_at TEXT DEFAULT (datetime('now'))
);

-- P2: 乳制品周度价格
CREATE TABLE IF NOT EXISTS agridata_dairy_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_state_code TEXT NOT NULL,
    member_state_name TEXT,
    begin_date TEXT NOT NULL,
    end_date TEXT,
    price REAL,
    unit TEXT DEFAULT '€/100Kg',
    week_number INTEGER,
    year INTEGER,
    product TEXT,                          -- "Butter", "SMP", "WMP"...
    fetched_at TEXT DEFAULT (datetime('now'))
);
```

### 3.3 增量采集断点

复用现有 `crawl_checkpoint` 表（在 `unified.db` 中），按 `source_name='agridata'` 过滤。

---

## 四、后端实现方案

### 4.1 新增文件清单

```
backend/src/apps/crawler/cattle_global/
├── infrastructure/
│   ├── adapters/
│   │   └── agridata_adapter.py          ← 新建：Agridata API 调用 + 解析
│   └── collectors/
│       └── agridata_collector.py        ← 新建：Agridata 采集器
└── (修改) collectors/__init__.py        ← 注册 "agridata"
```

### 4.2 AgridataAdapter 设计

```python
# agridata_adapter.py
class AgridataAdapter:
    BASE_URL = "https://api.tech.ec.europa.eu/agrifood"

    # 端点配置
    ENDPOINTS = {
        "beef": {
            "url": "/api/beef/prices",
            "table": "agridata_beef_prices",
            "params": ["memberStateCodes", "categories", "beginDate", "endDate"],
            "priority": "P0",
        },
        "pigmeat": {
            "url": "/api/pigmeat/prices",
            "table": "agridata_pigmeat_prices",
            "params": ["memberStateCodes", "pigClasses", "beginDate", "endDate"],
            "priority": "P1",
        },
        "sheep": {
            "url": "/api/sheepAndGoat/prices",
            "table": "agridata_sheep_prices",
            "params": ["memberStateCodes", "productCodes", "beginDate", "endDate"],
            "priority": "P1",
        },
        "milk": {
            "url": "/api/rawMilk/prices",
            "table": "agridata_milk_prices",
            "params": ["memberStateCodes", "products", "beginDate", "endDate"],
            "priority": "P2",
        },
        "dairy": {
            "url": "/api/dairy/prices",
            "table": "agridata_dairy_prices",
            "params": ["memberStateCodes", "products", "beginDate", "endDate"],
            "priority": "P2",
        },
    }

    async def fetch_prices(self, db_path: Path, sector: str, full_refresh: bool) -> int:
        """
        拉取指定 sector 的价格数据并写入 SQLite
        返回: 写入行数
        """
        ...

    async def _fetch_with_pagination(self, endpoint: str, params: dict):
        """处理 API 限流 + 分页 + 重试"""
        ...
```

**关键设计决策**:

- 默认 `memberStateCodes=EU`（聚合欧盟数据），可配置为全成员国
- 日期范围：首次全量拉取 2010-01-01 至今，后续增量拉取最近 30 天
- API 限流处理：遇到 429 时等待 `nextAccessTime` 后重试
- 写入策略：`INSERT OR REPLACE` 按 (member_state_code, begin_date, category) 去重

### 4.3 AgridataCollector 设计

```python
# agridata_collector.py
class AgridataCollector(BaseCollector):
    source_name: str = "agridata"
    source_type: DataSourceType = DataSourceType.API

    _TABLES: list[str] = [
        "agridata_beef_prices",
        "agridata_pigmeat_prices",
        "agridata_sheep_prices",
        "agridata_milk_prices",
        "agridata_dairy_prices",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        adapter = AgridataAdapter()
        total = 0
        for sector in ["beef", "pigmeat", "sheep", "milk", "dairy"]:
            count = await adapter.fetch_prices(
                self._source_db_path, sector, full_refresh
            )
            total += count
        return FetchResult(total_rows=total, ...)
```

### 4.4 注册到 COLLECTOR_REGISTRY

```python
# collectors/__init__.py 添加
from .agridata_collector import AgridataCollector

COLLECTOR_REGISTRY["agridata"] = AgridataCollector
```

### 4.5 数据清洗规则

在 `infrastructure/shared/data_cleaner.py` 的清洗调度表中新增：

- `clean_agridata_date_format`: 将 `dd/mm/yyyy` 转为 `YYYY-MM-DD`
- `clean_agridata_null_price`: 过滤 price 为 null 的行
- `fix_eu_member_state`: 将 "European Union" 统一为 "EU"

---

## 五、前端实现方案

### 5.1 爬虫控制台 — CattleGlobalPanel

在 `src/api/system/crawler-manage.ts` 的 `CATTLE_GLOBAL_CARDS` 数组中新增：

```typescript
{
  key: 'agridata',
  displayName: '🇪🇺 Agridata 价格',
  scriptName: 'agridata/fetch_prices.py',
  targetDb: 'cattle_europe.db',
  estimatedDuration: '1-3min',
  group: 'core',
  disabled: false,
  badges: ['牛肉', '猪肉', '羊肉', '牛奶'],
  order: 3.5  // 排在 europe(3) 后面
}
```

同时在 `CattleGlobalScriptKey` 类型中添加 `'agridata'`。

### 5.2 EU Tab 可视化 — 数据提取

在 `src/views/market-analysis/cattle-global/composables/use-production-charts.ts` 中：

**现有逻辑**（第 306-309 行）:

```typescript
// 价格: 欧盟无价格数据源，接受 EmptyState
if (countryId === 'europe') return { type: 'empty', message: '暂无价格数据' }
```

**改为**:

```typescript
if (countryId === 'europe') {
  const data = await fetchAgridataPrices(db, {
    table: 'agridata_beef_prices',
    memberStateCodes: ['EU'],
    category: 'Adult male indicative price'
  })
  return transformToChartData(data)
}
```

### 5.3 前端 API 层

在 `src/api/market/cattle-global.ts` 中新增：

```typescript
// 获取 Agridata 价格数据
export function getAgridataPrices(params: {
  sourceName?: string // 默认 'europe'
  table: string // 'agridata_beef_prices'
  memberStateCodes?: string[]
  category?: string
  startDate?: string
  endDate?: string
}) {
  return request.get('/api/v1/cattle-global/data/europe/agridata_beef_prices', { params })
}
```

### 5.4 数据提取器 (extractors)

在 `src/views/market-analysis/cattle-global/composables/extractors-extended.ts` 中新增：

```typescript
// extractAgridataPrice(): 从 agridata_beef_prices 提取价格趋势
// 返回格式: { dates: string[], prices: number[], unit: string }
```

### 5.5 显示位置

| 产业链段                             | 现有内容             | 新增 Agridata 内容           |
| ------------------------------------ | -------------------- | ---------------------------- |
| S2 养殖段 (CountryUpstreamSection)   | 存栏趋势 + 屠宰/产量 | **新增: 牛肉周度价格趋势图** |
| S3 屠宰段 (CountryMidstreamSection)  | —                    | 可选: 猪肉价格               |
| S4 消费段 (CountryDownstreamSection) | —                    | 可选: 羊肉价格               |

---

## 六、数据流全链路

```
┌─────────────────────────────────────────────────────────────────┐
│                        爬虫控制台 (前端)                          │
│  CattleGlobalPanel.vue → CattleGlobalCard.vue                   │
│  点击 "开始采集" 按钮                                             │
└──────────────────────────────┬──────────────────────────────────┘
                               │ POST /api/v1/cattle-global/fetch/agridata
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                     FastAPI DDD 后端                              │
│  api/controllers.py → application/command_handlers.py           │
│  → domain/services.py → AgridataCollector.collect()             │
└──────────────────────────────┬──────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                    AgridataCollector                             │
│  _fetch_external() → AgridataAdapter.fetch_prices()             │
│  → HTTP GET https://api.tech.ec.europa.eu/agrifood/api/beef/... │
│  → 解析 JSON → INSERT INTO cattle_europe.db                     │
│  → 更新 crawl_checkpoint                                        │
└──────────────────────────────┬──────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                    cattle_europe.db (SQLite)                      │
│  agridata_beef_prices / agridata_pigmeat_prices / ...           │
│  (与现有 euro_meat_prod / euro_slaughter 等共存)                  │
└──────────────────────────────┬──────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                  EU Tab 前端数据提取                              │
│  extractors-extended.ts: extractAgridataPrice()                 │
│  → GET /api/v1/cattle-global/data/europe/agridata_beef_prices   │
└──────────────────────────────┬──────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                  CountryUpstreamSection.vue                      │
│  ECharts 折线图: 牛肉周度价格趋势 (€/100Kg)                      │
│  替代原来 "暂无价格数据" 的 EmptyState                            │
└─────────────────────────────────────────────────────────────────┘
```

---

## 七、实施计划 (按优先级)

### Phase 1 — P0 (核心: 牛肉价格)

| #   | 任务                                       | 文件                            | 预估  |
| --- | ------------------------------------------ | ------------------------------- | ----- |
| 1.1 | 创建 `agridata_adapter.py`                 | 新建                            | 1h    |
| 1.2 | 创建 `agridata_collector.py`               | 新建                            | 0.5h  |
| 1.3 | 注册到 `COLLECTOR_REGISTRY`                | 修改 `__init__.py`              | 5min  |
| 1.4 | 测试采集器: 拉取 beef/prices 全量数据      | 测试                            | 0.5h  |
| 1.5 | 前端: CattleGlobalPanel 添加 Agridata 卡片 | 修改 `crawler-manage.ts`        | 15min |
| 1.6 | 前端: extractors 新增 extractAgridataPrice | 修改 `extractors-extended.ts`   | 0.5h  |
| 1.7 | 前端: CountryUpstreamSection 显示牛肉价格  | 修改 `use-production-charts.ts` | 0.5h  |
| 1.8 | 端到端验证: 采集→入库→前端图表             | 测试                            | 0.5h  |

### Phase 2 — P1 (扩展: 猪肉 + 羊肉)

| #   | 任务                                         |
| --- | -------------------------------------------- |
| 2.1 | Adapter 扩展 pigmeat/sheep 端点              |
| 2.2 | 前端 CountryMidstreamSection 增加猪肉价格图  |
| 2.3 | 前端 CountryDownstreamSection 增加羊肉价格图 |

### Phase 3 — P2 (补充: 牛奶 + 乳制品)

| #   | 任务                                     |
| --- | ---------------------------------------- |
| 3.1 | Adapter 扩展 milk/dairy 端点             |
| 3.2 | 前端 S1 饲料段或 S4 消费段增加乳制品价格 |

---

## 八、风险与注意事项

| 风险                       | 缓解措施                             |
| -------------------------- | ------------------------------------ |
| API 限流 429               | 实现退避重试，单次请求间隔 2s        |
| API 域名变更               | 使用配置化 BASE_URL                  |
| 数据格式变化               | 解析时做 schema 校验，异常时告警日志 |
| 与 Eurostat 日期格式不一致 | 清洗规则统一转 `YYYY-MM-DD`          |
| cattle_europe.db 表膨胀    | 按周去重，增量只拉最近 30 天         |

---

## 九、待确认问题

1. **memberStateCodes 范围**: 只拉 `EU` 聚合数据？还是拉所有 27 个成员国？→ 建议默认 `EU`，配置可切换
2. **历史数据范围**: 从哪年开始拉？→ 建议 2010-01-01
3. **定时调度频率**: 周度数据建议每周一凌晨 2:00 自动采集
4. **是否需要独立的 Agridata DB**: → 建议共用 `cattle_europe.db`，不新建

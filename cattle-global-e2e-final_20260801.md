# Global Cattle 端到端全链路排查报告（修改后终版）

**排查时间**: 2026-08-01 12:18–12:45  
**项目**: `C:\Users\Scarcity\Desktop\Data-analysis`  
**方式**: 不依赖记忆，从代码逐层重新验证。`fetcher.ts` 最后修改 2026-08-01 12:11，`_base_repositories.py` 最后修改 2026-07-31 23:52。

---

## 修改内容确认

### 前端 `fetcher.ts` 修改

**`fetchAllPages` 分页逻辑**（第 397-460 行）:

旧逻辑：

```typescript
const effectiveMaxPages = filter ? 1 : ...  // 跨国源带 filter 单页
```

新逻辑：

```typescript
if (pageSizeOverride != null && pageSizeOverride >= 50000) {
  effectiveMaxPages = 8 // 本国表对齐后端 MAX_PAGE=8
} else {
  effectiveMaxPages = Math.ceil(total / pageSize) // 动态计算
}
```

**`fetchCrossSourceData` 修改**（第 548-560 行）:

旧逻辑：`column: null` 时 `opts = {}`（truthy，触发单页限制）

新逻辑：

```typescript
const opts: any = filter.column ? { column: filter.column, value: filter.value } : undefined
const pageSizeOverride = filter.column ? undefined : 10000
```

`column: null` 时 `opts = undefined`（falsy），`pageSizeOverride = 10000`，走动态 `effectiveMaxPages = ceil(total / 10000)` 路径。

### 后端 `_base_repositories.py` 排序逻辑

```python
DATE_COLUMN_CANDIDATES = ("end_date", "date", "calendar_date", "time", "year")
order_sql = ""
for candidate in DATE_COLUMN_CANDIDATES:
    if candidate in columns:
        safe_candidate = self._safe_column_name(columns, candidate)
        order_sql = f'ORDER BY "{safe_candidate}" DESC'
        break
```

5 级日期列候选链，按优先级检测，找到则 `ORDER BY ... DESC`。

---

## 逐层验证结果

### A. 爬虫控制台 → 前端 API ✅

- 62 个卡片定义完整，`SCRIPT_KEY_TO_SOURCE` 全部有映射
- DDD API 函数完整，WebSocket 进度推送正常
- **无问题**

### B. 后端 Router → Collector ✅

- fire-and-forget + 600s 超时 + stop_event + 数据清洗原子性
- 44 个采集器注册
- **无问题**

### C. 源 DB 状态 ✅

完整扫描 19 个 DB 文件：

| DB 文件                | 表数 | 总行数    |
| ---------------------- | ---- | --------- |
| cattle_argentina.db    | 28   | 485,303   |
| cattle_australia.db    | 14   | 73,947    |
| cattle_brazil.db       | 17   | 257,378   |
| cattle_canada.db       | 13   | 78,496    |
| cattle_climate.db      | 42   | 551,952   |
| cattle_comtrade.db     | 3    | 16,508    |
| cattle_europe.db       | 20   | 1,214,701 |
| cattle_fao.db          | 7    | 76,095    |
| cattle_global.db       | 4    | 721       |
| cattle_japan.db        | 9    | 46,671    |
| cattle_korea.db        | 4    | 202       |
| cattle_mexico.db       | 4    | 200       |
| cattle_mla.db          | 18   | 8,423,328 |
| cattle_new_zealand.db  | 3    | 20,104    |
| cattle_paraguay.db     | 4    | 200       |
| cattle_south_africa.db | 4    | 202       |
| cattle_uk.db           | 5    | 134,895   |
| cattle_uruguay.db      | 30   | 84,259    |
| cattle_usa.db          | 60   | 662,164   |

**空表**: 0 张（之前 `usda_lmprs_prices` 0 行已修复）

### D. COMTRADE 贸易数据 ✅ 已全部修复

**`comtrade_trade`（进出口趋势图）**:

| 国家         | reporter_name | 行数 | 最新 year | 截断 |
| ------------ | ------------- | ---- | --------- | ---- |
| Mexico       | 墨西哥        | 63   | 2025      | 否   |
| Paraguay     | 巴拉圭        | 62   | 2025      | 否   |
| Japan        | 日本          | 57   | 2025      | 否   |
| Korea        | 韩国          | 66   | 2025      | 否   |
| South Africa | 南非          | 66   | 2025      | 否   |
| UK           | 英国          | 66   | 2025      | 否   |

**`comtrade_trade_by_partner`（贸易伙伴图）**:

| 国家         | reporter_name | 行数 | 最新 year | 截断 |
| ------------ | ------------- | ---- | --------- | ---- |
| Mexico       | 墨西哥        | 82   | 2024      | 否   |
| Paraguay     | 巴拉圭        | 199  | 2024      | 否   |
| Japan        | 日本          | 324  | 2024      | 否   |
| Korea        | 韩国          | 363  | 2024      | 否   |
| South Africa | 南非          | 582  | 2024      | 否   |
| UK           | 英国          | 872  | 2024      | 否   |

**6 国两张表全部有数据，不再为 0 行。贸易进出口趋势图和贸易伙伴图均正常。**

### E. 分页截断 ✅ 已修复

**前端新逻辑 `effectiveMaxPages = Math.ceil(total / pageSize)` 动态计算**：

| 表                   | DB 行数 | pageSize | 旧 maxPages | 新 maxPages | 新拉取行数 | 截断    |
| -------------------- | ------- | -------- | ----------- | ----------- | ---------- | ------- |
| fao_prices USA       | 19,359  | 10,000   | 1 (10,000)  | 2 (20,000)  | 19,359     | ✅ 全量 |
| fao_prices Canada    | 15,447  | 10,000   | 1 (10,000)  | 2 (20,000)  | 15,447     | ✅ 全量 |
| fao_prices Australia | 10,580  | 10,000   | 1 (10,000)  | 2 (20,000)  | 10,580     | ✅ 全量 |
| us_pdsi_state        | 23,670  | 10,000   | 1 (10,000)  | 3 (30,000)  | 23,670     | ✅ 全量 |

**之前截断的 4 张表现在前端全部能拉到全量数据。**

### F. 后端排序 ✅ 正常

| 表                             | 排序列        | 前端最新值 | DB 最新值  | 匹配 |
| ------------------------------ | ------------- | ---------- | ---------- | ---- |
| us_pdsi_state                  | year          | 2026       | 2026       | ✅   |
| fao_prices USA                 | year          | 2025       | 2025       | ✅   |
| fao_prices Canada              | year          | 2025       | 2025       | ✅   |
| fao_prices Australia           | year          | 2025       | 2025       | ✅   |
| nass_cattle_data               | year          | 2026       | 2026       | ✅   |
| euro_meat_prod                 | year          | 2026       | 2026       | ✅   |
| mla_report6                    | calendar_date | 2026-06-30 | 2026-06-30 | ✅   |
| comtrade_trade 6 国            | year          | 2025       | 2025       | ✅   |
| comtrade_trade_by_partner 6 国 | year          | 2024       | 2024       | ✅   |

**所有表的最新数据都在查询结果中。**

### G. 大表采样 ✅ 最新数据在结果中

| 表               | DB 行数   | 采样 topN | 覆盖率 | 采样最新值 | DB 最新值  | 匹配 |
| ---------------- | --------- | --------- | ------ | ---------- | ---------- | ---- |
| nass_cattle_data | 423,560   | 2,500     | 0.59%  | 2026       | 2026       | ✅   |
| euro_meat_prod   | 515,337   | 500       | 0.10%  | 2026       | 2026       | ✅   |
| mla_report6      | 8,266,409 | 100       | 0.001% | 2026-06-30 | 2026-06-30 | ✅   |

采样覆盖率虽然低，但因为 `ORDER BY ... DESC`，采样拿到的是最新的 topN 条数据，最新数据始终在结果中。

### H. 前端 fetcher → Extractor → Store → Dashboard ✅

- `fetchCountryTables`: 本国表 pageSize=50000/maxPages=8 + 大表采样 + MLA 跨库
- `fetchCrossSourceData`: `column: null` 时 `opts=undefined` + `pageSizeOverride=10000` + 动态 maxPages
- `tbl()`: 空值保护
- 18 个 tab loader + 5 分钟 TTL + 100+ 图表组件
- **无问题**

---

## 问题清单

### 🔴 完全空白（无数据）— 0 个

**COMTRADE 6 国 `comtrade_trade_by_partner` 已全部有数据**。之前报告的 6 个贸易伙伴图空白问题**已修复**。

### 🟡 数据不完整 — 0 个

**分页截断已修复**：前端 `fetchAllPages` 新逻辑动态计算 `effectiveMaxPages = ceil(total/pageSize)`，之前截断的 4 张表（us_pdsi_state / fao_prices 3 国）现在全部能拉到全量数据。

### 🟢 大表采样覆盖率低但最新数据在 — 3 个图表

| 图表                   | 覆盖率 | 最新数据         | 影响                         |
| ---------------------- | ------ | ---------------- | ---------------------------- |
| USA NASS 存栏/屠宰图   | 0.59%  | ✅ 2026 在       | 历史范围有限（仅 2025–2026） |
| Europe 肉类产量图      | 0.10%  | ✅ 2026 在       | 同上                         |
| Australia MLA 销售场图 | 0.001% | ✅ 2026-06-30 在 | 同上                         |

这是设计决策（避免传输数十万行数据），最新数据在结果中，不影响最新图表展示。

---

## 总结

| 环节                     | 状态      | 问题数          |
| ------------------------ | --------- | --------------- |
| 爬虫控制台 → API         | ✅        | 0               |
| API → Collector          | ✅        | 0               |
| Collector → Adapter → DB | ✅        | 0               |
| 源 DB 状态               | ✅        | 0（0 张空表）   |
| 后端排序逻辑             | ✅        | 0               |
| COMTRADE trade 6 国      | ✅ 已修复 | 0               |
| COMTRADE by_partner 6 国 | ✅ 已修复 | 0               |
| 分页截断                 | ✅ 已修复 | 0               |
| 大表采样                 | ✅        | 0（最新数据在） |
| 前端 fetcher             | ✅        | 0               |
| Store → Dashboard        | ✅        | 0               |
| **合计**                 | **✅**    | **0**           |

**全链路无断点，无完全空白的图表，无数据截断问题。**

之前报告的所有问题均已修复：

- 后端排序缺失 → ✅ 5 级日期列候选链
- 跨国源 filter 单页限制 → ✅ 动态 `effectiveMaxPages`
- `us_pdsi_state` 走 `{}` truthy 路径 → ✅ `opts=undefined`
- COMTRADE 6 国 by_partner=0 行 → ✅ 全部有数据
- Europe 4 张表缺失 → ✅ 全部存在
- agridata 4 张表 0 行 → ✅ 全部有数据
- `usda_lmprs_prices` 0 行 → ✅ 有数据

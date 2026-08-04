# B3 牛肉上市企业股价 — 端到端实现

**实现时间**: 2026-08-03 23:54  
**目标**: 在巴西 tab 的 S2 养殖段加入 B3 交易所牛肉上市企业股价 K 线图，纳入 cattle_brazil.db，支持爬虫控制台一键采集

---

## 实现内容

### 1. 后端 adapter（新建）

**文件**: `backend/src/apps/crawler/cattle_global/infrastructure/adapters/b3_beef_stocks_adapter.py`

- 数据来源：yfinance (Yahoo Finance)
- 采集标的：JBSS3.SA（JBS）、MRFG3.SA（Marfrig）、BEEF3.SA（Minerva）
- 输出表：`cattle_brazil.db.b3_beef_stocks`
- 表结构：`date, symbol, symbol_name, open, high, low, close, volume, market_cap`
- 采集方式：增量（从 `MAX(date)` 继续）或全量（`full_refresh=true`，从 2020-01-01）
- 去重：`UNIQUE(date, symbol)` + `ON CONFLICT DO UPDATE`
- checkpoint：写入 `fetch_state` 表

### 2. 后端 collector（修改）

**文件**: `backend/.../collectors/brazil_collector.py`

- `_TABLES` 中新增 `"b3_beef_stocks"`
- `_fetch_external()` 中新增调用 `fetch_b3_beef_stocks()`，位于 IPEA 之前
- 采集失败时 `try/except` 静默处理，不影响其他 adapter

### 3. 爬虫控制台（无需修改）

- `CATTLE_GLOBAL_CARDS` 中 `brazil` 卡片已存在（key='brazil', targetDb='cattle_brazil.db'）
- 用户点击"🇧🇷 巴西 (Brazil Collector)"卡片 → 触发 `fetch-all` → `BrazilCollector._fetch_external()` → 调用 `fetch_b3_beef_stocks()`
- 用户也可以通过"一键采集全部"触发

### 4. 前端 API（无需修改）

- `getTableData('brazil', 'b3_beef_stocks', 1, 50000)` 即可获取数据
- `b3_beef_stocks` 不在 `SKIP_TABLES` 中，会被正常加载

### 5. 前端图表组件（修改）

**文件**: `src/.../components/brazil/BrazilLiveCattleSection.vue`

新增 2 个图表：

**D7：牛肉企业股价（B3 上市）— K 线图**

- 品种选择器：JBS / Marfrig / Minerva
- K 线图 + 收盘价虚线 + 成交量柱状图
- tooltip 显示开/收/高/低/成交量
- 数据通过 `getTableData('brazil', 'b3_beef_stocks')` 独立获取
- `onMounted` 时自动加载

**D8：牛肉企业股价对比 — 多股收盘价折线图**

- JBS / Marfrig / Minerva 三条收盘价折线
- 统一 Y 轴（BRL）
- dataZoom 支持缩放

### 6. chartCount 更新

`chartCount` 从 3 更新为 5（新增 D7 + D8）

---

## 数据流

```
爬虫控制台 → 点击"🇧🇷 巴西"卡片
  → POST /api/v1/cattle-global/fetch/brazil
  → BrazilCollector._fetch_external()
    → fetch_b3_beef_stocks(cattle_brazil.db)
      → yfinance.Ticker("JBSS3.SA").history()
      → yfinance.Ticker("MRFG3.SA").history()
      → yfinance.Ticker("BEEF3.SA").history()
      → INSERT INTO b3_beef_stocks ... ON CONFLICT DO UPDATE
      → fetch_state checkpoint

前端 → 巴西 tab → S2 养殖段
  → BrazilLiveCattleSection.vue onMounted()
  → getTableData('brazil', 'b3_beef_stocks', 1, 50000)
  → 后端 SELECT * FROM b3_beef_stocks ORDER BY date DESC LIMIT 50000
  → 前端渲染 K 线图 + 对比图
```

---

## 文件变更清单

| 文件 | 操作 | 说明 |
| --- | --- | --- |
| `backend/.../adapters/b3_beef_stocks_adapter.py` | 新建 | yfinance 采集 JBS/Marfrig/Minerva 股价 |
| `backend/.../collectors/brazil_collector.py` | 修改 | `_TABLES` 新增 `b3_beef_stocks` + `_fetch_external` 新增调用 |
| `src/.../brazil/BrazilLiveCattleSection.vue` | 修改 | 新增 D7 K 线图 + D8 对比图 + 独立 API 调用 |

# 数据源架构说明（重构后）

## 📊 统一数据入口设计

本项目所有数据获取均通过 **DataAPI** 统一入口，确保因子分析与回测引擎使用完全一致的数据源。

```
┌─────────────────────────────────────────────────────────────────┐
│                        统一数据入口                              │
│                    DataAPI.get_kline()                          │
│              (backend/easyxt_core/data_api.py)                  │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ├─→ easy_xt_adapter (优先)
                         │   └─→ xtquant (QMT 本地/远程)
                         │   └─→ xqshare (QMT 远程订阅)
                         │   └─→ akshare (免费备选)
                         │   └─→ tushare (需 Token)
                         │
                         ├─→ 因子分析引擎
                         │   └─→ AlphalensEngine
                         │       └─→ /api/factor/single
                         │       └─→ /api/factor/tear-sheet
                         │       └─→ /api/factor/multi-factor
                         │
                         └─→ 回测引擎
                             └─→ Backtrader
                                 └─→ create_data_feed()
                                 └─→ /api/backtrader/run
```

## 🔄 数据流路径

### 1. 因子分析数据流

```python
# 单标的分析（自动构建截面）
POST /api/factor/single
  ↓
SingleTearSheetRequest
  ↓
DataAPI(prefer_source=req.source).get_kline(symbol, period, count)
  ↓
easy_xt_adapter → xtquant/akshare/tushare
  ↓
AlphalensEngine.run_full_tear_sheet()
  ↓
返回 IC/收益/换手率分析结果
```

```python
# 多标的分析（手动提供截面）
POST /api/factor/tear-sheet
  ↓
TearSheetRequest (prices + factors)
  ↓
AlphalensEngine.run_full_tear_sheet()
  ↓
返回完整 Tear Sheet
```

### 2. 回测引擎数据流

```python
# Backtrader 回测
POST /api/backtrader/run
  ↓
BacktraderRequest
  ↓
create_data_feed(symbol, period, count, data_source)
  ↓
DataAPI(prefer_source=data_source).get_kline(symbol, period, count)
  ↓
easy_xt_adapter → xtquant/akshare/tushare
  ↓
转换为 bt.feeds.PandasData
  ↓
Backtrader 引擎执行策略
```

## ✅ 数据源一致性保证

### 关键设计点

1. **统一入口**
   - 因子分析和回测引擎都调用 `DataAPI.get_kline()`
   - 不存在直连 xtquant/akshare 的重复链路

2. **自动降级**

   ```python
   # DataAPI 内部降级链路
   xtquant (最快、最完整)
     ↓ 失败
   xqshare (远程 QMT，Mac/Linux 可用)
     ↓ 失败
   akshare (免费备选，东方财富)
     ↓ 失败
   tushare (需 Token)
     ↓ 失败
   返回空数据 / 模拟数据
   ```

3. **数据源偏好**

   ```python
   # 前端可指定数据源偏好
   api = DataAPI(prefer_source="xtquant")  # 优先使用 xtquant
   api = DataAPI(prefer_source="akshare")  # 优先使用 akshare
   api = DataAPI()                         # 自动选择最优
   ```

4. **期货/期权支持**

   ```python
   # 期货数据
   DataAPI.get_futures_kline(symbol, period, count)

   # 期权数据
   DataAPI.get_option_kline(symbol, period, count)

   # 内部都走 easy_xt_adapter，支持多数据源降级
   ```

## 📁 核心文件

### 数据层

- `backend/easyxt_core/data_api.py` - 统一数据 API
- `backend/easyxt_core/easy_xt_adapter/` - 多数据源适配器
  - `_stock.py` - 股票数据
  - `_futures.py` - 期货数据
  - `_options.py` - 期权数据

### 因子分析层

- `backend/modules/alphalens_engine.py` - Alphalens 引擎
- `backend/routers/quant/factor_router.py` - 因子分析路由
- `backend/easyxt_core/factor_analysis.py` - 因子计算引擎

### 回测引擎层

- `backend/backtrader_engine/data_feeds.py` - Backtrader 数据源适配
- `backend/backtrader_engine/engine.py` - Backtrader 引擎
- `backend/routers/quant/backtrader_router.py` - 回测路由

## 🔍 验证数据源一致性

### 测试方法

```python
# 1. 因子分析获取数据
from backend.easyxt_core.data_api import DataAPI
api = DataAPI(prefer_source="akshare")
factor_data = api.get_kline("000001.SZ", period="1d", count=100)

# 2. 回测引擎获取数据
from backend.backtrader_engine.data_feeds import _fetch_kline_data
backtest_data = _fetch_kline_data("000001.SZ", period="1d", count=100, data_source="akshare")

# 3. 验证一致性
assert len(factor_data) == len(backtest_data)
assert factor_data[0]['date'] == backtest_data.iloc[0]['datetime'].strftime('%Y-%m-%d')
assert factor_data[0]['close'] == backtest_data.iloc[0]['close']
```

### 日志验证

```bash
# 因子分析日志
[DataAPI] akshare K线获取成功: 000001.SZ, 100 条

# 回测引擎日志
[Backtrader DataFeed] 股票K线获取成功: 000001.SZ, 100 条, source=akshare
```

## 🎯 重构成果

### 重构前问题

- ❌ 因子分析和回测引擎各自直连数据源
- ❌ 数据源切换逻辑重复
- ❌ 数据一致性无法保证
- ❌ 端点命名混乱（/single-tear-sheet, /prepare, /ic, /returns）

### 重构后优势

- ✅ 统一数据入口 `DataAPI.get_kline()`
- ✅ 自动降级机制（xtquant → akshare → tushare）
- ✅ 数据源完全一致
- ✅ 端点清晰简洁（/single, /tear-sheet, /multi-factor）
- ✅ 新增统一分析入口 `/analyze`（智能路由）

## 📋 API 端点对照表

### 因子分析端点（重构后）

| 端点                            | 功能                       | 数据源                    |
| ------------------------------- | -------------------------- | ------------------------- |
| `POST /api/factor/single`       | 单标的分析（自动构建截面） | DataAPI.get_kline()       |
| `POST /api/factor/tear-sheet`   | 多标的完整分析             | 手动提供 prices + factors |
| `POST /api/factor/multi-factor` | 多因子组合分析             | DataAPI.get_kline()       |
| `POST /api/factor/correlation`  | 因子相关性矩阵             | 手动提供 factors          |
| `POST /api/factor/analyze`      | 统一分析入口（智能路由）   | 根据 mode 自动分发        |

### 回测端点

| 端点                            | 功能     | 数据源              |
| ------------------------------- | -------- | ------------------- |
| `POST /api/backtrader/run`      | 策略回测 | DataAPI.get_kline() |
| `POST /api/backtrader/optimize` | 参数优化 | DataAPI.get_kline() |

### 已废弃端点（保留兼容性）

| 端点                            | 状态        | 替代方案           |
| ------------------------------- | ----------- | ------------------ |
| `/api/factor/single-tear-sheet` | ⚠️ 已重命名 | 使用 `/single`     |
| `/api/factor/prepare`           | ❌ 已移除   | 使用 `/tear-sheet` |
| `/api/factor/ic`                | ❌ 已移除   | 使用 `/tear-sheet` |
| `/api/factor/returns`           | ❌ 已移除   | 使用 `/tear-sheet` |
| `/api/factor/turnover`          | ❌ 已移除   | 使用 `/tear-sheet` |
| `/api/factor/event-study`       | ❌ 已移除   | 使用 `/tear-sheet` |

## 🚀 使用示例

### 前端调用（TypeScript）

```typescript
import { factorApi } from '@/api/quant/factor'

// 1. 单标的分析（推荐）
const result = await factorApi.analyzeSingle({
  symbol: '000001.SZ',
  factor_name: 'alpha001',
  period: '1d',
  count: 250,
  n_peers: 30,
  source: 'akshare'
})

// 2. 统一入口（智能路由）
const result = await factorApi.analyze({
  mode: 'single',
  symbol: '000001.SZ',
  factor_name: 'alpha001',
  period: '1d',
  count: 250,
  source: 'akshare'
})

// 3. 多因子组合
const result = await factorApi.analyzeMultiFactor({
  prices: [...],
  factors: [
    { name: 'momentum', factors: [...] },
    { name: 'value', factors: [...] }
  ],
  method: 'ir',  // IC IR 加权
  quantiles: 5,
  periods: [1, 5, 10]
})
```

### 后端调用（Python）

```python
from backend.easyxt_core.data_api import DataAPI
from backend.modules.alphalens_engine import get_alphalens_engine

# 1. 获取数据
api = DataAPI(prefer_source="akshare")
bars = api.get_kline("000001.SZ", period="1d", count=250)

# 2. 计算因子
from backend.easyxt_core.factor_analysis import get_engine
factor_engine = get_engine(prefer_source="akshare")
df = factor_engine.get_kline_data("000001.SZ", "1d", 250)
factor_values = factor_engine.compute_factor(df, "alpha001")

# 3. Alphalens 分析
alphalens_engine = get_alphalens_engine()
result = alphalens_engine.run_full_tear_sheet(prices, factors)
```

## 📝 总结

通过本次重构，我们实现了：

1. **统一数据入口**：所有数据获取都通过 `DataAPI.get_kline()`
2. **数据源一致性**：因子分析和回测引擎使用完全相同的数据
3. **清晰的端点结构**：`/single`（单标的）、`/tear-sheet`（多标的）、`/multi-factor`（多因子）
4. **智能路由**：新增 `/analyze` 统一入口，根据 mode 自动分发
5. **向后兼容**：保留已废弃端点的兼容性包装，避免破坏现有功能

这确保了因子研究和策略回测使用的是同一份数据，消除了数据不一致的风险。

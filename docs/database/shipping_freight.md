# Shipping Freight DB Schema

> 最后更新: 2026-07-25路径: `data/app/shipping_freight.db` 引擎: SQLite 3表总数: 4

## 概述

Shipping Freight 是海运运价模块的专用数据库，存储五大运价指数（CICFI/SCFI/CCFI/BDI/BDTI）的航线、价格、期货数据和采集日志。数据从 unified.db 迁移至此独立数据库，以支持异步读写分离。

## 表清单

| 表名                  | 说明                                         | 行数    |
| --------------------- | -------------------------------------------- | ------- |
| `shipping_routes`     | 航线元数据（航线编码、名称、数据来源、单位） | 102     |
| `shipping_prices`     | 运价时间序列数据（日期 + 指数值）            | 137,329 |
| `scfis_futures`       | SCFIS 欧线期货合约数据                       | 1,410   |
| `shipping_crawl_logs` | 采集任务执行日志                             | 0       |

## 表结构详情

### shipping_routes

航线元数据表，存储每条航线的静态信息。

| 列名         | 类型       | 说明                                |
| ------------ | ---------- | ----------------------------------- |
| `id`         | INTEGER PK | 主键                                |
| `route_code` | TEXT       | 航线唯一编码 (如 `CICFI_EU_BASE`)   |
| `route_name` | TEXT       | 航线中文名称 (如 `中国-欧洲基本港`) |
| `source`     | TEXT       | 数据来源 (CICFI/SCFI/CCFI/BDI/BDTI) |
| `unit`       | TEXT       | 价格单位 (USD/FEU, Index 等)        |

### shipping_prices

运价时间序列表，核心数据表。

| 列名          | 类型       | 说明                      |
| ------------- | ---------- | ------------------------- |
| `id`          | INTEGER PK | 主键                      |
| `route_id`    | INTEGER FK | 关联 `shipping_routes.id` |
| `price_date`  | TEXT       | 价格日期 (YYYY-MM-DD)     |
| `index_value` | REAL       | 指数值                    |
| `source`      | TEXT       | 数据来源                  |

> 唯一约束: `(route_id, price_date, source)`

### scfis_futures

SCFIS 欧线集装箱运价指数期货数据。

| 列名            | 类型       | 说明                         |
| --------------- | ---------- | ---------------------------- |
| `id`            | INTEGER PK | 主键                         |
| `contract`      | TEXT       | 合约代码 (如 `EC2608`)       |
| `trade_date`    | TEXT       | 交易日 (YYYY-MM-DD)          |
| `open`          | REAL       | 开盘价                       |
| `high`          | REAL       | 最高价                       |
| `low`           | REAL       | 最低价                       |
| `close`         | REAL       | 收盘价                       |
| `volume`        | INTEGER    | 成交量                       |
| `open_interest` | INTEGER    | 持仓量                       |
| `contract_type` | TEXT       | 合约类型 (active/continuous) |

### shipping_crawl_logs

采集任务日志表（可能由 cattle_global 的 `crawl_log` 替代）。

| 列名            | 类型       | 说明                      |
| --------------- | ---------- | ------------------------- |
| `id`            | INTEGER PK | 主键                      |
| `source`        | TEXT       | 数据来源                  |
| `status`        | TEXT       | 采集状态 (success/failed) |
| `records_count` | INTEGER    | 采集记录数                |
| `started_at`    | TEXT       | 开始时间                  |
| `completed_at`  | TEXT       | 完成时间                  |
| `error_message` | TEXT       | 错误信息                  |

## 关键关系

```
shipping_routes (1) ──→ (N) shipping_prices
  FK: route_id → shipping_routes.id
```

## 数据来源映射

| source  | 说明                   | routes 数量 | prices 占比 |
| ------- | ---------------------- | ----------- | ----------- |
| `CICFI` | 中国进口集装箱运价指数 | ~15         | ~25%        |
| `SCFI`  | 上海出口集装箱运价指数 | ~13         | ~25%        |
| `CCFI`  | 中国出口集装箱运价指数 | ~12         | ~20%        |
| `BDI`   | 波罗的海干散货指数     | ~3          | ~15%        |
| `BDTI`  | 波罗的海原油油轮指数   | ~2          | ~15%        |

## 数据库连接

```python
# 异步连接（推荐，用于 API 层）
from backend.db.async_engine import get_async_db

async for session in get_async_db("shipping_freight"):
    # 使用 session 进行异步查询

# 同步连接
from backend.db.engine import get_sync_session
session = get_sync_session("shipping_freight")
```

## 查询示例

```sql
-- 获取某航线近30天运价趋势
SELECT price_date, index_value
FROM shipping_prices
WHERE route_id = 1 AND price_date >= date('now', '-30 days')
ORDER BY price_date;

-- 按数据来源统计
SELECT source, COUNT(*) as records, MAX(price_date) as latest
FROM shipping_prices
GROUP BY source;

-- 获取涨跌幅排行（基于最新两期数据）
WITH latest AS (
  SELECT route_id, index_value, price_date,
         ROW_NUMBER() OVER (PARTITION BY route_id ORDER BY price_date DESC) as rn
  FROM shipping_prices
)
SELECT r.route_name, l1.index_value as latest_price,
       l2.index_value as prev_price,
       ROUND((l1.index_value - l2.index_value) / l2.index_value * 100, 2) as change_pct
FROM latest l1
JOIN latest l2 ON l1.route_id = l2.route_id AND l2.rn = 2
JOIN shipping_routes r ON l1.route_id = r.id
WHERE l1.rn = 1
ORDER BY change_pct DESC
LIMIT 10;
```

# Global PSD DB Schema

> 最后更新: 2026-07-25路径: `data/app/global_psd.db` 引擎: SQLite 3表总数: 5

## 概述

Global PSD 存储 USDA PSD (Production, Supply and Distribution) 全球供需平衡表数据，覆盖11个主要牛肉生产/消费国，以及中国牛肉成本效益分析数据。

## 表清单

| 表名                      | 说明                  | 行数  |
| ------------------------- | --------------------- | ----- |
| `psd_raw`                 | USDA PSD 原始供需数据 | 3,927 |
| `psd_countries`           | 支持的国家/地区列表   | 11    |
| `psd_commodities`         | 商品类型定义          | 2     |
| `psd_pull_log`            | 数据拉取日志          | 13    |
| `china_beef_cost_benefit` | 中国牛肉成本效益      | 0     |

## 表结构详情

### psd_raw

USDA PSD 原始供需平衡表数据，包含11个市场的年度供需明细。

| 列名             | 类型       | 说明                                                            |
| ---------------- | ---------- | --------------------------------------------------------------- |
| `id`             | INTEGER PK | 主键                                                            |
| `country_code`   | TEXT       | 国家代码 (AR/AU/BR/CA/CN/EU/IN/JP/MX/RU/US)                     |
| `commodity_code` | TEXT       | 商品代码                                                        |
| `market_year`    | INTEGER    | 市场年度                                                        |
| `attribute`      | TEXT       | 属性名称 (Production/Imports/Exports/Consumption/Ending Stocks) |
| `value`          | REAL       | 数值 (千吨)                                                     |
| `unit`           | TEXT       | 单位                                                            |

### psd_countries

支持的国家/地区列表。

| 列名   | 类型       | 说明         |
| ------ | ---------- | ------------ |
| `id`   | INTEGER PK | 主键         |
| `code` | TEXT       | ISO 国家代码 |
| `name` | TEXT       | 国家名称     |

**支持国家** (11):

| Code | 国家           | 说明                 |
| ---- | -------------- | -------------------- |
| AR   | Argentina      | 阿根廷               |
| AU   | Australia      | 澳大利亚             |
| BR   | Brazil         | 巴西                 |
| CA   | Canada         | 加拿大               |
| CN   | China          | 中国（独立公式计算） |
| EU   | European Union | 欧盟                 |
| IN   | India          | 印度                 |
| JP   | Japan          | 日本                 |
| MX   | Mexico         | 墨西哥               |
| RU   | Russia         | 俄罗斯               |
| US   | United States  | 美国                 |

### psd_commodities

商品类型定义。

| 列名   | 类型       | 说明     |
| ------ | ---------- | -------- |
| `id`   | INTEGER PK | 主键     |
| `code` | TEXT       | 商品代码 |
| `name` | TEXT       | 商品名称 |

**商品类型**: 牛肉 (Beef and Veal), 猪肉 (Pork)

### psd_pull_log

数据拉取操作日志，记录每次从 USDA API 拉取数据的结果。

| 列名            | 类型       | 说明                  |
| --------------- | ---------- | --------------------- |
| `id`            | INTEGER PK | 主键                  |
| `pulled_at`     | TEXT       | 拉取时间              |
| `status`        | TEXT       | 状态 (success/failed) |
| `records_count` | INTEGER    | 拉取记录数            |
| `error_message` | TEXT       | 错误信息              |

### china_beef_cost_benefit

中国牛肉成本效益分析数据（独立计算，非 USDA 来源）。

| 列名   | 类型       | 说明     |
| ------ | ---------- | -------- |
| `id`   | INTEGER PK | 主键     |
| `year` | INTEGER    | 年度     |
| `指标` | TEXT       | 指标名称 |
| `值`   | REAL       | 指标值   |

## API 端点

| 方法 | 路径                                                       | 说明          |
| ---- | ---------------------------------------------------------- | ------------- |
| GET  | `/api/v1/cattle-global/balance-sheet/countries`            | 11 国列表     |
| GET  | `/api/v1/cattle-global/balance-sheet/{code}`               | 单国供需数据  |
| POST | `/api/v1/cattle-global/balance-sheet/admin/pull`           | 手动触发拉取  |
| GET  | `/api/v1/cattle-global/balance-sheet/admin/status`         | 拉取状态      |
| GET  | `/api/v1/cattle-global/balance-sheet/admin/logs`           | 拉取历史      |
| GET  | `/api/v1/cattle-global/balance-sheet/admin/summary/{code}` | 单国概览      |
| GET  | `/api/v1/cattle-global/china/years`                        | 中国年度列表  |
| GET  | `/api/v1/cattle-global/china/table-data`                   | 中国4段公式表 |
| GET  | `/api/v1/cattle-global/china/kpi`                          | 中国最新KPI   |

## 数据流

```
USDA FAS API (官方)
    ↓ HTTP 拉取
psd_raw (原始数据)
    ↓ 解析 + 派生计算
API 端点 (balance-sheet)
    ↓
前端展示 (11 国供需平衡表)

中国 (独立公式):
    ↓ 4 段公式计算
china_beef_cost_benefit + 派生
    ↓
/china/* 端点
```

## 查询示例

```sql
-- 美国牛肉供需平衡表
SELECT market_year, attribute, value
FROM psd_raw
WHERE country_code = 'US' AND commodity_code = 'BEEF'
ORDER BY market_year DESC, attribute;

-- 各国牛肉产量趋势
SELECT country_code, market_year, value
FROM psd_raw
WHERE attribute = 'Production'
ORDER BY country_code, market_year DESC;

-- 数据拉取历史
SELECT * FROM psd_pull_log ORDER BY pulled_at DESC LIMIT 5;
```

## 依赖

- USDA FAS PSD API (https://apps.fas.usda.gov/psdonline/)
- 中国牛肉供需平衡表为独立计算（4段公式法），不依赖 USDA

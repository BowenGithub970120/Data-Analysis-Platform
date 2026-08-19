# Shipping Freight API 文档

> 最后更新: 2026-07-25路由前缀: `/api/v1/cattle-global/shipping` 数据库: `shipping_freight.db` 认证: JWT (Bearer Token)

## 概述

海运运价模块提供全球海运运价数据查询，覆盖 CICFI/SCFI/CCFI/BDI/BDTI 五大指数体系，支持航线查询、运价趋势、涨跌幅排行、Section 分组、SCFIS 期货等。路由从独立 `/api/v1/shipping` 迁移至 `/api/v1/cattle-global/shipping`。

## 端点列表

| 方法 | 路径                                          | 说明                | 认证 |
| ---- | --------------------------------------------- | ------------------- | ---- |
| GET  | /api/v1/cattle-global/shipping/routes         | 获取航线列表        | JWT  |
| GET  | /api/v1/cattle-global/shipping/prices         | 运价查询            | JWT  |
| GET  | /api/v1/cattle-global/shipping/prices/latest  | 最新运价            | JWT  |
| GET  | /api/v1/cattle-global/shipping/prices/ranking | 涨跌幅排行          | JWT  |
| GET  | /api/v1/cattle-global/shipping/prices/section | 按 Section 查询运价 | JWT  |
| GET  | /api/v1/cattle-global/shipping/scfis-futures  | SCFIS 欧线期货      | JWT  |
| POST | /api/v1/cattle-global/shipping/crawl/{source} | 手动触发采集        | JWT  |
| GET  | /api/v1/cattle-global/shipping/crawl/logs     | 采集日志            | JWT  |
| GET  | /api/v1/cattle-global/shipping/stats          | 数据概览统计        | JWT  |

## 请求/响应示例

### GET /api/v1/cattle-global/shipping/routes

获取航线列表，按数据来源筛选。

**查询参数**:

| 参数   | 类型   | 必填 | 说明                                       |
| ------ | ------ | ---- | ------------------------------------------ |
| source | string | 否   | 数据来源: CICFI / SCFI / CCFI / BDI / BDTI |

**响应**:

```json
{
  "code": 200,
  "data": [
    {
      "id": 1,
      "route_code": "CICFI_EU_BASE",
      "route_name": "中国-欧洲基本港",
      "source": "CICFI"
    }
  ],
  "message": "success"
}
```

> 前端使用 `res.data || []` 获取数据。

---

### GET /api/v1/cattle-global/shipping/prices

运价数据查询，支持多条件组合筛选。

**查询参数**:

| 参数       | 类型   | 必填 | 说明                              |
| ---------- | ------ | ---- | --------------------------------- |
| route_ids  | string | 否   | 航线ID列表，逗号分隔 (如 "1,2,3") |
| date_start | string | 否   | 开始日期 (YYYY-MM-DD)             |
| date_end   | string | 否   | 结束日期 (YYYY-MM-DD)             |
| source     | string | 否   | 数据来源筛选                      |

**响应**:

```json
{
  "code": 200,
  "data": [
    {
      "route_id": 1,
      "route_code": "CICFI_EU_BASE",
      "route_name": "中国-欧洲基本港",
      "price_date": "2026-07-18",
      "index_value": 2350.5,
      "unit": "USD/FEU",
      "source": "CICFI"
    }
  ],
  "message": "success"
}
```

---

### GET /api/v1/cattle-global/shipping/prices/latest

获取每条航线最新一期的运价。

**查询参数**:

| 参数   | 类型   | 必填 | 说明           |
| ------ | ------ | ---- | -------------- |
| source | string | 否   | 按数据来源筛选 |

**响应**:

```json
{
  "code": 200,
  "data": [
    {
      "route_code": "SCFI_SHANGHAI_EU",
      "route_name": "上海-欧洲基本港",
      "latest_price": 2850,
      "prev_price": 2900,
      "change_pct": -1.72,
      "latest_date": "2026-07-18",
      "source": "SCFI"
    }
  ],
  "message": "success"
}
```

---

### GET /api/v1/cattle-global/shipping/prices/ranking

获取涨跌幅排行，按 `change_pct` 排序。

**查询参数**:

| 参数  | 类型   | 必填 | 默认值 | 说明                                     |
| ----- | ------ | ---- | ------ | ---------------------------------------- |
| limit | int    | 否   | 10     | 返回条数 (1-100)                         |
| sort  | string | 否   | desc   | 排序方向: desc(涨幅最大) / asc(涨幅最小) |

**响应**:

```json
{
  "code": 200,
  "data": [
    {
      "route_code": "BDI_CAPESIZE",
      "route_name": "好望角型散货船",
      "latest_price": 32500,
      "change_pct": 8.5,
      "rank": 1
    }
  ],
  "message": "success"
}
```

---

### GET /api/v1/cattle-global/shipping/prices/section

按 Section 分组获取运价数据，自动聚合该分组下所有数据来源。

**查询参数**:

| 参数       | 类型   | 必填 | 说明                  |
| ---------- | ------ | ---- | --------------------- |
| section    | string | 是   | Section key           |
| date_start | string | 否   | 开始日期 (YYYY-MM-DD) |
| date_end   | string | 否   | 结束日期 (YYYY-MM-DD) |

**Section 分组**:

| Key             | 说明       | 包含数据源        |
| --------------- | ---------- | ----------------- |
| global-dry-bulk | 全球干散货 | BDI, BDTI         |
| china-europe    | 中国-欧洲  | CICFI, SCFI, CCFI |
| china-us        | 中国-美国  | CICFI, SCFI, CCFI |
| other-routes    | 其他航线   | CICFI, SCFI, CCFI |

**响应**:

```json
{
  "code": 200,
  "data": {
    "section_key": "china-europe",
    "series": [
      {
        "name": "CICFI 欧洲基本港",
        "route_code": "CICFI_EU_BASE",
        "source": "CICFI",
        "unit": "USD/FEU",
        "data": [{ "date": "2026-07-18", "value": 2350.5, "prev_value": 2400, "change_pct": -2.06 }]
      }
    ],
    "scfis_futures": [
      {
        "contract": "EC2608",
        "date": "2026-07-18",
        "close": 2800,
        "volume": 15000
      }
    ],
    "last_update": "2026-07-18"
  },
  "message": "success"
}
```

> china-europe section 会自动附加 SCFIS 欧线期货数据。

---

### GET /api/v1/cattle-global/shipping/scfis-futures

获取 SCFIS 欧线集装箱运价指数期货数据。

**查询参数**:

| 参数          | 类型   | 必填 | 默认值 | 说明                          |
| ------------- | ------ | ---- | ------ | ----------------------------- |
| contract_type | string | 否   | active | 合约类型: active / continuous |
| date_start    | string | 否   | -      | 开始日期 (YYYY-MM-DD)         |
| date_end      | string | 否   | -      | 结束日期 (YYYY-MM-DD)         |

**响应**:

```json
{
  "code": 200,
  "data": [
    {
      "contract": "EC2608",
      "trade_date": "2026-07-18",
      "open": 2750,
      "high": 2850,
      "low": 2730,
      "close": 2800,
      "volume": 15000,
      "open_interest": 45000
    }
  ],
  "message": "success"
}
```

---

### POST /api/v1/cattle-global/shipping/crawl/{source}

手动触发数据采集，使用 COLLECTOR_REGISTRY 执行。

**路径参数**:

| 参数   | 说明                                       |
| ------ | ------------------------------------------ |
| source | 数据来源: cicfi / scfi / ccfi / bdi / bdti |

**查询参数**:

| 参数         | 类型   | 必填 | 默认值 | 说明                         |
| ------------ | ------ | ---- | ------ | ---------------------------- |
| triggered_by | string | 否   | manual | 触发方式: manual / scheduler |

**响应**:

```json
{
  "code": 200,
  "data": {
    "source": "CICFI",
    "status": "SUCCESS",
    "records_count": 1250,
    "crawled_at": null,
    "message": "采集成功: 1250 条记录"
  },
  "message": "success"
}
```

---

### GET /api/v1/cattle-global/shipping/crawl/logs

获取采集日志列表，按时间倒序。

**查询参数**:

| 参数   | 类型   | 必填 | 默认值 | 说明             |
| ------ | ------ | ---- | ------ | ---------------- |
| source | string | 否   | -      | 按数据来源筛选   |
| limit  | int    | 否   | 50     | 返回条数 (1-200) |

**响应**:

```json
{
  "code": 200,
  "data": [
    {
      "id": 1,
      "source": "CICFI",
      "status": "SUCCESS",
      "records_count": 1250,
      "started_at": "2026-07-18T09:00:00",
      "completed_at": "2026-07-18T09:00:30"
    }
  ],
  "message": "success"
}
```

---

### GET /api/v1/cattle-global/shipping/stats

获取数据概览统计。

**响应**:

```json
{
  "code": 200,
  "data": {
    "total_routes": 45,
    "total_records": 125000,
    "last_crawl_at": "2026-07-18T09:00:30",
    "sources_summary": [
      { "source": "CICFI", "routes": 15, "latest_date": "2026-07-18" },
      { "source": "SCFI", "routes": 13, "latest_date": "2026-07-18" },
      { "source": "CCFI", "routes": 12, "latest_date": "2026-07-18" },
      { "source": "BDI", "routes": 3, "latest_date": "2026-07-18" },
      { "source": "BDTI", "routes": 2, "latest_date": "2026-07-18" }
    ]
  },
  "message": "success"
}
```

## 数据源说明

| 指数  | 全称                                     | 说明                   |
| ----- | ---------------------------------------- | ---------------------- |
| CICFI | China Import Containerized Freight Index | 中国进口集装箱运价指数 |
| SCFI  | Shanghai Containerized Freight Index     | 上海出口集装箱运价指数 |
| CCFI  | China Containerized Freight Index        | 中国出口集装箱运价指数 |
| BDI   | Baltic Dry Index                         | 波罗的海干散货指数     |
| BDTI  | Baltic Dirty Tanker Index                | 波罗的海原油油轮指数   |

## 错误处理

标准错误响应格式（与 `docs/api/api-conventions.md` 一致）：

```json
{
  "code": 400,
  "data": null,
  "message": "错误描述"
}
```

> 前端使用 `res.data || []` 获取数据。

常见错误:

- `无效的数据来源: xxx` — source 不在 COLLECTOR_REGISTRY 中
- `route_ids 格式错误` — route_ids 参数非逗号分隔整数
- `日期格式错误，应为 YYYY-MM-DD` — 日期参数格式不正确
- `无效的 section: xxx` — section key 不在预定义列表中
- `sort 参数无效，应为 asc 或 desc` — 排序参数错误

## 架构说明

- **DDD 四层**: api → application → domain → infrastructure
- **独立数据库**: `shipping_freight.db`，通过 `get_async_db("shipping_freight")` 获取异步会话
- **仓储模式**: `SqlShippingRepository` 封装数据访问
- **CQRS**: 查询通过 `PriceQueryHandler` / `RouteQueryHandler` 处理
- **采集器注册**: `COLLECTOR_REGISTRY` 管理各数据源采集器
- **Section 聚合**: `indicator_registry.get_section_sources()` 管理分组映射

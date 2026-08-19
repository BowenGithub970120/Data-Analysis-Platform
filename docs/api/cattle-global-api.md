# Cattle Global API 文档

> 最后更新: 2026-07-25路由前缀: `/api/v1/cattle-global` 数据库: `cattle_global.db` (主库) + 17 个专用 DB: `cattle_brazil.db` / `cattle_usa.db` / `cattle_argentina.db` / `cattle_uruguay.db` / `cattle_australia.db` / `cattle_europe.db` / `cattle_china.db` / `cattle_climate.db` / `cattle_fao.db` / `cattle_secex.db` / `cattle_oecd.db` / `cattle_wasde.db` / `cattle_mars.db` / `cattle_ams.db` / `cattle_cold_storage.db` / `cattle_drought.db` / `cattle_agridata.db` 认证: JWT (Bearer Token)

## 概述

Cattle Global 是全球牛肉产业链数据采集与分析平台，覆盖巴西、美国、阿根廷、乌拉圭、澳大利亚、欧洲等主要产区，集成 USDA PS&D 供需平衡表、SECEX 贸易数据、FAO 供需、AMS LMR 市场数据、气候遥感等多种数据源。支持 RESTful 查询、WebSocket 实时进度推送、一键全量采集。

## 核心端点

### 数据源状态

| 方法 | 路径                                        | 说明           | 认证 |
| ---- | ------------------------------------------- | -------------- | ---- |
| GET  | /api/v1/cattle-global/sources               | 所有数据源状态 | JWT  |
| GET  | /api/v1/cattle-global/sources/{name}        | 单个数据源状态 | JWT  |
| GET  | /api/v1/cattle-global/sources/health        | 所有源健康状态 | JWT  |
| GET  | /api/v1/cattle-global/sources/{name}/health | 单源健康详情   | JWT  |

### 数据采集

| 方法 | 路径                                            | 说明           | 认证 |
| ---- | ----------------------------------------------- | -------------- | ---- |
| POST | /api/v1/cattle-global/fetch/{source}            | 采集单个数据源 | JWT  |
| POST | /api/v1/cattle-global/fetch-all                 | 一键全量采集   | JWT  |
| POST | /api/v1/cattle-global/stop/{source}             | 停止采集       | JWT  |
| GET  | /api/v1/cattle-global/fetch-all/status/{job_id} | 全量采集进度   | JWT  |

### 数据查询

| 方法 | 路径                                          | 说明         | 认证 |
| ---- | --------------------------------------------- | ------------ | ---- |
| GET  | /api/v1/cattle-global/tables                  | 列出所有表   | JWT  |
| GET  | /api/v1/cattle-global/data/{source}/{table}   | 分页查询数据 | JWT  |
| GET  | /api/v1/cattle-global/schema/{source}/{table} | 表结构信息   | JWT  |
| GET  | /api/v1/cattle-global/stats                   | 数据统计概览 | JWT  |

### 采集日志

| 方法   | 路径                                | 说明         | 认证 |
| ------ | ----------------------------------- | ------------ | ---- |
| GET    | /api/v1/cattle-global/logs/{source} | 采集日志     | JWT  |
| DELETE | /api/v1/cattle-global/logs/{source} | 清空采集日志 | JWT  |

### WebSocket

| 协议 | 路径                              | 说明             |
| ---- | --------------------------------- | ---------------- |
| WS   | /api/v1/cattle-global/ws/progress | 实时采集进度推送 |

## 子路由模块

Cattle Global 主路由注册了 25+ 个子路由模块，挂载于 `/api/v1/cattle-global` 下：

| 子路由                  | 挂载路径                 | 说明                      |
| ----------------------- | ------------------------ | ------------------------- |
| sample_data (USA)       | /usa/nass-cattle-data    | 美国 NASS 牛群数据采样    |
| sample_data (Europe)    | /europe/meat-prod        | 欧洲肉类生产采样          |
| sample_data (Australia) | /australia/mla-saleyard  | 澳大利亚 MLA 拍卖市场采样 |
| sample_data (Uruguay)   | /uruguay/weekly-dressing | 乌拉圭周度屠宰采样        |
| usa_inventory_clean     | /usa/inventory-clean     | 美国牛群库存清洗数据      |
| china_beef              | /china                   | 中国牛肉供需平衡表        |
| climate_extra           | /climate                 | 气候额外数据              |
| balance_sheet_admin     | /balance-sheet/admin     | 供需平衡表管理            |
| balance_sheet           | /balance-sheet           | 供需平衡表查询 (11 国)    |
| mars_market             | /mars-market             | MARS 市场数据             |
| ams_lmr                 | /ams-lmr                 | AMS LMR 市场数据          |
| cold_storage            | /cold-storage            | 冷库库存数据              |
| usda_market_price       | /usda-market-price       | USDA 市场价格             |
| cost_benefit            | /cost-benefit            | 成本效益分析              |
| ers_feed_grains         | /ers-feed-grains         | ERS 饲料谷物              |
| ers_livestock_outlook   | /ers-livestock-outlook   | ERS 畜牧业展望            |
| nass_cattle_inventory   | /nass-cattle-inventory   | NASS 牛群存栏             |
| us_drought              | /us-drought              | 美国干旱监测              |
| oecd                    | /oecd                    | OECD 牛肉消费量           |
| wasde                   | /wasde                   | WASDE 月度供需报告        |
| gee_ndvi                | /gee-ndvi                | GEE NDVI 植被指数         |
| grace                   | /grace                   | GRACE 地下水储量          |
| secex                   | /secex                   | SECEX 巴西贸易数据        |
| fao                     | /fao                     | FAO 供需平衡数据          |
| agridata_extra          | /agridata                | Agridata 奶制品           |
| trade                   | /trade                   | 通用贸易数据              |
| shipping                | /shipping                | 海运运价 (独立文档)       |

## 请求/响应示例

### GET /api/v1/cattle-global/sources

获取所有数据源状态。

**响应**:

```json
{
  "sources": [
    {
      "name": "brazil",
      "country": "Brazil",
      "type": "production",
      "tables": 12,
      "total_rows": 350000,
      "last_collect_at": "2026-07-18T09:00:00"
    },
    {
      "name": "usa",
      "country": "USA",
      "type": "production",
      "tables": 18,
      "total_rows": 520000,
      "last_collect_at": "2026-07-18T08:30:00"
    }
  ]
}
```

---

### GET /api/v1/cattle-global/sources/{name}/health

获取单个数据源健康详情，包含最近 10 条日志。

**响应**:

```json
{
  "success": true,
  "data": {
    "name": "brazil",
    "status": "healthy",
    "latest_date": "2026-07-06",
    "rows_total": 12345,
    "last_collect_at": "2026-07-06T09:00:00",
    "recent_success_rate": 1.0,
    "errors": [],
    "recent_logs": [
      {
        "id": 123,
        "sourceName": "brazil",
        "tableName": "cepea_precos",
        "status": "success",
        "rowsInserted": 500,
        "startedAt": "2026-07-06T09:00:00",
        "completedAt": "2026-07-06T09:00:30"
      }
    ]
  }
}
```

---

### POST /api/v1/cattle-global/fetch-all

一键全量采集（fire-and-forget），立即返回 job_id。

**请求体**:

```json
{
  "fullRefresh": false
}
```

**响应** (202 Accepted):

```json
{
  "status": "started",
  "jobId": "job_abc123",
  "totalSources": 25,
  "message": "已启动全量采集 (job_id=job_abc123)，进度请通过 WebSocket 监听或轮询 /fetch-all/status/job_abc123"
}
```

---

### GET /api/v1/cattle-global/fetch-all/status/{job_id}

轮询全量采集进度。

**响应**:

```json
{
  "jobId": "job_abc123",
  "status": "running",
  "total": 25,
  "succeeded": 15,
  "failed": 1,
  "completed": 16,
  "startedAt": "2026-07-18T09:00:00",
  "completedAt": null,
  "sources": [
    {
      "sourceName": "brazil",
      "status": "completed",
      "message": "采集成功: 12500 行",
      "timestamp": "2026-07-18T09:00:30"
    },
    {
      "sourceName": "usa",
      "status": "running",
      "message": "正在采集...",
      "timestamp": "2026-07-18T09:00:35"
    },
    {
      "sourceName": "argentina",
      "status": "failed",
      "message": "API 403",
      "timestamp": "2026-07-18T09:00:20"
    }
  ]
}
```

---

### GET /api/v1/cattle-global/data/{source}/{table}

分页查询数据。

**查询参数**:

| 参数          | 类型   | 必填 | 默认值 | 说明                  |
| ------------- | ------ | ---- | ------ | --------------------- |
| page          | int    | 否   | 1      | 页码 (1-8)            |
| page_size     | int    | 否   | 500    | 每页条数 (1-50000)    |
| filter_column | string | 否   | -      | 等值过滤列名          |
| filter_value  | string | 否   | -      | 过滤值                |
| date_start    | string | 否   | -      | 日期起始 (YYYY-MM-DD) |
| date_end      | string | 否   | -      | 日期结束 (YYYY-MM-DD) |

**响应**:

```json
{
  "success": true,
  "data": {
    "rows": [
      { "date": "2026-01-15", "price": 320.5, "unit": "BRL/arroba" },
      { "date": "2026-01-16", "price": 322.0, "unit": "BRL/arroba" }
    ],
    "total": 3500,
    "page": 1,
    "page_size": 500
  }
}
```

---

### WebSocket /api/v1/cattle-global/ws/progress

连接时需提供 Bearer Token (通过 `?token=` 查询参数)。

**消息类型**:

```json
{"type": "connected", "message": "WebSocket connected", "timestamp": "..."}
{"type": "progress", "sourceName": "brazil", "status": "running", "message": "Fetching cepea_precos...", "timestamp": "..."}
{"type": "progress", "sourceName": "brazil", "status": "completed", "message": "采集成功: 12500 行", "timestamp": "..."}
{"type": "heartbeat", "message": "", "timestamp": "..."}
{"type": "pong", "message": "pong", "timestamp": "..."}
```

客户端可发送 `ping` 保持连接，服务端回复 `pong`。60 秒无消息自动发送心跳。

---

### GET /api/v1/cattle-global/logs/{source_name}

获取指定数据源的采集日志。

**查询参数**:

| 参数  | 类型 | 必填 | 默认值 | 说明              |
| ----- | ---- | ---- | ------ | ----------------- |
| limit | int  | 否   | 200    | 返回条数 (1-1000) |

**响应**:

```json
{
  "sourceName": "brazil",
  "logs": [
    {
      "id": 456,
      "sourceName": "brazil",
      "tableName": "cepea_precos",
      "status": "success",
      "rowsInserted": 500,
      "startedAt": "2026-07-18T09:00:00",
      "completedAt": "2026-07-18T09:00:30",
      "errorMessage": null
    }
  ],
  "total": 1
}
```

---

## 供需平衡表子路由

### Balance Sheet (USDA PS&D)

| 方法 | 路径                                | 说明                 |
| ---- | ----------------------------------- | -------------------- |
| GET  | /balance-sheet/countries            | 11 国列表            |
| GET  | /balance-sheet/{code}               | 单国原始数据(无派生) |
| POST | /balance-sheet/admin/pull           | 手动触发拉取         |
| GET  | /balance-sheet/admin/status         | 拉取状态             |
| GET  | /balance-sheet/admin/logs           | 拉取历史             |
| GET  | /balance-sheet/admin/summary/{code} | 单国概览             |

**支持国家** (10 + 中国独立公式 = 11): Argentina, Australia, Brazil, Canada, China, EU, India, Japan, Mexico, Russia, USA

---

### 中国牛肉供需平衡表

| 方法 | 路径              | 说明             |
| ---- | ----------------- | ---------------- |
| GET  | /china/years      | 中国平衡表年度   |
| GET  | /china/table-data | 中国 4 段公式表  |
| GET  | /china/kpi        | 中国最新年度 KPI |

---

## AMS LMR 子路由

| 方法 | 路径                   | 说明         |
| ---- | ---------------------- | ------------ |
| GET  | /ams-lmr/cattle-prices | 牛价数据     |
| GET  | /ams-lmr/boxed-beef    | 盒装牛肉价格 |

---

## Agridata 子路由

| 方法 | 路径                      | 说明       |
| ---- | ------------------------- | ---------- |
| GET  | /agridata/dairy-prices    | 奶制品价格 |
| GET  | /agridata/raw-milk-prices | 原奶价格   |

---

## 采样端点 (CP2)

| 方法 | 路径                            | 说明              |
| ---- | ------------------------------- | ----------------- |
| GET  | /usa/nass-cattle-data/sample    | 美国 NASS 采样    |
| GET  | /europe/meat-prod/sample        | 欧洲肉类生产采样  |
| GET  | /australia/mla-saleyard/sample  | 澳大利亚 MLA 采样 |
| GET  | /uruguay/weekly-dressing/sample | 乌拉圭屠宰采样    |

---

## 健康状态定义

| 状态     | 含义                    |
| -------- | ----------------------- |
| healthy  | 最近 7 天成功率 >= 90%  |
| degraded | 最近 7 天成功率 50%-90% |
| failed   | 最近 7 天成功率 < 50%   |
| unknown  | 无采集记录              |

## 架构说明

- **DDD 四层**: api → application → domain → infrastructure
- **CQRS**: 查询/命令分离，通过 `GetAllStatusHandler`, `FetchSourceHandler` 等处理（待验证：是否实际采用 CQRS 模式，或仅为命名约定）
- **采集器注册**: `COLLECTOR_REGISTRY` 统一管理所有数据源采集器
- **Job Manager**: `get_job_manager()` 管理全量采集异步任务
- **WebSocket 广播**: `_broadcast_ws()` 向所有连接客户端推送进度
- **多数据库**: 主库 `cattle_global.db` + 17 个专用 DB（共 18 DB）

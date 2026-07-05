# Market Data（市场数据）

> 所属域：MarketData | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责市场数据的统一管理，包括行情数据 CRUD、宏观数据查询和海外活牛价格数据。

## 目录结构

```
market_data/
├── api/
│   ├── controllers.py                   — FastAPI 路由（market_data_router, market_product_router）
│   ├── macro_data_controller.py         — 宏观数据端点
│   ├── market_price_controller.py       — 市场价格端点
│   ├── overseas_live_cattle_controller.py — 海外活牛数据端点
│   └── schemas.py                       — Pydantic DTO
├── application/
│   ├── commands.py       — CQRS 命令定义
│   ├── command_handlers.py
│   ├── queries.py        — CQRS 查询定义
│   └── query_handlers.py
├── domain/
│   ├── entities.py
│   ├── repositories.py   — 仓储接口
│   ├── services.py       — 领域服务
│   └── value_objects.py
├── infrastructure/
│   └── repositories.py   — 仓储实现
└── tests/
```

## 依赖

TODO: 列出主要的跨模块依赖

## API 端点

- `market_data_router`: `/api/v1/market-data/data/*`
- `market_product_router`: `/api/v1/market-data/products/*`
- 宏观数据、市场价格、海外活牛各有独立 controller

TODO: 列出各子路由的具体端点

## 数据库表

TODO: 列出本模块使用的主要数据库表

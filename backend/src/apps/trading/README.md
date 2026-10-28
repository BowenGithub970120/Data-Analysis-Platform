# Trading（交易管理）

> 所属域：Trading | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责交易订单和持仓管理，包括订单创建/查询和持仓查询。

## 目录结构

```
trading/
├── api/
│   ├── controllers.py    — FastAPI 路由（router: /api/trading）
│   └── schemas.py        — Pydantic DTO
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

| 方法 | 路径                     | 说明         |
| ---- | ------------------------ | ------------ |
| POST | `/api/trading/orders`    | 创建订单     |
| GET  | `/api/trading/orders`    | 查询订单列表 |
| GET  | `/api/trading/positions` | 查询持仓列表 |

## 数据库表

TODO: 列出本模块使用的主要数据库表

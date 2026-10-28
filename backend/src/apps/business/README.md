# Business（业务管理）

> 所属域：Business | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责业务利润分析，包括利润记录的增删改查。

## 目录结构

```
business/
├── api/
│   ├── controllers.py    — FastAPI 路由（router: /api/business/profit）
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

| 方法 | 路径                                       | 说明         |
| ---- | ------------------------------------------ | ------------ |
| GET  | `/api/business/profit/records`             | 查询利润记录 |
| POST | `/api/business/profit/records`             | 创建利润记录 |
| PUT  | `/api/business/profit/records/{record_id}` | 更新利润记录 |

## 数据库表

TODO: 列出本模块使用的主要数据库表

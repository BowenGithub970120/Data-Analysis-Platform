# Inventory（库存管理）

> 所属域：Inventory | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责产品库存与规模分析，包括产品 CRUD 和库存规模统计计算。

## 目录结构

```
inventory/
├── api/
│   ├── controllers.py    — FastAPI 路由（router: /api/v1/inventory）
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
│   ├── computation.py    — 库存规模计算逻辑
│   └── repositories.py   — 仓储实现
└── tests/
```

## 依赖

TODO: 列出主要的跨模块依赖

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/inventory/products` | 创建产品 |
| GET | `/api/v1/inventory/products` | 查询产品列表 |
| — | `/api/v1/inventory/scale` | 库存规模分析 |

## 数据库表

TODO: 列出本模块使用的主要数据库表

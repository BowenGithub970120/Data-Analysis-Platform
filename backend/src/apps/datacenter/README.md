# Datacenter（数据中心）

> 所属域：Datacenter | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责统一的数据源管理，包括数据源的注册、查询和配置管理。

## 目录结构

```
datacenter/
├── api/
│   ├── controllers.py    — FastAPI 路由（router: /api/datacenter）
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

| 方法 | 路径                                  | 说明           |
| ---- | ------------------------------------- | -------------- |
| GET  | `/api/datacenter/sources`             | 查询数据源列表 |
| POST | `/api/datacenter/sources`             | 创建数据源     |
| GET  | `/api/datacenter/sources/{source_id}` | 获取数据源详情 |

## 数据库表

TODO: 列出本模块使用的主要数据库表

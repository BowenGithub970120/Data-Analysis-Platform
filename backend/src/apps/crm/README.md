# CRM（客户关系管理）

> 所属域：CRM | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责客户信息管理，包括客户的新增、查询和详情获取。

## 目录结构

```
crm/
├── api/
│   ├── controllers.py    — FastAPI 路由（router: /api/crm）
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

| 方法 | 路径                               | 说明         |
| ---- | ---------------------------------- | ------------ |
| GET  | `/api/crm/customers`               | 查询客户列表 |
| POST | `/api/crm/customers`               | 创建客户     |
| GET  | `/api/crm/customers/{customer_id}` | 获取客户详情 |

## 数据库表

TODO: 列出本模块使用的主要数据库表

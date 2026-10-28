# Monitor（监控管理）

> 所属域：Monitor | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责系统监控与告警管理，包括告警规则 CRUD 和监控指标的记录与查询。

## 目录结构

```
monitor/
├── api/
│   ├── controllers.py    — FastAPI 路由（router: /api/monitor）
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

| 方法 | 路径                   | 说明         |
| ---- | ---------------------- | ------------ |
| POST | `/api/monitor/alerts`  | 创建告警     |
| GET  | `/api/monitor/alerts`  | 查询告警列表 |
| POST | `/api/monitor/metrics` | 上报监控指标 |

## 数据库表

TODO: 列出本模块使用的主要数据库表

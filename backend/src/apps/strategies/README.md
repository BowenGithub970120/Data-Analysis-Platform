# Strategies（策略管理）

> 所属域：Strategies | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责量化策略的创建、管理和因子策略桥接，支持多策略类型（均值回归等）。

## 目录结构

```
strategies/
├── api/
│   ├── controllers.py    — FastAPI 路由（router: /api/strategies）
│   └── schemas.py        — Pydantic DTO
├── application/
│   ├── commands.py              — CQRS 命令定义
│   ├── command_handlers.py
│   ├── factor_strategy_bridge.py — 因子策略桥接
│   ├── queries.py               — CQRS 查询定义
│   └── query_handlers.py
├── domain/
│   ├── entities.py       — 含 StrategyType 枚举（MEAN_REVERSION 等）
│   ├── events.py         — 领域事件
│   ├── repositories.py   — 仓储接口
│   ├── services.py       — 领域服务
│   └── value_objects.py
├── infrastructure/
│   └── repositories.py   — 仓储实现
└── tests/
```

## 依赖

- `backend/factors/` — 统一因子注册表

## API 端点

| 方法 | 路径                            | 说明         |
| ---- | ------------------------------- | ------------ |
| POST | `/api/strategies/`              | 创建策略     |
| GET  | `/api/strategies/`              | 获取策略列表 |
| GET  | `/api/strategies/{strategy_id}` | 获取策略详情 |

## 数据库表

TODO: 列出本模块使用的主要数据库表

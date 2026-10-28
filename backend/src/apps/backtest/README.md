# Backtest（回测管理）

> 所属域：Backtest | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责量化策略的回测执行与结果管理，包括回测创建、列表查询和详情获取。

## 目录结构

```
backtest/
├── api/
│   ├── controllers.py    — FastAPI 路由（router: /api/backtest）
│   └── schemas.py        — Pydantic DTO
├── application/
│   ├── commands.py       — CQRS 命令定义
│   ├── command_handlers.py
│   ├── queries.py        — CQRS 查询定义
│   └── query_handlers.py
├── domain/
│   ├── entities.py
│   ├── events.py         — 领域事件
│   ├── repositories.py   — 仓储接口
│   ├── services.py       — 领域服务
│   └── value_objects.py
├── infrastructure/
│   ├── data_feed.py          — 数据源适配
│   ├── engine_adapter.py     — 回测引擎适配器
│   ├── repositories.py       — 仓储实现
│   └── strategy_registry.py  — 策略注册表
└── tests/
```

## 依赖

TODO: 列出主要的跨模块依赖

## API 端点

| 方法 | 路径                          | 说明         |
| ---- | ----------------------------- | ------------ |
| POST | `/api/backtest/`              | 创建回测     |
| GET  | `/api/backtest/`              | 获取回测列表 |
| GET  | `/api/backtest/{backtest_id}` | 获取回测详情 |

## 数据库表

TODO: 列出本模块使用的主要数据库表

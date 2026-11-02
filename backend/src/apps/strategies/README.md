# Strategies（策略管理）

> 所属域：Strategies | 版本：3.1.0 | 最后更新：2026-11-02

## 职责

负责量化策略的创建、管理和因子策略桥接，支持多策略类型（均值回归等）。

## 目录结构

```
strategies/
├── api/
│   ├── factor_router.py           — 因子路由（router: /api/factor）
│   ├── factor_router_advanced.py
│   ├── factor_router_analysis.py
│   ├── factor_router_editor.py
│   ├── factor_router_tools.py
│   ├── factor_schemas.py          — 因子 Pydantic DTO
│   ├── scoring_router.py          — 评分路由（router: /api/scoring）
│   ├── strategy_router.py         — 策略路由（router: /api/strategy，真库）
│   └── strategy_version_router.py — 策略版本路由（router: /api/strategy-version）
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
│   ├── repositories.py   — 仓储实现（内存实现仅供测试）
│   ├── strategy_repository.py — 真库仓储（SQLite，quant_strategies）
│   └── strategy_service.py    — 真库服务
└── tests/
```

## 依赖

- `backend/factors/` — 统一因子注册表

## API 端点

真库路由面（`strategy_router.py`，SQLite 唯一真相源）：

| 方法   | 路径                                   | 说明         |
| ------ | -------------------------------------- | ------------ |
| POST   | `/api/strategy`                        | 创建策略     |
| GET    | `/api/strategy/list`                   | 获取策略列表 |
| GET    | `/api/strategy/{strategy_id}`          | 获取策略详情 |
| PUT    | `/api/strategy/{strategy_id}`          | 更新策略     |
| DELETE | `/api/strategy/{strategy_id}`          | 删除策略     |
| POST   | `/api/strategy/{strategy_id}/promote`  | 推进策略状态 |
| GET    | `/api/strategy/{strategy_id}/versions` | 版本列表     |
| POST   | `/api/strategy/{strategy_id}/rollback` | 版本回滚     |

⚠️ **已下线（2026-11-02）**：`/api/strategies/*`（复数）路由面已整体删除 ——它背后是 `InMemoryStrategyRepository`（内存 dict，**不落库**），与真库路由语义重叠且前端零调用。策略的唯一入口是 `/api/strategy/*`。

## 数据库表

TODO: 列出本模块使用的主要数据库表

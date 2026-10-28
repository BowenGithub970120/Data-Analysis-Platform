# Futures Discount（期货升贴水）

> 所属域：FuturesDiscount | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责期货升贴水数据的查询与筛选，提供筛选选项和合约部件查询。

## 目录结构

```
futures_discount/
├── api/
│   ├── controllers.py    — FastAPI 路由（router: /api/futures-discount）
│   └── schemas.py        — Pydantic DTO
├── application/
│   ├── commands.py       — CQRS 命令定义
│   ├── command_handlers.py
│   ├── dependencies.py   — 应用层依赖注入
│   ├── queries.py        — CQRS 查询定义
│   └── query_handlers.py
├── domain/
│   ├── entities.py
│   ├── interfaces.py     — 领域接口
│   └── services.py       — 领域服务
├── infrastructure/
│   └── repositories.py   — 仓储实现
└── tests/
```

## 依赖

TODO: 列出主要的跨模块依赖

## API 端点

| 方法 | 路径                                         | 说明         |
| ---- | -------------------------------------------- | ------------ |
| GET  | `/api/futures-discount/filter-options`       | 获取筛选选项 |
| GET  | `/api/futures-discount/filter-options/parts` | 获取筛选部件 |

## 数据库表

TODO: 列出本模块使用的主要数据库表

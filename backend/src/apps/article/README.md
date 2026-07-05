# Article（文章管理）

> 所属域：Article | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

TODO: 负责文章内容管理，包括 CRUD、搜索和分类管理

## 目录结构

```
article/
├── api/
│   ├── controllers.py    — FastAPI 路由（article_crud_router, category_router）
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

- 路径前缀（通过 router_registry `__router_meta__` 声明，domain: `Article`）
- 文章 CRUD: `/api/v1/articles/*`
- 分类管理: `/api/v1/articles/categories/*`

TODO: 列出所有端点及其请求/响应模型

## 数据库表

TODO: 列出本模块使用的主要数据库表

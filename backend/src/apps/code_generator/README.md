# Code Generator（代码生成器）

> 所属域：CodeGen | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责基于数据库表结构自动生成代码（如 CRUD 模板），支持 DB introspection 和 Jinja2 模板引擎。

## 目录结构

```
code_generator/
├── api/
│   ├── controllers.py    — FastAPI 路由（code_gen_router: /api/v1/code-gen）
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
│   ├── db_introspector.py — 数据库结构探查
│   ├── repositories.py    — 仓储实现
│   └── template_engine.py — Jinja2 模板引擎
├── templates/            — 代码生成模板（.j2 文件）
└── tests/
```

## 依赖

TODO: 列出主要的跨模块依赖

## API 端点

- 路径前缀: `/api/v1/code-gen`（通过 `__router_meta__` 声明，domain: `CodeGen`）

TODO: 列出主要端点

## 数据库表

TODO: 列出本模块使用的主要数据库表

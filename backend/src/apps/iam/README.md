# IAM（身份识别与访问管理）

> 所属域：IAM | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责用户认证、授权与角色管理，包括 JWT 令牌管理、用户 CRUD 和 RBAC 角色控制。

## 目录结构

```
iam/
├── api/
│   ├── controllers.py    — FastAPI 路由（auth_router, user_router, role_router）
│   └── schemas.py        — Pydantic DTO
├── application/
│   ├── commands.py       — CQRS 命令定义
│   ├── command_handlers.py
│   ├── queries.py        — CQRS 查询定义
│   └── query_handlers.py
├── domain/
│   ├── entities.py       — 含密码哈希版本控制（_CURRENT_HASH_VERSION: v2）
│   ├── repositories.py   — 仓储接口
│   ├── services.py       — 领域服务
│   └── value_objects.py
├── infrastructure/
│   └── repositories.py   — 仓储实现
└── tests/
```

## 依赖

- `backend/core/auth.py` — Supabase JWT 验证 + 中间件

## API 端点

- 路径前缀（通过 `__router_meta__` 声明，domain: `IAM`）
- `auth_router` — 认证相关端点
- `user_router` — 用户 CRUD
- `role_router` — 角色管理

TODO: 列出具体端点路径

## 数据库表

TODO: 列出本模块使用的主要数据库表（如 users, roles, permissions）

# Business（经营分析）

> 所属域：Business | 版本：3.0.1 | 最后更新：2026-12-31

## 职责

负责「经营分析 → 利润分析」菜单的数据持久化：业务利润记录的增删改查，以及未提交表单的草稿存取。

> 计算逻辑不在此模块：利润/成本的前后端计算在前端 `src/views/business-analysis/profit-analysis/utils`，盈亏平衡计算已按 ADR-007 收敛至 `backend/src/apps/backtest/infrastructure/break_even_service.py`。

## 目录结构

```
business/
├── api/
│   ├── controllers.py    — FastAPI 路由（prefix: /api/business/profit）
│   └── schemas.py        — Pydantic DTO
├── application/
│   ├── commands.py       — CQRS 命令定义
│   ├── command_handlers.py
│   ├── queries.py        — CQRS 查询定义
│   └── query_handlers.py
├── domain/
│   ├── entities.py       — BusinessRecord / Draft
│   ├── repositories.py   — 仓储接口
│   ├── services.py       — 领域服务（当前为空，计算已外移）
│   └── value_objects.py
├── infrastructure/
│   └── repositories.py   — SQLite 仓储实现（WAL + busy_timeout）
└── tests/
```

## 依赖

- `shared.core.auth` — `get_current_user` 认证依赖
- `shared.core.permissions` — `require_perm` 按钮权限门禁、`_collect_role_codes` 角色提取
- `shared.core.config` — `settings.DB_DIR`

## API 端点

前缀：`/api/business/profit`

| 方法   | 路径                   | 说明         | 权限码                                     |
| ------ | ---------------------- | ------------ | ------------------------------------------ |
| GET    | `/records`             | 查询记录列表 | 登录即可（管理员看全量，普通用户看自己）   |
| POST   | `/records`             | 创建记录     | `business-analysis:profit-analysis:add`    |
| PUT    | `/records/{record_id}` | 更新记录     | `business-analysis:profit-analysis:edit`   |
| DELETE | `/records/{record_id}` | 删除记录     | `business-analysis:profit-analysis:delete` |
| GET    | `/draft`               | 读取草稿     | 登录即可                                   |
| POST   | `/draft`               | 保存草稿     | `business-analysis:profit-analysis:save`   |
| DELETE | `/draft`               | 删除草稿     | `business-analysis:profit-analysis:delete` |

> 权限码的 domain 段使用**前端模块名** `business-analysis`（与 `quant-analysis` 同理），以便与授权页写入 Supabase `sys_role_button_permissions` 的 button_key 一致。

## 数据库表

库：`data/app/profit_analysis.db`（迁移：`backend/src/db/migrations/app/profit_analysis`）

| 表                 | 状态     | 说明                                                    |
| ------------------ | -------- | ------------------------------------------------------- |
| `business_records` | 在用     | 业务记录，camelCase 列名，`businessData` 为 JSON 字符串 |
| `drafts`           | 在用     | 用户草稿，主键 `userId`，`draftData` 为 JSON 字符串     |
| `profit_records`   | 废弃待迁 | snake_case 新版设计，无代码引用，迁移完成前保留         |

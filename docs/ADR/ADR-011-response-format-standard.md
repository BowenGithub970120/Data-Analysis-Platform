# ADR-011: 统一响应格式标准

**Status:** Accepted **Date:** 2026-07-05

## 背景

项目目前存在三套响应格式标准并存：

| 风格       | 位置                      | 格式                                        | 文件数 |
| ---------- | ------------------------- | ------------------------------------------- | ------ |
| Beef 风格  | `backend/routers/beef/`   | `{"code": 0, "data": xxx, "message": "ok"}` | 64     |
| Quant 风格 | `backend/routers/quant/`  | `ApiResponse(data=xxx)`                     | ~1     |
| DDD 风格   | `backend/src/apps/*/api/` | `{"success": True, ...}` 或 `JSONResponse`  | 18     |

关键数据（2026-07-05 验证）：

- 37 个文件使用 `JSONResponse` / `jsonify` / `return {`
- 23 个文件使用 `raise HTTPException`
- 0 个文件使用 `backend.core.responses.success()`（已有统一模块）
- 1 个文件使用 `ApiResponse`（`backtrader_router.py`）

`backend/core/responses.py`（~310 行）已完整实现，提供： `success()` / `error()` / `bad_request()` / `not_found()` / `list_response()` / `created()` 等 10 个辅助函数。

## Decision Drivers

1. 前端需为每种格式写适配器，开发/维护成本高
2. 代码可读性差，新人难以追踪响应格式
3. Pydantic 模型与响应分离，无法自动化校验

## Considered Options

### Option A: 维持现状

- 不做任何改动
- 前端继续维护 3 套适配器
- 代码债持续累积
- **被否决**：与长期可维护性目标冲突

### Option B: 统一使用 `backend.core.responses`

- 所有路由统一使用 `success()` / `error()` 等辅助函数
- 模块已存在且完整，无需新建
- 一次前端适配，后续零成本
- **采纳**

### Option C: 引入 fastapi-utils

- 引入第三方库的标准化响应
- 增加外部依赖
- 生态绑定风险
- **被否决**：`core.responses` 已满足需求

## 决策

**采用 Option B**：统一使用 `backend.core.responses` 模块。

### 响应格式

```json
{
  "code": 200,
  "status": "OK",
  "message": "请求成功",
  "data": {...} | [...] | null,
  "trace_id": "abc123def456",
  "timestamp": 1716057600
}
```

### 迁移规则

| Before                                          | After                                       |
| ----------------------------------------------- | ------------------------------------------- |
| `return {"code": 0, "data": x}`                 | `return success(data=x)`                    |
| `return {"code": -1, "msg": "..."}`             | `return bad_request(message="...")`         |
| `raise HTTPException(status_code=404)`          | `return not_found(message="...")`           |
| `return {"code": 0, "data": [...], "total": N}` | `return list_response(data=[...], total=N)` |
| POST 成功返回                                   | `return created(data=x)`                    |

### 关键变更

- `code` 字段：Beef 风格 `code: 0` 表示成功 → 统一为 `code: 200`
- 错误处理：`raise HTTPException` → 改为 `return error(...)` 或专用辅助函数
- 新增字段：`status`（字符串）、`trace_id`、`timestamp`

## 影响

### Positive

- 前端统一一个适配器，`res.code === 200` 单一路径
- 响应模型可在 Pydantic 中统一定义
- linter 可静态检查格式合规
- 自动生成 `trace_id`，便于日志追踪

### Negative

- Beef 路由成功码从 `0` 变为 `200`，前端需同步更新
- `raise HTTPException` 改为 return 语义，部分中间件可能受影响
- 历史接口行为变化，需端到端验证

### 变容易

- 新增路由：直接使用 `success()` / `error()`，无需关心格式
- 日志追踪：每个响应自动带 `trace_id`
- 代码审查：统一格式一目了然

### 需要重新审视

- 前端适配器更新计划（Phase 5）
- 中间件中对 `HTTPException` 的全局处理

## 迁移计划

| Phase      | 范围                  | 说明                    |
| ---------- | --------------------- | ----------------------- |
| P0（本次） | 5 个 Beef 路由        | ADR + 工具 + 示范迁移   |
| P1         | 剩余 59 个 Beef 路由  | 批量迁移                |
| P1         | 18 个 DDD controllers | 审计 + 迁移             |
| P1         | Quant 路由            | 审计 + 迁移             |
| P2         | 前端适配器            | `code: 0` → `code: 200` |

## 回滚策略

- 每个文件迁移后立即验证（import + ruff + 相关测试）
- 验证失败立即回滚该文件，不强行修复
- Git 分支隔离：`refactor/response-format-unify`

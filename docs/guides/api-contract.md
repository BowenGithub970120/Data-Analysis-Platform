# 后端 API 与前端路由的契约规范

> **适用版本**: v3.0.1  
> **最后更新**: 2026-07-29  
> **相关文件**: `src/types/api.ts`、`src/types/api/api.d.ts`、`src/utils/http/api-base.ts`、`src/utils/http/auth-fetch.ts`、`src/utils/http/error.ts`、`src/utils/http/status.ts`、`src/types/common/constants.ts`、`vite.config.ts`

---

## 1. 概述

本规范定义后端 API 与前端之间的数据契约，包括响应格式、分页标准、错误码体系、空值约定、枚举同步策略和 API 版本策略。所有新增或修改的 API 必须遵循本规范。

---

## 2. 统一响应信封

### 2.1 成功响应

所有后端接口必须遵循统一响应格式（与 `backend/core/responses.py` 的 `APIResponse` 对齐）：

```typescript
// src/types/api.ts — ApiResponse<T>
{
  code: number       // 业务状态码，200 = 成功
  message: string    // 用户友好的消息
  data: T            // 响应数据（泛型）
  trace_id?: string  // 请求追踪 ID（可选，用于日志关联）
  timestamp?: number // Unix 时间戳（可选）
  status?: string    // HTTP 状态描述（可选）
}
```

**前端解析逻辑**（`src/utils/http/api-base.ts` 的 `parseResponse()`）：

```
1. 检查 res.ok（HTTP 状态码 2xx）
   └─ 非 2xx → 抛出 Error（extractError 提取 message/error/detail）

2. 检查 Content-Type 是否为 application/json
   └─ 非 JSON → 抛出 Error（含 HTML 检测提示）

3. result.error 非空 → 抛出 Error

4. result.data 存在 → 返回 result.data（自动解包）

5. 否则返回原始 result
```

### 2.2 错误响应

```typescript
// src/types/api.ts — ApiErrorResponse
{
  code: number       // 业务错误码（见第 4 节错误码体系）
  message: string    // 错误描述（面向用户）
  detail?: string    // 详细错误信息（可选，面向开发者）
  trace_id?: string  // 请求追踪 ID
  timestamp?: number // Unix 时间戳
}
```

### 2.3 前端 API 客户端工厂

项目提供两种工厂函数，通过 `authFetch` 自动携带 JWT 并处理 401 重试：

| 工厂 | 用途 | data 提取 |
| --- | --- | --- |
| `createApi(basePath)` | 标准 CRUD 接口 | 自动提取 `result.data` |
| `createRawApi(basePath)` | 非标准响应（直接返回数组、`{records, total}` 等） | 返回完整 JSON |

```typescript
// 标准模式 — 自动解包 data
import { createApi } from '@/utils/http/api-base'
const api = createApi('/api/v1/system')
const users = await api.get<Api.Auth.UserInfo[]>('/users') // 直接拿到 data

// 原始模式 — 返回完整 JSON
import { createRawApi } from '@/utils/http/api-base'
const raw = createRawApi('/api/python')
const full = await raw.get<{ records: T[]; total: number }>('/endpoint')
```

**禁止**在 Vue 组件中裸写 `fetch` 或直接调用 `authFetch`（SSE 流和文件上传除外）。

---

## 3. 分页标准

### 3.1 请求参数

分页请求使用以下参数：

```typescript
// 标准分页请求
{
  page: number // 当前页码（从 1 开始）
  pageSize: number // 每页条数（默认 10，最大 100）
  // ...其他筛选参数
}
```

**前端类型定义**（`src/types/api/api.d.ts`）：

```typescript
namespace Api.Common {
  interface PaginationParams {
    current: number // 当前页码
    size: number // 每页条数
    total: number // 总条数（响应中使用）
    from?: number // Supabase 分页偏移起始
    to?: number // Supabase 分页偏移结束
  }
}
```

**注意**：前端 `PaginationParams` 的 `current`/`size` 字段命名与后端 `page`/`pageSize` 存在历史差异。新接口推荐后端使用 `page`/`pageSize`，前端在 API 调用层做字段映射。

### 3.2 响应格式

```typescript
// 标准分页响应
{
  code: 200,
  message: "success",
  data: {
    items: T[]        // 当前页数据
    total: number     // 总记录数
    page: number      // 当前页码
    pageSize: number  // 每页条数
  }
}
```

**前端 `ApiListResponse`** 提供了简化版：

```typescript
export interface ApiListResponse<T = unknown> extends ApiResponse<T[]> {
  total: number // 总条数（用于分页）
}
```

### 3.3 非标准分页

部分 Supabase 接口使用 `from`/`to` 偏移量分页（`Api.Common.CommonSearchParams`）。新模块应统一使用 `page`/`pageSize` 分页。

### 3.4 分页约束

- 每页条数上限 100 条（后端强制截断）
- 列表接口必须支持分页或显式限制最大返回行数
- 导出接口不受分页限制，但需异步任务化处理大数据量

---

## 4. 错误码分段体系

错误码采用 5 位数字，按万位分段：

### 4.1 错误码分段

| 段              | 范围          | 含义                | 示例                                    |
| --------------- | ------------- | ------------------- | --------------------------------------- |
| **HTTP 状态码** | `200`         | 成功                | —                                       |
| **1xxxx**       | `10000–19999` | 认证 / 授权错误     | Token 过期、无权限、登录失败            |
| **2xxxx**       | `20000–29999` | 业务逻辑错误        | 数据不存在、状态不允许、业务规则冲突    |
| **3xxxx**       | `30000–39999` | 系统 / 基础设施错误 | 数据库连接失败、外部 API 超时、队列异常 |
| **4xxxx**       | `40000–49999` | 参数校验错误        | 必填字段缺失、格式不合法、值超出范围    |

### 4.2 前端 HTTP 状态码枚举

```typescript
// src/utils/http/status.ts
export enum ApiStatus {
  success = 200,
  error = 400,
  unauthorized = 401,
  forbidden = 403,
  notFound = 404,
  methodNotAllowed = 405,
  requestTimeout = 408,
  internalServerError = 500,
  notImplemented = 501,
  badGateway = 502,
  serviceUnavailable = 503,
  gatewayTimeout = 504,
  httpVersionNotSupported = 505
}
```

### 4.3 前端 HttpError 类

```typescript
// src/utils/http/error.ts
export class HttpError extends Error {
  public readonly code: number
  public readonly data?: unknown
  public readonly timestamp: string
  public readonly url?: string
  public readonly method?: string
}

// 类型守卫
export const isHttpError = (error: unknown): error is HttpError => {
  return error instanceof HttpError
}
```

### 4.4 错误处理约定

| HTTP 状态码 | 前端行为 | 用户感知 |
| --- | --- | --- |
| **401** | `authFetch` 自动 refreshSession 并重试 1 次；失败后清除 token 跳转登录 | 登录页（含 redirect 回跳） |
| **403** | 抛出 Error，调用方显示错误提示 | "无权限访问" 提示 |
| **404** | 抛出 Error，资源类页面跳转 404 页 | 404 页面或 "未找到" 提示 |
| **408** | `authFetch` GET 请求可选重试（`retries` 参数） | 网络超时提示 |
| **500** | 抛出 Error，显示错误提示或跳转 500 页 | "服务器错误" 提示 |
| **502/503/504** | 抛出 Error，显示服务不可用提示 | "服务暂不可用" 提示 |

---

## 5. 空值兜底约定

### 5.1 使用场景对照表

| 值              | 使用场景                           | 示例                            |
| --------------- | ---------------------------------- | ------------------------------- |
| `null`          | 明确表示"不存在"的值               | 用户头像未设置 → `avatar: null` |
| `undefined`     | 字段不存在于响应中（不应主动使用） | TypeScript 可选属性默认值       |
| `[]` (空数组)   | 列表查询无结果                     | `items: []`、`children: []`     |
| `{}` (空对象)   | 结构化数据暂无内容                 | `meta: {}`、`extra: {}`         |
| `""` (空字符串) | 文本字段无内容                     | `remark: ""`、`description: ""` |
| `0`             | 数值字段的零值                     | `count: 0`、`total: 0`          |

### 5.2 强制规则

1. **列表字段**：必须返回 `[]` 而非 `null`
2. **对象字段**：必须返回 `{}` 或 `null`，禁止返回 `undefined`
3. **可选字段**：使用 TypeScript `?` 标记，前端通过 `??` 或默认值兜底
4. **字符串字段**：无内容时返回 `""`，不要返回 `null`
5. **数字字段**：计数类字段无数据时返回 `0`，不要返回 `null`

### 5.3 前端兜底示例

```typescript
// ✅ 正确：安全访问嵌套数据
const userName = user?.profile?.name ?? '未知用户'
const items = response?.data?.items ?? []
const total = response?.data?.total ?? 0

// ❌ 禁止：不安全的访问
const userName = user.profile.name // 可能抛出 TypeError
```

---

## 6. 前端枚举与后端枚举同步

### 6.1 分类原则

| 枚举类型         | 维护方 | 示例                               | 同步机制                  |
| ---------------- | ------ | ---------------------------------- | ------------------------- |
| **UI 展示枚举**  | 前端   | 状态标签颜色、图标映射、格式化文本 | 前端硬编码                |
| **业务逻辑枚举** | 后端   | 订单状态流转、审批状态、交易方向   | 后端下发或 API 返回映射表 |
| **配置枚举**     | 后端   | 数据字典（`sys_dict` 表）          | API 查询 + 前端缓存       |

### 6.2 前端维护的枚举（UI 展示用）

这些枚举仅影响展示，不影响业务逻辑，适合前端硬编码：

```typescript
// 示例：状态标签颜色映射
const STATUS_COLORS: Record<string, string> = {
  active: 'success',
  inactive: 'info',
  pending: 'warning',
  banned: 'danger'
}

// 示例：启用状态
type EnableStatus = '1' | '2' // 1=启用 2=禁用
```

### 6.3 后端下发的枚举（业务逻辑用）

涉及业务规则流转的枚举，必须由后端控制：

```typescript
// API 返回枚举映射表
GET /api/v1/system/dict/order-status
→ {
  code: 200,
  data: {
    "pending": { "label": "待处理", "color": "warning" },
    "processing": { "label": "处理中", "color": "info" },
    "completed": { "label": "已完成", "color": "success" },
    "cancelled": { "label": "已取消", "color": "info" }
  }
}
```

### 6.4 同步机制

| 方式                   | 适用场景                         | 刷新策略                   |
| ---------------------- | -------------------------------- | -------------------------- |
| **API 返回枚举映射表** | 数据字典、状态配置               | 页面加载时获取，Store 缓存 |
| **路由 meta 属性**     | 权限标识（`authMark`、`roles`）  | 动态路由注册时处理         |
| **代码硬编码**         | 固定不变的 UI 常量（颜色、图标） | 随代码版本发布             |

### 6.5 当前项目实践

- **数据字典**（`Api.DataCenter.DictListItem`）：通过 `src/api/datacenter.ts` 获取，前端使用 `DictService` 缓存
- **按钮权限**（`perm_key`）：后端 `@require_perm_async` 控制，前端 `src/config/modules/button-permissions.ts` 兜底
- **角色码**（`R_SUPER`、`R_ADMIN`、`R_USER`）：前后端各自维护，后端统一小写比较

---

## 7. API 版本策略

### 7.1 选型决策

项目选择 **URL 路径版本**（`/api/v1/`），理由如下：

| 维度 | URL 路径版本 (`/api/v1/`) | Header 版本 (`Accept-Version`) |
| --- | --- | --- |
| **可见性** | ✅ URL 中直接可见，易于调试和文档化 | ❌ 对开发者不直观 |
| **缓存友好** | ✅ 不同版本天然不同 URL，CDN 友好 | ❌ 需 Vary header 配合 |
| **代理兼容** | ✅ Vite proxy / Nginx 按前缀路由 | ⚠️ 需额外配置 header 路由 |
| **工具链支持** | ✅ Swagger/OpenAPI 天然支持 | ⚠️ 需自定义配置 |
| **迁移复杂度** | ⚠️ 大版本升级需改所有 URL | ✅ 客户端无需改 URL |
| **当前项目契合度** | ✅ 已有 `vite.config.ts` 代理规则基于路径前缀 | ❌ 需改造代理层 |

### 7.2 当前 Vite 代理配置

```typescript
// vite.config.ts — proxy 规则（按路径前缀匹配）
'/api/v1': {
  target: pythonApiTarget,
  changeOrigin: true,
  ws: true
}
```

所有 `/api/v1/*` 请求直接透传到 Python 后端，新增模块无需修改代理配置。

### 7.3 版本升级规则

1. **向后兼容变更**（新增字段、新增端点）→ 不升级版本号
2. **破坏性变更**（删除字段、改变字段含义、改变认证方式）→ 升级到 `/api/v2/`
3. **废弃字段**：先标记 `@deprecated`，至少保留一个大版本后删除
4. **大版本过渡期**：新旧版本共存至少 1 个发布周期

### 7.4 后端路由注册

新增 API 必须遵循 `backend/core/router_registry.py` 统一注册：

```python
# 路径格式
/api/v1/{domain}/{resource}

# 示例
/api/v1/market-data/products
/api/v1/backtest/runs
/api/v1/iam/users
```

---

## 8. 与相关规范的联动

- **架构设计规范**（`docs/standards/architecture-design-standards.md`）：第 4 章 API 与路由规范
- **开发规则**（`docs/guides/development-rules.md`）：第 6 章 API 开发规则
- **前端架构约定**（`docs/guides/frontend-conventions.md`）：第 3 章 API 层架构
- **权限系统**（`docs/guides/permissions.md`）：后端装饰器规范

---

## 9. 常见问题

### Q: 为什么 `createApi` 自动解包 `data`，但 `createRawApi` 不？

A: `createApi` 适用于标准 `{code, message, data}` 响应，自动解包减少模板代码。`createRawApi` 适用于 Python 端返回非标准格式（如直接返回数组、`{records, total}` 等），保留完整响应由调用方自行处理。

### Q: 分页参数用 `page/pageSize` 还是 `current/size`？

A: 新接口统一使用 `page/pageSize`（与后端 FastAPI 惯例一致）。`current/size` 仅保留用于 Supabase 分页兼容。

### Q: 新增错误码应该放在哪个段？

A: 按万位分段：

- 认证/授权 → 1xxxx
- 业务逻辑 → 2xxxx
- 系统/基础设施 → 3xxxx
- 参数校验 → 4xxxx

每个域内按模块细分千位、百位（如 `21001` = 业务逻辑 → 用户模块 → 用户不存在）。

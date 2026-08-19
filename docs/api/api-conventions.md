# ART 量化分析系统 — API 设计约定

> **版本**: 2.0.0 **日期**: 2026-05-18 **适用范围**: 后端 FastAPI + 前端 API 层

---

## 1. 双轨制路由架构

### 1.1 架构概述

本系统采用 **Legacy + DDD 双轨制**路由架构，这是当前架构的核心特征：

```
                    ┌─────────────────────────────────────┐
                    │        FastAPI App (8002)            │
                    │                                     │
                    │  ┌───────────────────────────────┐  │
                    │  │    router_registry.py          │  │
                    │  │  统一路由注册 + prefix 验证     │  │
                    │  └───────────────────────────────┘  │
                    │            │                        │
                    │      ┌─────┴──────┐                │
                    │      ▼            ▼                │
                    │   Legacy 路由   DDD 路由             │
                    │   /routers/    /src/apps/           │
                    │      │            │                │
                    │      ▼            ▼                │
                    │   Service 层   四层+CQRS             │
                    │   (薄路由)     (领域驱动)            │
                    └─────────────────────────────────────┘
```

### 1.2 Legacy 路由（backend/routers/）

**特征**：薄路由 + Service 层，架构健康，无需 DDD 化。

| 域              | 路由目录                             | 主要端点 | 状态           |
| --------------- | ------------------------------------ | -------- | -------------- |
| Beef            | `routers/beef/`                      | 59 端点  | 永久保留       |
| Sktime          | `routers/sktime/`                    | 21 端点  | 永久保留       |
| Backtrader      | `routers/quant/backtrader_router.py` | 回测引擎 | 永久保留       |
| Performance     | `routers/performance/`               | 绩效分析 | 永久保留       |
| Market (Legacy) | `routers/market/`                    | 市场洞察 | 部分迁移至 DDD |
| System          | `routers/system/`                    | 系统管理 | 部分迁移至 DDD |
| Monitoring      | `routers/monitoring/`                | 告警管理 | 部分迁移至 DDD |
| Gateway         | `routers/gateway/`                   | 网关     | 保留           |

### 1.3 DDD 路由（backend/src/apps/）

**特征**：四层架构 + CQRS 模式，14 个模块全部激活并注册（13 standard + 1 service-only）。

| 模块 | 路由前缀 | 控制器 | 架构模式 |
| --- | --- | --- | --- |
| article | `/api/articles` | `article/api/controllers.py` | standard |
| backtest | `/api/v1/backtest` | `backtest/api/controllers.py` | standard |
| business | `/api/v1/business/profit` | `business/api/controllers.py` | standard |
| cattle_global | `/api/v1/cattle-global` | `cattle_global/api/controllers.py` | standard |
| code_generator | `/api/v1/code-generator` | `code_generator/api/controllers.py` | standard |
| crawler | `/api/crawler` | `crawler/api/controllers.py` | standard |
| crm | `/api/v1/crm` | `crm/api/controllers.py` | standard |
| datacenter | `/api/v1/datacenter` | `datacenter/api/controllers.py` | standard |
| iam | `/api/v1/iam/*` | `iam/api/controllers.py` | standard |
| inventory | `/api/v1/inventory` | `inventory/api/controllers.py` | standard |
| market_data | `/api/v1/market-data` | `market_data/api/controllers.py` | standard |
| monitor | `/api/v1/monitor` | `monitor/api/controllers.py` | standard |
| scheduler | （内部，无外部路由） | `scheduler/api/controllers.py` | service-only |
| shipping_freight | `/api/v1/cattle-global/shipping` | `shipping_freight/api/controllers.py` | standard |
| strategies | `/api/v1/strategies` | `strategies/api/controllers.py` | standard |
| trading | `/api/v1/trading` | `trading/api/controllers.py` | standard |

---

## 2. router_registry 注册机制

### 2.1 统一注册流程

所有路由通过 `backend/core/router_registry.py` 统一注册：

```python
from backend.core.router_registry import register_routers

# 在 app_factory.py 中调用
register_routers(app)
```

### 2.2 注册表结构

路由注册表定义在 `_ROUTER_GROUPS` 中，每条记录格式：

```python
(域名, 期望前缀, router对象)
```

示例：

```python
_ROUTER_GROUPS = [
    ("System", "/api/v1/cache", cache_router),
    ("Quant", "/api/v1/backtrader", backtrader_router),
    ("DDD", "/api/v1/backtest", backtest_ddd_router),
    ("IAM", "/api/v1/iam/auth", iam_auth_router),
    ...
]
```

### 2.3 Prefix 验证

`_EXPECTED_PREFIXES` 定义了每个 router 的期望 prefix，启动时自动验证：

```python
_EXPECTED_PREFIXES = [
    (cache_router, "/api/v1/cache", "System - Cache"),
    (backtest_ddd_router, "/api/v1/backtest", "Quant - Backtest (DDD)"),
    ...
]
```

- prefix 不匹配时记录 WARNING 日志
- 空 prefix（inline path 定义）记录 DEBUG 日志

### 2.4 注册逻辑

```python
def register_routers(app: FastAPI) -> None:
    for _domain, _prefix, router in _ROUTER_GROUPS:
        router_has_prefix = bool(getattr(router, 'prefix', '') or '')
        if not router_has_prefix:
            # 无 prefix 的 router：强制传入 _prefix
            app.include_router(router, prefix=_prefix)
        else:
            # 有 prefix 的 router：使用 router 自己定义的 prefix
            app.include_router(router)
```

---

## 3. 路由前缀约定

### 3.1 统一 API 版本前缀

```
/api/v1/{domain}[/sub-domain]
```

| 前缀模式                 | 示例                            | 说明                    |
| ------------------------ | ------------------------------- | ----------------------- |
| `/api/v1/{domain}`       | `/api/v1/backtest`              | 标准 DDD 路由           |
| `/api/v1/{domain}/{sub}` | `/api/v1/iam/auth`              | 子域路由                |
| `/api/{domain}`          | `/api/articles`, `/api/crawler` | 非 v1 前缀（历史原因）  |
| `/metrics`               | `/metrics`                      | 系统指标（无 API 前缀） |
| `/ws/{domain}`           | `/ws/gateway`                   | WebSocket 路由          |
| `/health`                | `/health`                       | 健康检查                |

### 3.2 前端代理规则

Vite 开发服务器将前端请求代理到后端，统一 rewrite 规则：

```
前端路径                          →  后端路径
/api/python/**                   →  /api/v1/**
/api/python/api/**               →  /api/v1/**（精确匹配优先）
/api/python/v1/market-data/**    →  /api/v1/market-data/**（v1 保留）
/api/backtrader/**               →  /api/v1/backtrader/**
/api/strategy/**                 →  /api/v1/strategy/**
/api/inventory/**                →  /api/v1/inventory/**（无 rewrite）
```

**注意**：`/api/inventory` 路由在 FastAPI 中 inline 定义，无需 prefix rewrite。

---

## 4. 依赖注入模式（Depends）

### 4.1 认证依赖

```python
from backend.core.auth import get_current_user

@router.get("/api/v1/protected")
async def protected_endpoint(user: dict = Depends(get_current_user)):
    user_id = user.get("id")
    ...
```

### 4.2 权限依赖

```python
from backend.core.dependencies import check_sktime_permission

@router.post("/api/v1/sktime/train")
async def train_model(
    identity: dict = Depends(check_sktime_permission("sktime:train"))
):
    ...
```

### 4.3 数据库会话依赖

```python
from backend.db.engine import get_db

@router.get("/api/v1/backtest/list")
async def list_backtests(db: Session = Depends(get_db)):
    repo = SQLAlchemyBacktestRepository(db=db)
    ...
```

### 4.4 DDD 仓储依赖

```python
def get_backtest_repo(db: Session = Depends(get_db)) -> SQLAlchemyBacktestRepository:
    return SQLAlchemyBacktestRepository(db=db)

@router.post("/api/v1/backtest")
async def create_backtest(
    cmd: BacktestCreate,
    repo: SQLAlchemyBacktestRepository = Depends(get_backtest_repo)
):
    ...
```

---

## 5. SSE 流式端点规范

### 5.1 后端 SSE 实现

SSE 端点用于长时间运行的操作（回测、参数优化），返回 `text/event-stream`：

```python
from fastapi import Request
from fastapi.responses import StreamingResponse

@router.post("/api/v1/backtrader/run-stream")
async def run_backtest_stream(request: BacktestRequest, req: Request):
    async def event_generator():
        task_id = generate_task_id()
        yield f"data: {json.dumps({'type': 'start', 'task_id': task_id})}\n\n"

        try:
            for step in run_backtest_steps(request):
                if await req.is_disconnected():
                    break
                yield f"data: {json.dumps({'type': 'progress', 'progress': step.progress})}\n\n"

            result = get_backtest_result()
            yield f"data: {json.dumps({'type': 'done', 'result': result})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
```

### 5.2 SSE 事件格式

```
data: {"type": "start", "task_id": "xxx"}\n\n
data: {"type": "progress", "progress": 0.5, "message": "正在回测..."}\n\n
data: {"type": "done", "result": {...}}\n\n
data: {"type": "error", "error": "错误信息"}\n\n
```

### 5.3 SSE 取消端点

```python
@router.post("/api/v1/backtrader/cancel/{task_id}")
async def cancel_backtest(task_id: str):
    cancel_task(task_id)
    return {"status": "cancelled", "task_id": task_id}
```

### 5.4 前端 SSE 消费

使用 `createSSEStream` 或 `backtraderApi.runBacktestStream`：

```typescript
// 通用 SSE 流
const controller = await createSSEStream<Event, Result>('/api/path', body, handlers)

// 回测专用 SSE 流
const controller = await backtraderApi.runBacktestStream(params, {
  onMessage: (event) => {
    /* 处理流事件 */
  },
  onResult: (result) => {
    /* 处理回测结果 */
  },
  onError: (error) => {
    /* 处理错误 */
  },
  onDone: () => {
    /* 流结束 */
  }
})

// 取消
await controller.cancel()
```

### 5.5 Vite 代理 SSE 配置

SSE 流需要关闭代理缓冲：

```typescript
// vite.config.ts
'/api/backtrader': {
  target: pythonApiTarget,
  changeOrigin: true,
  rewrite: (path) => path.replace(/^\/api\//, '/api/v1/'),
  configure: (proxy) => {
    proxy.on('proxyRes', (proxyRes, req) => {
      const accept = req.headers['accept'] || ''
      if (accept.includes('text/event-stream')) {
        proxyRes.headers['cache-control'] = 'no-cache'
        proxyRes.headers['x-accel-buffering'] = 'no'
      }
    })
  }
}
```

---

## 6. createApi 工具

### 6.1 工厂函数

`src/utils/http/api-base.ts` 提供 `createApi` 工厂，只暴露 `post`/`get`/`req` 三个方法：

```typescript
function createApi(config: string | ApiClientConfig): {
  get: <T>(path: string, params?: Record<string, unknown>) => Promise<T>
  post: <T>(path: string, body?: unknown) => Promise<T>
  req: <T>(
    path: string,
    options?: { method?: string; body?: unknown; headers?: Record<string, string> }
  ) => Promise<T>
}
```

### 6.2 使用约定

```typescript
// ✅ 标准 createApi 用法
const { get, post, req } = createApi('/api/my-module')
get<ResponseType>('/list', { page: 1 })
post<ResponseType>('/create', { name: 'test' })
req<ResponseType>('/item/1', { method: 'DELETE' })

// ✅ 带自定义错误提取
const api = createApi({
  basePath: '/api/special',
  extractError: (result, status) => result?.detail || `HTTP ${status}`
})

// ✅ 特殊场景使用 authFetch（SSE、文件上传、多端点聚合）
import { authFetch } from '@/utils/http/auth-fetch'
const res = await authFetch('/api/backtrader/run-stream', { ... })
```

### 6.3 响应解析规则

`parseResponse` 统一处理 API 响应：

1. 非 2xx → 抛出错误
2. `result.error` 非空 → 抛出错误
3. `result.data` 存在 → 返回 `data`
4. 否则返回原始 `result`

标准响应格式：

```json
{
  "code": 200,
  "data": { ... },
  "message": "success"
}
```

---

## 7. safe_api 异常处理

### 7.1 safe_api_call

`backend/core/safe_api.py` 提供统一的异常捕获 → 日志记录 → 安全响应模式：

```python
from backend.core.safe_api import safe_api_call

@router.get("/api/v1/data")
def get_data():
    return safe_api_call(
        lambda: my_service.get_data(),
        error_msg="获取数据失败"
    )
```

### 7.2 错误处理链

```
Router (safe_api_call)
    → Service 层
        → Domain 层（领域异常）
            → Infrastructure 层（外部异常）

全局异常处理器（app_factory.py 注册）
    → HTTPException → 标准错误响应
    → 领域异常 → 业务错误响应
    → 未知异常 → 500 安全响应（不泄露内部信息）
```

---

## 8. 独立部署服务路由映射

> **架构说明**：各服务通过 `router_registry` 共享代码库，为模块化单体 + 独立部署模式，非进程隔离微服务。

独立部署模式下，API Gateway 按路由前缀转发请求：

| 服务 | 端口 | 路由前缀 |
| --- | --- | --- |
| Quant Service | 8003（规划中） | `/api/v1/backtrader`, `/api/v1/strategy`, `/api/v1/paper`, `/api/v1/factor`, `/api/v1/comparison`, `/api/v1/quant-bridge`, `/api/v1/backtest` |
| Market Service | 8004（规划中） | `/api/v1/market-data`, `/api/v1/market-insight`, `/api/v1/market-sktime`, `/api/v1/beefo-data`, `/api/v1/mooket-data`, `/api/v1/cattle-global` |
| System Service | 8005（规划中） | `/api/v1/inventory`, `/api/v1/cache`, `/api/v1/base-data`, `/api/v1/iam/*`, `/api/v1/crawler`, `/api/v1/articles`, `/api/v1/crawl`, 及所有未匹配路由 |

**默认规则**：未匹配 `/api/v1/*` 前缀的请求转发到 System Service。

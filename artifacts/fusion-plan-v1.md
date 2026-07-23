# 项目融合方案：Art-Supabase-Pro 超级化

> 融合 art-design-pro-edge-go-server / elysia-admin / xygo-admin 精华
> 版本: 1.0 | 日期: 2026-05-18

---

## 一、项目定位

**目标**：将 `Data-analysis` 打造成一个功能完整、架构先进的超级后台管理系统模板。

**不做什么**：
- 不迁移到 Go/Elysia 技术栈
- 不推倒重来，保持现有 FastAPI + Vue 3 + Supabase 架构
- 不引入过多依赖，保持轻量

**做什么**：
- 吸收三个参考项目的精华架构
- 用 Python/FastAPI 实现 Go Server 的架构思想
- 用 TypeScript/Vue 实现 XYGo/Elysia 的前端方案

---

## 二、四个项目核心能力对比

| 能力 | 当前项目 | Go Server | Elysia Admin | XYGo Admin | 融合目标 |
|------|---------|-----------|-------------|-----------|---------|
| **后端架构** | | | | | |
| DDD + CQRS | ✅ DDD层完整 | ❌ 简单三层 | ❌ 简单三层 | ❌ 简单三层 | ✅ 保持 |
| 多租户 | ❌ 无 | ✅ 完整 | ❌ 无 | ❌ 无 | 🔄 可选 |
| API级权限 | ❌ 无 | ✅ 完整 | ✅ 有 | ✅ 完整 | ➕ 新增 |
| 统一响应格式 | ❌ 分散 | ✅ Google风格 | ❌ 无 | ❌ 无 | ➕ 新增 |
| 请求限流 | ❌ 无 | ✅ 令牌桶 | ❌ 无 | ❌ 无 | ➕ 新增 |
| **前端架构** | | | | | |
| useTable | ✅ 完善 | - | ✅ 完善 | ✅ 最完善(23KB) | 🔄 增强 |
| useAuth | ✅ 完善 | - | ✅ 完善 | ✅ 完善 | 🔄 增强 |
| useFieldPerm | ⚠️ Phase 1完成 | - | ❌ 无 | ✅ 完整 | 🔄 Phase 2 |
| art-form集成 | ⚠️ 基础 | - | ✅ 有 | ✅ 有 | ➕ 新增 |
| **组件库** | | | | | |
| 表格组件 | ✅ 完善 | - | ✅ 有 | ✅ 有 | 🔄 保持 |
| 表单组件 | ✅ 完善 | - | ✅ 有 | ✅ 有 | 🔄 增强 |
| Cron设计器 | ❌ 无 | - | ❌ 无 | ✅ 有 | ➕ 新增 |
| **其他** | | | | | |
| 监控大屏 | ✅ 量化有 | ❌ 无 | ✅ 有 | ❌ 无 | 🔄 保持 |
| 代码生成器 | ❌ 无 | ❌ 无 | ❌ 无 | ✅ 有 | ➕ 新增 |

**图例**：✅ 已有且完善 | ⚠️ 有但不完整 | ❌ 无 | 🔄 增强 | ➕ 新增

---

## 三、融合架构设计

### 3.1 后端架构（FastAPI 增强版）

```
backend/
├── core/                          # 核心基础设施（新增/增强）
│   ├── responses.py              # 统一响应格式（吸收 Go Server）
│   │   ├── class ApiResponse     # code/status/message/data/trace_id/timestamp
│   │   ├── class ApiListResponse # 列表响应（含 total）
│   │   └── class ErrorResponse   # 错误响应
│   ├── exceptions.py             # 统一异常类
│   ├── middleware/
│   │   ├── rate_limit.py        # 请求限流（吸收 Go Server 令牌桶）
│   │   ├── request_id.py         # 请求追踪ID
│   │   └── tenant_context.py     # 多租户上下文（可选）
│   └── dependencies/
│       ├── auth.py               # 认证依赖
│       ├── api_perm.py           # API权限验证依赖 ← 新增
│       └── tenant.py             # 租户依赖（可选）
│
├── src/apps/iam/                 # IAM 模块（已有，Phase 2 增强）
│   ├── domain/services.py        # ← 增强：添加 API 权限服务
│   ├── application/
│   │   ├── commands.py           # ← 增强：ApiPermCommand
│   │   └── queries.py            # ← 增强：ApiPermQuery
│   ├── infrastructure/
│   │   └── repositories.py       # ← 增强：ApiPermRepository
│   └── api/
│       ├── schemas.py            # ← 增强：ApiPermSchema
│       └── controllers.py        # ← 增强：api_perm_router
│
└── routers/                       # 路由注册
    └── api_v1.py                 # 注册 api_perm_router
```

### 3.2 前端架构（Vue 3 增强版）

```
src/
├── hooks/core/                    # 核心 Hooks（增强）
│   ├── useTable.ts               # ← 增强：集成字段权限
│   ├── useAuth.ts                # ← 增强：API级权限
│   └── useFieldPerm.ts           # ← Phase 2：表单集成
│
├── components/core/forms/         # 表单组件（增强）
│   ├── art-form/                 # ← 增强：字段权限感知
│   │   └── index.vue
│   └── art-cron-designer/        # ← 新增：Cron表达式设计器
│
├── components/core/tables/        # 表格组件（增强）
│   ├── art-table/                # ← 增强：字段权限感知
│   │   └── index.vue
│   └── art-table-header/          # ← 新增：列配置权限化
│
├── store/modules/                 # Store（增强）
│   ├── fieldPerm.ts              # ← Phase 2：增加表单权限
│   └── apiPerm.ts                # ← 新增：API级权限Store
│
└── api/                          # API（新增）
    └── iam/
        └── apiPerm.ts            # ← 新增：API权限接口
```

---

## 四、详细实现计划

### Phase 1: 后端基础设施（1-2小时）

#### 1.1 统一响应格式
**文件**: `backend/core/responses.py`

```python
from dataclasses import dataclass, asdict
from datetime import datetime
import time

@dataclass
class ApiResponse:
    code: int = 200
    status: str = "OK"
    message: str = "请求成功"
    data: Any = None
    trace_id: str = None
    timestamp: int = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = int(time.time())

    def to_dict(self):
        return {k: v for k, v in asdict(self).items() if v is not None}

@dataclass
class ApiListResponse(ApiResponse):
    total: int = 0
    data: List[Any] = None

# 使用示例
@router.get("/users")
async def list_users():
    users = await get_users()
    return ApiListResponse(
        data=users,
        total=len(users),
        message="获取成功"
    )
```

#### 1.2 请求限流中间件
**文件**: `backend/core/middleware/rate_limit.py`

```python
# 基于 slowapi + 令牌桶算法
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
import time
from collections import defaultdict

class TokenBucketRateLimiter:
    """令牌桶限流器（吸收 Go Server 思想）"""
    def __init__(self, rate: float, burst: int, ttl: int = 300):
        self.rate = rate  # 每秒生成令牌数
        self.burst = burst  # 桶容量
        self.ttl = ttl  # TTL（秒）
        self.buckets: dict[str, tuple[float, float]] = {}  # key -> (tokens, last_update)

    def allow(self, key: str) -> bool:
        now = time.time()
        tokens, last = self.buckets.get(key, (self.burst, now))

        # 补充令牌
        elapsed = now - last
        tokens = min(self.burst, tokens + elapsed * self.rate)

        if tokens >= 1:
            tokens -= 1
            self.buckets[key] = (tokens, now)
            return True
        return False

# 全局限流器
global_limiter = TokenBucketRateLimiter(rate=100, burst=200)

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    key = get_remote_address(request)
    if not global_limiter.allow(key):
        return JSONResponse(
            {"code": 429, "message": "请求过于频繁，请稍后再试"},
            status_code=429
        )
    return await call_next(request)
```

#### 1.3 API 级权限守卫
**文件**: `backend/core/dependencies/api_perm.py`

```python
from fastapi import Depends, HTTPException, status
from typing import Literal

# API 权限定义
# resource:action -> perm_type
# perm_type: 0=禁止, 1=只读, 2=可写

async def require_api_perm(
    resource: str,
    action: Literal["create", "read", "update", "delete"],
    current_user: User = Depends(get_current_user)
):
    """
    API 权限验证依赖
    用法: @router.post("/users", dependencies=[Depends(require_api_perm("user", "create"))])
    """
    perm_type = await check_api_perm(current_user.roles, resource, action)

    if perm_type == 0:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"无权执行 {resource}:{action} 操作"
        )

    if action in ["create", "update", "delete"] and perm_type < 2:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"{resource}:{action} 需要写权限"
        )

    return current_user

# 数据库模型
@dataclass
class ApiPerm:
    id: int
    resource: str
    action: str
    role_id: str
    perm_type: int  # 0=禁止, 1=只读, 2=可写
```

### Phase 2: 前端 Hook 增强（1-2小时）

#### 2.1 useTable 集成字段权限
**文件**: `src/hooks/core/useTable.ts`

```typescript
// 在 useTable 中添加字段权限支持
export interface UseTableConfig {
  // ... 现有配置 ...
  fieldPerm?: {
    /** 资源标识，用于获取字段权限 */
    resource: string
    /** 是否自动过滤隐藏列，默认 true */
    autoFilterHidden?: boolean
    /** 是否自动应用只读列，默认 true */
    autoApplyReadonly?: boolean
  }
}

// 在列配置中支持权限
interface ColumnOption {
  // ... 现有字段 ...
  /** 字段权限配置 */
  fieldPerm?: {
    /** 字段名 */
    field: string
    /** 是否支持权限控制，默认 true */
    enabled?: boolean
  }
}
```

#### 2.2 useFieldPerm Phase 2: 表单集成
**文件**: `src/hooks/core/useFieldPerm.ts`

```typescript
// 增强版 useFieldPerm
export function useFieldPerm(resource?: string) {
  // ... 现有代码 ...

  // 新增：表单集成
  const applyToFormFields = <T extends { prop?: string; field?: string; disabled?: boolean }>(
    fields: T[]
  ): T[] => {
    if (isSuperuser.value) return fields

    return fields.map(field => {
      const fieldName = field.prop || field.field || ''
      const permType = getFieldPermType(fieldName)

      if (permType === 0) return null  // 隐藏
      if (permType === 1) return { ...field, disabled: true }  // 只读

      return field
    }).filter(Boolean)
  }

  return {
    // ... 现有导出 ...
    applyToFormFields,  // 新增
  }
}
```

### Phase 3: 组件库增强（2-3小时）

#### 3.1 art-form 字段权限感知
**文件**: `src/components/core/forms/art-form/index.vue`

```vue
<template>
  <el-form ref="formRef" :model="model" ...>
    <template v-for="field in visibleFields" :key="field.prop">
      <!-- 权限控制 -->
      <el-form-item
        v-if="!isFieldHidden(field.prop)"
        :label="field.label"
        :prop="field.prop"
      >
        <!-- 只读模式 -->
        <template v-if="isFieldReadonly(field.prop)">
          <component :is="getReadonlyComponent(field)" :value="model[field.prop]" />
        </template>
        <!-- 可编辑模式 -->
        <template v-else>
          <component :is="getFieldComponent(field)" v-model="model[field.prop]" />
        </template>
      </el-form-item>
    </template>
  </el-form>
</template>

<script setup lang="ts">
import { useFieldPerm } from '@/hooks/core/useFieldPerm'

const props = defineProps<{ resource: string; fields: FormField[] }>()

const { isFieldHidden, isFieldReadonly } = useFieldPerm(props.resource)

const visibleFields = computed(() =>
  props.fields.filter(f => !isFieldHidden(f.prop || f.field))
)
</script>
```

### Phase 4: 高级功能（可选，长期）

#### 4.1 Cron 表达式设计器
从 XYGo 移植 `art-cron-designer` 组件，用于可视化配置定时任务。

#### 4.2 DDD 代码生成器
基于数据库 Schema 自动生成：
- 后端：Model + Repository + Service + Router
- 前端：API + Store + Hooks + Views

---

## 五、风险评估

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| 引入过多依赖 | 包体积增大 | 只引入必要依赖，使用 tree-shaking |
| 破坏现有功能 | 系统不稳定 | 每个 Phase 都进行完整测试 |
| 过度工程 | 开发效率降低 | 先验证价值，再全面推广 |
| 字段权限与现有代码冲突 | 功能异常 | 渐进式迁移，提供回滚机制 |

---

## 六、优先级建议

| 优先级 | 任务 | 预计时间 | 价值 |
|--------|------|---------|------|
| P0 | 统一响应格式 | 30分钟 | 规范化API，提升可维护性 |
| P0 | useTable 字段权限集成 | 1小时 | 完善权限系统闭环 |
| P1 | 请求限流中间件 | 1小时 | 安全性保障 |
| P1 | art-form 字段权限感知 | 1.5小时 | 表单权限闭环 |
| P2 | API级权限守卫 | 2小时 | 前后端权限对齐 |
| P2 | Cron 设计器 | 2小时 | 提升易用性 |

---

## 七、执行确认

请确认以下问题后开始执行：

1. **技术栈确认**：是否保持 FastAPI + Vue 3 + Supabase？
2. **Phase 顺序**：是否按 P0 → P1 → P2 顺序执行？
3. **范围确认**：今晚执行哪些 Phase？
4. **多租户需求**：是否需要多租户架构？


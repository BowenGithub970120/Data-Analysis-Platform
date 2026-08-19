# ADR-019: 前端数据访问层标准化

**日期**: 2026-06-13 **状态**: 已接受（Accepted） **决定者**: 软件架构师

---

## 上下文

前端当前存在两种数据访问模式并存：

1. **直接 API 调用** (~90+ 处) — Views/Composables 直接 `import ... from '@/api/...'`
2. **Repository 模式** (部分模块) — CRM、量化分析等使用 `@/repositories/` 封装

这造成：

- 数据流不可追踪：同一数据可能被多处不同组件直接 fetch
- 缓存不一致：无统一的请求去重/缓存层
- 测试困难：View 层直接依赖 HTTP，Mock 成本高
- 新人困惑：不知道应该用哪种模式

## 决策

采用**渐进式标准化**，不强制全量重构，但立规矩：

### 目标数据流

```
View (页面)
  ↓ 调用
Composable (页面级 hooks)
  ↓ 调用
Store (Pinia - 状态 + 缓存)
  ↓ 调用
Repository (数据仓库 - 封装 API)
  ↓ 调用
API Layer (HTTP 请求)
```

### 铁律（新代码强制）

1. **View 层禁止直接 import API** — 必须通过 Composable 或 Store
2. **API 调用必须有 Repository 封装** — 即使只有一行 `return api.xxx()`
3. **跨页面共享数据必须走 Store** — 不允许两个页面各自 fetch 同一数据

### 既有代码处理

| 位置                                | 数量  | 处理策略                  |
| ----------------------------------- | ----- | ------------------------- |
| `views/quant-analysis/` composables | ~40处 | 保持现状，下次重构时迁移  |
| `views/business-analysis/`          | ~10处 | 创建 Repository，逐步迁移 |
| `views/inventory-analysis/`         | ~8处  | 同上                      |
| `views/market-analysis/`            | ~15处 | 同上                      |
| `views/auth/`                       | ~5处  | 低优先级（认证逻辑特殊）  |
| 其他零散                            | ~12处 | 触碰时迁移                |

### 标准 Repository 模板

```typescript
// src/repositories/break-even-analysis.ts
import { apiClient } from '@/utils/http'
import type { BreakEvenParams, BreakEvenResult } from '@/types/api/business'

export const breakEvenRepository = {
  async getBreakEvenAnalysis(params: BreakEvenParams): Promise<BreakEvenResult> {
    const { data, error } = await apiClient.get('/api/v1/break-even', { params })
    if (error) throw new Error(error.message)
    return data
  }
}
```

## 后果

### 正面

- ✅ **数据流可追踪**：一条线上的每一步都可拦截/日志/缓存
- ✅ **测试友好**：Mock Repository 比 Mock HTTP 容易得多
- ✅ **新人规范**：铁律清晰，不需要询问"该放哪里"

### 负面

- ⚠️ **额外代码**：即使是简单的单行 fetch 也需要 Repository 文件
- ⚠️ **初看过度设计**：对简单 CRUD 页面显得臃肿
- ⚠️ **迁移成本**：90+ 处需要逐步重构

## 考虑的替代方案

1. **无 Repository，仅通过 Store 访问**：
   - 优点：少一层抽象
   - 缺点：Store 会变得臃肿（API 调用 + 状态管理混合）

2. **全量 API → React Query / SWR**：
   - 优点：自动缓存/去重/重试
   - 缺点：引入新依赖，需要全量迁移

---

**状态更新 (2026-07-26)**: 本 ADR 已接受并实施。Phase 7 前端深化已全面推行使数据访问标准化：View → Composable → Store (Pinia) → Repository → API 的五层数据流铁律已确立。Quant 模块采用 6 个子 Store + 1 个 Facade（`quant-store.ts`）模式。前端 Repository 层已覆盖全部 19 个 DDD 模块。vue-tsc 预存债 349 errors 已知，逐步清理中。

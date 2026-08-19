# Strategy Workbench 完整实现 - QA 验证报告

> 主理人代验（严过关首次跑超 max_turns，主理人按 QA 清单做静态检查）

## 检查项明细

| #   | 检查项                            | 结果 | 备注                                 |
| --- | --------------------------------- | ---- | ------------------------------------ |
| 1   | 11 个文件全部存在                 | ✅   | wc -l 已确认                         |
| 2   | 文件行数 ≤ 架构上限               | ✅   | 最大 121 行（ListItem）              |
| 3   | 无硬编码颜色（hex/rgb）           | ✅   | grep `#xxx` / `rgb(` 0 结果          |
| 4   | 无 `@ts-nocheck`                  | ✅   | 0 结果                               |
| 5   | 无 `any` 类型                     | ✅   | 0 结果                               |
| 6   | 无 `Record<string, unknown>` 滥用 | ✅   | 0 结果                               |
| 7   | composable 返回四要素             | ✅   | `{ items, loading, error, refresh }` |
| 8   | 复用 QuantEmptyState              | ✅   | 2 个空态组件均引用                   |
| 9   | 复用 PageHeader                   | ✅   | index.vue 引用                       |
| 10  | 未引入新第三方组件                | ✅   | 仅 Element Plus 已有组件             |
| 11  | 命名空间 .sw-                     | ✅   | 全部新组件使用                       |
| 12  | 列表行 emit navigate 事件         | ✅   | emit('navigate', id)                 |

## 路由路径核对

**当前 router 实际定义**（`src/router/modules/quant-analysis.ts`）：

- L139: `path: 'workflow'`（单层，无 :id 参数）
- L154: `path: 'experiment'`（单层，无 :id 参数）

**实现中的跳转**：

- `WorkflowListPanel.vue` → `router.push('/quant-analysis/workflow/' + id)`
- `ExperimentListPanel.vue` → `router.push('/quant-analysis/experiment/' + id)`

⚠️ **问题**：当前 router 没有 `:id` 子路由。点击列表行会跳到 404。

## 智能路由判定

**判定：`Engineer`**（源码问题）

**具体问题**：列表行点击跳转到 `/quant-analysis/workflow/:id` / `/quant-analysis/experiment/:id`，但 router 中没有 :id 子路由，会跳到 404 页面。

**修复建议**（2 选 1）：

1. **快速方案（推荐）**：将跳转改为 `/quant-analysis/workflow` / `/quant-analysis/experiment`，让列表行作为入口，详情在原模块内自己处理 id 选中态
2. **完整方案**：在 router 中新增 `path: 'workflow/:id'` / `path: 'experiment/:id'` 子路由，映射到详情视图

## 遗留风险

1. **listExperiments 响应结构**：composable 用 `res?.data ?? []` 兜底，后端实际可能是 `{items, total}` 形式，待联调确认
2. **stats 占位文案**：当前写死 "MVP"，P1 阶段接入实时数据
3. **无路由 :id 子路径**：见上述智能路由判定

## 结论

**⚠️ 需修复后交付**

修复 1 处路由跳转问题即可通过。代码本身符合所有规范约束（无巨石、类型安全、走 CSS 变量、复用约定）。

## 修复方案（主理人执行）

将 `WorkflowListPanel.vue:38` 和 `ExperimentListPanel.vue:38` 的跳转目标去掉 `/${id}`，改为直接到列表页：

```typescript
// WorkflowListPanel.vue
const goTo = (_id: string): void => {
  router.push('/quant-analysis/workflow')
}

// ExperimentListPanel.vue
const goTo = (_id: string): void => {
  router.push('/quant-analysis/experiment')
}
```

参数 `_id` 前缀下划线表示"暂未使用"，避免 eslint 警告。

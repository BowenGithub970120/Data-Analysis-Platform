# Strategy Workbench 完整实现 - 架构设计

> 主理人代笔（高见远首次跑超 max_turns，重写为精简版）

## 一、实现方案

把 291 行的占位页面拆成「主页面 + 2 个 Tab Panel + 2 个列表组件 + 2 个列表行组件 + 2 个 composable + 1 个 SCSS」。每个 Vue 组件 ≤ 200 行。

## 二、文件清单

| 文件路径 | 职责 | 预估行数 |
|----------|------|----------|
| `src/views/quant-analysis/strategy-workbench/index.vue` | 主页：PageHeader + Tabs 切换 + Panel 组合 | ~90 |
| `src/views/quant-analysis/strategy-workbench/types.ts` | 类型重导出 + WorkbenchTab 联合类型 | ~25 |
| `src/views/quant-analysis/strategy-workbench/composables/useWorkflowList.ts` | 工作流列表数据获取（拉 + 加载 + 错误） | ~60 |
| `src/views/quant-analysis/strategy-workbench/composables/useExperimentList.ts` | 实验列表数据获取 | ~60 |
| `src/views/quant-analysis/strategy-workbench/components/WorkflowListPanel.vue` | 工作流 Tab 容器 | ~120 |
| `src/views/quant-analysis/strategy-workbench/components/ExperimentListPanel.vue` | 实验 Tab 容器 | ~120 |
| `src/views/quant-analysis/strategy-workbench/components/WorkflowListItem.vue` | 工作流列表行 | ~80 |
| `src/views/quant-analysis/strategy-workbench/components/ExperimentListItem.vue` | 实验列表行 | ~80 |
| `src/views/quant-analysis/strategy-workbench/components/WorkflowEmptyState.vue` | 工作流空态 | ~50 |
| `src/views/quant-analysis/strategy-workbench/components/ExperimentEmptyState.vue` | 实验空态 | ~50 |
| `src/views/quant-analysis/strategy-workbench/styles/workbench.scss` | `.sw-` 命名空间样式 | ~50 |

**总计：~785 行**（拆成 11 个文件，单文件最大 120 行）

## 三、组件树

```
StrategyWorkbenchPage (index.vue)
├── PageHeader（已存在，stats 改成 3 个数字）
├── el-tabs (activeTab: 'workflow' | 'experiment')
│   ├── el-tab-pane name="workflow"
│   │   └── WorkflowListPanel
│   │       ├── WorkflowListItem × N（点击 → /quant-analysis/workflow/:id）
│   │       └── WorkflowEmptyState（无数据）
│   └── el-tab-pane name="experiment"
│       └── ExperimentListPanel
│           ├── ExperimentListItem × N（点击 → /quant-analysis/experiment/:id）
│           └── ExperimentEmptyState（无数据）
```

**外部依赖**（全部已存在）：
- `PageHeader`（`src/components/...`）
- `QuantEmptyState`（`src/views/quant-analysis/components/...`）
- `listWorkflows`（`@/api/quant/workflow:24`）
- `listExperiments`（`@/api/quant/experiment:58`）
- `Workflow`/`Experiment`/`WorkflowRunStatus`/`ExperimentStatus`（已有类型）

## 四、数据流

```
Page (组合)
  └─ Tab Panel
       └─ useWorkflowList() / useExperimentList()  ← composable
            ├─ loading: Ref<boolean>
            ├─ error: Ref<string | null>
            ├─ items: Ref<Workflow[] | Experiment[]>
            ├─ refresh() → 重新拉取
            └─ mounted 时自动 fetch()
       └─ <EmptyState v-if="!loading && items.length === 0" />
       └─ <ListItem v-for="item in items" :key="item.id" :item="item" />
```

## 五、复用约定（铁律）

1. **类型**：从 `workflow/types.ts` 和 `experiment/types.ts` 直接 import，**不重复定义**
2. **API**：从 `@/api/quant/workflow` / `@/api/quant/experiment` 调用，**不绕过**
3. **空态**：复用 `QuantEmptyState`（接受 `title` / `description` / `actionText` / `onAction` props）
4. **样式**：命名空间 `.sw-`，颜色/圆角/间距走 CSS 变量，**禁止硬编码**
5. **不引入第三方组件库新组件**

## 六、任务列表（按实现顺序）

### T1: 类型定义
- 文件：`types.ts`
- 输入：无
- 输出：导出 `WorkbenchTab` 联合类型 + 重导出 `Workflow` / `Experiment`
- 验收：`vue-tsc` 通过

### T2: 数据 composable × 2（并行）
- 文件：`composables/useWorkflowList.ts` + `composables/useExperimentList.ts`
- 输入：`listWorkflows` / `listExperiments` API
- 输出：返回 `{ items, loading, error, refresh }`
- 验收：调用 API、返回 items 数组、loading 状态切换正确

### T3: 空态组件 × 2（并行）
- 文件：`WorkflowEmptyState.vue` + `ExperimentEmptyState.vue`
- 输入：`QuantEmptyState` 组件
- 输出：包装一层，传入 workbench 场景的中文文案
- 验收：纯展示无逻辑

### T4: 列表行组件 × 2（并行）
- 文件：`WorkflowListItem.vue` + `ExperimentListItem.vue`
- 输入：item prop + click 事件
- 输出：渲染单行 + 触发 `navigate` 事件
- 验收：展示名称/时间/状态/节点数（工作流）/进度（实验），点击触发跳转

### T5: Tab Panel 组件 × 2（并行）
- 文件：`WorkflowListPanel.vue` + `ExperimentListPanel.vue`
- 输入：composable + 空态 + 列表行
- 输出：调用 composable → 渲染列表或空态
- 验收：loading 时显示 loading 文案，无数据走空态，有数据渲染列表

### T6: SCSS 样式
- 文件：`styles/workbench.scss`
- 输入：无
- 输出：`.sw-tabs` 容器 + 列表 grid 布局
- 验收：颜色/间距走 CSS 变量

### T7: 主页改造
- 文件：`index.vue`（覆盖 291 行占位）
- 输入：Tabs + Panel × 2
- 输出：约 90 行的组合页面
- 验收：3 个 stats 数字（工作流数/实验中/已完成实验）、Tab 切换正常

### T8: 全局一致性检查
- 工具：vue-tsc / eslint
- 输入：所有新文件
- 输出：通过 / 修复
- 验收：`vue-tsc --noEmit` 0 错误（限本模块新增文件）

## 七、待明确事项

1. **Stats 数字怎么算**：3 个数字（工作流数/实验中实验/已完成实验）还是 4 个？建议先 3 个，后续可加
2. **点击列表行的跳转目标**：工作流 → `/quant-analysis/workflow/:id` 还是 `/quant-analysis/workflow/edit/:id`？需要查 router 确认
3. **列表分页**：先前端全量（≤100），还是后端分页？建议先全量，超 100 再加

## 八、风险点

- `useWorkflowList` 复用 `useExperimentList` 的代码会不会有耦合？答：不复用，分别两个文件保持独立
- `QuantEmptyState` 组件接口可能不够用？答：先按现有接口用，不够再扩展

# Strategy Workbench 完整实现 - PRD

> 主理人代笔（许清楚首次跑超 max_turns，重写为精简版）

## 产品目标

Strategy Workbench 是量化研究流程的**统一工作台**，整合"工作流编排"和"实验管理"两个核心场景。目标：让用户在一个页面内完成"搭流程→跑实验→对比结果"的全链路操作。

## 当前现状

- `src/views/quant-analysis/strategy-workbench/index.vue`（291 行，scoped）
- 2 个 Tab 均显示"功能开发中" + 跳转卡片
- 已有 4 个跳转目标：`workflow / strategy-template / experiment / backtest / performance`
- 已使用 `PageHeader`、`QuantEmptyState` 等共享组件

## 用户故事

| ID   | 故事                                              | 优先级 |
| ---- | ------------------------------------------------- | ------ |
| US-1 | 作为研究员，我想在工作台看到所有工作流的列表+状态 | P0     |
| US-2 | 作为研究员，我想在 Tab 内点击工作流直接打开编辑器 | P0     |
| US-3 | 作为研究员，我想看到所有实验的列表+运行状态       | P0     |
| US-4 | 作为研究员，我想点击实验直接跳到结果对比页        | P0     |
| US-5 | 作为研究员，我想看到最近活动的快捷入口            | P1     |
| US-6 | 作为研究员，我想从工作台发起新的工作流/实验       | P1     |

## 需求池

### P0（MVP 必做）

| 需求 | 描述 | 验收 |
| --- | --- | --- |
| 工作流列表 Tab | 列表展示用户的所有工作流（名称/更新时间/状态/节点数） | 从 `workflow` 模块 API 拉取 |
| 实验列表 Tab | 列表展示用户的所有实验（名称/状态/进度/胜出策略） | 从 `experiment` 模块 API 拉取 |
| 空状态 | 无数据时显示引导卡片+新建按钮 | 复用 `QuantEmptyState` |
| 列表行点击 | 点击行跳转到对应模块 | 复用现有 router |
| 新建按钮 | Tab 顶部"新建"按钮→跳转对应新建页 | P1 时做 |

### P1（增强体验）

- 顶部"最近活动"横条（最近 5 条工作流/实验操作）
- 列表筛选（按状态/时间）
- 快速新建对话框（不跳转，直接在工作台创建）

### P2（远期）

- 协作分享、评论、AI 辅助生成

## UI 结构（Mermaid）

```
StrategyWorkbench (主页面，路由容器)
├── PageHeader（统计卡片：工作流数/实验中/已完成）
├── Tabs
│   ├── Tab "工作流编排"
│   │   ├── WorkflowListPanel（拉数据，渲染列表）
│   │   │   └── WorkflowListTable（纯展示组件）
│   │   └── WorkflowEmptyState（无数据时）
│   └── Tab "实验管理"
│       ├── ExperimentListPanel（拉数据，渲染列表）
│       │   └── ExperimentListTable
│       └── ExperimentEmptyState
```

## 组件拆分原则（防巨石）

1. **主页面 `index.vue` ≤ 100 行**：只负责 Tab 切换 + 子组件组合
2. **每个 Tab 抽成独立 Panel 组件**（如 `WorkflowListPanel.vue`）≤ 200 行
3. **数据获取用 composable**（`useWorkflowList.ts` / `useExperimentList.ts`）
4. **列表行用独立组件**（如 `WorkflowListItem.vue`）≤ 100 行
5. **不重复造轮子**：表格复用 `art-table-card`、空态用 `QuantEmptyState`

## 待确认问题

1. 工作流列表分页策略：每页 20 条/全部（≤100）？—— 建议前端分页 20/页
2. 列表数据是否走 Pinia store 还是组件内 fetch？—— 建议局部 composable
3. "新建"按钮 P1 阶段做还是先不做？—— 建议先做按钮点击跳转
4. 是否需要在主页面显示工作流的"运行状态"（待运行/运行中/已完成/失败）？—— 建议 P0 包含

## 下一步

- 架构师高见远：基于此 PRD 输出组件树 + 文件清单 + composable 设计
- 工程师寇豆码：批量实现，按依赖顺序写
- QA 严过关：跑 vue-tsc + Playwright e2e

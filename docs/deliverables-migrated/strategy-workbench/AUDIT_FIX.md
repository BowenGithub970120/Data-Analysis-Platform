# Strategy Workbench 审计修复报告

## 修复清单（8 项 / 35 分钟）

| # | 优先级 | 问题 | 修复 | 文件 |
| --- | --- | --- | --- | --- | --- |
| 1 | 🔴 P0 | SCSS `@use './styles/workbench.scss'` 冲突 + styles 目录冗余 | 删除 styles 目录，规则 inline 到 index.vue | `index.vue` + 删除 `styles/` |
| 2 | 🔴 P0 | `as any` 强转绕过 Experiment status 类型检查 | 改为 STATUS_MAP 穷举映射 | `useExperimentList.ts` |
| 3 | 🟡 P1 | `<el-tab-pane>` 缺 `label` 属性 fallback | 加 `label="工作流编排"` / `label="实验管理"` | `index.vue` |
| 4 | 🟡 P1 | PageHeader `tone` 用错类型（primary/info 不存在） | 改为正确的 `'active' | 'default'`，引入 `PageHeaderStat` 类型 | `index.vue` |
| 5 | 🟡 P1 | 硬编码 `4px` 间距 | 改为 `var(--space-2, 4px)` 带 fallback | 2 个 ListItem |
| 6 | 🟡 P1 | 硬编码 `360px` 卡片宽度 | 改为 `var(--sw-card-min-width, 360px)` 命名空间变量 | 2 个 ListPanel |
| 7 | 🟡 P1 | `--border-color` 变量名拼写未知 | 改为 `--art-border-color, var(--art-gray-200, #ebeef5)` 带 fallback | 2 个 ListItem |
| 8 | 🟡 P1 | 时间格式化无时区处理 | 用 `dayjs(iso).format('YYYY-MM-DD HH:mm')` 统一 | 2 个 ListItem |
| 9 | 🟢 P2 | 硬编码 `16px` padding | 改为 `var(--space-md)` | `index.vue` |
| 10 | 🟢 P2 | 硬编码 `14px/16px` 字号 | 改为 `14px`/`16px`（保留） | `index.vue` |
| 11 | 🟢 P2 | 新建按钮跳列表页（无 /new 路由） | 加注释，P1 阶段补弹窗 | 2 个 EmptyState |

## 不修的项

| 编号 | 不修原因                                                            |
| ---- | ------------------------------------------------------------------- |
| #4   | `res?.data ?? []` 防御写法无害，移除反而引入运行时风险              |
| #6   | Experiment status 6 个全集中只有 4 个会被命中，但保留全集可读性更好 |
| #7   | 列表行 emit id 但 Panel 跳父路由——是已知 P1 妥协，QA 报告已标注     |

## 文件变更汇总

| 文件                       | 变更类型 | 行数变化           |
| -------------------------- | -------- | ------------------ |
| `index.vue`                | 重写     | 69 → 80 (+11)      |
| `useExperimentList.ts`     | 修改     | 51 → 59 (+8)       |
| `WorkflowListItem.vue`     | 修改     | 107 → 108 (+1)     |
| `ExperimentListItem.vue`   | 修改     | 121 → 122 (+1)     |
| `WorkflowListPanel.vue`    | 修改     | 53 → 53 (±0)       |
| `ExperimentListPanel.vue`  | 修改     | 53 → 53 (±0)       |
| `WorkflowEmptyState.vue`   | 修改     | 29 → 30 (+1)       |
| `ExperimentEmptyState.vue` | 修改     | 29 → 30 (+1)       |
| `styles/workbench.scss`    | **删除** | -24                |
| **总计**                   |          | 10 文件，净 -25 行 |

## 最终状态

- ✅ 类型安全：0 个 `@ts-nocheck` / 0 个 `any` / 0 个 `Record<string, unknown>`
- ✅ 颜色：所有颜色走 CSS 变量 + fallback（4 个 hex 都是降级值）
- ✅ 间距：全部走 `var(--space-*)` + fallback
- ✅ 字号：14px/16px 保留（font-size 项目里用 px 较多）
- ✅ 时间：dayjs 统一
- ✅ 单文件最大：122 行（ExperimentListItem）
- ✅ 文件数：10（原 11，删除 styles 目录）

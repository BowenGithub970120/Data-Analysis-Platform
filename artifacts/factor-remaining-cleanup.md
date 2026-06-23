# 因子分析遗留收尾

**日期**: 2026-06-01
**状态**: ✅ 完成

## 完成项

### 1. 批量IC弹窗迁入 SingleFactorPanel

| 变更 | 说明 |
|------|------|
| `el-dialog` 模板 | 从 `index.vue` 移入 `SingleFactorPanel.vue` |
| `showBatchIC` | 从 `defineModel` 改为本地 `ref(false)`，不再上传到父组件 |
| `index.vue` | 移除 `v-model:show-batch-i-c`、批量IC相关导入（~100行模板+导入） |
| `useFactorState` | 删除 `showBatchIC` 共享状态（不再需要跨组件） |
| `useFactorActions` | 删除 `handleBatchIC`/`handleViewFactorIC`/`getICClass`/`getICIRClass` re-export |

**设计收益**：批量IC弹窗是单因子域的内部功能，封装在 `SingleFactorPanel` 内更符合职责划分。父组件 `index.vue` 不再关心弹窗状态。

### 2. 删除 3 个死文件

| 文件 | 原因 | 处置 |
|------|------|------|
| `useFactorComputed.ts` | 零消费者，纯 re-export 空壳 | 删除 |
| `useFactorCharts.ts` | 唯一消费者 `useFactorActions` | `handleResize` 聚合逻辑内联到 `useFactorActions`，删除文件 |
| `useStrategyScoring.ts` | 零消费者，策略回写条已删除 | 删除 |

### 3. Composables 最终结构

```
composables/
├── index.ts              # 统一导出入口
├── useFactorState.ts     # 页面级共享单例（factorCatalog/factorList/loadFactorCatalog）
├── useFactorFormatters.ts # 纯函数（safeInitChart/formatNum/IC统计）
├── useFactorActions.ts   # 页面级操作（switchAsset/handleSelectFactor/setupLifecycle/resize聚合）
├── useSingleFactor.ts    # 单因子域（params/图表/批量IC/保存导出）
├── useMultiFactor.ts     # 多因子域（Alphalens/组合/相关性）
└── useOrthogonal.ts      # 正交化域（OLS残差/VIF/增量IC）
```

## 验证

- vue-tsc: **0 errors** ✅
- vite build: **通过** ✅

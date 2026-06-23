# 因子分析 Composable 去冗余重构

## 审计结论

对因子分析页面 6 个 composable 文件进行架构审计，发现 7 类冗余/设计问题并全部修复。

## 修复清单

| # | 问题 | 修复 |
|---|------|------|
| 1 | `factorCatalog` 三份独立实例 | 上提到 `useFactorState` 单例 |
| 2 | `factorList` 重复 computed | 共享单例 + re-export |
| 3 | `loadFactorCatalog` 重复函数 | 共享单例 |
| 4 | `safeInit` 重复 3 次 | 抽取到 `useFactorFormatters.safeInitChart` |
| 5 | 死代码未清理 | 删除 `strategyBackfeedSummary`、`useStrategyScoring` 导出、`useFactorCharts` 空壳简化 |
| 6 | `activeAsset`/`sharedFactorLibrary` 双份 | 从 `useFactorState` 共享 |
| 7 | 废弃 import | 清理 `ECharts` type、`onBeforeUnmount`、`FactorCatalogItem` 等 |

## 验证

- vue-tsc: **0 errors** ✅
- vite build: **通过** ✅

## 架构改进后的数据流

```
useFactorState (单例)
  ├── factorCatalog (共享因子目录)
  ├── factorList (共享已实现因子列表)
  ├── factorCatalogLabel
  ├── loadFactorCatalog()
  ├── activeAsset
  └── sharedFactorLibrary

useFactorFormatters (纯函数)
  └── safeInitChart() (共享图表安全初始化)

useSingleFactor ──→ useFactorState.factorList
useMultiFactor  ──→ useFactorState.factorCatalog/factorList/activeAsset
useOrthogonal   ──→ useFactorState.factorCatalog
```

## 遗留项（低优先级）

- 批量 IC 弹窗仍在 `index.vue`，可后续移入 `SingleFactorPanel` 或独立组件
- `useFactorComputed.ts` / `useFactorCharts.ts` 仍为空壳 re-export 层，可考虑在下一轮清理中合并

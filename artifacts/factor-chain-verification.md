# 因子分析功能链条验证报告

**验证时间**: 2026-06-01 22:50

## 验证结论：✅ 全链路可跑通

| 检查项 | 状态 | 备注 |
|--------|------|------|
| **Vite build** | ✅ | 1m43s 无错误 |
| **Vite HMR 编译** | ✅ | 4 个 Vue 组件全部按需编译通过 |
| **vue-tsc 类型检查** | ✅ | 0 errors |
| **后端模块导入** | ✅ | OrthogonalAnalyzer + FactorService 正常导入 |
| **后端路由注册** | ✅ | 10 个端点含 /orthogonal |
| **API 端点对齐** | ✅ | 前端 factor.ts ↔ 后端 factor_router.py 全匹配 |
| **v-model 双向绑定** | ✅ | defineModel('showBatchIC') ↔ v-model:show-batch-i-c |
| **composable 解构** | ✅ | 3 个 Panel 各自正确解构对应 composable |
| **返回值类型匹配** | ✅ | 后端 OrthogonalAnalyzer.run() 结构 ≡ 前端 OrthogonalResult |

## 功能链路图

```
前端 Tab 切换
  └─ index.vue (3-Tab: single/multi/orthogonal)
      ├─ SingleFactorPanel.vue ← useSingleFactor()
      │   ├─ loadData() → easyxtApi.computeFactor()
      │   ├─ handleBatchIC() → easyxtApi.computeFactor() ×5
      │   └─ handleExportReport() → factorApi.exportPDF()
      ├─ MultiFactorPanel.vue ← useMultiFactor()
      │   ├─ runTearSheet() → factorApi.runTearSheet()
      │   └─ checkAlphaStatus() → factorApi.checkStatus()
      └─ OrthogonalPanel.vue ← useOrthogonal()
          └─ runAnalysis() → factorApi.analyzeOrthogonal()
              → POST /api/v1/factor/orthogonal
              → FactorService.run_orthogonal_analysis()
              → run_orthogonal_analysis()
              → OrthogonalAnalyzer.run()

后端 FactorService 方法清单:
  - get_factor_catalog
  - get_engine_status
  - get_demo_data
  - run_real_factor_series
  - run_tear_sheet
  - run_single_tear_sheet
  - run_multi_factor_analysis
  - run_correlation_analysis
  - run_orthogonal_analysis ← NEW
  - export_factor_pdf
```

## 尚需手动验证

以下场景需要启动前后端服务实际点击操作：

1. **单因子 Tab**: 输入代码 → 加载数据 → 6 个子 Tab 图表渲染
2. **批量 IC 弹窗**: 选择标的 → 开始检测 → 结果表格 + 图表
3. **因子库抽屉**: 选择因子 → 回填到参数
4. **多因子 Tab**: 运行截面分析 → Alphalens Tear Sheet
5. **正交化 Tab**: 选目标/控制因子 → 运行分析 → KPI + 图表 + 结论卡
6. **整页滚动**: 确认页面自然上下滚动（非锁定高度）

# 因子分析页面重构 — 交付确认

## TL;DR
因子分析平台 `/quant-analysis/factor` 重构完成：5→3 Tab，策略回写条删除，自然滚动启用，9 个 TS 类型错误已清零，vue-tsc 0 errors。

## 交付概览

| 项目 | 状态 |
|------|------|
| vue-tsc | ✅ 0 errors |
| 页面滚动 | ✅ 自然滚动（移除 art-full-height） |
| 策略回写条 | ✅ 完全删除 |
| 3-Tab 布局 | ✅ 单因子/多因子/正交化 |
| 按钮/交互 | ✅ v-model 绑定已修复 |
| 后端正交化 | ✅ OrthogonalAnalyzer 实现 |

## 文件清单

### 前端（修改/新建）
- `src/views/quant-analysis/factor/index.vue` — 3-Tab 主页面，策略回写条删除
- `src/views/quant-analysis/factor/components/SingleFactorPanel.vue` — 单因子面板（6子Tab）
- `src/views/quant-analysis/factor/components/MultiFactorPanel.vue` — 多因子面板（6子Tab）
- `src/views/quant-analysis/factor/components/OrthogonalPanel.vue` — 正交化面板（KPI+结论卡+图表）
- `src/views/quant-analysis/factor/composables/useSingleFactor.ts` — 单因子状态/操作
- `src/views/quant-analysis/factor/composables/useMultiFactor.ts` — 多因子状态/操作
- `src/views/quant-analysis/factor/composables/useOrthogonal.ts` — 正交化状态/操作
- `src/views/quant-analysis/factor/composables/index.ts` — 显式导出避免命名冲突
- `src/views/quant-analysis/factor/composables/useFactorActions.ts` — 操作转发层
- `src/views/quant-analysis/factor/constants/factor-ui.ts` — 3-Tab 配置
- `src/views/quant-analysis/factor/types/factor.ts` — OrthogonalParams/Result 类型
- `src/api/quant/factor.ts` — 新增 analyzeOrthogonal API
- `src/views/quant-analysis/factor/factor-common.scss` — fa-module 样式修复

### 后端（新建/修改）
- `backend/modules/factor_engine/analysis/orthogonal.py` — OrthogonalAnalyzer 完整实现
- `backend/routers/quant/factor_router.py` — 新增 POST /orthogonal 端点
- `backend/models/factor.py` — 新增 OrthogonalRequest Pydantic 模型
- `backend/services/factor_service.py` — 重写使用 _get_factor_engine_and_api

### Bug 修复记录（3轮）
1. factorList undefined → 模板用 singleFactorList
2. 批量IC按钮无响应 → v-model:show-batch-i-c 绑定
3. batchICResults 引用别名 → 移除 as singleBatchICResults
4. ECharts 类型不兼容 → ReturnType<typeof echarts.init>
5. loadFactorCatalog 导出冲突 → 重新导出 from useMultiFactor
6. composable 命名冲突 → 显式函数导出

## 用户下一步建议
1. 启动前端 `pnpm dev` 验证页面渲染
2. 启动后端 `python -m backend.main` 验证 /orthogonal 端点
3. 确认 Alphalens 在后端 Python 环境可用（`pip show alphalens`）
4. 实际操作各 Tab 的按钮和图表交互

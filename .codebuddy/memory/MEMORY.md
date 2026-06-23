# Project Memory

## Project: art-supabase-pro-master
- Full-stack market analysis app (Vue 3 + Pinia frontend, Python/Supabase backend)
- ECharts for chart rendering in market-analysis/insight module

## Key Architecture
- `src/views/market-analysis/insight/composables/` - insight page composables
  - `useInsightComputed.ts` - business computed properties (~40)
  - `useInsightCharts.ts` - ECharts config, dual-chart sync, watch triggers
  - `useInsightState.ts` - shared constants (SERIES_LABELS, SERIES_COLORS, COUNTRY_KEYS)
  - `useInsightFormatters.ts` - pure formatting functions
- `src/router/core/MenuProcessor.ts` - menu data fetching (frontend/backend modes)

## Bug Fixes
- 2026-06-07: `Set.filter is not a function` - `useInsightComputed.ts:305` used `new Set().filter()` (Set has no filter). Fixed with `Array.from(set).filter()`.
- 2026-06-07: `预测区间 series not exists` - `useInsightCharts.ts:560` used `forecastBandSeries ?` (array is always truthy). Fixed to `forecastBandSeries.length > 0 ?`.

## UI Improvements
- 2026-06-07: 特征列树选择器重构，完全参照 /market-analysis/data 后端 history_table.py 的筛选层级（`_build_history_filter_options_long`）：
  - 不再使用统一四级树，改为按数据源动态构建不同层级：
    - **商务部 (mofcom)**: 数据源 → 产品分类 → 指标名称 → 数据口径 → [合计 | 地区叶子]
    - **汇易网 (huiyi)**: 数据源 → 指标名称 → 地区范围(按产地/按省份) → 地区叶子
    - **海关 (customs)**: 数据源 → 指标名称 → 产品分类 → 地区叶子
  - 使用递归 `buildSubTree()` 泛化构建，`getSourceHierarchy()` 按数据源返回字段顺序
  - 合计项排在首位，分项按地区分组（参照 marketDictionary 排序）
  - 地区分组下只有 1 个子项时直接展平为叶子，避免"巴西 > 巴西"嵌套重复
  - 汇易网 region_scope 固定显示"按产地"和"按省份"两个选项（参照 data 页面后端硬编码），不再根据数据过滤
  - 海关层级改回 product_category → metric_name（完全照抄 data 页面后端 ordered_fields_map）

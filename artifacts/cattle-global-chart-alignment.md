# Cattle Global 图表 UI 对齐 macro-analysis — 评审与改进报告

**日期**: 2026-07-06 | **版本**: v2.2

---

## 一、评审发现

对比 `/market-analysis/macro-analysis` 的标杆实现，cattle-global 图表存在 3 类严重差距：

| 差距 | macro-analysis | cattle-global（改进前） |
|------|---------------|----------------------|
| dataZoom 缩放 | 所有图表标配 slider + inside | ❌ 完全缺失 |
| tooltip 交互 | axisPointer: cross + 堆叠累加 | 基础 trigger:'axis' |
| 图表/表格切换 | ChartTableCard 内置 toggle | ❌ 完全缺失 |
| 放大弹窗 | LazyChart 内置 ElDialog + 下载 | ❌ 完全缺失 |
| 颜色方案 | CSS变量主题感知 + 低饱和度 | 硬编码10色 + 高饱和度 |

---

## 二、改进内容（全部完成）

### P0: dataZoom 缩放 — 9 个图表构造器全部添加

**echarts-builder.ts** — 新增智能 dataZoom：
- 数据 > 24 条（超过2年月度数据）自动启用 slider + inside
- slider 底部留 70px（含 legend），使用 `ZOOM_GRID` 配置
- 数据 ≤ 24 条不启用（避免浪费空间）

影响范围：`buildAreaChart`、`buildDualAxisChart`、`buildCandlestickChart`、`buildStackedBarChart`、`buildMultiLineChart`、`buildDualLineChart`、`buildDivergingBarChart`、`buildGlobalBarOption`

### P1: tooltip 交互升级

- 所有图表添加 `axisPointer: { type: 'cross' }` 十字准星
- 堆叠柱状图：tooltip 底部显示累计值（对齐 macro-analysis 标准）
- K线图：tooltip 显示 OHLC 四个价格
- 所有数值格式化：千分位 + 自适应精度（K/M 缩写）

### P1: 新建 ChartTableCard 组件

`components/charts/ChartTableCard.vue` — 对齐 macro-analysis ChartTableCard：
- 图表/表格一键切换（自动从 ECharts option 提取表格数据）
- 右上角放大按钮（hover 显示）→ ElDialog 85% 大图
- 下载 PNG（2x DPR）+ 导出 CSV
- 骨架屏加载 + 错误状态
- 完全替换 SubTabContent / ClimateDashboard / index.vue 中的旧 ChartCard

### P2: 颜色方案升级

- 硬编码 10 色调色板 → 21 色低饱和度渐变体系（对齐 macro-analysis beef/chartColors.ts）
- 新增 `cssVar()` 函数支持 CSS 变量主题感知
- 涨跌色使用 CSS 变量 `--art-error` / `--art-success` 替代硬编码
- 所有图表标题/图例文字色通过 `cssVar('--el-text-color-primary')` 适配暗色主题

---

## 三、变更文件清单

| 文件 | 变更类型 | 说明 |
|------|---------|------|
| `src/utils/cattle-global/echarts-builder.ts` | 重构 | dataZoom + tooltip + 颜色方案，所有9个构造器升级 |
| `src/views/.../charts/ChartTableCard.vue` | **新建** | 图表/表格切换 + 放大弹窗 + 下载 |
| `src/views/.../charts/SubTabContent.vue` | 重写 | ChartCard→ChartTableCard，option prop 替代 slot |
| `src/views/.../ClimateDashboard.vue` | 修改 | ChartCard→ChartTableCard，移除 EChartsWrapper |
| `src/views/.../index.vue` | 修改 | 全球Tab ChartCard→ChartTableCard，移除 EChartsWrapper |

---

## 四、验证结果

- **vue-tsc**: 0 新增类型错误（7 个已有错误与本次修改无关）
- **设计规范**: 所有颜色通过 CSS 变量引用，支持亮/暗主题切换
- **向后兼容**: `ChartCard.vue` 保留未删除，现有其他引用不受影响

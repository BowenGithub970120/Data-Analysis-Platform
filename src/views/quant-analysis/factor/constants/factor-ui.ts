// ── constants/factor-ui.ts ──────────────────────────────────────────────
// UI 常量定义：资产类型、研究模式、图表颜色
// v2.0：MODULE_TABS → RESEARCH_MODES（三区联动式架构）
// =============================================================================

/**
 * 资产类型配置
 * 用于顶部资产切换栏
 */
export const ASSET_TYPES = [
  { key: 'stock' as const, label: '股票', icon: 'ri-stock-line' },
  { key: 'futures' as const, label: '期货', icon: 'ri-exchange-funds-line' },
  { key: 'options' as const, label: '期权', icon: 'ri-option-line' }
]

/**
 * 研究阶段（4 步主线）
 * AnalysisPathGuide 渲染为 4 个大按钮 + 按阶段折叠的扩展面板
 */
export const RESEARCH_STAGES = [
  {
    key: 'single' as const,
    label: '单因子',
    icon: 'ri-flashlight-line',
    description: '单标的 IC/ICIR/分层收益'
  },
  {
    key: 'crossSection' as const,
    label: '截面',
    icon: 'ri-microscope-line',
    description: '截面回归 + 因子暴露分析（Alphalens Tear Sheet）'
  },
  {
    key: 'factorModel' as const,
    label: '组合',
    icon: 'ri-node-tree',
    description: '截面验证 → PCA/EFA 因子模型'
  },
  {
    key: 'cost' as const,
    label: '实盘',
    icon: 'ri-money-cny-circle-line',
    description: '交易成本 + 容量 + 调仓优化'
  }
] as const

/**
 * 研究模式列表（v2.1 分层架构）
 * - stage: 属于哪个研究阶段（决定在 AnalysisPathGuide 中的分组）
 * - isExtension: true 表示属于该阶段的扩展面板（默认折叠）
 * - isToolbar: true 表示属于工具栏（不显示在导航中）
 *
 * index.vue 的 v-if 链仍然通过 key 匹配，无需改动
 */
export const RESEARCH_MODES = [
  // ── 阶段 1: 单因子 ──────────────────────────
  {
    key: 'single',
    label: '单因子分析',
    icon: 'ri-flashlight-line',
    description: '单标的 IC/ICIR/分层收益',
    stage: 'single',
    isExtension: false
  },
  {
    key: 'directory',
    label: '因子目录',
    icon: 'ri-folder-3-line',
    description: '统一因子注册表浏览 · 按来源/分类/实现状态筛选',
    stage: 'single',
    isExtension: true
  },
  {
    key: 'aiRecommend',
    label: '关联推荐',
    icon: 'ri-links-line',
    description: '同类与互补因子推荐',
    stage: 'single',
    isExtension: true
  },
  // ── 阶段 2: 截面 ───────────────────────────
  {
    key: 'crossSection',
    label: '截面分析',
    icon: 'ri-microscope-line',
    description: '截面回归 + 因子暴露分析（Alphalens Tear Sheet）',
    stage: 'crossSection',
    isExtension: false
  },
  {
    key: 'ranking',
    label: '因子排行',
    icon: 'ri-trophy-line',
    description: '因子评分排行 + 多维度对比',
    stage: 'crossSection',
    isExtension: true
  },
  {
    key: 'stability',
    label: '稳定性分析',
    icon: 'ri-bar-chart-grouped-line',
    description: '滚动IC + 市场环境分层',
    stage: 'crossSection',
    isExtension: true
  },
  {
    key: 'advanced',
    label: '进阶分析',
    icon: 'ri-magic-line',
    description: '事件驱动 + Bootstrap + 生命周期',
    stage: 'crossSection',
    isExtension: true
  },
  {
    key: 'decayAlert',
    label: '衰减预警',
    icon: 'ri-alarm-warning-line',
    description: '因子IC衰减检测 + 换手率异常',
    stage: 'crossSection',
    isExtension: true
  },
  // ── 阶段 3: 组合 ───────────────────────────
  {
    key: 'factorModel',
    label: '因子组合',
    icon: 'ri-node-tree',
    description: '截面验证 → PCA/EFA 因子模型',
    stage: 'factorModel',
    isExtension: false
  },
  {
    key: 'orthogonal',
    label: '因子正交化',
    icon: 'ri-git-merge-line',
    description: 'OLS/GruCa 正交化 + VIF',
    stage: 'factorModel',
    isExtension: true
  },
  {
    key: 'composition',
    label: '加权合成',
    icon: 'ri-scales-2-line',
    description: '多因子自定义权重组合 + IC 预览',
    stage: 'factorModel',
    isExtension: true
  },
  {
    key: 'correlation',
    label: '相关性热力图',
    icon: 'ri-grid-line',
    description: '多因子相关性矩阵 + 冗余检测',
    stage: 'factorModel',
    isExtension: true
  },
  {
    key: 'multiPeriod',
    label: '多周期对比',
    icon: 'ri-calendar-line',
    description: '不同预测窗口 IC/ICIR 对比',
    stage: 'factorModel',
    isExtension: true
  },
  {
    key: 'barra',
    label: 'Barra基准',
    icon: 'ri-scales-3-line',
    description: '自定义因子 vs Barra风格因子',
    stage: 'factorModel',
    isExtension: true
  },
  // ── 阶段 4: 实盘 ───────────────────────────
  {
    key: 'cost',
    label: '实盘评估',
    icon: 'ri-money-cny-circle-line',
    description: '交易成本 + 容量 + 调仓优化',
    stage: 'cost',
    isExtension: false
  },
  {
    key: 'strategyTemplate',
    label: '策略模板',
    icon: 'ri-lightbulb-flash-line',
    description: '经典因子策略模板一键应用',
    stage: 'cost',
    isExtension: true
  },
  // ── 工具栏（不显示在导航 Tab 中）──────────
  {
    key: 'history',
    label: '分析历史',
    icon: 'ri-history-line',
    description: '分析结果自动存储与恢复',
    stage: '_toolbar',
    isExtension: false,
    isToolbar: true
  },
  {
    key: 'autoRefresh',
    label: '定时刷新',
    icon: 'ri-refresh-line',
    description: '因子数据定时刷新 + 变化预警',
    stage: '_toolbar',
    isExtension: false,
    isToolbar: true
  }
] as const

export type ResearchModeKey = (typeof RESEARCH_MODES)[number]['key']

/**
 * MODULE_TABS — 向后兼容别名（v1.0 代码如有引用不报错）
 * @deprecated 请使用 RESEARCH_MODES
 */
export const MODULE_TABS = RESEARCH_MODES

/**
 * 分析路径引导步骤（v2.1：直接引用 RESEARCH_STAGES）
 */
export const ANALYSIS_PATH_STEPS = RESEARCH_STAGES

/**
 * 中性化选项
 */
export const NEUTRALIZE_OPTIONS = [
  { value: 'none', label: '无' },
  { value: 'cap', label: '市值中性' },
  { value: 'indu', label: '行业中性' },
  { value: 'cap_indu', label: '市值+行业' }
] as const

/**
 * 图表颜色常量
 * 统一的涨跌/因子/IC 颜色，便于全局调整
 */
export const COLORS = {
  upColor: '#ef5350',
  downColor: '#26a69a',
  factorColor: '#5470c6',
  icColor: '#9c27b0'
}

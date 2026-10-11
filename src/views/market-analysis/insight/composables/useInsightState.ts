import { getCssVar } from '@/utils/ui/colors'

/**
 * useInsightState — 纯常量模块
 * 行情洞察页：静态常量定义（零副作用）
 *
 * 响应式状态已迁移至 Pinia Store → useMarketInsightStore()
 */

// ── 静态常量 ────────────────────────────────────────────────────
export const SERIES_LABELS: Record<string, string> = {
  total_import: '总计',
  brazil: '巴西',
  argentina: '阿根廷',
  uruguay: '乌拉圭',
  new_zealand: '新西兰',
  australia: '澳大利亚',
  usa: '美国',
  other_countries: '其他国家'
}

export const SERIES_COLORS: Record<string, string> = {
  total_import: '#14b8ff',
  brazil: '#a3e635',
  argentina: '#f59e0b',
  uruguay: '#ef4444',
  new_zealand: '#60a5fa',
  australia: '#c084fc',
  usa: '#fb7185',
  other_countries: '#e5e7eb'
}

export const COUNTRY_KEYS: string[] = [
  'brazil',
  'usa',
  'uruguay',
  'argentina',
  'australia',
  'new_zealand',
  'other_countries'
]

export const COUNTRY_SUMMARY_ORDER = [
  'total_import',
  'brazil',
  'argentina',
  'australia',
  'uruguay',
  'other_countries',
  'new_zealand',
  'usa'
]

export const COUNTRY_SUMMARY_LABELS: Record<string, string> = {
  total_import: '总计',
  brazil: '巴西',
  argentina: '阿根廷',
  australia: '澳大利亚',
  uruguay: '乌拉圭',
  other_countries: '其他国家',
  new_zealand: '新西兰',
  usa: '美国'
}

export const sectionTabs = [
  { value: 'overview', label: '总览', desc: '预测结论 · 国别贡献 · Bottom-Up 加权 · 置信区间' },
  { value: 'diagnostic', label: '诊断', desc: '分国模型诊断 · 残差分析 · 因子分析' }
] as const

// 默认激活 Tab（如果 localStorage 存的是废弃的 'structure'，回退到 overview）
export const DEFAULT_ACTIVE_SECTION = 'overview' as const
export const VALID_SECTIONS = sectionTabs.map((t) => t.value)

// ── 常量导出完毕，useInsightState() 已迁移至 Pinia Store（useMarketInsightStore）──

/** 调和算法配置 */
export const RECONCILIATION_ALGORITHMS = {
  proportional: {
    label: '比例校准',
    color: getCssVar('--chart-2') || '#10b981',
    darkColor: '#059669'
  },
  ols: { label: 'OLS 最优调和', color: getCssVar('--chart-2') || '#10b981', darkColor: '#059669' },
  mint: {
    label: 'MinT 最小迹调和',
    color: getCssVar('--chart-2') || '#10b981',
    darkColor: '#059669'
  }
} as const

export type ReconciliationAlgorithm = keyof typeof RECONCILIATION_ALGORITHMS

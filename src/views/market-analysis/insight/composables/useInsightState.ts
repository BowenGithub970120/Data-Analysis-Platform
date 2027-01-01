import { chartToken, tokenMap } from './chartTokens'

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

export const SERIES_COLORS: Record<string, string> = tokenMap({
  total_import: '--chart-1',
  brazil: '--chart-2',
  argentina: '--chart-3',
  uruguay: '--chart-5',
  new_zealand: '--chart-6',
  australia: '--chart-4',
  usa: '--chart-7',
  other_countries: '--art-gray-400'
})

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

/** 中文国别名 → 英文 key（后端调和结果以中文名为键） */
export const COUNTRY_NAME_TO_KEY: Record<string, string> = {
  巴西: 'brazil',
  阿根廷: 'argentina',
  澳大利亚: 'australia',
  乌拉圭: 'uruguay',
  新西兰: 'new_zealand',
  美国: 'usa',
  其他国家: 'other_countries'
}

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
  { value: 'conclusion', label: '结论', desc: '总量 · 区间 · 分国贡献' },
  { value: 'trend', label: '走势', desc: '历史与预测时序 · 国别份额' },
  { value: 'structure', label: '结构', desc: '分国预测 · 层次调和' },
  { value: 'model', label: '模型诊断', desc: '模型对比 · 残差 · 因子' }
] as const

export type InsightSection = (typeof sectionTabs)[number]['value']

// 默认激活 Tab
export const DEFAULT_ACTIVE_SECTION: InsightSection = 'conclusion'
export const VALID_SECTIONS: string[] = sectionTabs.map((t) => t.value)

/** 旧版 Tab 值 → 新版 Tab 值（本地持久化迁移用） */
export const LEGACY_SECTION_MAP: Record<string, InsightSection> = {
  overview: 'conclusion',
  diagnostic: 'model'
}

// ── 常量导出完毕，useInsightState() 已迁移至 Pinia Store（useMarketInsightStore）──

/** 调和算法配置 */
export const RECONCILIATION_ALGORITHMS = {
  proportional: {
    label: '比例校准',
    get color() {
      return chartToken('--chart-2')
    }
  },
  ols: {
    label: 'OLS 最优调和',
    get color() {
      return chartToken('--chart-2')
    }
  },
  mint: {
    label: 'MinT 最小迹调和',
    get color() {
      return chartToken('--chart-2')
    }
  }
} as const

export type ReconciliationAlgorithm = keyof typeof RECONCILIATION_ALGORITHMS

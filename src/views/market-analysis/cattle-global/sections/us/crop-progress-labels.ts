/**
 * crop-progress-labels.ts — 玉米/大豆种植进度中文标签与配色常量
 *
 * 从 PastureCropProgressSection.vue 提取，供 NASS 作物进度相关组件复用。
 *
 * 数据来源：USDA NASS Crop Progress Report
 * 覆盖阶段：种植 → 出苗 → 生长 → 成熟 → 收获 + 品质评级
 */

/** 阶段中文标签映射（18 个阶段） */
export const STAGE_LABELS: Record<string, string> = {
  PLANTED: '已种植',
  EMERGED: '已出苗',
  SILKING: '抽丝期',
  DOUGHING: '蜡熟期',
  DENTED: '凹粒期',
  MATURE: '成熟期',
  HARVESTED: '已收获',
  GOOD_EXCELLENT: '优良率',
  VERY_POOR_POOR: '差劣率',
  FAIR: '一般率',
  BLOOMING: '开花期',
  SETTING_PODS: '结荚期',
  DROPPING_LEAVES: '落叶期',
  POOR: '差',
  VERY_POOR: '极差',
  GOOD: '良好',
  EXCELLENT: '优秀'
}

/** 品种中文标签 */
export const COMMODITY_LABELS: Record<string, string> = {
  CORN: '玉米',
  SOYBEANS: '大豆'
}

/** 阶段配色方案（复用牧区已有的调色板） */
export const STAGE_COLORS: Record<string, string> = {
  PLANTED: '#3b82f6',
  EMERGED: '#10b981',
  GOOD_EXCELLENT: '#22c55e',
  HARVESTED: '#f59e0b',
  SILKING: '#8b5cf6',
  DOUGHING: '#a855f7',
  DENTED: '#7c3aed',
  MATURE: '#f97316',
  VERY_POOR_POOR: '#ef4444',
  FAIR: '#94a3b8',
  BLOOMING: '#ec4899',
  SETTING_PODS: '#db2777',
  DROPPING_LEAVES: '#eab308'
}

/** 默认展示的主阶段数组 */
export const MAIN_STAGES: string[] = ['PLANTED', 'EMERGED', 'GOOD_EXCELLENT', 'HARVESTED']

/** 阶段排序顺序（前端展示用） */
export const STAGE_ORDER: string[] = [
  'PLANTED',
  'EMERGED',
  'SILKING',
  'BLOOMING',
  'SETTING_PODS',
  'DOUGHING',
  'DENTED',
  'DROPPING_LEAVES',
  'MATURE',
  'HARVESTED',
  'GOOD_EXCELLENT',
  'GOOD',
  'EXCELLENT',
  'FAIR',
  'POOR',
  'VERY_POOR',
  'VERY_POOR_POOR'
]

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

/** 美国州名中文映射 */
export const US_STATE_LABELS: Record<string, string> = {
  Alabama: '阿拉巴马州',
  Alaska: '阿拉斯加州',
  Arizona: '亚利桑那州',
  Arkansas: '阿肯色州',
  California: '加利福尼亚州',
  Colorado: '科罗拉多州',
  Connecticut: '康涅狄格州',
  Delaware: '特拉华州',
  Florida: '佛罗里达州',
  Georgia: '佐治亚州',
  Hawaii: '夏威夷州',
  Idaho: '爱达荷州',
  Illinois: '伊利诺伊州',
  Indiana: '印第安纳州',
  Iowa: '爱荷华州',
  Kansas: '堪萨斯州',
  Kentucky: '肯塔基州',
  Louisiana: '路易斯安那州',
  Maine: '缅因州',
  Maryland: '马里兰州',
  Massachusetts: '马萨诸塞州',
  Michigan: '密歇根州',
  Minnesota: '明尼苏达州',
  Mississippi: '密西西比州',
  Missouri: '密苏里州',
  Montana: '蒙大拿州',
  Nebraska: '内布拉斯加州',
  Nevada: '内华达州',
  'New Hampshire': '新罕布什尔州',
  'New Jersey': '新泽西州',
  'New Mexico': '新墨西哥州',
  'New York': '纽约州',
  'North Carolina': '北卡罗来纳州',
  'North Dakota': '北达科他州',
  Ohio: '俄亥俄州',
  Oklahoma: '俄克拉荷马州',
  Oregon: '俄勒冈州',
  Pennsylvania: '宾夕法尼亚州',
  'Rhode Island': '罗德岛州',
  'South Carolina': '南卡罗来纳州',
  'South Dakota': '南达科他州',
  Tennessee: '田纳西州',
  Texas: '德克萨斯州',
  Utah: '犹他州',
  Vermont: '佛蒙特州',
  Virginia: '弗吉尼亚州',
  Washington: '华盛顿州',
  'West Virginia': '西弗吉尼亚州',
  Wisconsin: '威斯康星州',
  Wyoming: '怀俄明州',
  'District of Columbia': '哥伦比亚特区'
}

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

import { getCssVar } from '@/utils/ui/colors'

// ── strategy-templates.ts ─────────────────────────────────────────────────────
// 因子策略模板数据（C1）
// 内置 12 个经典因子策略模板，一键填充因子组合 + 参数
// =============================================================================

export interface StrategyTemplate {
  /** 唯一标识 */
  id: string
  /** 模板名称 */
  name: string
  /** 简短描述 */
  description: string
  /** 模板分类 */
  category: 'value' | 'momentum' | 'quality' | 'volatility' | 'composite'
  /** 难度等级 */
  difficulty: 'beginner' | 'intermediate' | 'advanced'
  /** 涉及的因子列表 */
  factors: Array<{
    factorName: string
    weight: number
    direction: 'long' | 'short'
  }>
  /** 建议参数 */
  params: {
    period: string
    count: number
    forwardDays: number
    quantiles: number
    neutralize: string
  }
  /** 逻辑说明 */
  logic: string
  /** 适用场景 */
  suitableFor: string
  /** 风险提示 */
  riskNote: string
}

export const STRATEGY_TEMPLATES: StrategyTemplate[] = [
  {
    id: 'value-quality',
    name: '低估值 + 高质量',
    description: '选择估值低且盈利能力强的标的，经典双因子策略。',
    category: 'value',
    difficulty: 'beginner',
    factors: [
      { factorName: 'alpha042', weight: 0.5, direction: 'long' },
      { factorName: 'alpha012', weight: 0.5, direction: 'long' }
    ],
    params: { period: '1d', count: 250, forwardDays: 10, quantiles: 5, neutralize: 'cap' },
    logic:
      'Alpha#42 捕捉 VWAP 与收盘价偏离（低估值信号），Alpha#12 捕捉量价方向（质量信号），等权合成。',
    suitableFor: '震荡市、慢牛行情',
    riskNote: '纯多头策略，熊市需止损保护。'
  },
  {
    id: 'momentum-low-vol',
    name: '动量 + 低波动',
    description: '选择近期涨势好且波动率低的标的，动量因子与低波因子的经典组合。',
    category: 'momentum',
    difficulty: 'beginner',
    factors: [
      { factorName: 'alpha001', weight: 0.6, direction: 'long' },
      { factorName: 'alpha018', weight: 0.4, direction: 'short' }
    ],
    params: { period: '1d', count: 250, forwardDays: 5, quantiles: 5, neutralize: 'none' },
    logic: 'Alpha#1 动量因子做多，Alpha#18 波动因子做空（低波动优先），6:4 加权。',
    suitableFor: '趋势市、牛市初期',
    riskNote: '趋势反转时动量因子可能大幅回撤。'
  },
  {
    id: 'small-cap-reversal',
    name: '小盘 + 反转',
    description: '小市值标的短期反转效应，A股常见超额收益来源。',
    category: 'composite',
    difficulty: 'intermediate',
    factors: [
      { factorName: 'alpha009', weight: 0.5, direction: 'long' },
      { factorName: 'alpha033', weight: 0.5, direction: 'long' }
    ],
    params: { period: '1d', count: 250, forwardDays: 3, quantiles: 10, neutralize: 'cap_indu' },
    logic: 'Alpha#9 价格变化方向自适应 + Alpha#33 开收比反转，双中性化去市值和行业暴露。',
    suitableFor: '震荡市、结构性行情',
    riskNote: '小盘股流动性差，实盘需考虑冲击成本。'
  },
  {
    id: 'volume-price-divergence',
    name: '量价背离',
    description: '当成交量变化与价格变化方向相反时产生信号，捕捉资金分歧。',
    category: 'momentum',
    difficulty: 'intermediate',
    factors: [
      { factorName: 'alpha002', weight: 0.5, direction: 'long' },
      { factorName: 'alpha012', weight: 0.5, direction: 'long' }
    ],
    params: { period: '1d', count: 250, forwardDays: 5, quantiles: 5, neutralize: 'none' },
    logic: 'Alpha#2 量价相关性取负（背离信号）+ Alpha#12 量价方向，组合捕捉资金分歧后的方向。',
    suitableFor: '震荡市、回调后',
    riskNote: '背离信号有时持续较久才兑现，需耐心持有。'
  },
  {
    id: 'quality-growth',
    name: '盈利质量 + 成长',
    description: '筛选盈利质量高且持续成长的公司，长期持有型策略。',
    category: 'quality',
    difficulty: 'intermediate',
    factors: [
      { factorName: 'alpha007', weight: 0.5, direction: 'long' },
      { factorName: 'alpha019', weight: 0.5, direction: 'long' }
    ],
    params: { period: '1d', count: 500, forwardDays: 20, quantiles: 5, neutralize: 'indu' },
    logic: 'Alpha#7 放量动量（质量信号）+ Alpha#19 长期动量（成长信号），行业中性化。',
    suitableFor: '慢牛、结构性行情',
    riskNote: '长期持有需承受中期波动。'
  },
  {
    id: 'mean-reversion',
    name: '均值回归',
    description: '价格偏离均值后回归的统计套利策略，短周期高胜率。',
    category: 'volatility',
    difficulty: 'beginner',
    factors: [
      { factorName: 'alpha021', weight: 0.6, direction: 'long' },
      { factorName: 'alpha034', weight: 0.4, direction: 'short' }
    ],
    params: { period: '1d', count: 120, forwardDays: 3, quantiles: 5, neutralize: 'none' },
    logic: 'Alpha#21 均线突破判断 + Alpha#34 波动相对排名取负（低波动优先），3:2 加权。',
    suitableFor: '震荡市、箱体行情',
    riskNote: '趋势形成时均值回归失效，需严格止损。'
  },
  {
    id: 'trend-following',
    name: '趋势跟踪',
    description: '在趋势确立后跟随，配合成交量确认突破有效性。',
    category: 'momentum',
    difficulty: 'beginner',
    factors: [
      { factorName: 'alpha023', weight: 0.5, direction: 'long' },
      { factorName: 'alpha043', weight: 0.5, direction: 'long' }
    ],
    params: { period: '1d', count: 250, forwardDays: 10, quantiles: 5, neutralize: 'none' },
    logic: 'Alpha#23 高价均值突破（趋势信号）+ Alpha#43 放量动量时序排名（趋势确认）。',
    suitableFor: '趋势市、牛市主升浪',
    riskNote: '趋势结束时连续亏损，需资金管理。'
  },
  {
    id: 'volatility-squeeze',
    name: '波动率压缩突破',
    description: '低波动率收敛后往往伴随方向性突破，提前布局。',
    category: 'volatility',
    difficulty: 'advanced',
    factors: [
      { factorName: 'alpha018', weight: 0.4, direction: 'short' },
      { factorName: 'alpha034', weight: 0.3, direction: 'short' },
      { factorName: 'alpha001', weight: 0.3, direction: 'long' }
    ],
    params: { period: '1d', count: 250, forwardDays: 5, quantiles: 5, neutralize: 'cap' },
    logic:
      'Alpha#18 和 Alpha#34 双波动因子做空（低波优先）+ Alpha#1 动量做多方向，捕捉压缩后突破。',
    suitableFor: '盘整末期、变盘前夕',
    riskNote: '突破方向不确定，可能双向止损。'
  },
  {
    id: 'smart-money',
    name: '聪明资金追踪',
    description: '通过量价异动识别大资金进出，跟随主力方向。',
    category: 'composite',
    difficulty: 'advanced',
    factors: [
      { factorName: 'alpha007', weight: 0.4, direction: 'long' },
      { factorName: 'alpha011', weight: 0.3, direction: 'long' },
      { factorName: 'alpha036', weight: 0.3, direction: 'long' }
    ],
    params: { period: '1d', count: 250, forwardDays: 5, quantiles: 5, neutralize: 'cap_indu' },
    logic: 'Alpha#7 放量信号 + Alpha#11 VWAP极值量 + Alpha#36 多因子量价综合，追踪主力资金方向。',
    suitableFor: '个股波段、短线',
    riskNote: '量价信号可能有噪声，需配合止损。'
  },
  {
    id: 'multi-period-momentum',
    name: '多周期动量共振',
    description: '短中长期动量方向一致时信号更强，多周期确认。',
    category: 'momentum',
    difficulty: 'intermediate',
    factors: [
      { factorName: 'alpha001', weight: 0.3, direction: 'long' },
      { factorName: 'alpha008', weight: 0.3, direction: 'long' },
      { factorName: 'alpha019', weight: 0.4, direction: 'long' }
    ],
    params: { period: '1d', count: 500, forwardDays: 10, quantiles: 5, neutralize: 'cap' },
    logic: 'Alpha#1 短期动量 + Alpha#8 中期动量 + Alpha#19 长期动量，3:3:4 加权共振确认。',
    suitableFor: '趋势市、牛市',
    riskNote: '多周期共振信号较少，可能错过部分机会。'
  },
  {
    id: 'price-volume-consensus',
    name: '量价共识',
    description: '价格和成交量变化方向一致时趋势更可靠。',
    category: 'composite',
    difficulty: 'beginner',
    factors: [
      { factorName: 'alpha002', weight: 0.5, direction: 'long' },
      { factorName: 'alpha003', weight: 0.5, direction: 'long' }
    ],
    params: { period: '1d', count: 250, forwardDays: 5, quantiles: 5, neutralize: 'none' },
    logic: 'Alpha#2 量价相关性 + Alpha#3 开盘量相关性，两个量价因子互补确认趋势。',
    suitableFor: '趋势初期确认',
    riskNote: '量价一致也可能在趋势末期出现，需结合估值。'
  },
  {
    id: 'low-volatility-anomaly',
    name: '低波动异象',
    description: '学术研究发现低波动股票长期跑赢高波动股票，悖论策略。',
    category: 'volatility',
    difficulty: 'intermediate',
    factors: [
      { factorName: 'alpha018', weight: 0.6, direction: 'short' },
      { factorName: 'alpha034', weight: 0.4, direction: 'short' }
    ],
    params: { period: '1d', count: 500, forwardDays: 20, quantiles: 5, neutralize: 'cap_indu' },
    logic: 'Alpha#18 波动率排名做空 + Alpha#34 波动相对排名做空，纯低波做多策略，双中性化。',
    suitableFor: '长期持有、组合底仓',
    riskNote: '低波异象在 A 股可能不如美股显著，需验证。'
  }
]

/** 分类标签 */
export const TEMPLATE_CATEGORIES = [
  { value: 'value', label: '价值型', color: getCssVar('--art-success') || '#22c55e' },
  { value: 'momentum', label: '动量型', color: getCssVar('--art-info') || '#3b82f6' },
  { value: 'quality', label: '质量型', color: '#a855f7' },
  { value: 'volatility', label: '波动型', color: getCssVar('--art-warning') || '#f59e0b' },
  { value: 'composite', label: '复合型', color: getCssVar('--art-error') || '#ef4444' }
] as const

/** 难度标签 */
export const DIFFICULTY_LABELS = {
  beginner: { label: '入门', color: getCssVar('--art-success') || '#22c55e' },
  intermediate: { label: '进阶', color: getCssVar('--art-info') || '#3b82f6' },
  advanced: { label: '高级', color: getCssVar('--art-error') || '#ef4444' }
} as const

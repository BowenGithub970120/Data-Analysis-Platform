// ── composables/useGlobalParams.ts ─────────────────────────────────────────
// 全局参数状态管理（v2.0 三区联动式架构）
// 所有研究模式共享的参数集中管理，模式专属参数单独维护
// =============================================================================

import { reactive, computed } from 'vue'
import type { ResearchModeKey } from '../../constants/factor-ui'

// ── 全局共享参数（所有模式共享）──────────────────────────────────────────────

const _globalState = reactive({
  /** 标的代码 */
  symbol: '000001.SZ',
  /** K线周期 */
  period: '1d' as '1d' | '1w',
  /** 历史K线数 */
  count: 240,
  /** 因子名称 */
  factorName: 'alpha001',
  /** 中性化方式 */
  neutralize: 'none' as 'none' | 'cap' | 'indu' | 'cap_indu',
  /** 当前研究模式 */
  activeMode: 'single' as ResearchModeKey,
  /** 数据预处理：异常值处理 */
  outlierMethod: '3std' as '3std' | 'mad' | 'winsorize' | 'none',
  /** 数据预处理：标准化方法 */
  standardizeMethod: 'zscore' as 'zscore' | 'minmax' | 'rank' | 'none',
  /** 数据预处理：缺失值处理 */
  missingMethod: 'fillmean' as 'fillmean' | 'ffill' | 'drop' | 'none'
})

// ── 模式专属参数 ─────────────────────────────────────────────────────────────

const _modeParams = reactive({
  /** 单因子模式专属 */
  single: {
    forwardDays: 5,
    quantiles: 5,
    periods: [1, 5, 10] as number[]
  },
  /** 截面分析模式专属 */
  crossSection: {
    symbols: [] as string[],
    quantiles: 5,
    periods: [1, 5] as number[],
    demeaned: true,
    groupAdjust: false,
    zeroAware: false
  },
  /** 因子组合模式专属 */
  factorModel: {
    symbols: [] as string[],
    extractMethod: 'pca' as 'pca' | 'efa',
    rotation: 'varimax' as 'varimax' | 'promax' | 'none',
    scoreMethod: 'variance_weighted' as 'variance_weighted' | 'equal' | 'ic_weighted',
    quantiles: 5,
    periods: [1, 5] as number[]
  },
  /** 正交化模式专属 */
  orthogonal: {
    targetFactor: '',
    controlFactors: [] as string[],
    symbols: [] as string[],
    method: 'ols' as 'ols' | 'gruca'
  },
  /** 实盘评估模式专属 */
  cost: {
    commission: 0.0003,
    slippage: 0.001,
    capital: 1000000,
    rebalanceFreq: 'monthly' as 'daily' | 'weekly' | 'monthly',
    forwardDays: 5,
    nPeers: 20
  }
})

// ── 分析路径进度（已完成的步骤）────────────────────────────────────────────

const _completedSteps = reactive<Set<ResearchModeKey>>(new Set())

// ── 最近使用的标的列表（下拉记忆）──────────────────────────────────────────

const _recentSymbols = reactive<string[]>(['000001.SZ', '600036.SH', '000858.SZ'])

// ── 工具函数 ─────────────────────────────────────────────────────────────────

function markStepComplete(mode: ResearchModeKey) {
  _completedSteps.add(mode)
}

function addRecentSymbol(symbol: string) {
  const trimmed = symbol.trim().toUpperCase()
  if (!trimmed) return
  const idx = _recentSymbols.indexOf(trimmed)
  if (idx > -1) _recentSymbols.splice(idx, 1)
  _recentSymbols.unshift(trimmed)
  if (_recentSymbols.length > 8) _recentSymbols.splice(8)
}

// ── 计算属性 ─────────────────────────────────────────────────────────────────

const periodLabel = computed(() => (_globalState.period === '1d' ? '日线' : '周线'))

const yearsLabel = computed(
  () => `≈ ${Math.round((_globalState.count / 250) * 10) / 10} 年历史（日线）`
)

// ── Composable 入口 ─────────────────────────────────────────────────────────

export function useGlobalParams() {
  return {
    state: _globalState,
    modeParams: _modeParams,
    completedSteps: _completedSteps,
    recentSymbols: _recentSymbols,
    periodLabel,
    yearsLabel,
    markStepComplete,
    addRecentSymbol
  }
}

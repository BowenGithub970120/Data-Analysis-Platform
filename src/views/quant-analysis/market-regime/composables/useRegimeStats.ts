/**
 * useRegimeStats
 * 负责市场环境统计与标签映射：
 * - regimeStats computed（从 regimeHistory 计算 counts）
 * - regimeLabel / regimeClass / regimeIcon / regimeTagType / regimeTimelineType
 * - formatMetric
 */

import { computed, type Ref } from 'vue'

type ElTagType = '' | 'success' | 'warning' | 'danger' | 'info' | 'primary'

/** 环境标签映射（与后端 MarketRegimeService.REGIME_PROFILES 对齐） */
function regimeLabel(regime: string): string {
  const map: Record<string, string> = {
    bull_trend: '趋势上涨',
    bear_trend: '趋势下跌',
    range_compression: '震荡',
    high_volatility: '高波动',
    transition: '过渡'
  }
  return map[regime] || regime || '未知'
}

/** 环境样式类名 */
function regimeClass(regime: string): string {
  const map: Record<string, string> = {
    bull_trend: 'is-up',
    bear_trend: 'is-down',
    range_compression: 'is-range',
    high_volatility: 'is-volatile',
    transition: 'is-range'
  }
  return map[regime] || ''
}

/** 环境图标 */
function regimeIcon(regime: string): string {
  const map: Record<string, string> = {
    bull_trend: 'ri-arrow-up-circle-fill',
    bear_trend: 'ri-arrow-down-circle-fill',
    range_compression: 'ri-swap-line',
    high_volatility: 'ri-typhoon-line',
    transition: 'ri-swap-line'
  }
  return map[regime] || 'ri-question-line'
}

/** ElTag 类型映射 */
function regimeTagType(regime: string): ElTagType {
  const map: Record<string, ElTagType> = {
    bull_trend: 'danger',
    bear_trend: 'success',
    range_compression: 'warning',
    high_volatility: '',
    transition: 'info'
  }
  return map[regime] || 'info'
}

/** Timeline 节点类型映射 */
function regimeTimelineType(regime: string): ElTagType {
  const map: Record<string, ElTagType> = {
    bull_trend: 'danger',
    bear_trend: 'success',
    range_compression: 'warning',
    high_volatility: 'primary',
    transition: 'info'
  }
  return map[regime] || 'info'
}

/** 格式化数值指标 */
function formatMetric(v: number): string {
  if (v == null) return '-'
  return v.toFixed(4)
}

export function useRegimeStats(regimeHistory: Ref<Record<string, unknown>[]>) {
  /** 环境出现次数统计 */
  const regimeStats = computed(() => {
    const counts: Record<string, number> = {}
    for (const item of regimeHistory.value) {
      const r = (item.regime as string) || 'unknown'
      counts[r] = (counts[r] || 0) + 1
    }
    return Object.entries(counts).map(([key, count]) => ({
      key,
      label: regimeLabel(key),
      count,
      class: regimeClass(key)
    }))
  })

  return {
    regimeStats,
    regimeLabel,
    regimeClass,
    regimeIcon,
    regimeTagType,
    regimeTimelineType,
    formatMetric
  }
}

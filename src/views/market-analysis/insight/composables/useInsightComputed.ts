/**
 * useInsightComputed
 * 行情洞察页：所有业务 computed — 薄编排层
 *
 * 职责：组合 useInsightCoreComputed / useInsightNarrative / useInsightDiagnosticComputed
 * 三个子模块，统一返回所有 computed refs。
 * 调用签名不变，index.vue 无需改动。
 */
import { computed, type ComputedRef } from 'vue'
import type { MarketInsightControls } from '@/api/market/market-insight'
import { useInsightCoreComputed } from './useInsightCoreComputed'
import { useInsightNarrative } from './useInsightNarrative'
import { useInsightDiagnosticComputed } from './useInsightDiagnosticComputed'

interface InsightComputedExternals {
  buildMonthRangeFromList: (values: string[]) => string[]
  calculateForecastHorizon: (selectedTargetMonth?: string | string[]) => number
}

export function useInsightComputed(externals: InsightComputedExternals) {
  const core = useInsightCoreComputed(externals)
  const narrative = useInsightNarrative({
    forecastDelta: core.forecastDelta,
    accuracyNarrative: core.accuracyNarrative,
    selectedModelBusinessLabel: core.selectedModelBusinessLabel,
    modelTrustSignal: core.modelTrustSignal
  })
  const diagnostic = useInsightDiagnosticComputed({
    currentControls: core.currentControls as ComputedRef<MarketInsightControls | null>
  })

  return {
    // ── Core ──
    ...core,
    // ── Narrative ──
    ...narrative,
    // ── Diagnostic ──
    ...diagnostic
  }
}

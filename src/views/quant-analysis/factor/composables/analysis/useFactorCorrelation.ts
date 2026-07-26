// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
// ── useFactorCorrelation.ts ─────────────────────────────────────────────
// 因子相关性分析 composable（从 useMultiFactor.ts 拆出）
// =============================================================================

import { ref, computed } from 'vue'
import { ElMessage } from '@/utils/element'
import { factorApi } from '@/api/quant/factor'
import type { FactorItem, MultiFactorInput, CorrelationResult } from '@/api/quant/factor'
import { useQuantFactorStore } from '@/store/modules/quant-factor'
import {
  correlationMatrixRef,
  renderCorrelationHeatmap,
  clearCorrelationChart
} from './useAlphaCharts'
import { multiResolvedSymbols, alphaResolvedSymbols, multiParams } from './useMultiFactor'
import { activeAsset } from '../core/useFactorState'

const factorStore = useQuantFactorStore()

// ── State ──────────────────────────────────────────────────────────────

export const correlationResult = ref<CorrelationResult | null>(null)
export const correlationSelectedFactorIds = ref<string[]>([])
export const correlationIcThreshold = ref(0.02)
export const correlationLoading = ref(false)

// ── Computed ───────────────────────────────────────────────────────────

export const correlationAvailableFactors = computed(() =>
  factorStore.factorLibrary.filter((factor) => factor.assetType === activeAsset.value)
)

export const correlationFilteredFactors = computed(() =>
  correlationAvailableFactors.value.filter(
    (factor) => Math.abs(Number(factor.icMean || 0)) >= correlationIcThreshold.value
  )
)

interface CorrelationPair {
  key: string
  factor1Id: string
  factor2Id: string
  factor1: string
  factor2: string
  correlation: number
}

export const highCorrelationPairs = computed<CorrelationPair[]>(() => {
  const matrix = correlationResult.value?.correlation_matrix
  if (!matrix || !matrix.length) return []
  const ids = correlationSelectedFactorIds.value
  const pairs: CorrelationPair[] = []
  for (let i = 0; i < matrix.length; i++) {
    for (let j = i + 1; j < matrix[i].length; j++) {
      const corr = matrix[i][j]
      if (Math.abs(corr) < 0.65) continue
      pairs.push({
        key: `${ids[i]}-${ids[j]}`,
        factor1Id: ids[i],
        factor2Id: ids[j],
        factor1: getCorrelationFactorName(ids[i]),
        factor2: getCorrelationFactorName(ids[j]),
        correlation: corr
      })
    }
  }
  return pairs.sort((a, b) => Math.abs(b.correlation) - Math.abs(a.correlation))
})

export const correlationSuggestedGroups = computed(() => {
  const ids = correlationSelectedFactorIds.value
  const matrix = correlationResult.value?.correlation_matrix
  if (!matrix || ids.length < 3 || matrix.length < 3) return []
  const groups: string[][] = []
  const visited = new Set<string>()

  ids.forEach((factorId, index) => {
    if (visited.has(factorId)) return
    const group = [factorId]
    visited.add(factorId)

    ids.forEach((otherId, otherIndex) => {
      if (otherIndex === index || visited.has(otherId)) return
      const maxGroupCorr = Math.max(
        ...group.map((memberId) => {
          const memberIndex = ids.indexOf(memberId)
          return Math.abs(matrix[memberIndex]?.[otherIndex] ?? 1)
        })
      )
      if (maxGroupCorr < 0.45) {
        group.push(otherId)
        visited.add(otherId)
      }
    })

    if (group.length > 1) groups.push(group)
  })

  return groups
})

function getCorrelationFactorName(id: string): string {
  return correlationAvailableFactors.value.find((f) => f.id === id)?.name || id
}

// ── Actions ────────────────────────────────────────────────────────────

function getErrorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback
}

export async function runCorrelation() {
  const ids = correlationSelectedFactorIds.value
  if (ids.length < 2) {
    ElMessage.warning('请至少选择 2 个因子进行相关性分析')
    return
  }

  correlationLoading.value = true
  correlationResult.value = null
  try {
    const factorInputs: MultiFactorInput[] = []
    for (const factorId of ids) {
      const factor = correlationAvailableFactors.value.find((f) => f.id === factorId)
      if (!factor) continue

      const icArr = Array.isArray(factor.icSeries) ? factor.icSeries : []
      if (icArr.length > 0) {
        const series = icArr
          .map((val: number, idx: number) => ({
            date: `t${idx}`,
            asset: factor.symbol || factor.name,
            factor: Number(val)
          }))
          .filter((item) => Number.isFinite(item.factor))

        if (series.length >= 2) {
          factorInputs.push({
            name: factorId,
            factorName: factor.name,
            symbol: factor.symbol,
            sourceType: 'library',
            factors: series as FactorItem[]
          })
        }
      }
    }

    if (factorInputs.length < 2) {
      const resolvedSymbols =
        multiResolvedSymbols.value.length >= 2
          ? multiResolvedSymbols.value
          : alphaResolvedSymbols.value.length >= 2
            ? alphaResolvedSymbols.value
            : ['000001.SZ', '600036.SH']

      for (const factorId of ids) {
        const factor = correlationAvailableFactors.value.find((f) => f.id === factorId)
        const factorName = factor?.name || factorId
        const response = await factorApi.getRealFactorSeries({
          symbols: resolvedSymbols,
          period: multiParams.period,
          count: multiParams.count,
          factor_name: factorName,
          source: '' // source will be resolved by backend
        })
        factorInputs.push({
          name: factorId,
          factorName,
          sourceType: 'library',
          factors: response.factors as FactorItem[]
        })
      }
    }

    if (factorInputs.length < 2) {
      ElMessage.warning('所选因子缺少可用于相关性计算的时间序列')
      return
    }

    const result = await factorApi.getCorrelation({
      factors: factorInputs,
      method: 'spearman'
    })

    correlationResult.value = result
    ElMessage.success(`相关性矩阵已刷新（样本 ${result.sample_size} 条）`)

    await import('vue').then(({ nextTick }) => nextTick())
    const labels = ids.map(getCorrelationFactorName)
    renderCorrelationHeatmap(result.correlation_matrix, labels)
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '因子相关性分析失败'))
  } finally {
    correlationLoading.value = false
  }
}

export function toggleCorrelationFactor(id: string) {
  const index = correlationSelectedFactorIds.value.indexOf(id)
  if (index === -1) {
    if (correlationSelectedFactorIds.value.length >= 8) {
      ElMessage.warning('最多选择 8 个因子进行矩阵分析')
      return
    }
    correlationSelectedFactorIds.value.push(id)
  } else {
    correlationSelectedFactorIds.value.splice(index, 1)
  }
}

export function clearCorrelation() {
  clearCorrelationChart()
  correlationResult.value = null
}

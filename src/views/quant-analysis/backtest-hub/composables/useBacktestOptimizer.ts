// @ts-nocheck
/**
 * useBacktestOptimizer
 * 职责：参数优化完整逻辑（行构建、预览、执行流式优化、结果分析、敏感度、鲁棒性）
 */
import { computed, ref, watch } from 'vue'
import { ElMessage } from '@/utils/element'
import { useQuantStrategyStore } from '@/store/modules/quant-strategy'
import { useQuantBacktestStore } from '@/store/modules/quant-backtest'
import { backtraderApi } from '@/api/quant/backtrader'
import type { ComputedRef, Ref } from 'vue'
import type {
  BacktestResult,
  AssetType,
  DataSource,
  StrategyParameterField,
  SharedBacktestParams
} from '@/types/quant-analysis'
import type { Trade } from '@/api/quant/backtrader'
import { formatPercent } from './useBacktestMetrics'

type OptimizerRow = {
  key: string
  label: string
  type: StrategyParameterField['type']
  enabled: boolean
  optimizable: boolean
  start?: number
  end?: number
  step?: number
  options?: StrategyParameterField['options']
  candidates: Array<string | number | boolean>
  candidateText: string
}

const createOptimizerRow = (field: StrategyParameterField): OptimizerRow => {
  const isNumeric = field.type === 'number' || field.type === 'integer'
  const defaultNumeric =
    typeof field.defaultValue === 'number' ? field.defaultValue : Number(field.defaultValue || 0)
  return {
    key: field.key,
    label: field.label,
    type: field.type,
    enabled: false,
    optimizable: field.type !== 'text',
    start: isNumeric ? Number(field.min ?? defaultNumeric) : undefined,
    end: isNumeric ? Number(field.max ?? defaultNumeric) : undefined,
    step: isNumeric ? Number(field.step ?? (field.type === 'integer' ? 1 : 0.1)) : undefined,
    options: field.options ? [...field.options] : undefined,
    candidates:
      field.type === 'boolean'
        ? [field.defaultValue as boolean]
        : field.type === 'select'
          ? [field.defaultValue]
          : [],
    candidateText: field.type === 'text' ? String(field.defaultValue ?? '') : ''
  }
}

const estimateRowCount = (row: OptimizerRow) => {
  if (!row.enabled) return 1
  if (row.type === 'number' || row.type === 'integer') {
    const start = Number(row.start),
      end = Number(row.end),
      step = Number(row.step || 1)
    if (
      !Number.isFinite(start) ||
      !Number.isFinite(end) ||
      !Number.isFinite(step) ||
      step <= 0 ||
      end < start
    )
      return 0
    return Math.floor((end - start) / step) + 1
  }
  if (row.type === 'select' || row.type === 'boolean') return row.candidates.length
  if (row.type === 'text') {
    return (
      row.candidateText
        .split(/[，,]/)
        .map((item) => item.trim())
        .filter(Boolean).length || 1
    )
  }
  return 1
}

const buildRowCandidates = (
  row: OptimizerRow,
  selectedStrategyParams: StrategyParameterField[]
): Array<string | number | boolean> => {
  if (!row.enabled) {
    const original = selectedStrategyParams.find((item) => item.key === row.key)
    return original ? [original.defaultValue] : []
  }
  if (row.type === 'number' || row.type === 'integer') {
    const start = Number(row.start),
      end = Number(row.end),
      step = Number(row.step || 1)
    if (
      !Number.isFinite(start) ||
      !Number.isFinite(end) ||
      !Number.isFinite(step) ||
      step <= 0 ||
      end < start
    )
      return []
    const values: number[] = []
    for (let current = start; current <= end + step / 1000; current += step) {
      values.push(row.type === 'integer' ? Math.round(current) : Number(current.toFixed(6)))
      if (values.length >= 20) break
    }
    return values
  }
  if (row.type === 'select' || row.type === 'boolean')
    return row.candidates.length ? row.candidates : []
  const texts = row.candidateText
    .split(/[，,]/)
    .map((item) => item.trim())
    .filter(Boolean)
  return texts.length ? texts : []
}

export function useBacktestOptimizer(
  selectedStrategy: ComputedRef<{
    id?: string
    name?: string
    code?: string
    params?: StrategyParameterField[]
    advancedConfig?: { useMultiTimeframe?: boolean; referencePeriod?: string }
  } | null>,
  selectedStrategyId: ComputedRef<string>,
  activeAsset: ComputedRef<AssetType>,
  sharedBacktestParams: ComputedRef<SharedBacktestParams>,
  localDataSource: Ref<DataSource>,
  latestBacktestResult: ComputedRef<BacktestResult | null>,
  backtestConfigSnapshot: Ref<{
    params: Record<string, unknown>
    selectedSymbols: string[]
    dataSource: string
    strategyId: string
  } | null>,
  focusResult: (row: BacktestResult) => void
) {
  const optimizationObjective = ref<
    'sharpe_ratio' | 'total_return' | 'max_drawdown' | 'calmar_ratio'
  >('sharpe_ratio')
  const optimizationRunning = ref(false)
  const optimizationSortBy = ref<'totalReturn' | 'annualReturn' | 'sharpeRatio' | 'maxDrawdown'>(
    'totalReturn'
  )
  const optimizationResults = ref<
    Array<
      BacktestResult & {
        paramsSnapshot: Record<string, string | number | boolean>
        trades?: Trade[]
        summary?: Record<string, unknown>
      }
    >
  >([])
  const optimizationAppliedParams = ref<Record<string, string | number | boolean> | null>(null)
  const optimizationFailures = ref<Array<{ params: Record<string, unknown>; error: string }>>([])
  const optimizationMeta = ref({
    rawCombinations: 0,
    filteredCombinations: 0,
    filteredOut: 0,
    failed: 0,
    executionMode: 'serial',
    maxWorkers: 1
  })
  const optimizerProgress = ref({ current: 0, total: 0 })
  const optimizationExecutionMode = ref<'auto' | 'serial' | 'process_pool'>('auto')
  const optimizationMaxWorkers = ref(2)
  const optimizerRows = ref<OptimizerRow[]>([])
  const optimizerPreview = ref<
    Array<{ index: number; summary: string; values: Record<string, string | number | boolean> }>
  >([])
  const optimizerPreviewLimit = 20
  const optimizerExecutionLimit = 50

  // computed
  const optimizationSortedRows = computed(() => {
    const list = [...optimizationResults.value]
    const sortBy = optimizationSortBy.value
    return list.sort((a, b) => {
      if (sortBy === 'maxDrawdown') return a.maxDrawdown - b.maxDrawdown
      return Number(b[sortBy] ?? 0) - Number(a[sortBy] ?? 0)
    })
  })

  const optimizerStatsSummary = computed(() => ({
    raw: optimizationMeta.value.rawCombinations || optimizerCombinationCount.value,
    filtered: optimizationMeta.value.filteredCombinations || optimizerCombinationCount.value,
    filteredOut: optimizationMeta.value.filteredOut,
    failed: optimizationMeta.value.failed,
    mode: optimizationMeta.value.executionMode,
    maxWorkers: optimizationMeta.value.maxWorkers
  }))

  const optimizerEnabledCount = computed(
    () => optimizerRows.value.filter((row) => row.enabled && row.optimizable).length
  )

  const optimizationObjectiveLabel = computed(() => {
    switch (optimizationObjective.value) {
      case 'total_return':
        return '总收益'
      case 'max_drawdown':
        return '最大回撤'
      case 'calmar_ratio':
        return '卡玛比率'
      default:
        return '夏普比率'
    }
  })

  const optimizerProgressPercent = computed(() => {
    const total = optimizerProgress.value.total || 0
    if (!total) return 0
    return Math.min(100, Math.round((optimizerProgress.value.current / total) * 100))
  })

  const optimizerCombinationCount = computed(() => {
    if (!optimizerRows.value.length) return 0
    return optimizerRows.value.reduce((total, row) => {
      const count = estimateRowCount(row)
      if (!count) return 0
      return total * count
    }, 1)
  })

  const bestOptimizationResult = computed(() => optimizationSortedRows.value[0] || null)

  const bestObjectiveDisplay = computed(() => {
    const best = bestOptimizationResult.value
    if (!best) return '-'
    switch (optimizationObjective.value) {
      case 'total_return':
        return formatPercent(best.totalReturn)
      case 'max_drawdown':
        return formatPercent(best.maxDrawdown)
      case 'calmar_ratio': {
        const annual = Number(best.annualReturn || 0)
        const drawdown = Number(best.maxDrawdown || 0)
        return drawdown > 0 ? (annual / drawdown).toFixed(2) : '∞'
      }
      default:
        return best.sharpeRatio.toFixed(2)
    }
  })

  const bestParamEntries = computed(() => {
    if (!bestOptimizationResult.value?.paramsSnapshot) return []
    return Object.entries(bestOptimizationResult.value.paramsSnapshot).map(([key, value]) => ({
      key,
      label: optimizerRows.value.find((item) => item.key === key)?.label || key,
      value: String(value)
    }))
  })

  const optimizationScatterData = computed(() =>
    optimizationSortedRows.value.map((r, index) => ({
      name:
        Object.entries(r.paramsSnapshot || {})
          .map(([k, v]) => `${k}=${v}`)
          .join(',') || `参数组合 ${index + 1}`,
      value: [r.maxDrawdown * 100, r.totalReturn * 100, r.sharpeRatio] as [number, number, number]
    }))
  )

  const optimizationSensitivity = computed(() => {
    const list = optimizationSortedRows.value
    if (list.length < 2) return []
    const normalizeScore = (value: number, max: number) =>
      max > 0 ? Math.min(100, Number(((value / max) * 100).toFixed(1))) : 0
    const items = optimizerRows.value
      .map((row) => {
        const values = list
          .map((result) => result.paramsSnapshot?.[row.key])
          .filter((v) => v !== undefined)
        const distinctValues = [...new Set(values.map((v) => String(v)))]
        if (distinctValues.length < 2) return null
        const grouped = distinctValues.map((valueText) => {
          const matches = list.filter(
            (result) => String(result.paramsSnapshot?.[row.key]) === valueText
          )
          return {
            valueText,
            avgReturn: matches.reduce((sum, item) => sum + item.totalReturn, 0) / matches.length,
            avgDrawdown: matches.reduce((sum, item) => sum + item.maxDrawdown, 0) / matches.length,
            avgSharpe: matches.reduce((sum, item) => sum + item.sharpeRatio, 0) / matches.length
          }
        })
        const returnRange =
          Math.max(...grouped.map((item) => item.avgReturn)) -
          Math.min(...grouped.map((item) => item.avgReturn))
        const drawdownRange =
          Math.max(...grouped.map((item) => item.avgDrawdown)) -
          Math.min(...grouped.map((item) => item.avgDrawdown))
        const sharpeRange =
          Math.max(...grouped.map((item) => item.avgSharpe)) -
          Math.min(...grouped.map((item) => item.avgSharpe))
        return {
          key: row.key,
          label: row.label,
          distinctCount: distinctValues.length,
          returnRange,
          drawdownRange,
          sharpeRange,
          score: returnRange * 100 + drawdownRange * 80 + sharpeRange * 20
        }
      })
      .filter(Boolean) as Array<{
      key: string
      label: string
      distinctCount: number
      returnRange: number
      drawdownRange: number
      sharpeRange: number
      score: number
    }>

    const maxReturn = Math.max(...items.map((item) => item.returnRange * 100), 0)
    const maxDrawdown = Math.max(...items.map((item) => item.drawdownRange * 100), 0)
    const maxSharpe = Math.max(...items.map((item) => item.sharpeRange), 0)
    return items
      .sort((a, b) => b.score - a.score)
      .map((item) => ({
        key: item.key,
        label: item.label,
        distinctCount: item.distinctCount,
        score: item.score,
        returnImpact: normalizeScore(item.returnRange * 100, maxReturn),
        drawdownImpact: normalizeScore(item.drawdownRange * 100, maxDrawdown),
        sharpeImpact: normalizeScore(item.sharpeRange, maxSharpe)
      }))
  })

  const optimizationTopFiveAverage = computed(() => {
    const top = optimizationSortedRows.value.slice(0, 5)
    if (!top.length) return 0
    return top.reduce((sum, item) => sum + item.totalReturn, 0) / top.length
  })

  const optimizationRobustnessScore = computed(() => {
    if (!optimizationSortedRows.value.length) return '0.00'
    const best = optimizationSortedRows.value[0]
    const avgTop = optimizationTopFiveAverage.value
    const gapPenalty = Math.abs((best.totalReturn || 0) - avgTop)
    const score = Math.max(0, 100 - gapPenalty * 200 - Math.abs(best.maxDrawdown || 0) * 100)
    return score.toFixed(2)
  })

  const getOptimizationRowRobustness = (row: BacktestResult) => {
    const value = Math.max(
      0,
      100 -
        Math.abs(row.maxDrawdown || 0) * 100 -
        Math.max(0, 0.2 - Number(row.sharpeRatio || 0)) * 50
    )
    return value.toFixed(1)
  }

  const optimizationDriverTags = computed(() => {
    const best = bestOptimizationResult.value
    if (!best) return []
    const tags: Array<{ label: string; icon: string; tone: string }> = []
    if (best.totalReturn >= 0.2)
      tags.push({ label: '高收益驱动', icon: 'ri-rocket-line', tone: 'is-positive' })
    else if (best.totalReturn > 0)
      tags.push({ label: '正收益区间', icon: 'ri-trending-up-line', tone: 'is-neutral' })
    else tags.push({ label: '收益承压', icon: 'ri-arrow-right-up-line', tone: 'is-risk' })
    if (best.maxDrawdown <= 0.15)
      tags.push({ label: '低回撤防守', icon: 'ri-shield-star-line', tone: 'is-positive' })
    else if (best.maxDrawdown <= 0.25)
      tags.push({ label: '回撤可控', icon: 'ri-shield-check-line', tone: 'is-neutral' })
    else tags.push({ label: '回撤敏感', icon: 'ri-alarm-warning-line', tone: 'is-risk' })
    if (best.sharpeRatio >= 1.5)
      tags.push({ label: '高质量夏普', icon: 'ri-medal-line', tone: 'is-positive' })
    else if (best.sharpeRatio >= 1)
      tags.push({ label: '效率稳定', icon: 'ri-flashlight-line', tone: 'is-neutral' })
    else tags.push({ label: '效率待提升', icon: 'ri-dashboard-line', tone: 'is-risk' })
    const leader = optimizationSensitivity.value[0]
    if (leader)
      tags.push({ label: `主导：${leader.label}`, icon: 'ri-key-line', tone: 'is-neutral' })
    return tags
  })

  const bestOptimizationNarrative = computed(() => {
    const best = bestOptimizationResult.value
    if (!best) return '暂无可解释的优化结果。'
    const leader = optimizationSensitivity.value[0]
    const topParams = bestParamEntries.value
      .slice(0, 3)
      .map((item) => `${item.label}=${item.value}`)
      .join('，')
    const returnText = formatPercent(best.totalReturn)
    const drawdownText = formatPercent(best.maxDrawdown)
    const sharpeText = best.sharpeRatio.toFixed(2)
    if (leader) {
      return `当前最优组合以 ${topParams} 为核心，录得 ${returnText} 的总收益、${drawdownText} 的最大回撤和 ${sharpeText} 的夏普比率。从敏感度看，${leader.label} 是当前区间内影响结果最强的主导参数，建议优先围绕该参数做更细粒度扫描。`
    }
    return `当前最优组合以 ${topParams} 为核心，录得 ${returnText} 的总收益、${drawdownText} 的最大回撤和 ${sharpeText} 的夏普比率，可作为下一轮精细优化的基准点。`
  })

  const optimizerTypeLabel = (type: StrategyParameterField['type']) => {
    switch (type) {
      case 'number':
        return '数值'
      case 'integer':
        return '整数'
      case 'select':
        return '枚举'
      case 'boolean':
        return '布尔'
      case 'text':
        return '文本'
      default:
        return '参数'
    }
  }

  // ── 同步优化行 ────────────────────────────────────────────────
  const syncOptimizerRows = () => {
    const params = Array.isArray(selectedStrategy.value?.params)
      ? selectedStrategy.value.params
      : []
    optimizerRows.value = params.map(createOptimizerRow)
    optimizerPreview.value = []
  }

  // 当策略切换时同步
  watch(
    () => selectedStrategy.value?.id,
    () => {
      syncOptimizerRows()
    },
    { immediate: true }
  )

  const resetOptimizerRows = () => {
    syncOptimizerRows()
    optimizationResults.value = []
    optimizationFailures.value = []
    optimizationMeta.value = {
      rawCombinations: 0,
      filteredCombinations: 0,
      filteredOut: 0,
      failed: 0,
      executionMode: 'serial',
      maxWorkers: 1
    }
    optimizerProgress.value = { current: 0, total: 0 }
  }

  const buildOptimizerPreview = () => {
    const activeRows = optimizerRows.value.filter((row) => estimateRowCount(row) > 0)
    if (!activeRows.length) return []
    const params = Array.isArray(selectedStrategy.value?.params)
      ? selectedStrategy.value.params
      : []
    const candidateGroups = activeRows.map((row) => ({
      key: row.key,
      label: row.label,
      values: buildRowCandidates(row, params)
    }))
    const combos: Array<Record<string, string | number | boolean>> = []
    const walk = (index: number, current: Record<string, string | number | boolean>) => {
      if (combos.length >= optimizerPreviewLimit) return
      if (index >= candidateGroups.length) {
        combos.push({ ...current })
        return
      }
      const group = candidateGroups[index]
      group.values.forEach((value) => {
        if (combos.length >= optimizerPreviewLimit) return
        current[group.key] = value
        walk(index + 1, current)
      })
    }
    walk(0, {})
    return combos.map((values, index) => ({
      index: index + 1,
      values,
      summary: Object.entries(values)
        .map(([key, value]) => `${key}=${value}`)
        .join('，')
    }))
  }

  const runOptimizationPreview = () => {
    optimizerPreview.value = buildOptimizerPreview()
    if (!optimizerPreview.value.length) {
      ElMessage.warning('当前参数范围无法生成有效组合，请检查起止值或候选值')
      return
    }
    ElMessage.success(`已生成 ${optimizerPreview.value.length} 组参数预览`)
  }

  const runOptimization = async () => {
    const preview = buildOptimizerPreview()
    if (!preview.length) {
      ElMessage.warning('请先生成有效的参数组合')
      return
    }
    if (!latestBacktestResult.value?.stockCode) {
      ElMessage.warning('请先执行一次回测，以便继承当前标的执行优化')
      return
    }

    const paramGrid = preview.reduce(
      (acc, item) => {
        Object.entries(item.values).forEach(([key, value]) => {
          if (!acc[key]) acc[key] = []
          if (!acc[key].some((existing) => String(existing) === String(value))) acc[key].push(value)
        })
        return acc
      },
      {} as Record<string, Array<string | number | boolean>>
    )

    optimizationRunning.value = true
    optimizationResults.value = []
    optimizationFailures.value = []
    optimizationMeta.value = {
      rawCombinations: preview.length,
      filteredCombinations: preview.length,
      filteredOut: 0,
      failed: 0,
      executionMode: optimizationExecutionMode.value,
      maxWorkers: optimizationMaxWorkers.value
    }
    optimizerProgress.value = { current: 0, total: preview.length }

    try {
      const payload = {
        base_request: {
          symbol: latestBacktestResult.value.stockCode,
          strategy: selectedStrategyId.value,
          strategy_code: selectedStrategy.value?.code?.trim() || undefined,
          start_date: sharedBacktestParams.value.startDate,
          end_date: sharedBacktestParams.value.endDate,
          initial_capital: sharedBacktestParams.value.initialCapital,
          commission: sharedBacktestParams.value.commission,
          commission_template: sharedBacktestParams.value.commissionTemplate,
          stamp_duty: sharedBacktestParams.value.stampDuty,
          min_commission: sharedBacktestParams.value.minCommission,
          futures_fee_mode: sharedBacktestParams.value.futuresFeeMode,
          futures_fee_per_lot: sharedBacktestParams.value.futuresFeePerLot,
          period: sharedBacktestParams.value.period,
          data_source: localDataSource.value,
          asset_type: activeAsset.value,
          use_multi_timeframe: !!selectedStrategy.value?.advancedConfig?.useMultiTimeframe,
          reference_period: selectedStrategy.value?.advancedConfig?.useMultiTimeframe
            ? selectedStrategy.value?.advancedConfig?.referencePeriod || '1d'
            : undefined,
          params: (backtestConfigSnapshot.value?.params || {}) as Record<
            string,
            string | number | boolean
          >
        },
        param_grid: paramGrid as Record<string, (string | number | boolean)[]>,
        objective: optimizationObjective.value,
        top_k: Math.min(preview.length, optimizerExecutionLimit),
        execution: {
          mode: optimizationExecutionMode.value,
          max_workers: optimizationMaxWorkers.value,
          early_stop: false
        }
      }

      await new Promise<void>((resolve, reject) => {
        backtraderApi
          .optimizeBacktestStream(payload, {
            onMessage: (event) => {
              const tested = Number(event.payload?.tested || event.index || 0)
              const total = Number(event.payload?.total || event.total || preview.length)
              const failed = Number(event.payload?.failed || 0)
              optimizerProgress.value = { current: tested, total: total || preview.length }
              optimizationMeta.value = {
                ...optimizationMeta.value,
                rawCombinations: Number(
                  event.payload?.raw_combinations ||
                    optimizationMeta.value.rawCombinations ||
                    preview.length
                ),
                filteredCombinations:
                  total || optimizationMeta.value.filteredCombinations || preview.length,
                failed,
                executionMode: optimizationExecutionMode.value,
                maxWorkers: optimizationMaxWorkers.value
              }
            },
            onResult: (response) => {
              const items = Array.isArray(response.items) ? response.items : []
              optimizationFailures.value = Array.isArray(response.failures) ? response.failures : []
              optimizationMeta.value = {
                rawCombinations: Number(response.raw_combinations || preview.length),
                filteredCombinations: Number(response.filtered_combinations || items.length),
                filteredOut: Number(response.filtered_out || 0),
                failed: Number(response.failed || optimizationFailures.value.length),
                executionMode: String(response.execution?.mode || 'serial'),
                maxWorkers: Number(response.execution?.max_workers || 1)
              }
              optimizerProgress.value = {
                current: Number(response.tested || items.length),
                total: Number(response.filtered_combinations || preview.length)
              }
              optimizationResults.value = items.map((item, index) => ({
                id: `opt_${Date.now()}_${index}`,
                strategyName: selectedStrategy.value?.name || selectedStrategyId.value,
                strategyType: selectedStrategyId.value,
                assetType: activeAsset.value,
                stockCode: latestBacktestResult.value?.stockCode || '-',
                stockName:
                  latestBacktestResult.value?.stockName ||
                  latestBacktestResult.value?.stockCode ||
                  '-',
                startDate: sharedBacktestParams.value.startDate,
                endDate: sharedBacktestParams.value.endDate,
                totalReturn: Number(item.result?.summary?.total_return || 0),
                annualReturn: Number(item.result?.summary?.annual_return || 0),
                maxDrawdown: Number(item.result?.summary?.max_drawdown || 0),
                sharpeRatio: Number(item.result?.summary?.sharpe_ratio || 0),
                winRate: Number(item.result?.summary?.win_rate || 0),
                profitLossRatio: Number(item.result?.summary?.profit_loss_ratio || 0),
                calmarRatio: 0,
                returns: Array.isArray(item.result?.equity_curve)
                  ? (item.result.equity_curve as Array<{ value?: number }>).map((entry, i, arr) => {
                      if (i === 0) return 0
                      const prev = arr[i - 1]?.value ?? 0
                      const curr = entry?.value ?? 0
                      return prev ? (curr - prev) / prev : 0
                    })
                  : [],
                equityCurve: Array.isArray(item.result?.equity_curve)
                  ? (item.result.equity_curve as Array<{ value?: number }>).map(
                      (entry) => entry.value ?? 0
                    )
                  : [],
                timestamps: Array.isArray(item.result?.equity_curve)
                  ? (item.result.equity_curve as Array<{ date?: string }>).map(
                      (entry) => entry.date ?? ''
                    )
                  : [],
                createdAt: new Date().toISOString(),
                paramsSnapshot: item.params,
                trades: Array.isArray(item.result?.trades) ? item.result.trades : [],
                summary: item.summary
              }))
              ElMessage.success(
                `参数优化完成，共执行 ${optimizerProgress.value.current} 组，返回 ${optimizationResults.value.length} 组结果`
              )
            },
            onError: (streamError) => {
              reject(streamError)
            },
            onDone: () => {
              resolve()
            }
          })
          .catch(reject)
      })
    } catch (error: unknown) {
      ElMessage.error((error as { message?: string })?.message || '参数优化执行失败')
    } finally {
      optimizationRunning.value = false
    }
  }

  const applyOptimizationResult = (
    row: BacktestResult & {
      paramsSnapshot?: Record<string, string | number | boolean>
      trades?: Trade[]
    }
  ) => {
    focusResult(row)
    if (row.paramsSnapshot) {
      optimizationAppliedParams.value = { ...row.paramsSnapshot }
      backtestConfigSnapshot.value = {
        params: { ...(backtestConfigSnapshot.value?.params || {}), ...row.paramsSnapshot },
        selectedSymbols: row.stockCode
          ? [row.stockCode]
          : [...(backtestConfigSnapshot.value?.selectedSymbols || [])],
        dataSource: backtestConfigSnapshot.value?.dataSource || localDataSource.value,
        strategyId: selectedStrategyId.value
      }
    }
    const linkedStrategyId = row.strategyId || selectedStrategyId.value
    if (linkedStrategyId) {
      const strategyStore = useQuantStrategyStore()
      const backtestStore = useQuantBacktestStore()
      strategyStore.updateStrategyLifecycle(linkedStrategyId, {
        latestBacktestId: row.id,
        latestBacktestScore: backtestStore.evaluateBacktestResult(row).score,
        latestEvaluation: row.evaluationStatus,
        passReason: row.evaluationStatus === 'pass' ? row.evaluationSummary : undefined,
        failReason: row.evaluationStatus === 'fail' ? row.evaluationSummary : undefined
      })
    }
    ElMessage.success('已回填该组最优参数，可直接在执行配置区继续回测')
  }

  const exportOptimizationResults = () => {
    if (!optimizationSortedRows.value.length) return
    const headers = ['参数组合', '总收益', '年化收益', '最大回撤', '夏普比率', '胜率']
    const rows = optimizationSortedRows.value.map((row) => [
      Object.entries(row.paramsSnapshot || {})
        .map(([k, v]) => `${k}=${v}`)
        .join('；'),
      formatPercent(row.totalReturn),
      formatPercent(row.annualReturn),
      formatPercent(row.maxDrawdown),
      row.sharpeRatio.toFixed(2),
      `${(row.winRate * 100).toFixed(1)}%`
    ])
    const csv = [headers, ...rows]
      .map((row) => row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(','))
      .join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `optimization_results_${Date.now()}.csv`
    link.click()
    URL.revokeObjectURL(url)
    ElMessage.success('优化结果已导出')
  }

  return {
    optimizationObjective,
    optimizationRunning,
    optimizationSortBy,
    optimizationResults,
    optimizationAppliedParams,
    optimizationFailures,
    optimizationMeta,
    optimizerProgress,
    optimizationExecutionMode,
    optimizationMaxWorkers,
    optimizerRows,
    optimizerPreview,
    // computed
    optimizationSortedRows,
    optimizationTopFiveAverage,
    optimizerStatsSummary,
    optimizerEnabledCount,
    optimizationObjectiveLabel,
    optimizerProgressPercent,
    optimizerCombinationCount,
    bestOptimizationResult,
    bestObjectiveDisplay,
    bestParamEntries,
    optimizationScatterData,
    optimizationSensitivity,
    optimizationRobustnessScore,
    getOptimizationRowRobustness,
    optimizationDriverTags,
    bestOptimizationNarrative,
    // 方法
    optimizerTypeLabel,
    estimateRowCount,
    optimizerExecutionLimit,
    syncOptimizerRows,
    resetOptimizerRows,
    runOptimizationPreview,
    runOptimization,
    applyOptimizationResult,
    exportOptimizationResults
  }
}

/** 导出返回类型供 provide/inject 使用 */
export type UseBacktestOptimizerReturn = ReturnType<typeof useBacktestOptimizer>


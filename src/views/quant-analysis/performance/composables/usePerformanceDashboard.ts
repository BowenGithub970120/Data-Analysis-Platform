/**
 * usePerformanceDashboard — 绩效分析 composable
 *
 * 封装所有绩效分析 API 调用：
 * - 绩效摘要（getPerformanceSummary）
 * - 多回测对比（compareBacktests）
 * - 策略归因分析
 *
 * 注：因子表现（原 getFactorPerformance）已收敛至「因子研究」菜单，
 *     对应后端 /performance/factors 从未实现，故此处不再提供。
 *
 * 使用 @/api/quant/performance 的 performanceApi 客户端，
 * 将 snake_case API 响应映射为本地 camelCase 类型。
 */
import { computed, ref } from 'vue'
import { performanceApi } from '@/api/quant/performance'
import { API_PREFIX } from '@/config/app.config'
import { normalizeCompareEnvelope } from '../utils/compareEnvelope'
import type {
  PerformanceSummary,
  ComparisonItem,
  AttributionResult,
  AttributionRequest
} from '../types'

export function usePerformanceDashboard() {
  /** 绩效摘要 */
  const summary = ref<PerformanceSummary | null>(null)
  /** 回测对比列表 */
  const comparisons = ref<ComparisonItem[]>([])
  /** 归因分析结果 */
  const attribution = ref<AttributionResult | null>(null)
  /** 加载状态 */
  const loading = ref(false)
  /** 错误信息 */
  const error = ref<string | null>(null)
  /** 最近一次对比请求的 ID 列表（V0.2：用于显示未命中量与重试） */
  const requestedIds = ref<string[]>([])
  /** V0.3 / D5：后端回吐的具体未命中 ID（不再靠「请求数 - 命中数」猜） */
  const missingIds = ref<string[]>([])
  /** 优先用后端真实 missing；后端未回吐时回退到差值（V0.2 兼容） */
  const unmatchedCount = computed(() => {
    if (error.value) return 0
    if (missingIds.value.length) return missingIds.value.length
    return Math.max(0, requestedIds.value.length - comparisons.value.length)
  })

  /** 获取绩效摘要（按回测 ID） */
  async function fetchSummary(backtestId: string): Promise<void> {
    if (!backtestId) {
      error.value = '缺少 backtestId'
      return
    }
    loading.value = true
    error.value = null
    try {
      const data = await performanceApi.getPerformanceSummary(backtestId)
      summary.value = {
        totalReturn: data.total_return,
        annualReturn: data.annual_return,
        sharpeRatio: data.sharpe_ratio,
        maxDrawdown: data.max_drawdown,
        winRate: data.win_rate,
        profitLossRatio: data.profit_loss_ratio,
        totalTrades: data.total_trades
      }
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : '获取绩效摘要失败'
      summary.value = null
    } finally {
      loading.value = false
    }
  }

  /** 多回测对比 */
  async function fetchCompare(backtestIds: string[]): Promise<void> {
    if (!backtestIds.length) {
      error.value = '未选择回测任务'
      return
    }
    requestedIds.value = [...backtestIds]
    missingIds.value = []
    loading.value = true
    error.value = null
    try {
      const envelope = normalizeCompareEnvelope(
        await performanceApi.compareBacktestsRaw(backtestIds)
      )
      missingIds.value = envelope.missing
      comparisons.value = envelope.data.map((item) => ({
        id: item.id,
        name: item.name,
        strategyName: item.strategy_name,
        symbol: item.symbol,
        startDate: item.start_date,
        endDate: item.end_date,
        metrics: {
          totalReturn: item.metrics.total_return,
          annualReturn: item.metrics.annual_return,
          sharpeRatio: item.metrics.sharpe_ratio,
          maxDrawdown: item.metrics.max_drawdown,
          winRate: item.metrics.win_rate,
          profitLossRatio: item.metrics.profit_loss_ratio,
          totalTrades: item.metrics.total_trades
        },
        equityCurve: item.equity_curve
      }))
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : '回测对比失败'
      comparisons.value = []
      missingIds.value = []
    } finally {
      loading.value = false
    }
  }

  /** 策略归因分析 */
  async function fetchAttribution(strategyId: string, backtestId: string): Promise<void> {
    loading.value = true
    error.value = null
    try {
      const payload: AttributionRequest = { strategyId, backtestId }
      const response = await fetch(`${API_PREFIX.PERFORMANCE}/attribution`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      })
      const json = await response.json()
      if (json.code !== 0) {
        throw new Error(json.message || '归因分析失败')
      }
      attribution.value = json.data
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : '归因分析失败'
    } finally {
      loading.value = false
    }
  }

  return {
    summary,
    comparisons,
    attribution,
    loading,
    error,
    requestedIds,
    missingIds,
    unmatchedCount,
    fetchSummary,
    fetchCompare,
    fetchAttribution
  }
}

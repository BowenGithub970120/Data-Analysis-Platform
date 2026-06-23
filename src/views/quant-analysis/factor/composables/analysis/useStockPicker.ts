// ── useStockPicker.ts ──────────────────────────────────────────────────
// 选股输出 composable：Top/Bottom N 股票排名
// 从 useSingleFactor 拆出，职责单一
// =============================================================================

import { ref } from 'vue'
import { factorApi, type SingleFactorResult } from '@/api/quant/factor'
import { useQuantDataSource } from '@/composables/useQuantDataSource'
import type { StockPickRow } from '../../types/factor'

const { activeDataSource } = useQuantDataSource()

// ── State ──────────────────────────────────────────────────────────────

/** 选股输出（Top/Bottom N） */
export const stockPicks = ref<StockPickRow[]>([])
/** 选股输出加载状态 */
export const stockPicksLoading = ref(false)

// ── Actions ────────────────────────────────────────────────────────────

/**
 * 加载选股输出：调用 factorApi.calcScore() 获取 Top/Bottom N 股票
 * 如果 peerSymbols 为空（单标的模式），则尝试用 n_peers 构建截面
 */
export async function loadStockPicks(
  result: SingleFactorResult,
  opts: { factorName: string; period: string; count: number }
) {
  stockPicksLoading.value = true
  try {
    if (result.n_peers > 0 && result.peer_symbols?.length > 0) {
      const scoreResult = await factorApi.calcScore({
        symbols: result.peer_symbols,
        factor_name: opts.factorName,
        period: opts.period,
        count: opts.count,
        score_method: 'ic_weighted',
        source: activeDataSource.value
      })

      if (scoreResult?.score_rank?.length) {
        const ranks = scoreResult.score_rank
        stockPicks.value = [
          ...ranks.slice(0, 5).map((r) => ({
            symbol: r.symbol,
            score: r.score,
            rank: r.rank,
            group: 'top' as const
          })),
          ...ranks
            .slice(-5)
            .reverse()
            .map((r) => ({
              symbol: r.symbol,
              score: r.score,
              rank: r.rank,
              group: 'bottom' as const
            }))
        ]
        return
      }
    }

    // Fallback：无评分数据时，从分层收益构建简单选股输出
    const ts = result.tear_sheet
    if (ts?.returns_analysis?.quantile_returns) {
      const qr = ts.returns_analysis.quantile_returns
      const firstPeriod = Object.keys(qr)[0]
      if (firstPeriod && qr[firstPeriod]) {
        const quantileData = qr[firstPeriod]
        const keys = Object.keys(quantileData)
        stockPicks.value = keys.slice(0, 5).map((k, i) => ({
          symbol: `Q${i + 1}`,
          score: Number(quantileData[k]) || 0,
          rank: i + 1,
          group: (i === 0 ? 'top' : i === keys.length - 1 ? 'bottom' : 'middle') as
            | 'top'
            | 'bottom'
            | 'middle'
        }))
      }
    }
  } catch (error: unknown) {
    console.error('[useStockPicker->keys] error:', error)
    stockPicks.value = []
  } finally {
    stockPicksLoading.value = false
  }
}

/** 清空选股数据 */
export function clearStockPicks() {
  stockPicks.value = []
  stockPicksLoading.value = false
}

// ── Composable 入口 ────────────────────────────────────────────────────

export function useStockPicker() {
  return {
    stockPicks,
    stockPicksLoading,
    loadStockPicks,
    clearStockPicks
  }
}

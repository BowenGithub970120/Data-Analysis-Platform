/**
 * useRegimeDetection
 * 负责市场环境检测的核心状态与操作：
 * - symbol / startDate / endDate / analyzing
 * - currentRegime / regimeHistory
 * - runAnalysis / detectCurrent / loadHistory
 * - SYMBOL_SUGGESTIONS + querySymbolSuggestions + onSymbolSelect
 */

import { ref, onMounted } from 'vue'
import { nextTick } from 'vue'
import * as regimeApi from '@/api/quant/regime'
import { useRegimeRadar } from './useRegimeRadar'

/** 常用标的列表 */
const SYMBOL_SUGGESTIONS = [
  '000001.SZ',
  '000002.SZ',
  '000063.SZ',
  '000333.SZ',
  '000651.SZ',
  '000858.SZ',
  '002415.SZ',
  '002714.SZ',
  '003816.SZ',
  '600000.SH',
  '600036.SH',
  '600104.SH',
  '600276.SH',
  '600309.SH',
  '600519.SH',
  '600585.SH',
  '600690.SH',
  '600887.SH',
  '600900.SH',
  '601012.SH',
  '601166.SH',
  '601318.SH',
  '601398.SH',
  '601888.SH',
  '601899.SH',
  '603259.SH',
  '603288.SH',
  'BTC/USDT',
  'ETH/USDT',
  'SOL/USDT',
  'BNB/USDT'
]

export function useRegimeDetection() {
  const symbol = ref('000001.SZ')
  const startDate = ref('')
  const endDate = ref('')
  const analyzing = ref(false)
  const currentRegime = ref<Record<string, unknown> | null>(null)
  const regimeHistory = ref<Record<string, unknown>[]>([])

  const { radarChartRef, radarData, radarIsFallback, buildRadarFromRegime, renderRadarChart } =
    useRegimeRadar()

  /** 标的自动完成查询 */
  function querySymbolSuggestions(queryString: string, cb: (results: { value: string }[]) => void) {
    const results = queryString
      ? SYMBOL_SUGGESTIONS.filter((s) => s.toLowerCase().includes(queryString.toLowerCase()))
      : SYMBOL_SUGGESTIONS.slice(0, 10)
    cb(results.map((s) => ({ value: s })))
  }

  /** 标的选择回调 */
  function onSymbolSelect(item: Record<string, unknown>) {
    symbol.value = String(item.value ?? '')
  }

  /** 运行完整分析 */
  async function runAnalysis() {
    if (!symbol.value) return
    analyzing.value = true
    try {
      const result = await regimeApi.analyzeRegime({
        symbol: symbol.value,
        start_date: startDate.value || '2024-01-01',
        end_date: endDate.value || new Date().toISOString().split('T')[0]
      })
      currentRegime.value = result as Record<string, unknown>
      radarData.value = buildRadarFromRegime(result as Record<string, unknown>)
      await nextTick()
      renderRadarChart()
      // 后端返回 segments，将其转为前端 timeline 格式
      const segments = (result as Record<string, unknown>)?.segments
      if (Array.isArray(segments)) {
        const features = ((result as Record<string, unknown>).features || {}) as Record<
          string,
          unknown
        >
        regimeHistory.value = segments.map((seg: Record<string, unknown>) => ({
          regime: seg.regime,
          label: seg.label,
          confidence: seg.confidence,
          volatility:
            (result as Record<string, unknown>).volatility ??
            (features.realizedVolPct as number) / 100,
          trend_strength:
            (result as Record<string, unknown>).trend_strength ?? features.directionalEfficiency,
          detected_at: seg.startTime || ''
        }))
      }
    } catch (error: unknown) {
      console.error('[useRegimeDetection->features] error:', error)
      currentRegime.value = null
    } finally {
      analyzing.value = false
    }
  }

  /** 检测当前市场环境 */
  async function detectCurrent() {
    if (!symbol.value) return
    analyzing.value = true
    try {
      const result = await regimeApi.detectRegime({ symbol: symbol.value })
      currentRegime.value = result as Record<string, unknown>
      radarData.value = buildRadarFromRegime(result as Record<string, unknown>)
      await nextTick()
      renderRadarChart()
      // 同时刷新环境历史
      await loadHistory()
    } catch (error: unknown) {
      console.error('[useRegimeDetection->result] error:', error)
      currentRegime.value = null
    } finally {
      analyzing.value = false
    }
  }

  /** 加载环境历史 */
  async function loadHistory() {
    try {
      const result = await regimeApi.getRegimeHistory({ symbol: symbol.value })
      if (Array.isArray(result)) {
        regimeHistory.value = result
      }
    } catch (error: unknown) {
      console.error('[useRegimeDetection->result] error:', error)
      regimeHistory.value = []
    }
  }

  /** 初始化默认日期并加载历史 */
  function initDefaults() {
    const now = new Date()
    endDate.value = now.toISOString().split('T')[0]
    const threeMonthsAgo = new Date(now)
    threeMonthsAgo.setMonth(threeMonthsAgo.getMonth() - 3)
    startDate.value = threeMonthsAgo.toISOString().split('T')[0]
    loadHistory()
  }

  onMounted(() => {
    initDefaults()
  })

  return {
    symbol,
    startDate,
    endDate,
    analyzing,
    currentRegime,
    regimeHistory,
    radarChartRef,
    radarData,
    radarIsFallback,
    querySymbolSuggestions,
    onSymbolSelect,
    runAnalysis,
    detectCurrent,
    loadHistory
  }
}

// ── useFactorPersistence.ts ─────────────────────────────────────────────────
// 因子分析结果持久化（IndexedDB）
// 分析结果自动存储 + 历史恢复 + 对比复用
// =============================================================================

import { ref, watch } from 'vue'
import { indexedDBCache } from '@/utils/cache/indexed-db-cache'
import { ElMessage } from '@/utils/element'
import {
  qualityScore,
  qualityGrade,
  lastTearSheet,
  stockPicks,
  nPeers,
  peerSymbols,
  icSeries,
  factorValues,
  klineData,
  factorStats,
  allFactorsOverview,
  layerReturnsData,
  icStats,
  params
} from '../analysis/useSingleFactor'

// ── Types ────────────────────────────────────────────────────────────────

export interface PersistedAnalysis {
  id: string
  timestamp: number
  factorName: string
  symbol: string
  period: string
  count: number
  forwardDays: number
  qualityScore: number | null
  qualityGrade: string
  icStats: {
    icMean: string
    icir: string
    icWinRate: string
    dataPoints: string
  }
  nPeers: number
  peerSymbols: string[]
  stockPicksCount: number
  hasTearSheet: boolean
  crossSectionMode?: 'full' | 'degraded'
}

export interface PersistedFullResult extends PersistedAnalysis {
  klineData: Record<string, unknown>[]
  factorValues: number[]
  icSeries: number[]
  layerReturnsData: number[]
  factorStats: Array<{ name: string; value: string | number }>
  allFactorsOverview: Array<Record<string, unknown>>
  tearSheet: Record<string, unknown> | null
  stockPicks: Array<{ symbol: string; score: number; rank: number; group: string }>
}

const DB_KEY_PREFIX = 'factor_analysis_'
const DB_LIST_KEY = 'factor_analysis_list'
const PERSIST_TTL = 7 * 24 * 3600 * 1000 // 7 天

// ── State ────────────────────────────────────────────────────────────────

export const historyList = ref<PersistedAnalysis[]>([])
export const historyLoading = ref(false)
export const currentRecordId = ref<string | null>(null)

// ── Auto-persist on analysis complete ────────────────────────────────────

let autoPersistEnabled = true

/** 分析完成后自动保存 */
export function enableAutoPersist() {
  autoPersistEnabled = true
}

export function disableAutoPersist() {
  autoPersistEnabled = false
}

/** 当 qualityScore 变化且非空时自动触发持久化 */
watch(qualityScore, (newVal) => {
  if (autoPersistEnabled && newVal !== null && icStats.icMean !== '--') {
    persistCurrentResult()
  }
})

// ── Actions ──────────────────────────────────────────────────────────────

/** 生成分析记录 ID */
function generateId(): string {
  return `${params.factorName}_${params.symbol}_${params.period}_${Date.now()}`
}

/** 持久化当前分析结果 */
export async function persistCurrentResult(): Promise<string | null> {
  if (qualityScore.value === null && icStats.icMean === '--') return null

  const id = generateId()
  const summary: PersistedAnalysis = {
    id,
    timestamp: Date.now(),
    factorName: params.factorName,
    symbol: params.symbol,
    period: params.period,
    count: params.count,
    forwardDays: params.forwardDays,
    qualityScore: qualityScore.value,
    qualityGrade: qualityGrade.value,
    icStats: { ...icStats },
    nPeers: nPeers.value,
    peerSymbols: peerSymbols.value,
    stockPicksCount: stockPicks.value.length,
    hasTearSheet: lastTearSheet.value !== null
  }

  const fullResult: PersistedFullResult = {
    ...summary,
    klineData: klineData.value as Record<string, unknown>[],
    factorValues: factorValues.value,
    icSeries: icSeries.value,
    layerReturnsData: layerReturnsData.value,
    factorStats: factorStats.value as Array<{ name: string; value: string | number }>,
    allFactorsOverview: allFactorsOverview.value as Array<Record<string, unknown>>,
    tearSheet: lastTearSheet.value as Record<string, unknown> | null,
    stockPicks: stockPicks.value.map((s) => ({
      symbol: s.symbol,
      score: s.score,
      rank: s.rank,
      group: s.group
    }))
  }

  try {
    await indexedDBCache.set(DB_KEY_PREFIX + id, fullResult, PERSIST_TTL)
    currentRecordId.value = id

    // 更新列表
    const existing = historyList.value.findIndex((h) => h.id === id)
    if (existing >= 0) {
      historyList.value[existing] = summary
    } else {
      historyList.value.unshift(summary)
    }

    // 列表也持久化（仅保留最近 100 条元数据）
    if (historyList.value.length > 100) {
      historyList.value = historyList.value.slice(0, 100)
    }
    await indexedDBCache.set(DB_LIST_KEY, historyList.value, PERSIST_TTL)

    return id
  } catch (e) {
    console.error('[FactorPersistence] 保存失败:', e)
    return null
  }
}

/** 加载历史记录列表 */
export async function loadHistoryList(): Promise<void> {
  historyLoading.value = true
  try {
    const list = await indexedDBCache.get<PersistedAnalysis[]>(DB_LIST_KEY)
    if (list && Array.isArray(list)) {
      historyList.value = list
    }
  } catch (error: unknown) {
    console.error('[useFactorPersistence->list] error:', error)
    // 空列表
  } finally {
    historyLoading.value = false
  }
}

/** 恢复某条历史记录（返回完整数据，由调用方设置到 useSingleFactor 状态） */
export async function restoreRecord(id: string): Promise<PersistedFullResult | null> {
  try {
    const data = await indexedDBCache.get<PersistedFullResult>(DB_KEY_PREFIX + id)
    if (data) {
      currentRecordId.value = id
      return data
    }
  } catch (error: unknown) {
    console.error('[useFactorPersistence->data] error:', error)
    // 读取失败
  }
  return null
}

/** 删除某条历史记录 */
export async function deleteRecord(id: string): Promise<void> {
  try {
    await indexedDBCache.delete(DB_KEY_PREFIX + id)
    historyList.value = historyList.value.filter((h) => h.id !== id)
    await indexedDBCache.set(DB_LIST_KEY, historyList.value, PERSIST_TTL)
    if (currentRecordId.value === id) {
      currentRecordId.value = null
    }
  } catch (error: unknown) {
    console.error('[useFactorPersistence->deleteRecord] error:', error)
    // 删除失败
  }
}

/** 清空所有历史 */
export async function clearAllHistory(): Promise<void> {
  const ids = historyList.value.map((h) => h.id)
  for (const id of ids) {
    await indexedDBCache.delete(DB_KEY_PREFIX + id)
  }
  await indexedDBCache.delete(DB_LIST_KEY)
  historyList.value = []
  currentRecordId.value = null
  ElMessage.success('分析历史已清空')
}

/** 按因子名筛选历史 */
export function filterByFactor(name: string): PersistedAnalysis[] {
  return historyList.value.filter((h) => h.factorName === name)
}

/** 按标的筛选历史 */
export function filterBySymbol(symbol: string): PersistedAnalysis[] {
  return historyList.value.filter((h) => h.symbol === symbol)
}

// ── Composable 入口 ──────────────────────────────────────────────────────

export function useFactorPersistence() {
  return {
    historyList,
    historyLoading,
    currentRecordId,
    enableAutoPersist,
    disableAutoPersist,
    persistCurrentResult,
    loadHistoryList,
    restoreRecord,
    deleteRecord,
    clearAllHistory,
    filterByFactor,
    filterBySymbol
  }
}

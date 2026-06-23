// ── useFactorRanking.ts ───────────────────────────────────────────────────────
// 因子排行榜共享状态（#4 修复）
// 将 rankData 从 FactorRankingPanel 本地 ref 提升为跨面板可消费的共享状态
// =============================================================================

import { ref, computed } from 'vue'

export interface FactorRankRow {
  factorName: string
  label: string
  category: string
  qualityScore: number
  qualityGrade: string
  icMean: number
  icir: number
  icWinRate: number
}

/** 全量扫描结果（共享单例） */
export const rankData = ref<FactorRankRow[]>([])

/** 扫描时间戳 */
export const lastScanTime = ref<number>(0)

/** 所有分类 */
export const rankCategories = computed(() => {
  const cats = new Set(rankData.value.map((r) => r.category))
  return Array.from(cats)
})

/** 清除排名数据 */
export function clearRankData() {
  rankData.value = []
  lastScanTime.value = 0
}

export function useFactorRanking() {
  return {
    rankData,
    lastScanTime,
    rankCategories,
    clearRankData
  }
}

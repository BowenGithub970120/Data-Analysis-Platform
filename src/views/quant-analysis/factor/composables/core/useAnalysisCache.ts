// ── useAnalysisCache.ts ──────────────────────────────────────────────────────
// 跨面板分析结果缓存（#3 修复）
// 任何面板完成分析后写入缓存，其他面板可消费已有结果避免重复 API 调用
// =============================================================================

import { ref, computed } from 'vue'

interface CachedParams {
  symbol: string
  factorName: string
  period: string
  count: number
}

interface CachedAnalysis {
  params: CachedParams
  icSeries: number[]
  icMean: number
  icir: number
  qualityScore: number | null
  qualityGrade: string
  timestamp: number
}

const _cache = ref<CachedAnalysis | null>(null)

/** 写入缓存（由 SingleFactor 等面板调用） */
export function setAnalysisCache(data: Omit<CachedAnalysis, 'timestamp'>) {
  _cache.value = { ...data, timestamp: Date.now() }
}

/** 读取缓存 */
export function getAnalysisCache(): CachedAnalysis | null {
  return _cache.value
}

/** 检查缓存是否匹配指定参数 */
export function isCacheMatch(params: Partial<CachedParams>): boolean {
  if (!_cache.value) return false
  if (params.symbol && _cache.value.params.symbol !== params.symbol) return false
  if (params.factorName && _cache.value.params.factorName !== params.factorName) return false
  if (params.period && _cache.value.params.period !== params.period) return false
  if (params.count && _cache.value.params.count !== params.count) return false
  return true
}

/** 缓存年龄（秒） */
export const cacheAge = computed(() => {
  if (!_cache.value?.timestamp) return Infinity
  return (Date.now() - _cache.value.timestamp) / 1000
})

/** 清除缓存 */
export function clearAnalysisCache() {
  _cache.value = null
}

export function useAnalysisCache() {
  return {
    cache: computed(() => _cache.value),
    isCacheMatch,
    setAnalysisCache,
    getAnalysisCache,
    cacheAge,
    clearAnalysisCache
  }
}

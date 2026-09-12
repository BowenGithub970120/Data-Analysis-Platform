/**
 * 多源对比看板 API 层
 * ===================
 * 复用 system 域 DDD API 的 fetchCGDDDJSON（authFetch 自动携带 JWT、统一错误处理）。
 *
 * 端点映射：
 *   GET /api/v1/cattle-global/sources          → fetchCGDDDSources()（已在 cattle-global-ddd.ts 封装）
 *   GET /api/v1/cattle-global/sources/health   → fetchSourcesHealth()
 *   GET /api/v1/cattle-global/stats            → fetchSourcesStats()
 */

import { fetchCGDDDJSON } from '@/api/system/cattle-global-ddd'

/** GET /stats 响应（StatsResponse，未包 ApiResponse） */
export interface SourceStats {
  totalSources: number
  totalTables: number
  totalRows: number
  lastUpdated: string | null
  error?: string | null
}

/** GET /sources/health 单源健康条目（CrawlHealthHandler.get_source_health） */
export interface SourceHealthItem {
  name: string
  /** healthy / degraded / failed / unknown */
  status: string
  latest_date?: string | null
  rows_total?: number
  last_collect_at?: string | null
  recent_success_rate?: number | null
  errors?: string[]
}

/** GET /sources/health data 载荷 */
export interface SourcesHealthData {
  sources: SourceHealthItem[]
  summary: {
    healthy: number
    degraded: number
    failed: number
    unknown: number
  }
}

/**
 * 获取各数据源健康状态。
 * 失败时返回 null（健康列降级为 "—"，不阻塞页面主数据）。
 */
export async function fetchSourcesHealth(): Promise<SourcesHealthData | null> {
  try {
    const res = await fetchCGDDDJSON<{ success: boolean; data: SourcesHealthData | null }>(
      '/sources/health'
    )
    return res.data ?? null
  } catch {
    return null
  }
}

/** 获取统计概览。失败时返回 null（顶部统计条降级为按 /sources 数据计算）。 */
export async function fetchSourcesStats(): Promise<SourceStats | null> {
  try {
    return await fetchCGDDDJSON<SourceStats>('/stats')
  } catch {
    return null
  }
}

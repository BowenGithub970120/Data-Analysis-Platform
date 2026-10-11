/**
 * 多源对比看板 API 层（向后兼容 re-export）
 * ========================================
 * 已迁移至 @/api/system/cattle-global-ddd（与 Cattle Global DDD API 同域）。
 * 本文件保留以避免破坏相对路径引用，新代码请直接从 @/api/system/cattle-global-ddd 导入。
 *
 * 端点映射：
 *   GET /api/v1/cattle-global/sources/health   → fetchSourcesHealth()
 *   GET /api/v1/cattle-global/stats            → fetchSourcesStats()
 */

export {
  fetchSourcesHealth,
  fetchSourcesStats,
  type SourceStats,
  type SourceHealthItem,
  type SourcesHealthData
} from '@/api/system/cattle-global-ddd'

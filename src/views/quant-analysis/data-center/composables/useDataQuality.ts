/**
 * useDataQuality — 数据质量 composable
 *
 * 封装数据质量报告获取逻辑。
 * 使用 dataCenterApi 统一 API 客户端。
 */
import { ref } from 'vue'
import { dataCenterApi } from '@/api/quant/data-center'
import type { DataQualityReport } from '../types'

export function useDataQuality() {
  const qualityReport = ref<DataQualityReport | null>(null)
  const loading = ref(false)

  /** 获取指定表的数据质量报告 */
  async function fetchQuality(sourceId: string, tableName: string): Promise<void> {
    loading.value = true
    try {
      const data = await dataCenterApi.getDataQuality(sourceId, tableName)
      qualityReport.value = {
        sourceId: data.source_id,
        tableName: data.table_name,
        completeness: data.completeness,
        freshness: {
          lastUpdate: data.freshness.last_update,
          stalenessMinutes: data.freshness.staleness_minutes
        },
        nullColumns: data.null_columns.map((c) => ({
          column: c.column,
          nullCount: c.null_count,
          nullRatio: c.null_ratio
        })),
        outlierColumns: data.outlier_columns.map((c) => ({
          column: c.column,
          outlierCount: c.outlier_count
        })),
        duplicateRows: data.duplicate_rows,
        overallScore: data.overall_score
      }
    } finally {
      loading.value = false
    }
  }

  return {
    qualityReport,
    loading,
    fetchQuality
  }
}

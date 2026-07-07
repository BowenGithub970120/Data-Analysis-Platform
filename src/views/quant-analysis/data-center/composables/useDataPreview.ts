/**
 * useDataPreview — 数据预览 composable
 *
 * 封装数据表列表获取与数据预览请求逻辑。
 * 使用 dataCenterApi 统一 API 客户端。
 */
import { ref } from 'vue'
import { dataCenterApi } from '@/api/quant/data-center'
import type { DataPreviewRequest, DataPreviewResponse } from '../types'

export function useDataPreview() {
  const previewData = ref<DataPreviewResponse | null>(null)
  const tables = ref<string[]>([])
  const loading = ref(false)

  /** 获取数据源下的表列表 */
  async function fetchTables(sourceId: string): Promise<string[]> {
    loading.value = true
    try {
      const data = await dataCenterApi.getSourceTables(sourceId)
      tables.value = data
      return data
    } finally {
      loading.value = false
    }
  }

  /** 预览数据表内容 */
  async function fetchPreview(request: DataPreviewRequest): Promise<void> {
    loading.value = true
    try {
      const result = await dataCenterApi.previewData({
        source_id: request.sourceId,
        table_name: request.tableName,
        page: request.page,
        page_size: request.pageSize
      })
      previewData.value = {
        columns: result.columns,
        rows: result.rows,
        total: result.total,
        page: result.page,
        pageSize: result.page_size
      }
    } finally {
      loading.value = false
    }
  }

  return {
    previewData,
    tables,
    loading,
    fetchTables,
    fetchPreview
  }
}

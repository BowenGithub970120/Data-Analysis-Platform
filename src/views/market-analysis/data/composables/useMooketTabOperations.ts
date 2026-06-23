// @ts-nocheck
/**
 * useMooketTab 导出/删除 操作模块
 */
import { type Ref } from 'vue'
import { ElMessage, ElMessageBox } from '@/utils/element'
import dayjs from 'dayjs'
import { batchDeleteMooketPrices, batchDeleteMooketMacro } from '@/api/other/mooket-data'
import {
  formatDate,
  formatPrice,
  formatNumber,
  formatRatio,
  formatProductCategory
} from './useMooketTabConfig'
import type {
  MooketTableRow,
  MooketPriceQueryParams,
  MooketMacroQueryParams
} from './useMooketTab.types'

export interface UseMooketTabOperationsParams {
  isMacroMode: Ref<boolean>
  selectedRows: Ref<MooketTableRow[]>
  pagination: Ref<{ current: number; size: number; total: number }>
  buildPriceQueryParams: (page: number, pageSize: number) => MooketPriceQueryParams
  buildMacroQueryParams: (page: number, pageSize: number) => MooketMacroQueryParams
  loadData: () => Promise<void>
  fetchPrices: (
    params: MooketPriceQueryParams
  ) => Promise<{ data?: MooketTableRow[]; total?: number; error?: unknown }>
  fetchMacro: (
    params: MooketMacroQueryParams
  ) => Promise<{ data?: MooketTableRow[]; total?: number; error?: unknown }>
}

export function useMooketTabOperations(params: UseMooketTabOperationsParams) {
  const {
    isMacroMode,
    selectedRows,
    pagination,
    buildPriceQueryParams,
    buildMacroQueryParams,
    loadData,
    fetchPrices,
    fetchMacro
  } = params

  // ==================== 导出功能 ====================

  const exportRowsToCsv = (rows: MooketTableRow[]) => {
    const exportData = rows.map((item, index) => {
      const isMacro = item.data_mode === 'macro'
      const name = isMacro ? item.factor_name || '-' : item.product_name || '-'
      const value = isMacro ? formatPrice(item.metric_value) : formatPrice(item.spot_price)
      const unit = isMacro ? item.unit || '指标单位' : item.currency_type || 'CNY'
      const supplyTypeLabel = isMacro ? '数据类型' : '供货类型'
      const originLabel = isMacro ? '数据源' : '产地'
      const priceTypeLabel = isMacro ? '周期' : '类型'

      return {
        序号: index + 1,
        数据类型: isMacro ? '宏观数据' : '价格数据',
        [supplyTypeLabel]: item.supply_type || '-',
        [originLabel]: item.origin || '-',
        产品分类: formatProductCategory(item.product_category),
        部位: name,
        数值: value,
        货币类型: unit,
        [priceTypeLabel]: item.price_type || '-',
        日期: item.date ? String(formatDate(item.date)) : '-',
        厂号: item.factory_code || '-',
        饲养方式: item.feeding_mode || '-',
        分类路径: item.category_path || '-',
        涨跌值: formatNumber(item.change_value),
        涨跌幅: formatRatio(item.change_ratio)
      }
    })

    if (!exportData.length) {
      ElMessage.warning('当前筛选条件下没有可导出的数据')
      return
    }

    const headers = Object.keys(exportData[0] || {})
    const csvContent = [
      headers.join(','),
      ...exportData.map((row) =>
        headers
          .map((header) => {
            const cell = String(row[header as keyof (typeof exportData)[number]] ?? '')
            return `"${cell.replace(/"/g, '""')}"`
          })
          .join(',')
      )
    ].join('\n')

    const blob = new Blob(['\uFEFF' + csvContent], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `牧集数据_${isMacroMode.value ? '宏观' : '价格'}_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
    ElMessage.success(`导出成功，共 ${exportData.length} 条`)
  }

  const loadAllRowsForExport = async () => {
    const exportPageSize = Math.max(pagination.value.total || 0, 1)
    const result = isMacroMode.value
      ? await fetchMacro(buildMacroQueryParams(1, exportPageSize))
      : await fetchPrices(buildPriceQueryParams(1, exportPageSize))

    return { data: result.data || [], error: result.error }
  }

  const handleExport = async () => {
    try {
      const { data: rows } = await loadAllRowsForExport()
      if (rows.length > 5000) {
        try {
          await ElMessageBox.confirm(
            `本次将导出 ${rows.length} 条数据，数量较大可能需要较长时间，确认导出？`,
            '导出确认',
            {
              type: 'warning',
              confirmButtonText: '确认导出',
              cancelButtonText: '取消'
            }
          )
        } catch (error: unknown) {
          console.error('[useMooketTabOperations->handleExport] error:', error)
          return
        }
      }
      exportRowsToCsv(rows)
    } catch (error: unknown) {
      ElMessage.error(error?.message || '导出失败')
    }
  }

  // ==================== 批量删除 ====================

  const handleBatchDelete = async () => {
    if (selectedRows.value.length === 0) {
      ElMessage.warning('请先选择要删除的数据')
      return
    }

    try {
      await ElMessageBox.confirm(
        `确认删除选中的 ${selectedRows.value.length} 条数据？此操作不可恢复。`,
        '确认删除',
        { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
      )

      const ids = selectedRows.value.map((row) => row.id!).filter(Boolean)
      if (isMacroMode.value) {
        await batchDeleteMooketMacro(ids)
      } else {
        await batchDeleteMooketPrices(ids)
      }
      ElMessage.success('删除成功')
      selectedRows.value = []
      // 触发数据重新加载（通过外部回调）
      await loadData()
    } catch (error: unknown) {
      if (error !== 'cancel') {
        ElMessage.error(error?.message || '删除失败')
      }
    }
  }

  return {
    handleExport,
    handleBatchDelete
  }
}

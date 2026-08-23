import { ref, reactive, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from '@/utils/element'
import {
  getMacroData,
  deleteMacroData,
  batchDeleteMacroData,
  deleteAllMacroData,
  syncMacroData,
  type MacroDataRecord
} from '@/api/market/macro-data'
import { getMarketPriceDistinct } from '@/api/market/market-price'

export function useMooketMacroTab() {
  const loading = ref(false)
  const data = ref<MacroDataRecord[]>([])
  const total = ref(0)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const distinctOptions = ref<any>(null)

  const filterForm = reactive({
    keyword: '',
    factorName: [] as string[],
    categoryPath: [] as string[],
    productCategory: [] as string[],
    unit: [] as string[],
    priceType: [] as string[],
    dateRange: null as [string, string] | null
  })

  const pagination = reactive({
    page: 1,
    pageSize: 20
  })

  const sortState = reactive({
    sortBy: 'date',
    sortOrder: 'desc'
  })

  const loadDistinctOptions = async () => {
    try {
      distinctOptions.value = await getMarketPriceDistinct()
    } catch (error: unknown) {
      ElMessage.error(error instanceof Error ? error.message : '获取筛选项失败')
    }
  }

  const loadData = async () => {
    loading.value = true
    try {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const params: Record<string, any> = {
        page: pagination.page,
        pageSize: pagination.pageSize,
        keyword: filterForm.keyword,
        factorName: filterForm.factorName,
        categoryPath: filterForm.categoryPath,
        productCategory: filterForm.productCategory,
        unit: filterForm.unit,
        priceType: filterForm.priceType,
        sortBy: sortState.sortBy,
        sortOrder: sortState.sortOrder
      }

      if (filterForm.dateRange && filterForm.dateRange.length === 2) {
        params.startDate = filterForm.dateRange[0]
        params.endDate = filterForm.dateRange[1]
      }

      const res = await getMacroData(params)
      data.value = res.data
      total.value = res.total
    } catch (error: unknown) {
      ElMessage.error(error instanceof Error ? error.message : '获取数据失败')
    } finally {
      loading.value = false
    }
  }

  const handleSortChange = ({ prop, order }: { prop: string; order: string | null }) => {
    if (!order) {
      sortState.sortBy = 'date'
      sortState.sortOrder = 'desc'
    } else {
      sortState.sortBy = prop
      sortState.sortOrder = order === 'ascending' ? 'asc' : 'desc'
    }
    pagination.page = 1
    loadData()
  }

  const handleDelete = async (id: number) => {
    try {
      await ElMessageBox.confirm('确定要删除这条记录吗？', '提示', { type: 'warning' })
      await deleteMacroData(id)
      ElMessage.success('删除成功')
      loadData()
    } catch (e) {
      if (e !== 'cancel') {
        ElMessage.error('删除失败')
      }
    }
  }

  const handleBatchDelete = async (ids: number[]) => {
    if (!ids.length) return
    try {
      await ElMessageBox.confirm(`确定要删除选中的 ${ids.length} 条记录吗？`, '提示', {
        type: 'warning'
      })
      await batchDeleteMacroData(ids)
      ElMessage.success('批量删除成功')
      loadData()
    } catch (e) {
      if (e !== 'cancel') {
        ElMessage.error('批量删除失败')
      }
    }
  }

  const handleClearAll = async () => {
    try {
      await ElMessageBox.confirm('确定要清空所有宏观数据吗？此操作不可恢复！', '危险操作', {
        type: 'error',
        confirmButtonText: '确定清空',
        cancelButtonText: '取消'
      })
      await deleteAllMacroData()
      ElMessage.success('清空成功')
      loadData()
    } catch (e) {
      if (e !== 'cancel') {
        ElMessage.error('清空失败')
      }
    }
  }

  const handleSync = async () => {
    try {
      await ElMessageBox.confirm('确定要同步最新的宏观数据吗？', '提示', { type: 'info' })
      loading.value = true
      await syncMacroData({})
      ElMessage.success('同步成功')
      loadData()
    } catch (e: unknown) {
      if (e !== 'cancel') {
        ElMessage.error(e instanceof Error ? e.message : '同步失败')
      }
    } finally {
      loading.value = false
    }
  }

  const resetFilters = () => {
    filterForm.keyword = ''
    filterForm.factorName = []
    filterForm.categoryPath = []
    filterForm.productCategory = []
    filterForm.unit = []
    filterForm.priceType = []
    filterForm.dateRange = null
    pagination.page = 1
    loadData()
  }

  watch(
    () => filterForm,
    () => {
      pagination.page = 1
      loadData()
    },
    { deep: true }
  )

  onMounted(() => {
    loadDistinctOptions()
    loadData()
  })

  return {
    loading,
    data,
    total,
    filterForm,
    pagination,
    distinctOptions,
    loadData,
    handleSortChange,
    handleDelete,
    handleBatchDelete,
    handleClearAll,
    handleSync,
    resetFilters
  }
}

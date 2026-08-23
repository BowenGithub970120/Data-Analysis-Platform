import { ref, reactive, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from '@/utils/element'
import {
  getMarketPrices,
  getMarketPriceDistinct,
  deleteMarketPrice,
  batchDeleteMarketPrices,
  type MarketPriceRecord,
  type MarketPriceDistinctResponse
} from '@/api/market/market-price'

export function useMarketPriceTab() {
  const loading = ref(false)
  const data = ref<MarketPriceRecord[]>([])
  const total = ref(0)
  const distinctOptions = ref<MarketPriceDistinctResponse | null>(null)

  const filterForm = reactive({
    keyword: '',
    dataSource: [] as string[],
    productCategory: [] as string[],
    origin: [] as string[],
    feedingMode: [] as string[],
    productName: [] as string[],
    factoryCode: [] as string[],
    supplyType: [] as string[],
    priceType: [] as string[],
    currencyType: [] as string[],
    grade: [] as string[],
    spec: [] as string[],
    warehouse: [] as string[],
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
        sortBy: sortState.sortBy,
        sortOrder: sortState.sortOrder
      }

      // 关键字（空字符串不传）
      if (filterForm.keyword) {
        params.keyword = filterForm.keyword
      }

      // 多选字段：数组转逗号字符串（后端期望 comma-separated）
      const arrayFields: [string, string[]][] = [
        ['dataSource', filterForm.dataSource],
        ['productCategory', filterForm.productCategory],
        ['origin', filterForm.origin],
        ['feedingMode', filterForm.feedingMode],
        ['productName', filterForm.productName],
        ['factoryCode', filterForm.factoryCode],
        ['supplyType', filterForm.supplyType],
        ['priceType', filterForm.priceType],
        ['currencyType', filterForm.currencyType],
        ['grade', filterForm.grade],
        ['spec', filterForm.spec],
        ['warehouse', filterForm.warehouse]
      ]

      for (const [key, arr] of arrayFields) {
        if (arr.length > 0) {
          params[key] = arr.join(',')
        }
      }

      // 日期范围
      if (filterForm.dateRange && filterForm.dateRange.length === 2) {
        params.startDate = filterForm.dateRange[0]
        params.endDate = filterForm.dateRange[1]
      }

      const res = await getMarketPrices(params)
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
      await deleteMarketPrice(id)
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
      await batchDeleteMarketPrices(ids)
      ElMessage.success('批量删除成功')
      loadData()
    } catch (e) {
      if (e !== 'cancel') {
        ElMessage.error('批量删除失败')
      }
    }
  }

  const resetFilters = () => {
    filterForm.keyword = ''
    filterForm.dataSource = []
    filterForm.productCategory = []
    filterForm.origin = []
    filterForm.feedingMode = []
    filterForm.productName = []
    filterForm.factoryCode = []
    filterForm.supplyType = []
    filterForm.priceType = []
    filterForm.currencyType = []
    filterForm.grade = []
    filterForm.spec = []
    filterForm.warehouse = []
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
    sortState,
    distinctOptions,
    loadData,
    handleSortChange,
    handleDelete,
    handleBatchDelete,
    resetFilters
  }
}

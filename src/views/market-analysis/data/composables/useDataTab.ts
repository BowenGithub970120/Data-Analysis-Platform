// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
import { ref, computed, watch, h, type Ref, type ComputedRef } from 'vue'
import { storeToRefs } from '@/store'
import { useDebounceFn } from '@vueuse/core'
import { useSettingStore } from '@/store/modules/setting'
import {
  ElMessage,
  ElMessageBox,
  ElTag,
  ElButton,
  ElCheckbox,
  type CheckboxValueType
} from 'element-plus'
import dayjs from 'dayjs'
import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
import { exportProducts } from '@/api/market/market-data'
import { sortOptionsWithDict } from '../shared/marketDictionary'

// ==================== Type Definitions ====================

export interface ColumnConfig {
  prop: string
  label: string
  visible: boolean
}

export interface FilterFieldConfig {
  key: string
  label: string
  options: Ref<string[]>
  optionsForSelect?: Ref<{ label: string; value: string }[]>
  selectAll?: Ref<boolean>
  indeterminate?: Ref<boolean>
  onToggleAll?: (value: CheckboxValueType) => void
}

export interface ColumnRenderConfig {
  prop: string
  label: string
  sortable: boolean
  type?: 'selection' | 'globalIndex'
  width?: number
  minWidth?: number
  align?: string
  formatter?: (row: Record<string, unknown>) => string | ReturnType<typeof h>
}

export interface UseDataTabConfig<TData, TFilterForm, TQueryParams> {
  // Required API functions
  apiGetList: (params: TQueryParams) => Promise<{ data: TData[]; total: number; error?: string }>
  apiBuildParams: (
    page: number,
    pageSize: number,
    filterForm: TFilterForm,
    searchKeyword: string,
    sortConfig: { prop: string; order: string }
  ) => TQueryParams

  // Optional API functions
  apiGetDistinctValues?: () => Promise<{ data: unknown[]; error?: string }>
  apiBatchDelete?: (ids: number[]) => Promise<{ error?: string }>
  apiDelete?: (id: number) => Promise<{ error?: string }>

  // Configuration
  filterFormDefaults: () => TFilterForm
  columnConfigs: ColumnConfig[]
  exportFileName: string

  // Optional configurations
  filterOptionsMap?: Record<string, string> // maps filter key to API response key
  filterLabelMap?: Record<string, string> // maps filter key to Chinese label
  dictSortMap?: Record<string, string> // maps filter key to sortOptionsWithDict tabKey
  customFormatters?: Record<
    string,
    (row: TData, helpers: FormatterHelpers) => string | ReturnType<typeof h>
  >
  sortFieldMap?: Record<string, string>

  // Feature flags
  useSelectAll?: boolean // Enable select-all feature for ElSelect
  hasEditPermission?: ComputedRef<boolean>
  hasExportPermission?: ComputedRef<boolean>

  // Custom export formatter
  exportMapper?: (row: TData, index: number) => Record<string, string | number | boolean | null>

  // Build export parameters function (for backend export)
  apiBuildExportParams?: (
    filterForm: TFilterForm,
    searchKeyword: string,
    sortConfig: { prop: string; order: string },
    selectedIds?: number[]
  ) => Record<string, unknown>
}

export interface FormatterHelpers {
  h: typeof h
  ElTag: typeof ElTag
  ElButton: typeof ElButton
  ArtButtonTable: typeof ArtButtonTable
  dayjs: typeof dayjs
  formatPrice: (value: number | null | undefined) => string
  formatDate: (value: string | null | undefined) => string
  formatNumber: (value: number | null | undefined) => string
  formatRatio: (value: number | null | undefined) => string
}

// ==================== Helper Functions ====================

const formatPrice = (value: number | null | undefined): string => {
  if (value === null || value === undefined) return '-'
  return value.toFixed(2)
}

const formatDate = (value: string | null | undefined): string => {
  if (!value) return '-'
  return dayjs(value).isValid() ? dayjs(value).format('YYYY-MM-DD') : value
}

const formatNumber = (value: number | null | undefined): string => {
  if (value === null || value === undefined) return '-'
  return value.toFixed(2)
}

const formatRatio = (value: number | null | undefined): string => {
  if (value === null || value === undefined) return '-'
  return `${value.toFixed(2)}%`
}

const createHelpers = (): FormatterHelpers => ({
  h,
  ElTag,
  ElButton,
  ArtButtonTable,
  dayjs,
  formatPrice,
  formatDate,
  formatNumber,
  formatRatio
})

const formatOptionLabel = (value?: string) => (value && value.trim() ? value : '(空白)')

const uniqueOptionValues = (values?: Array<string | null | undefined>) => {
  const seen = new Set<string>()
  return (values || []).reduce<string[]>((acc, value) => {
    const normalized = (value ?? '').trim()
    if (seen.has(normalized)) return acc
    seen.add(normalized)
    acc.push(normalized)
    return acc
  }, [])
}

const toSelectOptions = (values: string[]) =>
  values.map((item) => ({ label: item === '__EMPTY__' ? '(空白)' : item, value: item }))

// ==================== Main Composable ====================

export function useDataTab<TData, TFilterForm, TQueryParams>({
  apiGetList,
  apiBuildParams,
  apiGetDistinctValues,
  apiBatchDelete,
  apiDelete,
  filterFormDefaults,
  columnConfigs: initialColumnConfigs,
  exportFileName,
  filterOptionsMap = {},
  filterLabelMap = {},
  dictSortMap = {},
  customFormatters = {},
  sortFieldMap = {},
  useSelectAll = false,
  hasEditPermission,
  hasExportPermission,
  exportMapper,
  apiBuildExportParams
}: UseDataTabConfig<TData, TFilterForm, TQueryParams>) {
  const settingStore = useSettingStore()
  const { isDark } = storeToRefs(settingStore)

  // ==================== Reactive State ====================

  const loading = ref(false)
  const searchKeyword = ref('')
  const tableData = ref<TData[]>([])
  const totalCount = ref(0)
  const showFilters = ref(false)
  const selectedRows = ref<TData[]>([])
  const sortConfig = ref({ prop: '', order: '' })

  const filterForm = ref<TFilterForm>(filterFormDefaults())
  const columnConfigs = ref<ColumnConfig[]>([...initialColumnConfigs])
  const pagination = ref({ current: 1, size: 20, total: 0 })

  // Select-all state management (for ElSelect with checkboxes)
  const selectAllStates = ref<
    Record<string, { selectAll: Ref<boolean>; indeterminate: Ref<boolean> }>
  >({})

  // Filter options
  const filterOptions = ref<Record<string, string[]>>({})

  // ==================== Computed ====================

  const paginatedData = computed(() => tableData.value)

  const visibleColumns = computed<ColumnRenderConfig[]>(() => {
    const helpers = createHelpers()
    return columnConfigs.value
      .filter((col) => col.visible)
      .map((col) => {
        const column: ColumnRenderConfig = {
          prop: col.prop,
          label: col.label,
          sortable: !['selection', 'index', 'operation', 'actions'].includes(col.prop)
        }

        if (col.prop === 'selection') {
          column.type = 'selection'
          column.width = 55
          return column
        }

        if (col.prop === 'index') {
          column.type = 'globalIndex'
          column.width = 60
          column.sortable = false
          return column
        }

        // Apply custom formatter if exists
        if (customFormatters[col.prop]) {
          const fn = customFormatters[col.prop]
          column.formatter = (row: Record<string, unknown>) =>
            fn(row as unknown as TData, createHelpers())
          column.minWidth = column.minWidth || 100
          return column
        }

        // Default formatter
        column.minWidth = 120
        column.formatter = (row: Record<string, unknown>) => {
          const value = (row as Record<string, unknown>)[col.prop]
          return value === null || value === undefined || value === '' ? '-' : String(value)
        }
        return column
      })
  })

  const activeFilterFields = computed<FilterFieldConfig[]>(() => {
    return Object.keys(filterOptions.value).map((key) => {
      const stringOptions = computed(() => filterOptions.value[key] || [])
      const field: FilterFieldConfig = {
        key,
        label: (filterLabelMap as Record<string, string>)[key] || key,
        options: stringOptions,
        optionsForSelect: computed(() =>
          stringOptions.value.map((opt) => ({ label: opt, value: opt }))
        )
      }

      if (useSelectAll && selectAllStates.value[key]) {
        field.selectAll = selectAllStates.value[key].selectAll
        field.indeterminate = selectAllStates.value[key].indeterminate
        field.onToggleAll = (value: CheckboxValueType) => {
          handleToggleAll(
            key,
            value,
            filterOptions.value[key],
            selectAllStates.value[key].indeterminate
          )
        }
      }

      return field
    })
  })

  // ==================== API Methods ====================

  const loadData = async () => {
    loading.value = true
    try {
      const params = apiBuildParams(
        pagination.value.current,
        pagination.value.size,
        filterForm.value,
        searchKeyword.value,
        sortConfig.value
      )
      const result = await apiGetList(params)
      if (!result.error) {
        tableData.value = result.data
        totalCount.value = result.total
        pagination.value.total = result.total
        selectedRows.value = []
      } else {
        tableData.value = []
        totalCount.value = 0
        pagination.value.total = 0
        ElMessage.error(result.error)
      }
    } finally {
      loading.value = false
    }
  }

  const loadOptions = async () => {
    if (!apiGetDistinctValues) return

    const result = await apiGetDistinctValues()
    if (!result.error && result.data) {
      Object.entries(filterOptionsMap).forEach(([filterKey, responseKey]) => {
        const data = result.data as unknown as Record<string, unknown>
        if (data[responseKey]) {
          filterOptions.value[filterKey] = uniqueOptionValues(
            data[responseKey] as (string | null | undefined)[]
          )
        }
      })

      // 字典排序：对 dictSortMap 中指定的字段应用排序
      Object.entries(dictSortMap).forEach(([filterKey, dictTabKey]) => {
        if (filterOptions.value[filterKey]) {
          filterOptions.value[filterKey] = sortOptionsWithDict(
            dictTabKey,
            filterOptions.value[filterKey]
          )
        }
      })
    }
  }

  // ==================== Event Handlers ====================

  const debouncedLoad = useDebounceFn(() => loadData(), 300)

  const handleSearch = () => {
    pagination.value.current = 1
    debouncedLoad()
  }

  const applyFilters = () => {
    pagination.value.current = 1
    debouncedLoad()
  }

  const resetFilters = () => {
    filterForm.value = filterFormDefaults()
    if (useSelectAll) {
      Object.values(selectAllStates.value).forEach((state) => {
        state.selectAll.value = false
        state.indeterminate.value = false
      })
    }
    pagination.value.current = 1
    loadData()
  }

  const clearField = (key: string) => {
    ;(filterForm.value as Record<string, unknown>)[key] = []
    applyFilters()
  }

  const handlePageChange = (page: number) => {
    pagination.value.current = page
    loadData()
  }

  const handleSizeChange = (size: number) => {
    pagination.value.size = size
    pagination.value.current = 1
    loadData()
  }

  const handleSortChange = ({ prop, order }: { prop: string; order: string }) => {
    sortConfig.value = { prop, order }
    loadData()
  }

  const handleSelectionChange = (rows: TData[]) => {
    selectedRows.value = rows.filter((row) => (row as Record<string, unknown>).id as number)
  }

  // ==================== Select-All Logic ====================

  const registerSelectAll = (key: string, selectAll: Ref<boolean>, indeterminate: Ref<boolean>) => {
    selectAllStates.value[key] = { selectAll, indeterminate }

    watch(
      () => (filterForm.value as Record<string, unknown>)[key],
      (value: string[]) => {
        selectAll.value =
          value.length === (filterOptions.value[key] || []).length &&
          (filterOptions.value[key] || []).length > 0
        indeterminate.value =
          value.length > 0 && value.length < (filterOptions.value[key] || []).length
      }
    )
  }

  const handleToggleAll = (
    key: string,
    value: CheckboxValueType,
    allOptions: string[],
    indeterminateRef: Ref<boolean>
  ) => {
    const checked = value === true
    ;(filterForm.value as Record<string, unknown>)[key] = checked ? [...allOptions] : []
    indeterminateRef.value = false
  }

  // ==================== Delete Operations ====================

  const handleDelete = async (row: TData) => {
    if (hasEditPermission && !hasEditPermission.value) {
      ElMessage.warning('您没有权限删除数据，仅超级管理员和管理员可操作')
      return
    }

    if (!apiDelete) {
      ElMessage.warning('删除功能未配置')
      return
    }

    try {
      await ElMessageBox.confirm('确定要删除该条数据吗？', '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })

      const id = (row as Record<string, unknown>).id as number
      if (!id) {
        ElMessage.error('当前数据缺少 ID，无法删除')
        return
      }

      const result = await apiDelete(id)
      if (result.error) {
        ElMessage.error(result.error)
        return
      }

      ElMessage.success('删除成功')
      await loadData()
    } catch (error: unknown) {
      if (error !== 'cancel') {
        ElMessage.error('删除失败')
      }
    }
  }

  const handleBatchDelete = async () => {
    if (hasEditPermission && !hasEditPermission.value) {
      ElMessage.warning('您没有权限删除数据，仅超级管理员和管理员可操作')
      return
    }

    if (!apiBatchDelete) {
      ElMessage.warning('批量删除功能未配置')
      return
    }

    if (!selectedRows.value.length) {
      ElMessage.warning('请先选择要删除的数据')
      return
    }

    try {
      await ElMessageBox.confirm(
        `确定删除选中的 ${selectedRows.value.length} 条数据吗？`,
        '批量删除',
        {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'warning'
        }
      )

      const ids = selectedRows.value
        .map((item) => (item as Record<string, unknown>).id)
        .filter((id): id is number => typeof id === 'number')

      const result = await apiBatchDelete(ids)
      if (result.error) {
        ElMessage.error(result.error)
        return
      }

      ElMessage.success('批量删除成功')
      await loadData()
    } catch (error: unknown) {
      if (error !== 'cancel') {
        ElMessage.error('批量删除失败')
      }
    }
  }

  // ==================== Export Functionality ====================

  const exportRowsToCsv = (rows: TData[]) => {
    const defaultMapper = (row: TData, index: number) => {
      const obj: Record<string, string | number | boolean | null> = { 序号: index + 1 }
      columnConfigs.value.forEach((col) => {
        if (!['selection', 'index', 'operation', 'actions'].includes(col.prop)) {
          obj[col.label] = ((row as Record<string, unknown>)[col.prop] as string) ?? '-'
        }
      })
      return obj
    }

    const mapper = exportMapper || defaultMapper
    const exportData = rows.map((item, index) => mapper(item, index))

    if (!exportData.length) {
      ElMessage.warning('当前筛选条件下没有可导出的数据')
      return
    }

    const headers = Object.keys(exportData[0] || {})
    const csvContent = [
      headers.join(','),
      ...exportData.map((row) =>
        headers
          .map(
            (header) =>
              `"${String((row as Record<string, unknown>)[header] ?? '').replace(/"/g, '""')}"`
          )
          .join(',')
      )
    ].join('\n')

    const blob = new Blob(['\uFEFF' + csvContent], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${exportFileName}_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
    ElMessage.success(`导出成功，共 ${exportData.length} 条`)
  }

  const loadAllRowsForExport = async () => {
    const exportPageSize = Math.max(totalCount.value || pagination.value.total || 0, 1)
    const params = apiBuildParams(
      1,
      exportPageSize,
      filterForm.value,
      searchKeyword.value,
      sortConfig.value
    )
    const result = await apiGetList(params)
    if (result.error) {
      ElMessage.error(result.error)
      return null
    }
    return result.data
  }

  const handleExport = async () => {
    try {
      // 情况 1：有选中行 → 导出选中行（调用后端，传递 ids）
      if (selectedRows.value.length > 0) {
        const ids = selectedRows.value
          .map((item) => (item as Record<string, unknown>).id)
          .filter((id): id is number => typeof id === 'number')

        if (ids.length === 0) {
          ElMessage.warning('选中行缺少 ID，无法导出')
          return
        }

        // 如果有自定义导出参数构建函数，使用它
        if (apiBuildExportParams) {
          const exportParams = apiBuildExportParams(
            filterForm.value,
            searchKeyword.value,
            sortConfig.value,
            ids
          )
          let result: { error: string | null }
          try {
            result = await exportProducts(exportParams)
          } catch (exportErr) {
            // 后端导出异常（如 500 错误），降级到前端导出
            const errMsg = exportErr instanceof Error ? exportErr.message : String(exportErr)
            console.warn('后端导出失败，降级到前端导出:', errMsg)
            ElMessage.warning(`后端导出失败(${errMsg})，使用前端方式导出`)
            exportRowsToCsv(selectedRows.value as TData[])
            return
          }

          if (result.error) {
            // 降级：使用前端导出
            ElMessage.warning('后端导出失败，使用前端方式导出')
            exportRowsToCsv(selectedRows.value as TData[])
            return
          }

          ElMessage.success(`导出成功，共 ${ids.length} 条`)
          return
        } else {
          // 无自定义函数，使用前端导出（保留原有行为）
          exportRowsToCsv(selectedRows.value as TData[])
          return
        }
      }

      // 情况 2：无选中 → 导出所有符合条件的数据
      // 优先使用后端导出
      if (apiBuildExportParams) {
        const exportParams = apiBuildExportParams(
          filterForm.value,
          searchKeyword.value,
          sortConfig.value
        )
        let result: { error: string | null }
        try {
          result = await exportProducts(exportParams)
        } catch (exportErr) {
          // 后端导出异常（如 500 错误），降级到前端导出
          const errMsg = exportErr instanceof Error ? exportErr.message : String(exportErr)
          console.warn('后端导出失败，降级到前端导出:', errMsg)
          ElMessage.warning(`后端导出失败(${errMsg})，使用前端方式导出`)
          const rows = await loadAllRowsForExport()
          if (!rows) return
          exportRowsToCsv(rows)
          return
        }

        if (result.error) {
          // 降级：使用前端导出
          ElMessage.warning('后端导出失败，使用前端方式导出')
          const rows = await loadAllRowsForExport()
          if (!rows) return
          exportRowsToCsv(rows)
          return
        }

        // 后端导出成功，文件名已包含数量信息
        return
      }

      // 无后端导出支持，使用前端导出（原有行为）
      const rows = await loadAllRowsForExport()
      if (!rows) return
      exportRowsToCsv(rows)
    } catch (error) {
      console.error('导出失败:', error)
      ElMessage.error('导出失败')
    }
  }

  // ==================== Utility Methods ====================

  const normalizeSortField = (prop: string): string => {
    return sortFieldMap[prop] ?? prop
  }

  const joinValues = (values: string[]): string | undefined => {
    return values.length > 0 ? values.join(',') : undefined
  }

  // ==================== Lifecycle ====================

  const onMounted = async () => {
    if (apiGetDistinctValues) {
      await loadOptions()
    }
    await loadData()
  }

  // ==================== Return ====================

  return {
    // Reactive state
    loading,
    searchKeyword,
    tableData,
    totalCount,
    showFilters,
    selectedRows,
    sortConfig,
    filterForm: filterForm as Ref<TFilterForm>,
    columnConfigs,
    pagination,
    isDark,

    // Computed
    paginatedData,
    visibleColumns,
    activeFilterFields,

    // Methods
    loadData,
    loadOptions,
    handleSearch,
    applyFilters,
    resetFilters,
    clearField,
    handlePageChange,
    handleSizeChange,
    handleSortChange,
    handleSelectionChange,
    handleDelete,
    handleBatchDelete,
    handleExport,

    // Select-all helpers
    registerSelectAll,
    handleToggleAll,

    // Utility functions
    normalizeSortField,
    joinValues,
    formatOptionLabel,
    toSelectOptions,

    // Lifecycle helper
    onMountedHook: onMounted
  }
}

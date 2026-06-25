/**
 * useMooketTab — 牧集数据表格核心 composable
 *
 * 拆分为：
 * - useMooketTabConfig.ts — 工具函数 + 静态列配置
 * - useMooketTabOperations.ts — 导出/删除/同步
 */
import { ref, computed, watch, onMounted } from 'vue'
import dayjs from 'dayjs'
import type { CheckboxValueType } from '@/utils/element'
import {
  getMooketPrices,
  getMooketMacroData,
  getMooketAllDistinctValues
} from '@/api/other/mooket-data'
import { sortOptionsWithDict } from '../shared/marketDictionary'
import {
  createInitialFilterState,
  uniqueOptionValues,
  formatProductCategory,
  formatDate,
  formatPrice,
  formatNumber,
  formatRatio,
  priceColumnConfigs,
  macroColumnConfigs,
  sortFieldMap,
  renderProductCategory,
  renderSupplyType,
  renderOrigin,
  renderFeedingMode,
  renderDetailButton
} from './useMooketTabConfig'
import { useMooketTabOperations } from './useMooketTabOperations'
import type {
  FilterState,
  MooketTableRow,
  MooketPriceQueryParams,
  MooketMacroQueryParams,
  ColumnConfig,
  ColumnRenderConfig,
  FilterGroup
} from './useMooketTab.types'
import type { Ref } from 'vue'

export function useMooketTab() {
  // ==================== 基础状态 ====================
  const isMacroMode = ref(false)
  const searchKeyword = ref('')
  const filterForm = ref<FilterState>(createInitialFilterState())
  const loading = ref(false)
  const selectedRows = ref<MooketTableRow[]>([])
  const currentRow = ref<MooketTableRow | null>(null)
  const detailVisible = ref(false)

  // 分页
  const pagination = ref({ current: 1, size: 20, total: 0 })

  // 排序
  const sortConfig = ref<{ prop: string; order: 'ascending' | 'descending' | null }>({
    prop: '',
    order: null
  })

  // 表格数据
  const priceTableData = ref<MooketTableRow[]>([])
  const macroTableData = ref<MooketTableRow[]>([])

  // 列配置
  const columnConfigs = ref<ColumnConfig[]>([...priceColumnConfigs])

  // ==================== 选项数据 ====================
  const allFactoryCodes = ref<string[]>([])
  const allSupplyTypes = ref<string[]>([])
  const allOrigins = ref<string[]>([])
  const allProductCategories = ref<string[]>([])
  const allProductNames = ref<string[]>([])
  const allCurrencyTypes = ref<string[]>([])
  const allPriceTypes = ref<string[]>([])
  const allFeedingModes = ref<string[]>([])
  const allMacroFactorNames = ref<string[]>([])
  const allMacroCategoryPaths = ref<string[]>([])
  const allMacroUnits = ref<string[]>([])
  const allMacroPriceTypes = ref<string[]>([])
  const allMacroDates = ref<string[]>([])

  // ==================== SelectAll 状态 ====================
  const factoryCodeSelectAll = ref(false)
  const factoryCodeIndeterminate = ref(false)
  const supplyTypeSelectAll = ref(false)
  const supplyTypeIndeterminate = ref(false)
  const originSelectAll = ref(false)
  const originIndeterminate = ref(false)
  const productCategorySelectAll = ref(false)
  const productCategoryIndeterminate = ref(false)
  const productNameSelectAll = ref(false)
  const productNameIndeterminate = ref(false)
  const currencyTypeSelectAll = ref(false)
  const currencyTypeIndeterminate = ref(false)
  const priceTypeSelectAll = ref(false)
  const priceTypeIndeterminate = ref(false)
  const feedingModeSelectAll = ref(false)
  const feedingModeIndeterminate = ref(false)
  const macroFactorNameSelectAll = ref(false)
  const macroFactorNameIndeterminate = ref(false)
  const macroCategoryPathSelectAll = ref(false)
  const macroCategoryPathIndeterminate = ref(false)
  const macroUnitSelectAll = ref(false)
  const macroUnitIndeterminate = ref(false)
  const macroDateSelectAll = ref(false)
  const macroDateIndeterminate = ref(false)
  const macroPriceTypeSelectAll = ref(false)
  const macroPriceTypeIndeterminate = ref(false)

  // ==================== 工具函数 ====================
  const joinValues = (values: string[]): string | undefined => {
    return values.length > 0 ? values.join(',') : undefined
  }

  const normalizeSortField = (prop: string): string => {
    return sortFieldMap[prop] ?? prop
  }

  // ==================== 查询参数构建 ====================
  const buildPriceQueryParams = (page: number, pageSize: number): MooketPriceQueryParams => ({
    page,
    pageSize,
    keyword: searchKeyword.value || undefined,
    skuCode: undefined,
    factoryCode: joinValues(filterForm.value.factoryCodes),
    origin: joinValues(filterForm.value.origins),
    feedingMode: joinValues(filterForm.value.feedingModes),
    productCategory: joinValues(filterForm.value.productCategories),
    part: joinValues(filterForm.value.productNames),
    priceType: joinValues(filterForm.value.priceTypes),
    supplyType: joinValues(filterForm.value.supplyTypes),
    currencyType: joinValues(filterForm.value.currencyTypes),
    startDate: filterForm.value.updateDateRange?.[0],
    endDate: filterForm.value.updateDateRange?.[1],
    sortBy: normalizeSortField(sortConfig.value.prop),
    sortOrder:
      sortConfig.value.order === 'ascending'
        ? ('asc' as const)
        : sortConfig.value.order === 'descending'
          ? ('desc' as const)
          : undefined
  })

  const buildMacroQueryParams = (page: number, pageSize: number): MooketMacroQueryParams => ({
    page,
    pageSize,
    keyword: searchKeyword.value || undefined,
    factorName: joinValues(filterForm.value.macroFactorNames),
    categoryPath: joinValues(filterForm.value.macroCategoryPaths),
    productCategory: joinValues(filterForm.value.productCategories),
    unit: joinValues(filterForm.value.macroUnits),
    priceType: joinValues(filterForm.value.macroPriceTypes),
    date: joinValues(filterForm.value.macroDates),
    startDate: filterForm.value.updateDateRange?.[0],
    endDate: filterForm.value.updateDateRange?.[1],
    sortBy: normalizeSortField(sortConfig.value.prop),
    sortOrder:
      sortConfig.value.order === 'ascending'
        ? ('asc' as const)
        : sortConfig.value.order === 'descending'
          ? ('desc' as const)
          : undefined
  })

  // ==================== 数据加载 ====================
  const loadOptions = async () => {
    const result = await getMooketAllDistinctValues()
    if (!result.error && result.data) {
      allFactoryCodes.value = uniqueOptionValues(result.data.factoryCodes)
      // 字典共享字段：使用字典排序（如 现货/期货、牛产品/猪产品 等）
      allSupplyTypes.value = sortOptionsWithDict(
        'supplyTypes',
        uniqueOptionValues(result.data.supplyTypes)
      )
      allOrigins.value = sortOptionsWithDict('origins', uniqueOptionValues(result.data.origins))
      allProductCategories.value = sortOptionsWithDict(
        'productCategories',
        uniqueOptionValues(result.data.productCategories)
      )
      allProductNames.value = sortOptionsWithDict(
        'productNames',
        uniqueOptionValues(result.data.productNames)
      )
      allCurrencyTypes.value = sortOptionsWithDict(
        'currencyTypes',
        uniqueOptionValues(result.data.currencyTypes?.length ? result.data.currencyTypes : ['CNY'])
      )
      allPriceTypes.value = sortOptionsWithDict(
        'priceTypes',
        uniqueOptionValues(result.data.priceTypes)
      )
      allFeedingModes.value = sortOptionsWithDict(
        'feedingModes',
        uniqueOptionValues(result.data.feedingModes)
      )
      allMacroFactorNames.value = uniqueOptionValues(result.data.macroFactorNames)
      allMacroCategoryPaths.value = uniqueOptionValues(result.data.macroCategoryPaths)
      allMacroUnits.value = uniqueOptionValues(result.data.macroUnits)
      allMacroDates.value = uniqueOptionValues(result.data.macroDates)
      allMacroPriceTypes.value = sortOptionsWithDict(
        'macroPriceTypes',
        uniqueOptionValues(result.data.macroPriceTypes)
      )
    }
  }

  const loadData = async () => {
    loading.value = true
    try {
      if (isMacroMode.value) {
        const result = await getMooketMacroData(
          buildMacroQueryParams(pagination.value.current, pagination.value.size)
        )
        if (!result.error) {
          macroTableData.value = result.data
          pagination.value.total = result.total
          selectedRows.value = []
        } else {
          macroTableData.value = []
          pagination.value.total = 0
        }
        return
      }

      const result = await getMooketPrices(
        buildPriceQueryParams(pagination.value.current, pagination.value.size)
      )
      if (!result.error) {
        priceTableData.value = result.data
        pagination.value.total = result.total
        selectedRows.value = []
      } else {
        priceTableData.value = []
        pagination.value.total = 0
      }
    } finally {
      loading.value = false
    }
  }

  // ==================== 事件处理 ====================
  const handleToggleAll = (
    key: keyof FilterState,
    value: CheckboxValueType,
    allOptions: string[],
    indeterminateRef: Ref<boolean>
  ) => {
    const checked = value === true
    filterForm.value[key] = checked ? [...allOptions] : []
    indeterminateRef.value = false
  }

  const clearField = (key: keyof FilterState) => {
    filterForm.value[key] = []
    applyFilters()
  }

  const resetSelectState = () => {
    factoryCodeSelectAll.value = factoryCodeIndeterminate.value = false
    supplyTypeSelectAll.value = supplyTypeIndeterminate.value = false
    originSelectAll.value = originIndeterminate.value = false
    productCategorySelectAll.value = productCategoryIndeterminate.value = false
    productNameSelectAll.value = productNameIndeterminate.value = false
    currencyTypeSelectAll.value = currencyTypeIndeterminate.value = false
    priceTypeSelectAll.value = priceTypeIndeterminate.value = false
    feedingModeSelectAll.value = feedingModeIndeterminate.value = false
    macroFactorNameSelectAll.value = macroFactorNameIndeterminate.value = false
    macroCategoryPathSelectAll.value = macroCategoryPathIndeterminate.value = false
    macroUnitSelectAll.value = macroUnitIndeterminate.value = false
    macroDateSelectAll.value = macroDateIndeterminate.value = false
    macroPriceTypeSelectAll.value = macroPriceTypeIndeterminate.value = false
  }

  const handleSearch = () => {
    pagination.value.current = 1
    loadData()
  }

  const applyFilters = () => {
    pagination.value.current = 1
    loadData()
  }

  const resetFilters = () => {
    filterForm.value = createInitialFilterState()
    resetSelectState()
    pagination.value.current = 1
    loadData()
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

  const handleSortChange = ({
    prop,
    order
  }: {
    prop: string
    order: 'ascending' | 'descending' | null
  }) => {
    sortConfig.value = { prop, order }
    loadData()
  }

  const handleSelectionChange = (rows: MooketTableRow[]) => {
    selectedRows.value = rows.filter((row) => row.id)
  }

  const handleViewDetail = (row: MooketTableRow) => {
    currentRow.value = row
    detailVisible.value = true
  }

  const handleModeChange = () => {
    columnConfigs.value = isMacroMode.value ? [...macroColumnConfigs] : [...priceColumnConfigs]
    searchKeyword.value = ''
    filterForm.value = createInitialFilterState()
    resetSelectState()
    selectedRows.value = []
    detailVisible.value = false
    currentRow.value = null
    pagination.value.current = 1
    sortConfig.value = { prop: '', order: null }
    loadData()
  }

  // ==================== 筛选面板配置（拆分为独立 computed 利用 Vue 缓存） ====================
  const priceFilterGroups = computed<FilterGroup[]>(() => [
    {
      key: 'factoryCodes',
      label: '厂号',
      options: allFactoryCodes.value,
      selectAll: factoryCodeSelectAll,
      indeterminate: factoryCodeIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll('factoryCodes', value, allFactoryCodes.value, factoryCodeIndeterminate)
    },
    {
      key: 'supplyTypes',
      label: '供货类型',
      options: allSupplyTypes.value,
      selectAll: supplyTypeSelectAll,
      indeterminate: supplyTypeIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll('supplyTypes', value, allSupplyTypes.value, supplyTypeIndeterminate)
    },
    {
      key: 'origins',
      label: '产地',
      options: allOrigins.value,
      selectAll: originSelectAll,
      indeterminate: originIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll('origins', value, allOrigins.value, originIndeterminate)
    },
    {
      key: 'productCategories',
      label: '产品分类',
      options: allProductCategories.value,
      selectAll: productCategorySelectAll,
      indeterminate: productCategoryIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll(
          'productCategories',
          value,
          allProductCategories.value,
          productCategoryIndeterminate
        )
    },
    {
      key: 'productNames',
      label: '部位',
      options: allProductNames.value,
      selectAll: productNameSelectAll,
      indeterminate: productNameIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll('productNames', value, allProductNames.value, productNameIndeterminate)
    },
    {
      key: 'currencyTypes',
      label: '货币类型',
      options: allCurrencyTypes.value,
      selectAll: currencyTypeSelectAll,
      indeterminate: currencyTypeIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll('currencyTypes', value, allCurrencyTypes.value, currencyTypeIndeterminate)
    },
    {
      key: 'priceTypes',
      label: '价格类型',
      options: allPriceTypes.value,
      selectAll: priceTypeSelectAll,
      indeterminate: priceTypeIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll('priceTypes', value, allPriceTypes.value, priceTypeIndeterminate)
    },
    {
      key: 'feedingModes',
      label: '饲养方式',
      options: allFeedingModes.value,
      selectAll: feedingModeSelectAll,
      indeterminate: feedingModeIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll('feedingModes', value, allFeedingModes.value, feedingModeIndeterminate)
    }
  ])

  const macroFilterGroups = computed<FilterGroup[]>(() => [
    {
      key: 'macroFactorNames',
      label: '指标名称',
      options: allMacroFactorNames.value,
      selectAll: macroFactorNameSelectAll,
      indeterminate: macroFactorNameIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll(
          'macroFactorNames',
          value,
          allMacroFactorNames.value,
          macroFactorNameIndeterminate
        )
    },
    {
      key: 'macroCategoryPaths',
      label: '分类路径',
      options: allMacroCategoryPaths.value,
      selectAll: macroCategoryPathSelectAll,
      indeterminate: macroCategoryPathIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll(
          'macroCategoryPaths',
          value,
          allMacroCategoryPaths.value,
          macroCategoryPathIndeterminate
        )
    },
    {
      key: 'productCategories',
      label: '产品分类',
      options: allProductCategories.value,
      selectAll: productCategorySelectAll,
      indeterminate: productCategoryIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll(
          'productCategories',
          value,
          allProductCategories.value,
          productCategoryIndeterminate
        )
    },
    {
      key: 'macroUnits',
      label: '单位',
      options: allMacroUnits.value,
      selectAll: macroUnitSelectAll,
      indeterminate: macroUnitIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll('macroUnits', value, allMacroUnits.value, macroUnitIndeterminate)
    },
    {
      key: 'macroPriceTypes',
      label: '价格类型',
      options: allMacroPriceTypes.value,
      selectAll: macroPriceTypeSelectAll,
      indeterminate: macroPriceTypeIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll(
          'macroPriceTypes',
          value,
          allMacroPriceTypes.value,
          macroPriceTypeIndeterminate
        )
    },
    {
      key: 'macroDates',
      label: '日期',
      options: allMacroDates.value,
      selectAll: macroDateSelectAll,
      indeterminate: macroDateIndeterminate,
      onToggleAll: (value: CheckboxValueType) =>
        handleToggleAll('macroDates', value, allMacroDates.value, macroDateIndeterminate)
    }
  ])

  // 模式切换只做三元选择，不重建整个数组
  const filterGroups = computed<FilterGroup[]>(() =>
    isMacroMode.value ? macroFilterGroups.value : priceFilterGroups.value
  )

  // ==================== 列渲染配置 ====================
  const visibleColumns = computed<ColumnRenderConfig[]>(() => {
    return columnConfigs.value
      .filter((col) => col.visible)
      .map((col) => {
        const column: ColumnRenderConfig = {
          prop: col.prop,
          label: col.label,
          sortable: !['selection', 'index', 'actions', 'currency_type'].includes(col.prop)
        }

        if (col.prop === 'selection') {
          column.type = 'selection'
          column.width = 55
          return column
        }

        if (col.prop === 'index') {
          column.type = 'index'
          column.width = 60
          return column
        }

        if (col.prop === 'product_category') {
          column.width = 120
          column.formatter = (row) => renderProductCategory(row.product_category)
          return column
        }

        if (col.prop === 'supply_type') {
          column.width = 120
          column.formatter = (row) => renderSupplyType(row.supply_type)
          return column
        }

        if (col.prop === 'origin') {
          column.width = 120
          column.formatter = (row) => renderOrigin(row.origin)
          return column
        }

        if (col.prop === 'feeding_mode') {
          column.width = 120
          column.formatter = (row) => renderFeedingMode(row.feeding_mode)
          return column
        }

        if (col.prop === 'spot_price' || col.prop === 'metric_value') {
          column.width = 130
          column.align = 'right'
          column.formatter = (row: MooketTableRow) => {
            const value = col.prop === 'metric_value' ? row.metric_value : row.spot_price
            return formatPrice(value)
          }
          return column
        }

        if (col.prop === 'date') {
          column.width = 120
          column.formatter = (row) => formatDate(row.date)
          return column
        }

        if (col.prop === 'change_value') {
          column.width = 100
          column.align = 'right'
          column.formatter = (row) => formatNumber(row.change_value)
          return column
        }

        if (col.prop === 'change_ratio') {
          column.width = 100
          column.align = 'right'
          column.formatter = (row) => formatRatio(row.change_ratio)
          return column
        }

        if (col.prop === 'actions') {
          column.width = 120
          column.formatter = (row) => renderDetailButton(row, handleViewDetail)
          return column
        }

        return column
      })
  })

  // ==================== SelectAll 状态绑定 ====================
  const bindSelectState = (
    getter: () => string[],
    allOptions: Ref<string[]>,
    selectAll: Ref<boolean>,
    indeterminate: Ref<boolean>
  ) => {
    watch(getter, (value) => {
      selectAll.value = value.length === allOptions.value.length && allOptions.value.length > 0
      indeterminate.value = value.length > 0 && value.length < allOptions.value.length
    })
  }

  bindSelectState(
    () => filterForm.value.factoryCodes,
    allFactoryCodes,
    factoryCodeSelectAll,
    factoryCodeIndeterminate
  )
  bindSelectState(
    () => filterForm.value.supplyTypes,
    allSupplyTypes,
    supplyTypeSelectAll,
    supplyTypeIndeterminate
  )
  bindSelectState(() => filterForm.value.origins, allOrigins, originSelectAll, originIndeterminate)
  bindSelectState(
    () => filterForm.value.productCategories,
    allProductCategories,
    productCategorySelectAll,
    productCategoryIndeterminate
  )
  bindSelectState(
    () => filterForm.value.productNames,
    allProductNames,
    productNameSelectAll,
    productNameIndeterminate
  )
  bindSelectState(
    () => filterForm.value.currencyTypes,
    allCurrencyTypes,
    currencyTypeSelectAll,
    currencyTypeIndeterminate
  )
  bindSelectState(
    () => filterForm.value.priceTypes,
    allPriceTypes,
    priceTypeSelectAll,
    priceTypeIndeterminate
  )
  bindSelectState(
    () => filterForm.value.feedingModes,
    allFeedingModes,
    feedingModeSelectAll,
    feedingModeIndeterminate
  )
  bindSelectState(
    () => filterForm.value.macroFactorNames,
    allMacroFactorNames,
    macroFactorNameSelectAll,
    macroFactorNameIndeterminate
  )
  bindSelectState(
    () => filterForm.value.macroCategoryPaths,
    allMacroCategoryPaths,
    macroCategoryPathSelectAll,
    macroCategoryPathIndeterminate
  )
  bindSelectState(
    () => filterForm.value.macroUnits,
    allMacroUnits,
    macroUnitSelectAll,
    macroUnitIndeterminate
  )
  bindSelectState(
    () => filterForm.value.macroDates,
    allMacroDates,
    macroDateSelectAll,
    macroDateIndeterminate
  )
  bindSelectState(
    () => filterForm.value.macroPriceTypes,
    allMacroPriceTypes,
    macroPriceTypeSelectAll,
    macroPriceTypeIndeterminate
  )

  // ==================== 操作模块 ====================
  const { handleExport, handleBatchDelete } = useMooketTabOperations({
    isMacroMode,
    selectedRows,
    pagination,
    buildPriceQueryParams,
    buildMacroQueryParams,
    loadData,
    fetchPrices: getMooketPrices,
    fetchMacro: getMooketMacroData
  })

  // ==================== 初始化 ====================
  onMounted(async () => {
    columnConfigs.value = [...priceColumnConfigs]
    await loadOptions()
    await loadData()
  })

  return {
    // 状态
    isMacroMode,
    searchKeyword,
    filterForm,
    loading,
    selectedRows,
    columnConfigs,
    visibleColumns,
    filterGroups,
    pagination,
    priceTableData,
    macroTableData,
    currentRow,
    detailVisible,

    // 选项数据
    allFactoryCodes,
    allSupplyTypes,
    allOrigins,
    allProductCategories,
    allProductNames,
    allCurrencyTypes,
    allPriceTypes,
    allFeedingModes,
    allMacroFactorNames,
    allMacroCategoryPaths,
    allMacroUnits,
    allMacroPriceTypes,
    allMacroDates,

    // 方法
    handleSearch,
    applyFilters,
    resetFilters,
    handlePageChange,
    handleSizeChange,
    handleSortChange,
    handleSelectionChange,
    handleViewDetail,
    handleExport,
    handleBatchDelete,
    handleModeChange,
    clearField,

    // 暴露给外部模板使用的格式化函数
    formatProductCategory,
    formatPrice,
    formatDate,
    formatNumber,
    formatRatio
  }
}

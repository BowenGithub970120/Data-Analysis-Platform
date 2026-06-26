/**
 * useMooketTab 类型定义
 */

import type { Ref, ComputedRef } from 'vue'
import type { CheckboxValueType } from '@/utils/element'

export interface FilterGroup {
  key: string
  label: string
  options: string[]
  selectAll: Ref<boolean>
  indeterminate: Ref<boolean>
  onToggleAll: (value: CheckboxValueType) => void
}

export interface PaginationConfig {
  current: number
  size: number
  total: number
}

export interface MooketTableRow {
  id?: number
  sku_code: string
  factory_code: string
  supply_type: string
  origin: string
  product_category: string
  product_name?: string
  factor_name?: string
  spot_price?: number | null
  metric_value?: number | null
  currency_type: string
  unit?: string
  price_type: string
  date: string
  feeding_mode?: string
  compare_date?: string
  change_value?: number | null
  change_ratio?: number | null
  category_path?: string
  data_mode: 'price' | 'macro'
}

export interface MooketPriceQueryParams {
  page: number
  pageSize: number
  keyword?: string
  skuCode?: string
  factoryCode?: string
  origin?: string
  feedingMode?: string
  productCategory?: string
  part?: string
  priceType?: string
  supplyType?: string
  currencyType?: string
  startDate?: string
  endDate?: string
  sortBy?: string
  sortOrder?: 'asc' | 'desc'
}

export interface MooketMacroQueryParams {
  page: number
  pageSize: number
  keyword?: string
  factorName?: string
  categoryPath?: string
  productCategory?: string
  unit?: string
  priceType?: string
  date?: string
  startDate?: string
  endDate?: string
  sortBy?: string
  sortOrder?: 'asc' | 'desc'
}

export interface ColumnConfig {
  prop: string
  label: string
  visible: boolean
}

export interface ColumnRenderConfig {
  prop: string
  label: string
  sortable?: boolean
  width?: number
  minWidth?: number
  align?: string
  type?: string
  formatter?: (row: MooketTableRow) => any
}

export interface FilterState {
  factoryCodes: string[]
  supplyTypes: string[]
  origins: string[]
  productCategories: string[]
  productNames: string[]
  currencyTypes: string[]
  priceTypes: string[]
  feedingModes: string[]
  updateDateRange: (string | undefined)[] | null
  macroFactorNames: string[]
  macroCategoryPaths: string[]
  macroUnits: string[]
  macroPriceTypes: string[]
  macroDates: string[]
}

export interface SelectAllState {
  selectAll: Ref<boolean>
  indeterminate: Ref<boolean>
}

export interface UseMooketTabReturn {
  // 状态
  isMacroMode: Ref<boolean>
  searchKeyword: Ref<string>
  filterForm: Ref<FilterState>
  loading: Ref<boolean>
  selectedRows: Ref<MooketTableRow[]>
  columnConfigs: Ref<ColumnConfig[]>
  visibleColumns: ComputedRef<ColumnRenderConfig[]>
  filterGroups: ComputedRef<FilterGroup[]>
  pagination: PaginationConfig | null
  priceTableData: Ref<MooketTableRow[]>
  macroTableData: Ref<MooketTableRow[]>
  currentRow: Ref<MooketTableRow | null>
  detailVisible: Ref<boolean>

  // 选项数据
  allFactoryCodes: Ref<string[]>
  allSupplyTypes: Ref<string[]>
  allOrigins: Ref<string[]>
  allProductCategories: Ref<string[]>
  allProductNames: Ref<string[]>
  allCurrencyTypes: Ref<string[]>
  allPriceTypes: Ref<string[]>
  allFeedingModes: Ref<string[]>
  allMacroFactorNames: Ref<string[]>
  allMacroCategoryPaths: Ref<string[]>
  allMacroUnits: Ref<string[]>
  allMacroPriceTypes: Ref<string[]>
  allMacroDates: Ref<string[]>

  // 方法
  handleSearch: () => void
  applyFilters: () => void
  resetFilters: () => void
  handlePageChange: (page: number) => void
  handleSizeChange: (size: number) => void
  handleSortChange: (params: { prop: string; order: 'ascending' | 'descending' | null }) => void
  handleSelectionChange: (rows: MooketTableRow[]) => void
  handleViewDetail: (row: MooketTableRow) => void
  handleExport: () => Promise<void>
  handleBatchDelete: () => Promise<void>
  handleModeChange: () => void
  clearField: (key: keyof FilterState) => void
}

/**
 * 行情数据筛选相关类型定义
 * 从 useMarketFilters.ts 提取，避免模块交叉引用
 */

export interface FilterOptions {
  factoryNumbers: string[]
  productNames: string[]
  supplyTypes: string[]
  locations: string[]
  warehouses: string[]
  parts: string[]

  categories?: string[]
  grades?: string[]
  feedingMethods?: string[]
  currencyTypes?: string[]
  productCategories?: string[]
  macroFactorNames?: string[]
  macroCategoryPaths?: string[]
  macroUnits?: string[]
  macroDates?: string[]
  dataSources?: string[]
  factorNames?: string[]
  dataCalibers?: string[]
}

export type MarketDataSource = 'roujiaosuo' | 'beefo' | 'mooket' | 'import-data'

export interface ImportDataSheet {
  sheet_name: string
  columns: string[]
  row_count: number
  error?: string
}

export interface CacheStatus {
  cached: boolean
  valid: boolean
  timestamp: number
}

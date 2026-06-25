/**
 * 行情数据筛选项管理（共享给行情数据和行情图表使用）
 *
 * 核心思路：
 * 1. 筛选项从数据库去重获取（不是从样本数据）
 * 2. 行情数据和行情图表共享同一套筛选项（避免重复加载）
 * 3. 支持缓存机制，减少重复请求
 */

import { ref, computed } from 'vue'
import { getAllDistinctValues } from '@/api/market/market-data'
import { getBeefoChinaAllDistinctValues } from '@/api/beef/beefo-data'
import { getMooketAllDistinctValues } from '@/api/other/mooket-data'
import {
  analyzeMarketInsightExcel,
  getMarketInsightHistoryTable,
  type MarketInsightSheetAnalysis,
  type MarketInsightHistoryFilterOption
} from '@/api/market/market-insight'
import { logger } from '@/utils/logger'
import { getErrorMessage } from '@/utils/error'
import type { FilterOptions, MarketDataSource, ImportDataSheet } from './marketFilterTypes'
export type { FilterOptions, MarketDataSource, ImportDataSheet } from './marketFilterTypes'

// 缓存数据（全局共享）
const roujiaosuoCache = ref<FilterOptions | null>(null)
const beefoCache = ref<FilterOptions | null>(null)
const mooketCache = ref<FilterOptions | null>(null)
const cacheTimestamp = ref<Record<MarketDataSource, number>>({
  roujiaosuo: 0,
  beefo: 0,
  mooket: 0,
  'import-data': 0
})

// 缓存有效期（5分钟）
const CACHE_DURATION = 5 * 60 * 1000

// ==================== 单例状态（模块作用域，所有调用方共享）====================
// 这样 useMarketFilters() 在 index.vue 和 FilterPanel.vue 中返回的是同一份状态

const loading = ref(false)
const error = ref<string | null>(null)

// 肉交所筛选项
const roujiaosuoOptions = ref<FilterOptions>({
  factoryNumbers: [],
  productNames: [],
  supplyTypes: [],
  locations: [],
  warehouses: [],
  parts: []
})

// 必孚筛选项
const beefoOptions = ref<FilterOptions>({
  factoryNumbers: [],
  productNames: [],
  supplyTypes: [],
  locations: [],
  warehouses: [],
  parts: []
})

// 牧集筛选项
const mooketOptions = ref<FilterOptions>({
  factoryNumbers: [],
  productNames: [],
  supplyTypes: [],
  locations: [],
  warehouses: [],
  parts: [],
  productCategories: [],
  macroFactorNames: [],
  macroCategoryPaths: [],
  macroUnits: [],
  macroDates: []
})

// 牛肉进口 Sheet 列表
const importDataSheets = ref<MarketInsightSheetAnalysis[]>([])
// 当前选中的牛肉进口 Sheet 名称
const currentImportDataSheetName = ref<string>('商务部')

// 牛肉进口筛选项（固定值）
const importDataOptions = ref({
  dataSources: [] as string[],
  factorNames: [] as string[],
  dataCalibers: [] as string[],
  productCategories: [] as string[]
})

/**
 * 行情筛选项管理 Hook（单例模式）
 * 所有调用方共享同一份状态，避免重复加载和数据不一致
 */
export function useMarketFilters() {
  /**
   * 检查缓存是否有效
   */
  const isCacheValid = (dataSource: MarketDataSource): boolean => {
    const now = Date.now()
    const timestamp = cacheTimestamp.value[dataSource]
    return now - timestamp < CACHE_DURATION
  }

  /**
   * 加载肉交所筛选项（支持缓存）
   */
  const loadRoujiaosuoOptions = async (forceRefresh = false) => {
    // 如果缓存有效且不强制刷新，直接使用缓存
    if (!forceRefresh && roujiaosuoCache.value && isCacheValid('roujiaosuo')) {
      roujiaosuoOptions.value = roujiaosuoCache.value
      return { success: true, data: roujiaosuoCache.value }
    }

    loading.value = true
    error.value = null

    try {
      // 尝试使用新API获取去重值
      const result = await getAllDistinctValues()

      if (result.error) {
        logger.warn('⚠️ 新API不可用，使用降级方案')
        return await loadRoujiaosuoOptionsFromSample()
      }

      // 检查返回的数据是否有效
      const hasValidData =
        result.data &&
        (result.data.factoryNumbers?.length > 0 ||
          result.data.productNames?.length > 0 ||
          result.data.supplyTypes?.length > 0 ||
          result.data.locations?.length > 0 ||
          result.data.warehouses?.length > 0)

      if (!hasValidData) {
        logger.warn('⚠️ 新API返回空数据，使用降级方案（从样本数据提取）')
        return await loadRoujiaosuoOptionsFromSample()
      }

      // 处理空值：将 null/undefined 转换为空字符串，并添加到列表末尾
      const processValues = (values: (string | number | null | undefined)[]): string[] => {
        if (!values || values.length === 0) return []
        const nonEmptyValues = values
          .filter((v) => v !== null && v !== undefined && v !== '')
          .map(String)
          .sort()
        const hasEmpty = values.some((v) => v === null || v === undefined || v === '')
        return hasEmpty ? [...nonEmptyValues, ''] : nonEmptyValues
      }

      const options: FilterOptions = {
        factoryNumbers: processValues(result.data.factoryNumbers || []),
        productNames: processValues(result.data.productNames || []),
        categories: processValues(result.data.categories || []), // 修复：添加 categories 字段
        supplyTypes: processValues(result.data.supplyTypes || []),
        locations: processValues(result.data.locations || []),
        warehouses: processValues(result.data.warehouses || []),
        parts: []
      }

      // 更新缓存
      roujiaosuoCache.value = options
      cacheTimestamp.value.roujiaosuo = Date.now()
      roujiaosuoOptions.value = options

      return { success: true, data: options }
    } catch (err: unknown) {
      // 降级方案：从样本数据提取（异常兜底）
      logger.warn('⚠️ 新API异常，使用降级方案（从样本数据提取）:', err)
      return await loadRoujiaosuoOptionsFromSample()
    } finally {
      loading.value = false
    }
  }

  /**
   * 降级方案：从样本数据提取肉交所筛选项
   */
  const loadRoujiaosuoOptionsFromSample = async () => {
    try {
      const { getProducts } = await import('@/api/market/market-data')
      const result = await getProducts({ page: 1, pageSize: 5000 })

      if (!result.data || result.data.length === 0) {
        throw new Error('无法获取样本数据')
      }

      const data = result.data as Record<string, unknown>[]

      // 统一处理厂号：将 "/" 和 "-" 视为空白
      const normalizeFactoryNumber = (value: unknown): string | null => {
        if (!value) return null
        const str = String(value).trim()
        if (str === '' || str === '/' || str === '-') return null
        return str
      }

      // 提取各字段的去重值
      const extractDistinct = (
        field: string,
        normalize?: (v: unknown) => string | null
      ): string[] => {
        const values = new Set<string>()
        let hasEmpty = false

        data.forEach((item) => {
          const value = normalize ? normalize(item[field]) : item[field]
          if (value && String(value).trim()) {
            values.add(String(value).trim())
          } else {
            hasEmpty = true
          }
        })

        const sorted = Array.from(values).sort()
        return hasEmpty ? [...sorted, ''] : sorted
      }

      const options: FilterOptions = {
        factoryNumbers: extractDistinct('厂号', normalizeFactoryNumber),
        productNames: extractDistinct('产品名称'),
        categories: extractDistinct('产品分类'), // 修复：添加 categories 字段
        supplyTypes: extractDistinct('供货类型'),
        locations: extractDistinct('产地'),
        warehouses: extractDistinct('仓库'),
        parts: []
      }

      // 更新缓存
      roujiaosuoCache.value = options
      cacheTimestamp.value.roujiaosuo = Date.now()
      roujiaosuoOptions.value = options

      return { success: true, data: options }
    } catch (err: unknown) {
      error.value = getErrorMessage(err) || '加载肉交所筛选项失败'
      logger.error('❌ 加载肉交所筛选项失败:', err)
      return { success: false, error: error.value }
    }
  }

  /**
   * 加载必孚筛选项（支持缓存）
   */
  const loadBeefoOptions = async (forceRefresh = false) => {
    // 如果缓存有效且不强制刷新，直接使用缓存
    if (!forceRefresh && beefoCache.value && isCacheValid('beefo')) {
      beefoOptions.value = beefoCache.value
      return { success: true, data: beefoCache.value }
    }

    loading.value = true
    error.value = null

    try {
      // 尝试使用新API获取去重值
      const result = await getBeefoChinaAllDistinctValues()

      if (result.error) {
        logger.warn('⚠️ 新API不可用，使用降级方案')
        return await loadBeefoOptionsFromSample()
      }

      // 检查返回的数据是否有效
      const hasValidData =
        result.data &&
        (result.data.supplyTypes?.length > 0 ||
          result.data.locations?.length > 0 ||
          result.data.parts?.length > 0 ||
          result.data.factoryNumbers?.length > 0)

      if (!hasValidData) {
        logger.warn('⚠️ 新API返回空数据，使用降级方案（从样本数据提取）')
        return await loadBeefoOptionsFromSample()
      }

      // 处理空值
      const processValues = (values: (string | number | null | undefined)[]): string[] => {
        if (!values || values.length === 0) return []
        const nonEmptyValues = values
          .filter((v) => v !== null && v !== undefined && v !== '')
          .map(String)
          .sort()
        const hasEmpty = values.some((v) => v === null || v === undefined || v === '')
        return hasEmpty ? [...nonEmptyValues, ''] : nonEmptyValues
      }

      const options: FilterOptions = {
        factoryNumbers: processValues(result.data.factoryNumbers || []),
        productNames: [],
        supplyTypes: processValues(result.data.supplyTypes || []),
        locations: processValues(result.data.locations || []),
        warehouses: [],
        parts: processValues(result.data.parts || []),
        grades: processValues(result.data.grades || []),
        feedingMethods: processValues(result.data.feedingMethods || []),
        currencyTypes: processValues(result.data.currencyTypes || [])
      }

      // 更新缓存
      beefoCache.value = options
      cacheTimestamp.value.beefo = Date.now()
      beefoOptions.value = options

      return { success: true, data: options }
    } catch (err: unknown) {
      // 降级方案：从样本数据提取（异常兜底）
      logger.warn('⚠️ 新API异常，使用降级方案（从样本数据提取）:', err)
      return await loadBeefoOptionsFromSample()
    } finally {
      loading.value = false
    }
  }

  /**
   * 降级方案：从样本数据提取必孚筛选项
   */
  const loadBeefoOptionsFromSample = async () => {
    try {
      const { getBeefoChinaProducts } = await import('@/api/beef/beefo-data')
      const result = await getBeefoChinaProducts({ page: 1, pageSize: 5000 })

      if (!result.data || result.data.length === 0) {
        throw new Error('无法获取样本数据')
      }

      const data = result.data as Record<string, unknown>[]

      // 统一处理厂号：将 "/" 和 "-" 视为空白
      const normalizeFactoryNumber = (value: unknown): string | null => {
        if (!value) return null
        const str = String(value).trim()
        if (str === '' || str === '/' || str === '-') return null
        return str
      }

      // 提取各字段的去重值
      const extractDistinct = (
        field: string,
        normalize?: (v: unknown) => string | null
      ): string[] => {
        const values = new Set<string>()
        let hasEmpty = false

        data.forEach((item) => {
          const value = normalize ? normalize(item[field]) : item[field]
          if (value && String(value).trim()) {
            values.add(String(value).trim())
          } else {
            hasEmpty = true
          }
        })

        const sorted = Array.from(values).sort()
        return hasEmpty ? [...sorted, ''] : sorted
      }

      const options: FilterOptions = {
        factoryNumbers: extractDistinct('厂号', normalizeFactoryNumber),
        productNames: [],
        supplyTypes: extractDistinct('供货类型'),
        locations: extractDistinct('产地'),
        warehouses: [],
        parts: extractDistinct('部位'),
        grades: extractDistinct('等级'),
        feedingMethods: extractDistinct('饲养方式'),
        currencyTypes: extractDistinct('货币类型')
      }

      // 更新缓存
      beefoCache.value = options
      cacheTimestamp.value.beefo = Date.now()
      beefoOptions.value = options

      return { success: true, data: options }
    } catch (err: unknown) {
      error.value = getErrorMessage(err) || '加载必孚筛选项失败'
      logger.error('❌ 加载必孚筛选项失败:', err)
      return { success: false, error: error.value }
    }
  }

  /**
   * 加载牧集筛选项（支持缓存）
   */
  const loadMooketOptions = async (forceRefresh = false) => {
    if (!forceRefresh && mooketCache.value && isCacheValid('mooket')) {
      mooketOptions.value = mooketCache.value
      return { success: true, data: mooketCache.value }
    }

    loading.value = true
    error.value = null

    try {
      const result = await getMooketAllDistinctValues()

      if (result.error) {
        logger.warn('⚠️ 牧集去重接口不可用，使用降级方案')
        return await loadMooketOptionsFromSample()
      }

      const hasValidData =
        result.data &&
        (result.data.factoryCodes?.length > 0 ||
          result.data.productNames?.length > 0 ||
          result.data.supplyTypes?.length > 0 ||
          result.data.origins?.length > 0 ||
          result.data.priceTypes?.length > 0)

      if (!hasValidData) {
        logger.warn('⚠️ 牧集去重接口返回空数据，使用降级方案（从样本数据提取）')
        return await loadMooketOptionsFromSample()
      }

      const processValues = (values: (string | number | null | undefined)[]): string[] => {
        if (!values || values.length === 0) return []
        const nonEmptyValues = values
          .filter((v) => v !== null && v !== undefined && v !== '')
          .map(String)
          .sort()
        const hasEmpty = values.some((v) => v === null || v === undefined || v === '')
        return hasEmpty ? [...nonEmptyValues, ''] : nonEmptyValues
      }

      const options: FilterOptions = {
        factoryNumbers: processValues(result.data.factoryCodes || []),
        productNames: processValues(result.data.productNames || []),
        supplyTypes: processValues(result.data.supplyTypes || []),
        locations: processValues(result.data.origins || []),
        warehouses: processValues(result.data.priceTypes || []),
        parts: [],
        productCategories: processValues(result.data.productCategories || []),
        // 牧集宏观数据筛选项
        macroFactorNames: processValues(result.data.macroFactorNames || []),
        macroCategoryPaths: processValues(result.data.macroCategoryPaths || []),
        macroUnits: processValues(result.data.macroUnits || []),
        macroDates: processValues(result.data.macroDates || [])
      }

      mooketCache.value = options
      cacheTimestamp.value.mooket = Date.now()
      mooketOptions.value = options

      return { success: true, data: options }
    } catch (err: unknown) {
      logger.warn('⚠️ 新API异常，使用牧集筛选项降级方案（从样本数据提取）:', err)
      return await loadMooketOptionsFromSample()
    } finally {
      loading.value = false
    }
  }

  /**
   * 降级方案：从样本数据提取牧集筛选项
   */
  const loadMooketOptionsFromSample = async () => {
    try {
      const { getMooketPrices } = await import('@/api/other/mooket-data')
      const result = await getMooketPrices({ page: 1, pageSize: 5000 })

      if (!result.data || result.data.length === 0) {
        throw new Error('无法获取牧集样本数据')
      }

      const data = result.data as Record<string, unknown>[]

      const extractDistinct = (getter: (item: Record<string, unknown>) => unknown): string[] => {
        const values = new Set<string>()
        let hasEmpty = false

        data.forEach((item) => {
          const value = getter(item)
          if (value !== null && value !== undefined && String(value).trim()) {
            values.add(String(value).trim())
          } else {
            hasEmpty = true
          }
        })

        const sorted = Array.from(values).sort()
        return hasEmpty ? [...sorted, ''] : sorted
      }

      const options: FilterOptions = {
        factoryNumbers: extractDistinct((item) => item.factory_code),
        productNames: extractDistinct((item) => item.product_name),
        supplyTypes: extractDistinct((item) => item.supply_type || item.price_type),
        locations: extractDistinct((item) => item.origin),
        warehouses: extractDistinct((item) => item.price_type),
        parts: [],
        productCategories: [],
        // 牧集宏观数据筛选项（从样本数据提取）
        macroFactorNames: [],
        macroCategoryPaths: [],
        macroUnits: [],
        macroDates: []
      }

      mooketCache.value = options
      cacheTimestamp.value.mooket = Date.now()
      mooketOptions.value = options

      return { success: true, data: options }
    } catch (err: unknown) {
      error.value = getErrorMessage(err) || '加载牧集筛选项失败'
      logger.error('❌ 加载牧集筛选项失败:', err)
      return { success: false, error: error.value }
    }
  }

  /**
   * 加载牛肉进口 Sheet 列表（汇易网、商务部、海关总署等）
   * 与 market-analysis/data 页面的 ImportDataTab.vue 保持一致
   */
  const loadImportDataSheets = async () => {
    try {
      const analyzeResult = await analyzeMarketInsightExcel()

      if (analyzeResult.error) {
        logger.warn('⚠️ 获取牛肉进口数据源列表失败:', analyzeResult.error)
        importDataSheets.value = []
        return { success: true, data: [] }
      }

      const sheets: MarketInsightSheetAnalysis[] = analyzeResult.data?.sheets || []

      if (sheets.length === 0) {
        logger.warn('⚠️ 牛肉进口数据为空，未上传 Excel 文件')
        importDataSheets.value = []
        return { success: true, data: [] }
      }

      importDataSheets.value = sheets

      // 设置默认选中的 Sheet（如果有错误则跳过）
      const validSheet = sheets.find((s) => !s.error)
      if (validSheet) {
        currentImportDataSheetName.value = validSheet.sheet_name
      }

      return { success: true, data: sheets }
    } catch (err: unknown) {
      error.value = getErrorMessage(err) || '加载牛肉进口 Sheet 列表失败'
      logger.error('❌ 加载牛肉进口 Sheet 列表失败:', err)
      importDataSheets.value = []
      return { success: false, error: error.value }
    }
  }

  /**
   * 加载指定 Sheet 的牛肉进口筛选项
   * 与 market-analysis/data 页面的 ImportDataTab.vue 保持一致
   */
  const loadImportDataSheetOptions = async (sheetName: string) => {
    try {
      const historyResult = await getMarketInsightHistoryTable({
        sheet_name: sheetName,
        page: 1,
        page_size: 1
      })

      if (historyResult.error) {
        logger.warn('⚠️ 获取牛肉进口筛选选项失败:', historyResult.error)
        // 降级：使用 Sheet 名称作为数据源
        importDataOptions.value = {
          dataSources: importDataSheets.value.map((s) => s.sheet_name),
          factorNames: [],
          dataCalibers: [],
          productCategories: []
        }
        return { success: true, data: importDataOptions.value }
      }

      const filterOptions: MarketInsightHistoryFilterOption[] =
        historyResult.data?.filter_options || []

      // 转换为 FilterOptions 格式
      const dataSources: string[] = []
      const productCategories: string[] = []
      const factorNames: string[] = []
      const dataCalibers: string[] = []

      for (const filter of filterOptions) {
        if (filter.field === 'region_scope') {
          // 地区范围：country=按产地, province=按省份（保存原始值，显示时做映射）
          dataSources.push(...filter.options)
        } else if (filter.field === 'metric_name') {
          // 指标名称（后端字段名为 metric_name）
          factorNames.push(...filter.options)
        } else if (filter.field === 'caliber') {
          // 数据口径（后端字段名为 caliber）
          dataCalibers.push(...filter.options)
        } else if (filter.field === 'product_category') {
          // 产品分类（后端字段名为 product_category）
          productCategories.push(...filter.options)
        }
        // 其他字段（如 region_name 等）暂不纳入筛选项
      }

      // 如果没有从 API 获取到选项，使用 Sheet 名称作为数据源
      if (dataSources.length === 0) {
        dataSources.push(...importDataSheets.value.map((s) => s.sheet_name))
      }

      importDataOptions.value = {
        dataSources,
        factorNames,
        dataCalibers,
        productCategories
      }

      return {
        success: true,
        data: importDataOptions.value,
        filterOptions
      }
    } catch (err: unknown) {
      error.value = getErrorMessage(err) || '加载牛肉进口筛选项失败'
      logger.error('❌ 加载牛肉进口筛选项失败:', err)

      // 发生错误时返回空选项
      importDataOptions.value = {
        dataSources: [],
        factorNames: [],
        dataCalibers: [],
        productCategories: []
      }

      return { success: false, error: error.value }
    }
  }

  /**
   * 加载牛肉进口筛选项（从 market-insight API 获取动态选项）
   * 与 market-analysis/data 页面的 ImportDataTab.vue 保持一致
   * 先加载 Sheet 列表，再加载第一个 Sheet 的筛选选项
   */
  const loadImportDataOptions = async () => {
    // 1. 先加载 Sheet 列表
    const sheetsResult = await loadImportDataSheets()
    if (!sheetsResult.success || importDataSheets.value.length === 0) {
      return sheetsResult
    }

    // 2. 再加载第一个有效 Sheet 的筛选选项
    const validSheet = importDataSheets.value.find((s) => !s.error) || importDataSheets.value[0]
    return await loadImportDataSheetOptions(validSheet.sheet_name)
  }

  /**
   * 切换牛肉进口 Sheet 时调用此方法重新加载筛选项
   */
  const switchImportDataSheet = async (sheetName: string) => {
    currentImportDataSheetName.value = sheetName
    return await loadImportDataSheetOptions(sheetName)
  }

  /**
   * 根据数据源加载筛选项
   */
  const loadOptions = async (dataSource: MarketDataSource, forceRefresh = false) => {
    if (dataSource === 'roujiaosuo') {
      return await loadRoujiaosuoOptions(forceRefresh)
    }
    if (dataSource === 'beefo') {
      return await loadBeefoOptions(forceRefresh)
    }
    if (dataSource === 'import-data') {
      return await loadImportDataOptions()
    }
    return await loadMooketOptions(forceRefresh)
  }

  /**
   * 清除缓存
   */
  const clearCache = (dataSource?: MarketDataSource) => {
    if (!dataSource || dataSource === 'roujiaosuo') {
      roujiaosuoCache.value = null
      cacheTimestamp.value.roujiaosuo = 0
    }
    if (!dataSource || dataSource === 'beefo') {
      beefoCache.value = null
      cacheTimestamp.value.beefo = 0
    }
    if (!dataSource || dataSource === 'mooket') {
      mooketCache.value = null
      cacheTimestamp.value.mooket = 0
    }
  }

  /**
   * 获取缓存状态
   */
  const getCacheStatus = computed(() => ({
    roujiaosuo: {
      cached: !!roujiaosuoCache.value,
      valid: isCacheValid('roujiaosuo'),
      timestamp: cacheTimestamp.value.roujiaosuo
    },
    beefo: {
      cached: !!beefoCache.value,
      valid: isCacheValid('beefo'),
      timestamp: cacheTimestamp.value.beefo
    },
    mooket: {
      cached: !!mooketCache.value,
      valid: isCacheValid('mooket'),
      timestamp: cacheTimestamp.value.mooket
    }
  }))

  return {
    loading,
    error,
    roujiaosuoOptions,
    beefoOptions,
    mooketOptions,
    importDataOptions,
    importDataSheets,
    currentImportDataSheetName,
    loadRoujiaosuoOptions,
    loadBeefoOptions,
    loadMooketOptions,
    loadImportDataOptions,
    loadImportDataSheets,
    loadImportDataSheetOptions,
    switchImportDataSheet,
    loadOptions,
    clearCache,
    cacheStatus: getCacheStatus
  }
}

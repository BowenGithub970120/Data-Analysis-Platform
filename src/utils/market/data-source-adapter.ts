/**
 * 数据源适配器 - 统一抽象三个数据源（肉交所/必孚/牧集/牛肉进口）的差异
 *
 * 解决的问题：
 * 1. API 函数不同：getProducts / getBeefoChinaProducts / getMooketPrices / previewProjectSeries
 * 2. 字段命名差异：中文字段 vs 英文下划线字段
 * 3. 筛选维度不同：不同数据源有不同的筛选项组合
 * 4. 日期/价格字段不同： 更新时间/date, 价格_元_吨/价格/spot_price
 *
 * 使用方式：
 * const adapter = DATA_SOURCE_ADAPTERS[filterForm.dataSource]
 * const result = await adapter.loadData(params)
 * const date = adapter.getDate(item)
 * const price = adapter.getPrice(item)
 * const combinations = generateCombinations(adapter, filterForm.xxx)
 */

import type { MarketDataSource } from '@/composables/useMarketFilters'

// ─── 类型定义 ───────────────────────────────────────────────────────────

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export type DataItem = Record<string, any>
export type FilterRecord = Record<string, string | null>

/** 筛选维度配置 */
export interface FilterDimension {
  /** 筛选字段在 item 上的 key */
  fieldKey: string
  /** 标签显示名 */
  labelName: string
  /** 是否映射空值（mooket 使用 __EMPTY__ 标记空白） */
  mapEmpty?: boolean
}

/** 数据源适配器接口 */
export interface DataSourceAdapter {
  /** 数据源标识 */
  key: MarketDataSource
  /** 数据源中文名（用于日志） */
  label: string
  /** 加载数据的 API 函数 */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  loadData: (params: Record<string, any>) => Promise<{ data: DataItem[] }>
  /** 从 item 获取日期字段 */
  getDate: (item: DataItem) => string
  /** 从 item 获取价格字段 */
  getPrice: (item: DataItem) => number
  /** 获取数据单位（如 '元/千克', '美元/吨', '%' 等） */
  getUnit?: (data: DataItem[]) => string
  /** 筛选维度列表（顺序决定嵌套循环顺序） */
  dimensions: FilterDimension[]
  /** 所有筛选项字段的 key 列表（用于 isFilterMatch） */
  filterFieldKeys: string[]
}

// ─── 工具函数 ───────────────────────────────────────────────────────────

/**
 * 生成筛选组合的通用函数
 * 替代原来 generateFilterCombinations 中的三套五层嵌套循环
 */
export function generateCombinations(
  adapter: DataSourceAdapter,
  selectedValues: Record<string, string[]>,
  processOptions: (options: string[], mapEmpty?: boolean) => (string | null)[]
): { label: string; filters: FilterRecord }[] {
  const result: { label: string; filters: FilterRecord }[] = []

  // 提取每个维度的值列表
  // - 如果选择了值：展开"全部(__ALL__)"为 null，表示不筛选此维度
  // - 如果没有选择任何值：返回 [null]，表示不筛选此维度（生成所有数据的聚合）
  const dimensionValues: (string | null)[][] = adapter.dimensions.map((dim) => {
    const selected = selectedValues[dim.fieldKey] || []
    return selected.length > 0 ? processOptions(selected, dim.mapEmpty) : [null]
  })

  // 如果没有任何维度被选择，返回空（要求用户至少选择一个筛选条件）
  const hasAnySelection = adapter.dimensions.some(
    (dim) => (selectedValues[dim.fieldKey] || []).length > 0
  )
  if (!hasAnySelection) {
    return []
  }

  // 笛卡尔积：遍历所有维度组合
  const cartesianProduct = <T>(arrays: T[][]): T[][] => {
    return arrays.reduce((acc, arr) => acc.flatMap((x) => arr.map((y) => [...x, y])), [[]] as T[][])
  }

  const combinations = cartesianProduct(dimensionValues)

  for (const combo of combinations) {
    const filters: FilterRecord = {}
    const labelParts: string[] = []

    for (let i = 0; i < adapter.dimensions.length; i++) {
      const dim = adapter.dimensions[i]
      const value = combo[i]
      filters[dim.fieldKey] = value

      if (value !== null) {
        labelParts.push(`${dim.labelName}:${value || '(空白)'}`)
      }
    }

    const label = labelParts.length > 0 ? labelParts.join(' | ') : '全部数据'
    result.push({ label, filters })
  }

  return result
}

// ─── API 函数导入 ──────────────────────────────────────────────────────

import { getProducts as apiGetProducts } from '@/api/market/market-data'
import { getBeefoChinaProducts as apiGetBeefoChinaProducts } from '@/api/beef/beefo-data'
import { getMarketPrices as apiGetMarketPrices } from '@/api/market/market-price'
import { getMacroData as apiGetMacroData } from '@/api/market/macro-data'
import { getMarketInsightHistoryTable as apiGetMarketInsightHistoryTable } from '@/api/market/market-insight'

// ─── P1-6 修复：ISO 货币代码 → 可读中文单位映射 ──────────────────────────
const CURRENCY_UNIT_MAP: Record<string, string> = {
  CNY: '元/千克',
  USD: '美元/千克',
  BRL: '雷亚尔/千克',
  AUD: '澳元/千克',
  ARS: '阿根廷比索/千克',
  EUR: '欧元/千克'
}

/**
 * P2-1: 根据筛选表单获取对应的适配器
 * 消除 useChartData.ts 中 4 处重复的 if/else 适配器选择逻辑
 */
export function getAdapter(filterForm: {
  dataSource: MarketDataSource
  mooket?: { isMacroMode?: boolean }
}): DataSourceAdapter {
  if (filterForm.dataSource === 'mooket' && filterForm.mooket?.isMacroMode) {
    return MOOKET_ADAPTERS.macro
  }
  if (filterForm.dataSource === 'mooket') {
    return MOOKET_ADAPTERS.price
  }
  return DATA_SOURCE_ADAPTERS[filterForm.dataSource]
}

// ─── 数据源适配器实现 ──────────────────────────────────────────────────

// 牧集价格数据适配器
const mooketPriceAdapter: DataSourceAdapter = {
  key: 'mooket',
  label: '牧集-价格',
  loadData: (params) =>
    apiGetMarketPrices({ ...params, dataSource: '牧集数据' }) as Promise<{ data: DataItem[] }>,
  getDate: (item) => (item.date || item.更新时间 || '') as string,
  getPrice: (item) => (item.price ?? item.价格 ?? 0) as number,
  // P1-6 修复：将 ISO 货币代码映射为可读中文单位
  getUnit: (data) => {
    const firstItem = data[0]
    if (firstItem) {
      const raw = firstItem.currency_type || ''
      return CURRENCY_UNIT_MAP[raw] || `${raw}/千克`
    }
    return '元/千克'
  },
  dimensions: [
    { fieldKey: 'factory_code', labelName: '厂号' },
    { fieldKey: 'product_name', labelName: '产品' },
    { fieldKey: 'supply_type', labelName: '类型' },
    { fieldKey: 'origin', labelName: '产地' },
    { fieldKey: 'price_type', labelName: '价格类型' }
  ],
  filterFieldKeys: ['factory_code', 'product_name', 'supply_type', 'origin', 'price_type']
}

// 牧集宏观数据适配器
const mooketMacroAdapter: DataSourceAdapter = {
  key: 'mooket',
  label: '牧集-宏观',
  loadData: (params) => apiGetMacroData(params) as Promise<{ data: DataItem[] }>,
  getDate: (item) => (item.date || item.更新时间 || '') as string,
  getPrice: (item) => (item.metric_value ?? item.数值 ?? 0) as number,
  // 牧集宏观数据使用 unit 字段
  getUnit: (data) => {
    const firstItem = data[0]
    if (firstItem) {
      return firstItem.unit || '指标单位'
    }
    return '指标单位'
  },
  dimensions: [
    { fieldKey: 'product_category', labelName: '产品分类' },
    { fieldKey: 'factor_name', labelName: '指标名称' }
  ],
  filterFieldKeys: ['product_category', 'factor_name']
}

export const DATA_SOURCE_ADAPTERS: Record<MarketDataSource, DataSourceAdapter> = {
  roujiaosuo: {
    key: 'roujiaosuo',
    label: '肉交所',
    loadData: (params) => apiGetProducts(params) as Promise<{ data: DataItem[] }>,
    getDate: (item) => (item.更新时间 || item.date || '') as string,
    getPrice: (item) => item.价格_元_吨 as number,
    // 肉交所数据默认单位是元/千克
    getUnit: () => '元/千克',
    dimensions: [
      { fieldKey: '厂号', labelName: '厂号' },
      { fieldKey: '部位', labelName: '部位' },
      { fieldKey: '产品分类', labelName: '产品分类' },
      { fieldKey: '供货类型', labelName: '类型' },
      { fieldKey: '产地', labelName: '产地' },
      { fieldKey: '仓库', labelName: '仓库' }
    ],
    filterFieldKeys: ['厂号', '部位', '产品分类', '供货类型', '产地', '仓库']
  },

  beefo: {
    key: 'beefo',
    label: '必孚',
    loadData: (params) => apiGetBeefoChinaProducts(params) as Promise<{ data: DataItem[] }>,
    getDate: (item) => (item.date || item.更新时间 || '') as string,
    getPrice: (item) => (item.价格 ?? item.spot_price) as number,
    // 必孚数据从 currency_type 或 price_unit 字段获取单位
    getUnit: (data) => {
      const firstItem = data[0]
      if (firstItem) {
        // 尝试多个可能的单位字段
        return firstItem.currency_type || firstItem.价格单位 || firstItem.price_unit || '元/千克'
      }
      return '元/千克'
    },
    dimensions: [
      { fieldKey: '供货类型', labelName: '类型', mapEmpty: true },
      { fieldKey: '产地', labelName: '产地', mapEmpty: true },
      { fieldKey: '部位', labelName: '部位', mapEmpty: true },
      { fieldKey: '厂号', labelName: '厂号', mapEmpty: true }
    ],
    filterFieldKeys: ['供货类型', '产地', '部位', '厂号']
  },

  mooket: mooketPriceAdapter, // 默认使用价格模式适配器

  'import-data': {
    key: 'import-data',
    label: '牛肉进口',
    loadData: async (params) => {
      // 从 params 中获取筛选条件（由 useChartData.ts 传入）
      // params 可能包含: sheet_name, startDate, endDate, filters 等
      const sheetName = params.sheetName || params.sheet_name || '商务部'

      // 构建筛选条件
      const filters: Record<string, string[]> = {}
      if (params.productCategory || params.product_categories) {
        filters.product_category = Array.isArray(params.productCategory)
          ? params.productCategory
          : (params.product_categories || '').split(',').filter(Boolean)
      }
      if (params.factorName || params.factor_names) {
        filters.metric_name = Array.isArray(params.factorName)
          ? params.factorName
          : (params.factor_names || '').split(',').filter(Boolean)
      }
      if (params.caliber || params.data_calibers) {
        filters.caliber = Array.isArray(params.caliber)
          ? params.caliber
          : (params.data_calibers || '').split(',').filter(Boolean)
      }
      if (params.regionScope || params.dataSources) {
        filters.region_scope = Array.isArray(params.regionScope)
          ? params.regionScope
          : (params.dataSources || '').split(',').filter(Boolean)
      }

      const result = await apiGetMarketInsightHistoryTable({
        sheet_name: sheetName,
        page: params.page || 1,
        // 强制限制 page_size 不超过后端验证最大值 200，防止 422 错误
        page_size: Math.min(params.pageSize || params.page_size || 200, 200),
        filters: Object.keys(filters).length > 0 ? filters : undefined
      })

      if (result.error || !result.data) {
        console.error('❌ 牛肉进口数据加载失败:', result.error)
        return { data: [] }
      }

      const historyData = result.data

      // 优先使用 pivot_rows（透视后的数据），否则使用 rows
      if (historyData.pivot_rows && historyData.pivot_rows.length > 0) {
        // pivot_rows 的结构: { month: '2024-01', '巴西': 123, '阿根廷': 456, ... }
        // 从 footer_meta 获取单位信息
        const unit = historyData.footer_meta?.unit || '吨'
        const data: DataItem[] = []
        for (const row of historyData.pivot_rows) {
          const date = (row.month as string) || ''
          if (!date) continue

          // 每个透视列是一个国家/地区的值
          for (const [key, value] of Object.entries(row)) {
            // 跳过 month 和 sheet_name 等元数据字段
            if (key === 'month' || key === 'sheet_name') continue
            data.push({
              date,
              dateKey: date.substring(0, 7),
              时间: date,
              价格: value ?? 0,
              价格_元_吨: value ?? 0,
              metric_value: value ?? 0,
              数据源: key,
              数据源原始值: key,
              region_scope: key,
              // 保存单位信息
              _unit: unit
            })
          }
        }
        return { data }
      }

      // 使用原始 rows
      if (historyData.rows && historyData.rows.length > 0) {
        // 排除 API 返回的元数据字段
        const excludeFields = new Set(['page', 'page_size', 'total', 'error', 'data', 'sheet_name'])
        // 从 footer_meta 获取单位信息
        const unit = historyData.footer_meta?.unit || '吨'
        const data: DataItem[] = historyData.rows.map((row) => {
          // 过滤掉元数据字段
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          const filteredRow: Record<string, any> = {}
          Object.entries(row).forEach(([key, value]) => {
            if (!excludeFields.has(key)) {
              filteredRow[key] = value
            }
          })
          return {
            date: row.date || '',
            dateKey: (row.date || '').substring(0, 7),
            时间: row.date || '',
            ...filteredRow,
            // 提取数值字段作为价格
            价格:
              row.value ??
              row.metric_value ??
              Object.entries(row).find(([k]) => k !== 'date')?.[1] ??
              0,
            价格_元_吨: row.value ?? row.metric_value ?? 0,
            metric_value: row.value ?? row.metric_value ?? 0,
            // 保存单位信息
            _unit: unit
          }
        })
        return { data }
      }

      return { data: [] }
    },
    getDate: (item) => (item.date || item.更新时间 || item.month || '') as string,
    getPrice: (item) =>
      (item.价格 ?? item.价格_元_吨 ?? item.metric_value ?? item.value ?? 0) as number,
    // 牛肉进口数据从数据项的 _unit 字段获取单位（来自 footer_meta.unit）
    getUnit: (data) => {
      const firstItem = data[0]
      if (firstItem && firstItem._unit) {
        return firstItem._unit
      }
      return '吨' // 默认单位
    },
    dimensions: [
      // pivot_rows 数据的维度说明：
      // - region_scope: 从列名获取的国家/地区名（如"巴西"、"阿根廷"）
      // - product_category/metric_name/caliber: 不存在于 pivot_rows 中，不作为分组维度
      { fieldKey: 'region_scope', labelName: '地区范围' }
    ],
    // 只用 region_scope 过滤，因为 pivot_rows 中只有这个字段
    filterFieldKeys: ['region_scope']
  }
}

// 导出牧集适配器供外部使用
export const MOOKET_ADAPTERS = {
  price: mooketPriceAdapter,
  macro: mooketMacroAdapter
}

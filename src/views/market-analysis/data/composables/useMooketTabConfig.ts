/**
 * useMooketTab 工具函数和静态配置
 */
import { h } from 'vue'
import { ElButton } from 'element-plus'
import ArtDictTag from '@/components/core/dict/art-dict-tag/index.vue'
import dayjs from 'dayjs'
import { formatMooketProductCategory } from '@/utils/market/fieldMapping'
import { DictType } from '@/enums/dictEnum'
import type { FilterState, ColumnConfig, MooketTableRow } from './useMooketTab.types'

// ==================== 初始化工具 ====================

/** 创建初始筛选状态 */
export const createInitialFilterState = (): FilterState => ({
  factoryCodes: [],
  supplyTypes: [],
  origins: [],
  productCategories: [],
  productNames: [],
  currencyTypes: [],
  priceTypes: [],
  feedingModes: [],
  updateDateRange: null,
  macroFactorNames: [],
  macroCategoryPaths: [],
  macroUnits: [],
  macroPriceTypes: [],
  macroDates: []
})

/** 去重选项值 */
export const uniqueOptionValues = (values: (string | number | null | undefined)[]): string[] => {
  return [
    ...new Set(values?.filter((v) => v != null && String(v).trim() !== '')?.map(String) || [])
  ]
}

/** 格式化产品分类 */
export const formatProductCategory = (category: string | undefined | null): string => {
  return formatMooketProductCategory(String(category || ''))
}

// ==================== 格式化工具 ====================

export const formatDate = (value?: string): string => {
  if (!value) return '-'
  return dayjs(value).isValid() ? dayjs(value).format('YYYY-MM-DD') : value
}

export const formatPrice = (value?: number | null): string => {
  if (value === null || value === undefined) return '-'
  return value.toFixed(2)
}

export const formatNumber = (value?: number | null): string => {
  if (value === null || value === undefined) return '-'
  return value.toFixed(2)
}

export const formatRatio = (value?: number | null): string => {
  if (value === null || value === undefined) return '-'
  return `${value.toFixed(2)}%`
}

// ==================== 列配置 ====================

/** 价格表格列配置 */
export const priceColumnConfigs: ColumnConfig[] = [
  { prop: 'selection', label: '多选', visible: true },
  { prop: 'index', label: '序号', visible: true },
  { prop: 'factory_code', label: '厂号', visible: true },
  { prop: 'supply_type', label: '供货类型', visible: true },
  { prop: 'origin', label: '产地', visible: true },
  { prop: 'product_category', label: '产品分类', visible: true },
  { prop: 'product_name', label: '部位', visible: true },
  { prop: 'spot_price', label: '价格（元/吨）', visible: true },
  { prop: 'currency_type', label: '货币类型', visible: true },
  { prop: 'price_type', label: '类型', visible: true },
  { prop: 'date', label: '日期', visible: true },
  { prop: 'feeding_mode', label: '饲养方式', visible: true },
  { prop: 'change_value', label: '涨跌值', visible: false },
  { prop: 'change_ratio', label: '涨跌幅', visible: false },
  { prop: 'actions', label: '操作', visible: true }
]

/** 宏观数据表格列配置 */
export const macroColumnConfigs: ColumnConfig[] = [
  { prop: 'selection', label: '多选', visible: true },
  { prop: 'index', label: '序号', visible: true },
  { prop: 'supply_type', label: '数据类型', visible: true },
  { prop: 'origin', label: '数据源', visible: true },
  { prop: 'product_category', label: '产品分类', visible: true },
  { prop: 'factor_name', label: '指标名称', visible: true },
  { prop: 'metric_value', label: '数值', visible: true },
  { prop: 'unit', label: '单位', visible: true },
  { prop: 'price_type', label: '周期', visible: true },
  { prop: 'date', label: '日期', visible: true },
  { prop: 'category_path', label: '分类路径', visible: true },
  { prop: 'change_value', label: '涨跌值', visible: false },
  { prop: 'change_ratio', label: '涨跌幅', visible: false },
  { prop: 'actions', label: '操作', visible: true }
]

// ==================== 排序字段映射 ====================

export const sortFieldMap: Record<string, string> = {
  supply_type: 'supply_type',
  product_name: 'product_name',
  factor_name: 'factor_name',
  spot_price: 'spot_price',
  metric_value: 'metric_value',
  date: 'date',
  currency_type: 'currency_type',
  unit: 'unit',
  price_type: 'price_type',
  actions: '',
  selection: ''
}

// ==================== 列渲染辅助 ====================

/** 渲染产品分类标签（颜色从后端字典读取，无匹配时回退显示原始值） */
export const renderProductCategory = (category: string | undefined): ReturnType<typeof h> => {
  const label = formatProductCategory(category)
  if (!label || label === '-') return h('span', '-')
  return h(ArtDictTag, {
    dictType: DictType.PRODUCT_CATEGORY,
    value: label,
    size: 'small',
    emptyText: label
  })
}

/** 渲染供货类型标签（颜色从后端字典读取，无匹配时回退显示原始值） */
export const renderSupplyType = (supplyType: string | undefined): ReturnType<typeof h> => {
  if (!supplyType) return h('span', '-')
  return h(ArtDictTag, {
    dictType: DictType.SUPPLY_TYPE,
    value: supplyType,
    size: 'small',
    emptyText: supplyType
  })
}

/** 渲染产地标签（颜色从后端字典读取，无匹配时回退显示原始值） */
export const renderOrigin = (origin: string | undefined): ReturnType<typeof h> => {
  if (!origin) return h('span', '-')
  return h(ArtDictTag, {
    dictType: DictType.ORIGIN,
    value: origin,
    size: 'small',
    emptyText: origin
  })
}

/** 渲染饲养方式标签（颜色从后端字典读取，无匹配时回退显示原始值） */
export const renderFeedingMode = (feedingMode: string | undefined): ReturnType<typeof h> => {
  if (!feedingMode) return h('span', '-')
  return h(ArtDictTag, {
    dictType: DictType.FEEDING_MODE,
    value: feedingMode,
    size: 'small',
    emptyText: feedingMode
  })
}

/** 渲染详情查看按钮 */
export const renderDetailButton = (
  row: MooketTableRow,
  onViewDetail: (row: MooketTableRow) => void
): ReturnType<typeof h> => {
  return h(
    ElButton,
    {
      type: 'primary',
      size: 'small' as const,
      link: true,
      onClick: () => onViewDetail(row)
    },
    () => '查看详情'
  )
}

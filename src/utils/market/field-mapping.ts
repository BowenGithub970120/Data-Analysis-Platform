// 审计#9: 类型错误已修复
/**
 * 统一字段映射层
 *
 * 设计原则：
 * - dataField: 数据源实际字段名（用于 API 调用、数据读取）
 * - uiLabel: UI 显示名
 * - valueMapper: 可选，原始值 → 显示值的映射函数
 *
 * 使用场景：
 * 1. 表格列定义：prop=dataField, label=uiLabel
 * 2. 筛选器：显示名使用 uiLabel，筛选逻辑使用 dataField
 * 3. 导出：列名使用 uiLabel，数据使用 dataField 读取
 */

import type { MarketDataSource } from '@/composables/useMarketFilters'

/** 字段映射配置 */
export interface FieldMapping {
  /** 数据源实际字段名（用于 API 调用、数据读取） */
  dataField: string
  /** UI 显示名 */
  uiLabel: string
  /** 值映射函数 (原始值) => (显示值)，可选 */
  valueMapper?: (value: unknown) => string
  /** 是否在表格中显示，可选，默认 true */
  visible?: boolean
}

/** 字段映射集配置 */
export interface DataSourceFieldMappings {
  /** 表格列映射 */
  columns: FieldMapping[]
  /** 筛选字段映射（用于图表筛选面板） */
  filters: FieldMapping[]
  /** 导出字段映射 */
  exports: FieldMapping[]
}

// ─── 牧集产品分类映射表 ──────────────────────────────────────────────────────
// 注意：DB 统一存储"牛产品"/"猪产品"/"禽产品"；映射表保留短名兼容，兜底直接返回原值
// 用途：formatMooketProductCategory() 保证前端始终显示"牛产品"/"猪产品"/"禽产品"

export const MOOKET_PRODUCT_CATEGORY_MAP: Record<string, string> = {
  // 旧数据兼容（DB 历史数据可能还有 "牛"/"猪"/"禽"）
  牛: '牛产品',
  猪: '猪产品',
  羊: '羊产品',
  禽: '禽产品',
  // 新数据直通（DB 已存 "牛产品"/"猪产品"/"禽产品"）
  牛产品: '牛产品',
  猪产品: '猪产品',
  羊产品: '羊产品',
  禽产品: '禽产品'
}

/** 牧集产品分类格式化函数 */
export function formatMooketProductCategory(value: unknown): string {
  if (!value) return '-'
  return MOOKET_PRODUCT_CATEGORY_MAP[value as string] || String(value ?? '')
}

// ─── 工具函数 ────────────────────────────────────────────────────────────────

/**
 * 根据字段映射获取显示值
 * @param row 数据行对象
 * @param mapping 字段映射配置
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export function getFieldValue<T extends Record<string, any>>(
  row: T,
  mapping: FieldMapping
): string {
  const rawValue = row[mapping.dataField as keyof T]
  return mapping.valueMapper
    ? mapping.valueMapper(rawValue)
    : rawValue == null
      ? '-'
      : String(rawValue)
}

/**
 * 获取产品分类对应的 ElTag 类型
 */
export function getProductCategoryTagType(category: string): string {
  switch (category) {
    case '牛产品':
      return 'warning'
    case '羊产品':
      return 'danger'
    case '猪产品':
      return 'success'
    case '禽产品':
      return 'success'
    default:
      return 'info'
  }
}

// ─── 各数据源字段映射配置 ────────────────────────────────────────────────────

/**
 * 肉交所（ roujiaosuo）字段映射
 *
 * 特殊情况：
 * - '产品名称' 字段在 UI 上显示为 '部位'
 * - 需要通过 bracket notation 读取 row['产品名称']
 */
const roujiaosuoMappings: DataSourceFieldMappings = {
  columns: [
    { dataField: '厂号', uiLabel: '厂号', visible: true },
    // 特殊情况：数据字段是 '产品名称'，UI 显示为 '部位'
    { dataField: '产品名称', uiLabel: '部位', visible: true },
    { dataField: '产品分类', uiLabel: '产品分类', visible: true },
    { dataField: '供货类型', uiLabel: '供货类型', visible: true },
    { dataField: '产地', uiLabel: '产地', visible: true },
    { dataField: '价格_元_吨', uiLabel: '价格(元/吨)', visible: true },
    { dataField: '数量_吨', uiLabel: '数量(吨)', visible: true },
    { dataField: '仓库', uiLabel: '仓库', visible: true },
    { dataField: '更新时间', uiLabel: '更新时间', visible: true }
  ],
  filters: [
    { dataField: '厂号', uiLabel: '厂号' },
    { dataField: '产品名称', uiLabel: '部位' }, // 筛选也用"部位"显示
    { dataField: '产品分类', uiLabel: '产品分类' },
    { dataField: '供货类型', uiLabel: '供货类型' },
    { dataField: '产地', uiLabel: '产地' },
    { dataField: '仓库', uiLabel: '仓库' }
  ],
  exports: [
    { dataField: '厂号', uiLabel: '厂号' },
    { dataField: '产品名称', uiLabel: '部位' }, // 导出列名也是"部位"
    { dataField: '产品分类', uiLabel: '产品分类' },
    { dataField: '供货类型', uiLabel: '供货类型' },
    { dataField: '产地', uiLabel: '产地' },
    { dataField: '价格_元_吨', uiLabel: '价格(元/吨)' },
    { dataField: '数量_吨', uiLabel: '数量(吨)' },
    { dataField: '仓库', uiLabel: '仓库' },
    { dataField: '更新时间', uiLabel: '更新时间' }
  ]
}

/**
 * 牧集（mooket）字段映射
 *
 * 特殊情况：
 * - product_category: 原始值 beef_cattle/mutton_sheep/pig，显示为 牛产品/羊产品/猪产品
 * - product_name: UI 显示为"部位"
 */
const mooketMappings: DataSourceFieldMappings = {
  columns: [
    { dataField: 'factory_code', uiLabel: '厂号', visible: true },
    {
      dataField: 'product_category',
      uiLabel: '产品分类',
      visible: true,
      valueMapper: formatMooketProductCategory
    },
    { dataField: 'product_name', uiLabel: '部位', visible: true },
    { dataField: 'supply_type', uiLabel: '供货类型', visible: true },
    { dataField: 'origin', uiLabel: '产地', visible: true },
    { dataField: 'spot_price', uiLabel: '现货价格', visible: true },
    { dataField: 'price_type', uiLabel: '价格类型', visible: true },
    { dataField: 'date', uiLabel: '日期', visible: true }
  ],
  filters: [
    { dataField: 'factory_code', uiLabel: '厂号' },
    {
      dataField: 'product_category',
      uiLabel: '产品分类',
      valueMapper: formatMooketProductCategory
    },
    { dataField: 'product_name', uiLabel: '部位' },
    { dataField: 'supply_type', uiLabel: '供货类型' },
    { dataField: 'origin', uiLabel: '产地' },
    { dataField: 'price_type', uiLabel: '价格类型' }
  ],
  exports: [
    { dataField: 'factory_code', uiLabel: '厂号' },
    {
      dataField: 'product_category',
      uiLabel: '产品分类',
      valueMapper: formatMooketProductCategory
    },
    { dataField: 'product_name', uiLabel: '部位' },
    { dataField: 'supply_type', uiLabel: '供货类型' },
    { dataField: 'origin', uiLabel: '产地' },
    { dataField: 'spot_price', uiLabel: '现货价格' },
    { dataField: 'price_type', uiLabel: '价格类型' },
    { dataField: 'date', uiLabel: '日期' }
  ]
}

/**
 * 必孚（beefo）字段映射
 *
 * 特殊情况：
 * - API 没有产品分类字段，统一显示为"牛产品"
 * - 使用 valueMapper 返回固定值
 */
const beefoMappings: DataSourceFieldMappings = {
  columns: [
    { dataField: '供货类型', uiLabel: '供货类型', visible: true },
    // 特殊情况：API 无此字段，硬编码显示
    {
      dataField: '__constant__',
      uiLabel: '产品分类',
      visible: true,
      valueMapper: () => '牛产品'
    },
    { dataField: '产地', uiLabel: '产地', visible: true },
    { dataField: '部位', uiLabel: '部位', visible: true },
    { dataField: '价格', uiLabel: '价格', visible: true },
    { dataField: '货币类型', uiLabel: '货币类型', visible: true },
    { dataField: '等级', uiLabel: '等级', visible: true },
    { dataField: '更新时间', uiLabel: '更新时间', visible: true },
    { dataField: '厂号', uiLabel: '厂号', visible: true },
    { dataField: '饲养方式', uiLabel: '饲养方式', visible: true }
  ],
  filters: [
    { dataField: '供货类型', uiLabel: '供货类型' },
    { dataField: '产地', uiLabel: '产地' },
    { dataField: '部位', uiLabel: '部位' },
    { dataField: '等级', uiLabel: '等级' },
    { dataField: '厂号', uiLabel: '厂号' },
    { dataField: '饲养方式', uiLabel: '饲养方式' },
    { dataField: '货币类型', uiLabel: '货币类型' }
    // 注意：必孚没有产品分类筛选项（因为 API 没有此字段）
  ],
  exports: [
    { dataField: '供货类型', uiLabel: '供货类型' },
    // 特殊情况：API 无此字段，导出也硬编码
    {
      dataField: '__constant__',
      uiLabel: '产品分类',
      valueMapper: () => '牛产品'
    },
    { dataField: '产地', uiLabel: '产地' },
    { dataField: '部位', uiLabel: '部位' },
    { dataField: '价格', uiLabel: '价格' },
    { dataField: '货币类型', uiLabel: '货币类型' },
    { dataField: '等级', uiLabel: '等级' },
    { dataField: '更新时间', uiLabel: '更新时间' },
    { dataField: '厂号', uiLabel: '厂号' },
    { dataField: '饲养方式', uiLabel: '饲养方式' }
  ]
}

/**
 * 牛肉进口（import-data）字段映射
 */
const importDataMappings: DataSourceFieldMappings = {
  columns: [
    { dataField: 'factory_code', uiLabel: '厂号', visible: true },
    { dataField: 'product_category', uiLabel: '产品分类', visible: true },
    { dataField: 'origin', uiLabel: '产地', visible: true },
    { dataField: 'supply_type', uiLabel: '供货类型', visible: true },
    { dataField: 'spot_price', uiLabel: '现货价格', visible: true }
  ],
  filters: [
    { dataField: 'factory_code', uiLabel: '厂号' },
    { dataField: 'product_category', uiLabel: '产品分类' },
    { dataField: 'origin', uiLabel: '产地' },
    { dataField: 'supply_type', uiLabel: '供货类型' }
  ],
  exports: [
    { dataField: 'factory_code', uiLabel: '厂号' },
    { dataField: 'product_category', uiLabel: '产品分类' },
    { dataField: 'origin', uiLabel: '产地' },
    { dataField: 'supply_type', uiLabel: '供货类型' },
    { dataField: 'spot_price', uiLabel: '现货价格' }
  ]
}

/** 各数据源字段映射配置表 */
export const DATA_SOURCE_FIELD_MAPPINGS: Record<MarketDataSource, DataSourceFieldMappings> = {
  roujiaosuo: roujiaosuoMappings,
  beefo: beefoMappings,
  mooket: mooketMappings,
  'import-data': importDataMappings
}

/**
 * 根据数据源获取表格列配置
 */
export function getColumnConfigs(source: MarketDataSource): FieldMapping[] {
  return DATA_SOURCE_FIELD_MAPPINGS[source]?.columns || []
}

/**
 * 根据数据源获取筛选字段配置
 */
export function getFilterConfigs(source: MarketDataSource): FieldMapping[] {
  return DATA_SOURCE_FIELD_MAPPINGS[source]?.filters || []
}

/**
 * 根据数据源获取导出字段配置
 */
export function getExportConfigs(source: MarketDataSource): FieldMapping[] {
  return DATA_SOURCE_FIELD_MAPPINGS[source]?.exports || []
}

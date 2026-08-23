/**
 * 牛肉进口数据获取逻辑
 *
 * 数据获取流程：
 * 1. 调用 analyzeMarketInsightExcel() 获取数据库中所有已上传的 sheet 列表
 * 2. 按关键词（商务 / 汇易 / 海关总署）模糊匹配出目标 sheet 的真实名称
 * 3. 对每个匹配到的 sheet + 图表所需的 filters 调用 getMarketInsightHistoryTable 拉取 pivot 数据
 * 4. 各图表按自身维度独立获取数据（到港/装船分开、数量/金额/均价分开等）
 * 5. 商务部口径数据一次性拉取所有口径（当期值/当月值/下月预报/下期预报），切换口径不重新请求
 */
import {
  getMarketInsightHistoryTable,
  analyzeMarketInsightExcel
} from '@/api/market/market-insight'
import type { SheetData } from './types'

// ==================== 口径定义 ====================

/** 到港数量可选口径 */
export const ARRIVAL_CALIBERS = ['当期值', '当月值(当月预报)', '下月预报', '下期预报'] as const

/** 装船数量可选口径 */
export const SHIPMENT_CALIBERS = ['当期值', '当月值(当月预报)', '下月预报'] as const

/** 口径 → 展示标签映射 */
export const CALIBER_LABELS: Record<string, string> = {
  当期值: '当期值',
  '当月值(当月预报)': '当月值(当月预报)',
  下月预报: '下月预报',
  下期预报: '下期预报'
}

// ==================== 图表筛选预设 ====================

/** 商务部 → 到港数量（基础筛选，不含 caliber） */
const _MOFCOM_ARRIVAL_BASE_FILTERS: Record<string, string[]> = {
  product_category: ['牛肉'],
  metric_name: ['到港数量']
}

/** 商务部 → 装船数量（基础筛选，不含 caliber） */
const _MOFCOM_SHIPMENT_BASE_FILTERS: Record<string, string[]> = {
  product_category: ['牛肉'],
  metric_name: ['装船数量']
}

/** 汇易网 → 按产地（国家维度） */
const _HUIYI_COUNTRY_FILTERS: Record<string, string[]> = {
  metric_name: ['进口数量'],
  region_scope: ['country']
}

/** 汇易网 → 按省份 */
const _HUIYI_PROVINCE_FILTERS: Record<string, string[]> = {
  metric_name: ['进口数量'],
  region_scope: ['province']
}

// ==================== 海关总署 4 类维度可选值（前端 selector 用）====================

/** 5 个 8 位 HS 编码产品 */
export const CUSTOMS_HS8_PRODUCTS: string[] = [
  '鲜或冷的带骨牛肉（02012000）',
  '鲜或冷的去骨牛肉（02013000）',
  '冻整头及半头牛肉（02021000）',
  '冻带骨牛肉（02022000）',
  '冻去骨牛肉（02023000）'
]

/** 4 个 4/6 位 HS 大类 */
export const CUSTOMS_HS46_CATEGORIES: string[] = [
  '牛（0102）',
  '鲜、冷牛肉（0201）',
  '冻牛肉（0202）',
  '鲜、冷带骨牛肉（020120）'
]

/** 5 种贸易方式（与后端 _CUSTOMS_TRADE_MODES 一致） */
export const CUSTOMS_TRADE_MODES: string[] = [
  '一般贸易',
  '海关特殊监管区域物流货物',
  '保税监管场所进出境货物',
  '进料加工贸易',
  '其他'
]

/** 17 个分省份（与 Excel 源数据一致） */
export const CUSTOMS_PROVINCES: string[] = [
  '北京市',
  '重庆市',
  '福建省',
  '广东省',
  '河北省',
  '江苏省',
  '辽宁省',
  '山东省',
  '陕西省',
  '上海市',
  '天津市',
  '浙江省',
  '安徽省',
  '黑龙江省',
  '湖南省',
  '河南省',
  '青海省'
]

/** 分省份 product 选项 */
export const PROVINCE_PRODUCT_OPTIONS: {
  value: string
  label: string
  fullName: string
  metrics: string[]
}[] = [
  {
    value: '02012000',
    label: '鲜或冷的带骨牛肉(02012000)',
    fullName: '鲜或冷的带骨牛肉（02012000）',
    metrics: ['进口数量', '进口金额']
  },
  {
    value: '02013000',
    label: '鲜或冷的去骨牛肉(02013000)',
    fullName: '鲜或冷的去骨牛肉（02013000）',
    metrics: ['进口数量', '进口金额']
  }
]

/** 全品类总量可选指标 */
export const CUSTOMS_TOTAL_METRICS = ['进口数量', '进口金额', '进口均价'] as const

// ==================== 数据获取 ====================

export interface FetchTask {
  key: string
  sheetName: string
  filters: Record<string, string[]>
}

/**
 * 发现真实 sheet 名：获取数据库中所有 sheet 列表，按关键词模糊匹配
 */
export async function discoverSheetNames(): Promise<{
  mofcom: string
  huiyi: string
  customs: string
}> {
  const analyzeResult = await analyzeMarketInsightExcel()
  if (analyzeResult.error || !analyzeResult.data) {
    return { mofcom: '商务部', huiyi: '汇易网', customs: '海关总署' }
  }

  const sheets = analyzeResult.data.sheets || []

  const findSheet = (keywords: string[]): string => {
    for (const sheet of sheets) {
      const name = sheet.sheet_name as string
      for (const kw of keywords) {
        if (name.includes(kw)) return name
      }
    }
    return ''
  }

  const mofcom = findSheet(['商务', '部'])
  const huiyi = findSheet(['汇易', '网'])
  const customs = findSheet(['海关总署'])

  return { mofcom, huiyi, customs }
}

/**
 * 拉取单个 sheet 的 pivot 数据（带 filters）
 */
export async function fetchSheetData(
  sheetName: string,
  filters?: Record<string, string[]>
): Promise<SheetData | null> {
  try {
    const result = await getMarketInsightHistoryTable({
      sheet_name: sheetName,
      page: 1,
      page_size: 200,
      filters: filters || {}
    })

    if (result.error) return null

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const resp = result.data as any
    if (!resp) return null

    const pivotRows: Record<string, unknown>[] = resp.pivot_rows || resp.rows || []
    const columns = (resp.columns || []).map((c: Record<string, unknown>) => c.field_name || '')

    return {
      sheetName,
      columns,
      pivotRows,
      unit: resp.footer_meta?.unit || '',
      frequency: resp.footer_meta?.frequency || ''
    }
  } catch {
    return null
  }
}

// ==================== 海关总署 tasks 构建 ====================

/**
 * 构建海关总署 4 类子图的 fetch tasks
 */
export function buildCustomsTasks(
  sheetName: string,
  customsTotalMetric: string,
  customsTradeModeProduct: string,
  customsCategoryProducts: string[],
  customsProvinceProduct: string,
  customsProvinceMetric: string
): FetchTask[] {
  const tasks: FetchTask[] = []

  // ① 全品类总量（8位）
  tasks.push({
    key: 'customs-total',
    sheetName,
    filters: {
      metric_name: [customsTotalMetric],
      region_scope: ['product'],
      product_category: [...CUSTOMS_HS8_PRODUCTS]
    }
  })

  // ② 分贸易方式（8位）
  const tmProduct = customsTradeModeProduct
  const tmProducts =
    tmProduct === '合计' ? [...CUSTOMS_HS8_PRODUCTS] : [tmProduct || CUSTOMS_HS8_PRODUCTS[0]]
  tasks.push({
    key: 'customs-trade-mode',
    sheetName,
    filters: {
      metric_name: ['进口数量'],
      region_scope: ['product'],
      product_category: tmProducts,
      trade_mode: [...CUSTOMS_TRADE_MODES]
    }
  })

  // ③ 牛及细分牛肉大类（4/6位）
  const catProducts = customsCategoryProducts.length
    ? customsCategoryProducts
    : CUSTOMS_HS46_CATEGORIES
  tasks.push({
    key: 'customs-category',
    sheetName,
    filters: {
      metric_name: ['进口金额'],
      region_scope: ['product'],
      product_category: catProducts
    }
  })

  // ④ 分省份（8位）
  const provinceProductValue = customsProvinceProduct
  let provinceProducts: string[]
  if (provinceProductValue === '合计') {
    provinceProducts = PROVINCE_PRODUCT_OPTIONS.map((o) => o.fullName)
  } else {
    const provinceOption =
      PROVINCE_PRODUCT_OPTIONS.find((o) => o.value === provinceProductValue) ||
      PROVINCE_PRODUCT_OPTIONS[0]
    provinceProducts = [provinceOption.fullName]
  }
  tasks.push({
    key: 'customs-province',
    sheetName,
    filters: {
      metric_name: [customsProvinceMetric],
      region_scope: ['province'],
      product_category: provinceProducts,
      region_name: [...CUSTOMS_PROVINCES]
    }
  })

  return tasks
}

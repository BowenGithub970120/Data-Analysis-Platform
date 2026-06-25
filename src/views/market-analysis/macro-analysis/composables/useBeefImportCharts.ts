// @ts-nocheck
/**
 * useBeefImportCharts — 牛肉进口数据图表 composable
 *
 * 数据获取流程：
 * 1. 调用 analyzeMarketInsightExcel() 获取数据库中所有已上传的 sheet 列表
 * 2. 按关键词（商务 / 汇易 / 海关总署）模糊匹配出目标 sheet 的真实名称
 * 3. 对每个匹配到的 sheet + 图表所需的 filters 调用 getMarketInsightHistoryTable 拉取 pivot 数据
 * 4. 各图表按自身维度独立获取数据（到港/装船分开、数量/金额/均价分开等）
 * 5. 商务部口径数据一次性拉取所有口径（当期值/当月值/下月预报/下期预报），切换口径不重新请求
 *
 * 图表完全继承 CPI 折线图的样式基准。
 */
import { ref, computed, onMounted, watch } from 'vue'
import {
  getMarketInsightHistoryTable,
  analyzeMarketInsightExcel
} from '@/api/market/market-insight'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import type { EChartsCoreOption } from 'echarts'
import dayjs from 'dayjs'

// ==================== Theme helpers ====================

function cssVar(name: string, fallback: string): string {
  if (typeof document === 'undefined') return fallback
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
}

// ==================== 类型定义 ====================

export interface ImportTimeSeries {
  name: string
  dates: string[]
  values: (number | null)[]
}

export interface SheetData {
  sheetName: string
  columns: string[]
  pivotRows: Record<string, unknown>[]
  unit: string
  frequency: string
}

// ==================== 颜色体系（低饱和度，适合多 series 堆积）====================

const CHART_COLORS = [
  // 蓝色系
  '#5B8FF9',
  '#85A5FF',
  '#B4C6FF',
  // 青色系
  '#5AD8A6',
  '#87E8DE',
  '#B5F5EC',
  // 橙色系
  '#F6903D',
  '#FFBA7C',
  '#FFE0C7',
  // 紫色系
  '#9270CA',
  '#B49FDF',
  '#D8C5F4',
  // 绿色系
  '#6DC284',
  '#95DEA3',
  '#C6EBD3',
  // 红/粉系
  '#F66C6C',
  '#FF9F9F',
  '#FFD8D8',
  // 黄/棕系
  '#F6BD16',
  '#FAD870',
  '#FFF1C4'
]

const COLOR_PAIRS: { deep: string; light: string }[] = [
  { deep: '#5B8FF9', light: '#B4C6FF' },
  { deep: '#5AD8A6', light: '#B5F5EC' },
  { deep: '#F6903D', light: '#FFE0C7' },
  { deep: '#9270CA', light: '#D8C5F4' },
  { deep: '#6DC284', light: '#C6EBD3' },
  { deep: '#F66C6C', light: '#FFD8D8' },
  { deep: '#F6BD16', light: '#FFF1C4' },
  { deep: '#85A5FF', light: '#D6E4FF' },
  { deep: '#FFBA7C', light: '#FFEBD4' },
  { deep: '#95DEA3', light: '#DFF7E7' }
]

// ==================== 口径定义 ====================

/** 到港数量可选口径 */
const ARRIVAL_CALIBERS = ['当期值', '当月值(当月预报)', '下月预报', '下期预报'] as const

/** 装船数量可选口径 */
const SHIPMENT_CALIBERS = ['当期值', '当月值(当月预报)', '下月预报'] as const

/** 口径 → 展示标签映射 */
const CALIBER_LABELS: Record<string, string> = {
  当期值: '当期值',
  '当月值(当月预报)': '当月值(当月预报)',
  下月预报: '下月预报',
  下期预报: '下期预报'
}

// ==================== 图表筛选预设 ====================
// 对应后端 preferred_map 中定义的默认筛选偏好

/** 商务部 → 到港数量（基础筛选，不含 caliber） */
const MOFCOM_ARRIVAL_BASE_FILTERS: Record<string, string[]> = {
  product_category: ['牛肉'],
  metric_name: ['到港数量']
}

/** 商务部 → 装船数量（基础筛选，不含 caliber） */
const MOFCOM_SHIPMENT_BASE_FILTERS: Record<string, string[]> = {
  product_category: ['牛肉'],
  metric_name: ['装船数量']
}

/** 汇易网 → 按产地（国家维度） */
const HUIYI_COUNTRY_FILTERS: Record<string, string[]> = {
  metric_name: ['进口数量'],
  region_scope: ['country']
}

/** 汇易网 → 按省份 */
const HUIYI_PROVINCE_FILTERS: Record<string, string[]> = {
  metric_name: ['进口数量'],
  region_scope: ['province']
}

/** 海关总署 → 进口数量（8位 product 维度） */
const CUSTOMS_QTY_FILTERS: Record<string, string[]> = {
  metric_name: ['进口数量'],
  region_scope: ['product']
}

/** 海关总署 → 进口金额（8位 product 维度） */
const CUSTOMS_AMT_FILTERS: Record<string, string[]> = {
  metric_name: ['进口金额'],
  region_scope: ['product']
}

/** 海关总署 → 进口均价（8位 product 维度） */
const CUSTOMS_PRICE_FILTERS: Record<string, string[]> = {
  metric_name: ['进口均价'],
  region_scope: ['product']
}

/** 海关总署 → 分贸易方式（8位 product + trade_mode pivot） */
const CUSTOMS_TRADE_MODE_FILTERS: Record<string, string[]> = {
  metric_name: ['进口数量'],
  region_scope: ['product']
}

/** 海关总署 → 牛及细分牛肉大类进口金额（4/6位 product 维度） */
const CUSTOMS_CATEGORY_AMOUNT_FILTERS: Record<string, string[]> = {
  metric_name: ['进口金额'],
  region_scope: ['product']
}

/** 海关总署 → 分省份（3 个指标共用，region_scope='province'） */
const CUSTOMS_PROVINCE_FILTERS: Record<string, string[]> = {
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

// ==================== Composable ====================

export function useBeefImportCharts() {
  // ---- 状态 ----
  const loading = ref(false)
  const error = ref<string | null>(null)
  /** 按图表维度存储数据，key 如 'mofcom-arrival-当期值', 'huiyi-country' 等 */
  const chartDataSheets = ref<Record<string, SheetData>>({})
  const exportReady = ref(false)
  const huiyiDimension = ref<'province' | 'country'>('province')

  /** 汇易网 Top N 模式：false=Top N+其他 / true=完整明细 */
  const huiyiShowAll = ref(false)

  /** 汇易网 Top N 数量（默认 10） */
  const huiyiTopN = ref(10)

  /** 到港数量当前选中口径 */
  const arrivalCaliber = ref<string>('当期值')

  /** 装船数量当前选中口径 */
  const shipmentCaliber = ref<string>('当期值')

  /** 多口径对比图 — 到港数量选中地区 */
  const multiArrivalRegion = ref<string>('合计')

  /** 多口径对比图 — 装船数量选中地区 */
  const multiShipmentRegion = ref<string>('合计')

  /**
   * ── 海关总署 4 类区块用户筛选项（单选 + 动态依赖） ──
   * 筛选项变化后自动通过 watch 触发 refetchCustoms。
   */

  /** ① 全品类总量（8位）：metric 单选 */
  const CUSTOMS_TOTAL_METRICS = ['进口数量', '进口金额', '进口均价'] as const
  const customsTotalMetric = ref<(typeof CUSTOMS_TOTAL_METRICS)[number]>('进口数量')

  /** ② 分贸易方式（8位）：product 单选 */
  const customsTradeModeProduct = ref<string>(CUSTOMS_HS8_PRODUCTS[0])

  /** ③ 牛及细分牛肉大类（4/6位）：4 个大类全展示 */
  const customsCategoryProducts = ref<string[]>([...CUSTOMS_HS46_CATEGORIES])

  /** ④ 分省份：第三级 product 2 选 1，第四级 metric 受 product 约束 */
  /** 02012000 → 数量/金额；02013000 → 数量/金额 */
  const PROVINCE_PRODUCT_OPTIONS: {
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
  const customsProvinceProduct = ref<string>('02012000')
  const customsProvinceMetric = ref<string>('进口数量')

  /** product 切换时重置 metric 到该 product 的第一个可选项 */
  watch(customsProvinceProduct, (newProduct) => {
    if (newProduct === '合计') return // 合计支持全部 metric，无需重置
    const option = PROVINCE_PRODUCT_OPTIONS.find((o) => o.value === newProduct)
    if (option && !option.metrics.includes(customsProvinceMetric.value)) {
      customsProvinceMetric.value = option.metrics[0]
    }
  })

  // 实际匹配到的 sheet 名（调试用）
  const matchedSheetNames = ref<{ mofcom: string; huiyi: string; customs: string }>({
    mofcom: '',
    huiyi: '',
    customs: ''
  })

  // ---- 数据获取 ----

  /**
   * 第一步：获取数据库中所有 sheet 列表，按关键词模糊匹配
   */
  async function discoverSheetNames(): Promise<{ mofcom: string; huiyi: string; customs: string }> {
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
   * 第二步：拉取单个 sheet 的 pivot 数据（带 filters）
   */
  async function fetchSheetData(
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

      if (result.error) {
        return null
      }

      const resp = result.data as any
      if (!resp) {
        return null
      }

      const pivotRows: Record<string, unknown>[] = resp.pivot_rows || resp.rows || []
      const columns = (resp.columns || []).map((c: Record<string, unknown>) => c.field_name || '')

      return {
        sheetName,
        columns,
        pivotRows,
        unit: resp.footer_meta?.unit || '',
        frequency: resp.footer_meta?.frequency || ''
      }
    } catch (e: unknown) {
      return null
    }
  }

  /**
   * 构建海关总署 4 类子图的 fetch tasks（每个 customs tab 一个 task）。
   * 筛选项 → 后端 filter 的映射：
   *   ① customs-total       metric=customsTotalMetric  + 5 个 8 位 product
   *   ② customs-trade-mode   product=customsTradeModeProduct + 5 个 trade_mode
   *   ③ customs-category     metric=进口金额 + customsCategoryProducts (4/6位)
   *   ④ customs-province     product=customsProvinceProduct + metric=customsProvinceMetric + 17 省份
   */
  function buildCustomsTasks(sheetName: string): FetchTask[] {
    const tasks: FetchTask[] = []

    // ① 全品类总量（8位）— 1 个 task
    tasks.push({
      key: 'customs-total',
      sheetName,
      filters: {
        metric_name: [customsTotalMetric.value],
        region_scope: ['product'],
        product_category: [...CUSTOMS_HS8_PRODUCTS]
      }
    })

    // ② 分贸易方式（8位）— 1 个 task
    const tmProduct = customsTradeModeProduct.value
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

    // ③ 牛及细分牛肉大类（4/6位）— 1 个 task
    const catProducts = customsCategoryProducts.value.length
      ? customsCategoryProducts.value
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

    // ④ 分省份（8位）— 1 个 task
    const provinceProductValue = customsProvinceProduct.value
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
        metric_name: [customsProvinceMetric.value],
        region_scope: ['province'],
        product_category: provinceProducts,
        region_name: [...CUSTOMS_PROVINCES]
      }
    })

    return tasks
  }

  /** 按图表维度获取数据的任务描述 */
  interface FetchTask {
    key: string
    sheetName: string
    filters: Record<string, string[]>
  }

  async function fetchAllData() {
    loading.value = true
    error.value = null

    try {
      // 1. 先发现真实 sheet 名
      const names = await discoverSheetNames()
      matchedSheetNames.value = names

      // 2. 按图表维度构建独立获取任务（每个图表独立 filters）
      const tasks: FetchTask[] = []

      if (names.mofcom) {
        // 到港数量：每种口径独立拉取（当月值(当月预报) 同时兼容 当月值 格式）
        for (const caliber of ARRIVAL_CALIBERS) {
          const calValues =
            caliber === '当月值(当月预报)' ? ['当月值(当月预报)', '当月值'] : [caliber]
          tasks.push({
            key: `mofcom-arrival-${caliber}`,
            sheetName: names.mofcom,
            filters: { ...MOFCOM_ARRIVAL_BASE_FILTERS, caliber: calValues }
          })
        }
        // 装船数量：每种口径独立拉取
        for (const caliber of SHIPMENT_CALIBERS) {
          const calValues =
            caliber === '当月值(当月预报)' ? ['当月值(当月预报)', '当月值'] : [caliber]
          tasks.push({
            key: `mofcom-shipment-${caliber}`,
            sheetName: names.mofcom,
            filters: { ...MOFCOM_SHIPMENT_BASE_FILTERS, caliber: calValues }
          })
        }
      }

      if (names.huiyi) {
        tasks.push({ key: 'huiyi-country', sheetName: names.huiyi, filters: HUIYI_COUNTRY_FILTERS })
        tasks.push({
          key: 'huiyi-province',
          sheetName: names.huiyi,
          filters: HUIYI_PROVINCE_FILTERS
        })
      }

      if (names.customs) {
        tasks.push(...buildCustomsTasks(names.customs))
      }

      // 3. 并行拉取所有维度的数据
      const results = await Promise.all(
        tasks.map(async (task) => {
          const sheet = await fetchSheetData(task.sheetName, task.filters)
          return { key: task.key, sheet }
        })
      )

      // 4. 按图表维度 key 存储
      const sheets: Record<string, SheetData> = {}
      results.forEach((r) => {
        if (r.sheet) {
          sheets[r.key] = r.sheet
        }
      })

      chartDataSheets.value = sheets
      exportReady.value = true

      if (Object.keys(sheets).length === 0) {
        error.value = '未能加载任何牛肉进口数据，请确认已上传 Excel 文件'
      }
    } catch (e: unknown) {
      error.value = e?.message || '数据加载失败'
    } finally {
      loading.value = false
    }
  }

  /**
   * 仅重拉 customs 8 个 task（不重拉 mofcom/huiyi）。
   * 用于用户在 BeefImportTab customs 4 段区块切换子筛选时使用。
   * 若尚未 discoverSheetNames，会自动跑一次。
   */
  async function refetchCustoms() {
    loading.value = true
    try {
      if (!matchedSheetNames.value.customs) {
        matchedSheetNames.value = await discoverSheetNames()
      }
      const sheetName = matchedSheetNames.value.customs
      if (!sheetName) return

      const tasks = buildCustomsTasks(sheetName)
      const results = await Promise.all(
        tasks.map(async (task) => {
          const sheet = await fetchSheetData(task.sheetName, task.filters)
          return { key: task.key, sheet }
        })
      )

      const next: Record<string, SheetData> = { ...chartDataSheets.value }
      for (const r of results) {
        if (r.sheet) {
          next[r.key] = r.sheet
        } else {
          delete next[r.key]
        }
      }
      chartDataSheets.value = next
    } catch (e: unknown) {
      error.value = e?.message || '海关总署数据重拉失败'
    } finally {
      loading.value = false
    }
  }

  // ---- 数据辅助 ----

  function extractSeries(
    pivotRows: Record<string, unknown>[],
    fieldName: string
  ): ImportTimeSeries {
    const dates: string[] = []
    const values: (number | null)[] = []
    for (const row of pivotRows) {
      // 尝试多种日期字段名
      const month = (row.month ??
        row.date ??
        row.period ??
        row.time ??
        (Object.keys(row).find(
          (k) =>
            k.toLowerCase().includes('month') ||
            k.toLowerCase().includes('date') ||
            k.toLowerCase().includes('period')
        )
          ? row[
              Object.keys(row).find(
                (k) =>
                  k.toLowerCase().includes('month') ||
                  k.toLowerCase().includes('date') ||
                  k.toLowerCase().includes('period')
              )!
            ]
          : '')) as string
      const val = row[fieldName]
      dates.push(String(month ?? ''))
      values.push(val != null && val !== '' && !isNaN(Number(val)) ? Number(val) : null)
    }
    return { name: fieldName, dates, values }
  }

  /** 提取所有非元数据字段为时间序列 */
  function extractAllSeries(pivotRows: Record<string, unknown>[]): ImportTimeSeries[] {
    if (!pivotRows.length) return []

    // 收集所有行中出现过的所有 key（不只是第一行）
    const allKeys = new Set<string>()
    for (const row of pivotRows) {
      Object.keys(row).forEach((k) => allKeys.add(k))
    }

    const metaKeys = new Set([
      'month',
      'date',
      'period',
      'time',
      'sheet_name',
      'id',
      '_id',
      'frequency',
      'unit',
      'index',
      '__v',
      '_row_id'
    ])

    const dataKeys = Array.from(allKeys).filter((k) => {
      if (metaKeys.has(k)) return false
      // 排除明显是日期或 meta 的 key
      const lk = k.toLowerCase()
      if (lk.includes('_id') || lk === 'id') return false
      return true
    })

    return dataKeys
      .map((k) => extractSeries(pivotRows, k))
      .filter((s) => s.values.some((v) => v !== null))
  }

  function getUnifiedDates(seriesList: ImportTimeSeries[]): string[] {
    const dateSet = new Set<string>()
    for (const s of seriesList)
      s.dates.forEach((d) => {
        if (d) dateSet.add(d)
      })
    const arr = Array.from(dateSet).sort()
    return arr.length ? arr : ['']
  }

  function alignToDates(series: ImportTimeSeries, dates: string[]): (number | null)[] {
    const map = new Map<string, number | null>()
    series.dates.forEach((d, i) => map.set(d, series.values[i] ?? null))
    return dates.map((d) => map.get(d) ?? null)
  }

  // ---- ECharts 配置生成 ----

  interface SeriesConfig {
    name: string
    data: (number | null)[]
    color?: string
    lineStyle?: 'solid' | 'dashed'
    yAxisIndex?: number
    lineWidth?: number
    stack?: string
    areaStyle?: boolean
  }

  function createBaseOption(
    title: string,
    dates: string[],
    seriesList: SeriesConfig[],
    overrides: Record<string, any> = {}
  ): EChartsCoreOption {
    // ── 按 cpiStore 的数据周期裁剪（所有 BeefImportTab 图表统一遵守） ──
    const dateStart = cpiStore.displayDateStart || ''
    const dateEnd = cpiStore.displayDateEnd || ''
    const keptIndices: number[] = dates
      .map((d, i) => ({ d, i }))
      .filter(({ d }) => (!dateStart || d >= dateStart) && (!dateEnd || d <= dateEnd))
      .map(({ i }) => i)
    if (!keptIndices.length) {
      return getEmptyChartOption(title)
    }
    // 用裁剪后的 dates/seriesList 覆盖入参（保持函数内逻辑不动）
    dates = keptIndices.map((i) => dates[i])
    seriesList = seriesList.map((s) => ({
      ...s,
      data: keptIndices.map((i) => s.data[i] ?? null)
    }))

    const dualYAxis = overrides._dualYAxis as { names: string[] } | undefined
    const hasDualY = !!dualYAxis
    const yAxisConfig: Record<string, unknown>[] = hasDualY
      ? [
          {
            type: 'value',
            name: dualYAxis!.names[0] || '',
            axisLabel: { formatter: (val: number) => val.toFixed(2) }
          },
          {
            type: 'value',
            name: dualYAxis!.names[1] || '',
            axisLabel: { formatter: (val: number) => val.toFixed(2) }
          }
        ]
      : [
          {
            type: 'value',
            name: overrides.yAxisName || '',
            axisLabel: { formatter: (val: number) => val.toFixed(2) }
          }
        ]

    const subtitle = overrides.subtitle as string | undefined
    const headers: EChartsCoreOption['title'] = subtitle
      ? [
          {
            text: title,
            left: 'center',
            top: 4,
            textStyle: {
              fontSize: 14,
              fontWeight: 600,
              color: cssVar('--el-text-color-primary', '#303133')
            }
          },
          {
            text: subtitle,
            left: 'center',
            top: 24,
            textStyle: {
              fontSize: 11,
              fontWeight: 400,
              color: cssVar('--el-text-color-secondary', '#909399')
            }
          }
        ]
      : {
          text: title,
          left: 'center',
          top: 8,
          textStyle: {
            fontSize: 14,
            fontWeight: 600,
            color: cssVar('--el-text-color-primary', '#303133')
          }
        }

    const gridTop = subtitle ? 48 : 36

    const isStacked = seriesList.some((s) => s.stack)

    const baseOption: EChartsCoreOption = {
      title: headers,
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: (params: Record<string, unknown>) => {
          if (!Array.isArray(params) || !params.length) return ''
          const date = params[0].axisValue ?? ''
          const lines = [`<strong>${date}</strong>`]
          let total = 0
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            const v = Number(p.value)
            total += v
            lines.push(`${p.marker} ${p.seriesName}: <strong>${v.toFixed(2)}</strong>`)
          }
          if (isStacked && params.some((p: Record<string, unknown>) => p.value != null)) {
            lines.push('<hr style="margin:4px 0; border-color:#dcdfe6"/>')
            lines.push(`<span style="font-weight:600">累计值: ${total.toFixed(2)}</span>`)
          }
          return lines.join('<br/>')
        }
      },
      legend: {
        data: seriesList.map((s) => s.name),
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: { left: '3%', right: '4%', bottom: 70, top: gridTop, containLabel: true },
      xAxis: { type: 'category', data: dates, boundaryGap: false },
      yAxis: yAxisConfig,
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 36, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series: seriesList.map((s) => ({
        name: s.name,
        type: 'line',
        data: s.data,
        smooth: true,
        connectNulls: true,
        yAxisIndex: s.yAxisIndex ?? 0,
        stack: s.stack,
        areaStyle: s.areaStyle ? {} : undefined,
        lineStyle: {
          color: s.color,
          width: s.lineWidth ?? 1.5,
          type: s.lineStyle === 'dashed' ? 'dashed' : 'solid'
        },
        itemStyle: { color: s.color },
        symbol: 'none'
      }))
    }
    return baseOption
  }

  function getEmptyChartOption(title: string): EChartsCoreOption {
    return {
      title: {
        text: title,
        left: 'center',
        top: 8,
        textStyle: {
          fontSize: 14,
          fontWeight: 600,
          color: cssVar('--el-text-color-primary', '#303133')
        }
      },
      xAxis: { type: 'category', data: [] },
      yAxis: { type: 'value' },
      series: [],
      graphic: {
        type: 'text',
        left: 'center',
        top: 'middle',
        style: { text: '暂无数据', fontSize: 14, fill: '#c0c4cc' }
      }
    } as EChartsCoreOption
  }

  // ---- 多口径对比图：地区筛选辅助 ----

  /** 从多口径数据中收集所有系列名称（排除合计），供地区筛选下拉使用 */
  function collectRegionNames(calibers: readonly string[], prefix: string): string[] {
    const sheets = chartDataSheets.value
    const seen = new Set<string>()
    const names: string[] = []
    for (const caliber of calibers) {
      const sheet = sheets[`${prefix}-${caliber}`]
      if (!sheet) continue
      for (const s of extractAllSeries(sheet.pivotRows)) {
        if (s.name !== '合计' && !seen.has(s.name)) {
          seen.add(s.name)
          names.push(s.name)
        }
      }
    }
    // 合计放最前
    names.sort((a, b) => {
      if (a === '合计') return -1
      if (b === '合计') return 1
      return a.localeCompare(b)
    })
    // 如果合计不在数据中，手动插入
    if (!seen.has('合计')) names.unshift('合计')
    return names
  }

  /** 到港数量多口径图的可用地区列表 */
  const arrivalMultiRegions = computed<string[]>(() =>
    collectRegionNames(ARRIVAL_CALIBERS, 'mofcom-arrival')
  )

  /** 装船数量多口径图的可用地区列表 */
  const shipmentMultiRegions = computed<string[]>(() =>
    collectRegionNames(SHIPMENT_CALIBERS, 'mofcom-shipment')
  )

  // ---- 多口径聚合辅助 ----

  /**
   * 将某个口径下所有 series 按日期汇总为单一折线。
   * 对于多口径对比图，每个口径聚合为一条折线。
   */
  function aggregateCaliberToSingle(sheet: SheetData, unifiedDates: string[]): (number | null)[] {
    const all = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
    if (!all.length) return unifiedDates.map(() => null)

    const aligned = all.map((s) => alignToDates(s, unifiedDates))
    return unifiedDates.map((_, di) => {
      let sum = 0
      let hasAny = false
      for (const ad of aligned) {
        if (ad[di] != null) {
          sum += ad[di]!
          hasAny = true
        }
      }
      return hasAny ? Math.round(sum * 100) / 100 : null
    })
  }

  // ==================== 各图表 computed ====================

  // ---- 图1：商务部到港走势（堆积面积图，排除合计）----
  const mofcomArrivalOption = computed<EChartsCoreOption>(() => {
    const dataKey = `mofcom-arrival-${arrivalCaliber.value}`
    const sheet = chartDataSheets.value[dataKey]
    if (!sheet) return getEmptyChartOption('到港数量')
    const all = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
    if (!all.length) return getEmptyChartOption('到港数量')
    const dates = getUnifiedDates(all)
    return createBaseOption(
      '到港数量',
      dates,
      all.map((s, i) => ({
        name: s.name,
        data: alignToDates(s, dates),
        color: CHART_COLORS[i % CHART_COLORS.length],
        stack: 'total',
        areaStyle: true
      })),
      {
        subtitle: `数据源：商务部 | 口径：${CALIBER_LABELS[arrivalCaliber.value] || arrivalCaliber.value} | 更新频率：月度`
      }
    )
  })

  // ---- 图2：商务部装船走势（堆积面积图，排除合计）----
  const mofcomShipmentOption = computed<EChartsCoreOption>(() => {
    const dataKey = `mofcom-shipment-${shipmentCaliber.value}`
    const sheet = chartDataSheets.value[dataKey]
    if (!sheet) return getEmptyChartOption('装船数量')
    const all = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
    if (!all.length) return getEmptyChartOption('装船数量')
    const dates = getUnifiedDates(all)
    return createBaseOption(
      '装船数量',
      dates,
      all.map((s, i) => ({
        name: s.name,
        data: alignToDates(s, dates),
        color: CHART_COLORS[(i + 4) % CHART_COLORS.length],
        stack: 'total',
        areaStyle: true
      })),
      {
        subtitle: `数据源：商务部 | 口径：${CALIBER_LABELS[shipmentCaliber.value] || shipmentCaliber.value} | 更新频率：月度`
      }
    )
  })

  // ---- 图3：到港数量多口径对比（普通折线，非堆叠，按地区筛选）----
  const mofcomArrivalMultiOption = computed<EChartsCoreOption>(() => {
    const sheets = chartDataSheets.value
    const region = multiArrivalRegion.value

    // 收集所有口径的 series 用于获取统一日期轴
    const allCaliberSeries: ImportTimeSeries[] = []
    const validCalibers: string[] = []

    for (const caliber of ARRIVAL_CALIBERS) {
      const dataKey = `mofcom-arrival-${caliber}`
      const sheet = sheets[dataKey]
      if (sheet) {
        const series = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
        allCaliberSeries.push(...series)
        validCalibers.push(caliber)
      }
    }

    if (!allCaliberSeries.length) return getEmptyChartOption('到港数量（多口径对比）')

    const allDates = getUnifiedDates(allCaliberSeries)
    // 裁剪：只保留有数据起始后的日期 + 受日期周期控制
    const dateStart = cpiStore.displayDateStart || ''
    const dateEnd = cpiStore.displayDateEnd || ''
    const trimmedDates = allDates
      .filter((d) => !dateStart || d >= dateStart)
      .filter((d) => !dateEnd || d <= dateEnd)
    // 从第一个有数据的日期开始
    const startIdx = trimmedDates.findIndex((d) =>
      validCalibers.some((caliber) => {
        const s = sheets[`mofcom-arrival-${caliber}`]
        if (!s) return false
        const target =
          region === '合计'
            ? null
            : extractAllSeries(s.pivotRows).find((ser) => ser.name === region)
        if (region === '合计') {
          const aggregated = aggregateCaliberToSingle(s, trimmedDates)
          return aggregated[trimmedDates.indexOf(d)] != null
        }
        const data = target ? alignToDates(target, trimmedDates) : trimmedDates.map(() => null)
        return data[trimmedDates.indexOf(d)] != null
      })
    )
    const dates = startIdx >= 0 ? trimmedDates.slice(startIdx) : trimmedDates

    if (!dates.length) return getEmptyChartOption('到港数量（多口径对比）')

    const seriesConfigs: SeriesConfig[] = validCalibers.map((caliber, i) => {
      const dataKey = `mofcom-arrival-${caliber}`
      const sheet = sheets[dataKey]
      const label = CALIBER_LABELS[caliber] || caliber
      if (!sheet) {
        return {
          name: label,
          data: dates.map(() => null),
          color: CHART_COLORS[i % CHART_COLORS.length],
          lineWidth: 2
        }
      }
      // 按地区筛选：取指定系列名的数据，若选合计则聚合全部
      let rawData: (number | null)[]
      if (region === '合计') {
        rawData = aggregateCaliberToSingle(sheet, trimmedDates)
      } else {
        const target = extractAllSeries(sheet.pivotRows).find((s) => s.name === region)
        rawData = target ? alignToDates(target, trimmedDates) : trimmedDates.map(() => null)
      }
      // 裁剪到实际日期范围
      const data = startIdx >= 0 ? rawData.slice(startIdx) : rawData
      return {
        name: label,
        data,
        color: CHART_COLORS[i % CHART_COLORS.length],
        lineWidth: 2
      }
    })

    if (!seriesConfigs.length) return getEmptyChartOption('到港数量（多口径对比）')

    return createBaseOption('到港数量（多口径对比）', dates, seriesConfigs, {
      subtitle: `数据源：商务部 | 地区：${region} | 更新频率：月度`
    })
  })

  // ---- 图4：装船数量多口径对比（普通折线，非堆叠，按地区筛选）----
  const mofcomShipmentMultiOption = computed<EChartsCoreOption>(() => {
    const sheets = chartDataSheets.value
    const region = multiShipmentRegion.value

    // 收集所有口径的 series 用于获取统一日期轴
    const allCaliberSeries: ImportTimeSeries[] = []
    const validCalibers: string[] = []

    for (const caliber of SHIPMENT_CALIBERS) {
      const dataKey = `mofcom-shipment-${caliber}`
      const sheet = sheets[dataKey]
      if (sheet) {
        const series = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
        allCaliberSeries.push(...series)
        validCalibers.push(caliber)
      }
    }

    if (!allCaliberSeries.length) return getEmptyChartOption('装船数量（多口径对比）')

    const allDates = getUnifiedDates(allCaliberSeries)
    // 裁剪：只保留有数据起始后的日期 + 受日期周期控制
    const dateStart = cpiStore.displayDateStart || ''
    const dateEnd = cpiStore.displayDateEnd || ''
    const trimmedDates = allDates
      .filter((d) => !dateStart || d >= dateStart)
      .filter((d) => !dateEnd || d <= dateEnd)
    // 从第一个有数据的日期开始
    const startIdx = trimmedDates.findIndex((d) =>
      validCalibers.some((caliber) => {
        const s = sheets[`mofcom-shipment-${caliber}`]
        if (!s) return false
        const target =
          region === '合计'
            ? null
            : extractAllSeries(s.pivotRows).find((ser) => ser.name === region)
        if (region === '合计') {
          const aggregated = aggregateCaliberToSingle(s, trimmedDates)
          return aggregated[trimmedDates.indexOf(d)] != null
        }
        const data = target ? alignToDates(target, trimmedDates) : trimmedDates.map(() => null)
        return data[trimmedDates.indexOf(d)] != null
      })
    )
    const dates = startIdx >= 0 ? trimmedDates.slice(startIdx) : trimmedDates

    if (!dates.length) return getEmptyChartOption('装船数量（多口径对比）')

    const seriesConfigs: SeriesConfig[] = validCalibers.map((caliber, i) => {
      const dataKey = `mofcom-shipment-${caliber}`
      const sheet = sheets[dataKey]
      const label = CALIBER_LABELS[caliber] || caliber
      if (!sheet) {
        return {
          name: label,
          data: dates.map(() => null),
          color: CHART_COLORS[(i + 2) % CHART_COLORS.length],
          lineWidth: 2
        }
      }
      // 按地区筛选
      let rawData: (number | null)[]
      if (region === '合计') {
        rawData = aggregateCaliberToSingle(sheet, trimmedDates)
      } else {
        const target = extractAllSeries(sheet.pivotRows).find((s) => s.name === region)
        rawData = target ? alignToDates(target, trimmedDates) : trimmedDates.map(() => null)
      }
      // 裁剪到实际日期范围
      const data = startIdx >= 0 ? rawData.slice(startIdx) : rawData
      return {
        name: label,
        data,
        color: CHART_COLORS[(i + 2) % CHART_COLORS.length],
        lineWidth: 2
      }
    })

    if (!seriesConfigs.length) return getEmptyChartOption('装船数量（多口径对比）')

    return createBaseOption('装船数量（多口径对比）', dates, seriesConfigs, {
      subtitle: `数据源：商务部 | 地区：${region} | 更新频率：月度`
    })
  })

  // ---- 图5：汇易网进口走势（堆积面积图，排除合计；支持 Top N + 其他 / 完整明细）----
  const huiyiDualAxisOption = computed<EChartsCoreOption>(() => {
    const dim = huiyiDimension.value
    const dataKey = dim === 'country' ? 'huiyi-country' : 'huiyi-province'
    const sheet = chartDataSheets.value[dataKey]
    if (!sheet) return getEmptyChartOption('牛肉进口数据')
    const all = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
    if (!all.length) return getEmptyChartOption('牛肉进口数据')

    const dates = getUnifiedDates(all)
    const isProvince = dim === 'province'
    const titleSuffix = isProvince ? '按省份' : '按产地'

    // 计算每个 series 的累计量，用于排序
    const totals = all.map((s) => {
      let sum = 0
      for (const v of s.values) {
        if (v != null && !isNaN(Number(v))) sum += Number(v)
      }
      return { name: s.name, sum }
    })
    // 按累计值降序排序
    const sortedDesc = [...totals].sort((a, b) => b.sum - a.sum)
    const n = Math.max(1, Math.min(huiyiTopN.value, sortedDesc.length))
    const topNames = new Set(sortedDesc.slice(0, n).map((t) => t.name))
    const othersNames = sortedDesc.slice(n).map((t) => t.name)

    // 决定最终参与堆叠的 series 列表（其它项会合并为「其他」一条）
    const finalSeriesNames: string[] = []
    const isTopMode = !huiyiShowAll.value
    if (isTopMode) {
      // Top 模式：top N 顺序 + 其他
      sortedDesc.slice(0, n).forEach((t) => finalSeriesNames.push(t.name))
      if (othersNames.length) finalSeriesNames.push('其他')
    } else {
      // 完整模式：按累计值降序全列
      sortedDesc.forEach((t) => finalSeriesNames.push(t.name))
    }

    const seriesByName = new Map(all.map((s) => [s.name, s]))
    const seriesConfigs: SeriesConfig[] = finalSeriesNames.map((name, i) => {
      if (name === '其他') {
        // 聚合「其他」包含的 series（按日期求和）
        const othersSeries = othersNames
          .map((nm) => seriesByName.get(nm))
          .filter(Boolean) as ImportTimeSeries[]
        const aligned = othersSeries.map((s) => alignToDates(s, dates))
        const data = dates.map((_, di) => {
          let sum = 0
          let hasAny = false
          for (const ad of aligned) {
            if (ad[di] != null) {
              sum += ad[di]!
              hasAny = true
            }
          }
          return hasAny ? Math.round(sum * 100) / 100 : null
        })
        return {
          name: '其他',
          data,
          // 用一个中性色（灰色），区别于 Top N 的彩色
          color: '#B4B4B4',
          stack: 'total',
          areaStyle: true
        }
      }
      const s = seriesByName.get(name)!
      return {
        name,
        data: alignToDates(s, dates),
        color: CHART_COLORS[i % CHART_COLORS.length],
        stack: 'total',
        areaStyle: true
      }
    })

    const subTitle = isTopMode
      ? `数据源：汇易网 | ${titleSuffix} | 更新频率：月度 | Top ${n} 明细 + 其他（${othersNames.length} 项）`
      : `数据源：汇易网 | ${titleSuffix} | 更新频率：月度 | 完整明细（${sortedDesc.length} 项）`

    return createBaseOption(`牛肉进口数据（${titleSuffix}）`, dates, seriesConfigs, {
      subtitle: subTitle
    })
  })

  /**
   * 汇易网图表：返回指定月份下，「其他」分组包含的明细项（按值降序）
   * 供表格视图 cell 点击时展开查看
   */
  function getHuiyiOtherBreakdown(date: string): Array<{ name: string; value: number }> {
    const dim = huiyiDimension.value
    const dataKey = dim === 'country' ? 'huiyi-country' : 'huiyi-province'
    const sheet = chartDataSheets.value[dataKey]
    if (!sheet) return []
    const all = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
    if (!all.length) return []

    const totals = all.map((s) => {
      let sum = 0
      for (const v of s.values) {
        if (v != null && !isNaN(Number(v))) sum += Number(v)
      }
      return { name: s.name, sum }
    })
    const sortedDesc = [...totals].sort((a, b) => b.sum - a.sum)
    const n = Math.max(1, Math.min(huiyiTopN.value, sortedDesc.length))
    const othersNames = sortedDesc.slice(n).map((t) => t.name)
    const seriesByName = new Map(all.map((s) => [s.name, s]))

    const result: Array<{ name: string; value: number }> = []
    for (const nm of othersNames) {
      const s = seriesByName.get(nm)
      if (!s) continue
      const idx = s.dates.findIndex((d) => d === date)
      if (idx < 0) continue
      const v = s.values[idx]
      if (v == null || isNaN(Number(v))) continue
      result.push({ name: nm, value: Math.round(Number(v) * 100) / 100 })
    }
    return result.sort((a, b) => b.value - a.value)
  }

  /** 当前 Top N 模式下「其他」分组包含的明细项名称（按累计值降序） */
  const huiyiOtherNames = computed<string[]>(() => {
    const dim = huiyiDimension.value
    const dataKey = dim === 'country' ? 'huiyi-country' : 'huiyi-province'
    const sheet = chartDataSheets.value[dataKey]
    if (!sheet) return []
    const all = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
    if (!all.length) return []

    const totals = all.map((s) => {
      let sum = 0
      for (const v of s.values) {
        if (v != null && !isNaN(Number(v))) sum += Number(v)
      }
      return { name: s.name, sum }
    })
    const sortedDesc = [...totals].sort((a, b) => b.sum - a.sum)
    const n = Math.max(1, Math.min(huiyiTopN.value, sortedDesc.length))
    return sortedDesc.slice(n).map((t) => t.name)
  })

  function switchHuiyiDimension(dim: 'province' | 'country') {
    huiyiDimension.value = dim
  }

  // ==================== 海关总署 4 段子图（每段 1 个 chart，series 名 = 其他叶节点）====================

  /** metric → (单位, y 轴标签, 是否除以 10000 转万美元) */
  function getMetricDecorations(metric: string): {
    yAxisName: string
    convertToWanUsd: boolean
    convertToTons?: boolean
    stackSuffix?: string
  } {
    if (metric === '进口数量')
      return { yAxisName: '吨', convertToWanUsd: false, convertToTons: true }
    if (metric === '进口金额') return { yAxisName: '万美元', convertToWanUsd: true }
    if (metric === '进口均价') return { yAxisName: '美元/吨', convertToWanUsd: false }
    return { yAxisName: '', convertToWanUsd: false }
  }

  /** ① 全品类总量（8位）：1 个 chart，series = 5 个 8 位产品 */
  const customsTotalOption = computed<EChartsCoreOption>(() => {
    const sheet = chartDataSheets.value['customs-total']
    const metric = customsTotalMetric.value
    const deco = getMetricDecorations(metric)
    if (!sheet) return getEmptyChartOption(`全品类总量（8位HS）— ${metric}`)
    const all = extractAllSeries(sheet.pivotRows)
    if (!all.length) return getEmptyChartOption(`全品类总量（8位HS）— ${metric}`)
    const dates = getUnifiedDates(all)
    return createBaseOption(
      `全品类总量（8位HS）— ${metric}`,
      dates,
      all.map((s, i) => ({
        name: s.name,
        data: alignToDates(s, dates).map((v) =>
          v == null
            ? null
            : deco.convertToWanUsd
              ? Math.round((v / 10000) * 100) / 100
              : deco.convertToTons
                ? Math.round((v / 1000) * 100) / 100
                : v
        ),
        color: CHART_COLORS[i % CHART_COLORS.length]
      })),
      {
        subtitle: `数据源：海关总署 | 8位HS编码 | ${metric} | 更新频率：月度`,
        yAxisName: deco.yAxisName
      }
    )
  })

  /** ② 分贸易方式（8位）：1 个 chart，series = 5 个 trade_mode（堆叠） */
  const customsTradeModeOption = computed<EChartsCoreOption>(() => {
    const sheet = chartDataSheets.value['customs-trade-mode']
    const productShort =
      customsTradeModeProduct.value === '合计'
        ? '合计'
        : customsTradeModeProduct.value.split('（')[0]
    if (!sheet) return getEmptyChartOption(`分贸易方式进口数量 — ${productShort}`)
    const all = extractAllSeries(sheet.pivotRows)
    if (!all.length) return getEmptyChartOption(`分贸易方式进口数量 — ${productShort}`)
    const dates = getUnifiedDates(all)
    return createBaseOption(
      `分贸易方式进口数量 — ${productShort}`,
      dates,
      all.map((s, i) => ({
        name: s.name,
        data: alignToDates(s, dates).map((v) =>
          v == null ? null : Math.round((v / 1000) * 100) / 100
        ),
        color: CHART_COLORS[i % CHART_COLORS.length],
        stack: 'total',
        areaStyle: true
      })),
      {
        subtitle: `数据源：海关总署 | 8位HS编码 | 进口数量 | 按贸易方式堆叠 | 更新频率：月度`,
        yAxisName: '吨'
      }
    )
  })

  /** ③ 牛及细分牛肉大类（4/6位）：1 个 chart，series = 4 个 4/6 位大类 */
  const customsCategoryOption = computed<EChartsCoreOption>(() => {
    const sheet = chartDataSheets.value['customs-category']
    if (!sheet) return getEmptyChartOption('牛及细分牛肉大类月度进口金额（4/6位HS）')
    const all = extractAllSeries(sheet.pivotRows)
    if (!all.length) return getEmptyChartOption('牛及细分牛肉大类月度进口金额（4/6位HS）')
    const dates = getUnifiedDates(all)
    return createBaseOption(
      '牛及细分牛肉大类月度进口金额（4/6位HS）',
      dates,
      all.map((s, i) => ({
        name: s.name,
        data: alignToDates(s, dates).map((v) =>
          v == null ? null : Math.round((v / 10000) * 100) / 100
        ),
        color: CHART_COLORS[i % CHART_COLORS.length]
      })),
      {
        subtitle: '数据源：海关总署 | 4/6位HS大类 | 进口金额（万美元） | 更新频率：月度',
        yAxisName: '万美元'
      }
    )
  })

  /** ④ 分省份（8位）：1 个 chart，series = 17 省份 */
  const customsProvinceOption = computed<EChartsCoreOption>(() => {
    const sheet = chartDataSheets.value['customs-province']
    const isTotal = customsProvinceProduct.value === '合计'
    const productOption = isTotal
      ? null
      : PROVINCE_PRODUCT_OPTIONS.find((o) => o.value === customsProvinceProduct.value) ||
        PROVINCE_PRODUCT_OPTIONS[0]
    const productLabel = isTotal ? '合计' : productOption!.label
    const metric = customsProvinceMetric.value
    const deco = getMetricDecorations(metric)
    if (!sheet) return getEmptyChartOption(`分省份${metric} — ${productLabel}`)
    const all = extractAllSeries(sheet.pivotRows)
    if (!all.length) return getEmptyChartOption(`分省份${metric} — ${productLabel}`)
    const dates = getUnifiedDates(all)
    return createBaseOption(
      `分省份${metric} — ${productLabel}`,
      dates,
      all.map((s, i) => ({
        name: s.name,
        data: alignToDates(s, dates).map((v) =>
          v == null
            ? null
            : deco.convertToWanUsd
              ? Math.round((v / 10000) * 100) / 100
              : deco.convertToTons
                ? Math.round((v / 1000) * 100) / 100
                : v
        ),
        color: CHART_COLORS[i % CHART_COLORS.length]
      })),
      {
        subtitle: `数据源：海关总署 | 8位HS编码 | ${metric} | 按省份展示 | 更新频率：月度`,
        yAxisName: deco.yAxisName
      }
    )
  })

  // ==================== 数据导出 ====================

  function exportToExcel() {
    const exportData: Map<string, Record<string, string | number>> = new Map()

    for (const [dataKey, sheet] of Object.entries(chartDataSheets.value)) {
      const seriesList = extractAllSeries(sheet.pivotRows)
      const dates = getUnifiedDates(seriesList)

      for (const d of dates) {
        if (!exportData.has(d)) exportData.set(d, { 日期: d })
      }

      for (const s of seriesList) {
        const colName = `[${dataKey}] ${s.name}`
        const valueMap = new Map<string, number | null>()
        s.dates.forEach((d, i) => valueMap.set(d, s.values[i] ?? null))
        for (const d of dates) {
          exportData.get(d)![colName] = valueMap.get(d) ?? ''
        }
      }
    }

    const rows = Array.from(exportData.values())
    if (!rows.length) return

    const headerSet = new Set<string>()
    rows.forEach((r) => Object.keys(r).forEach((k) => headerSet.add(k)))
    const headers = Array.from(headerSet)
    headers.sort((a, b) => {
      if (a === '日期') return -1
      if (b === '日期') return 1
      return a.localeCompare(b)
    })

    const csvContent = [
      headers.join(','),
      ...rows.map((row) => headers.map((h) => row[h] ?? '').join(','))
    ].join('\n')

    const BOM = '\uFEFF'
    const blob = new Blob([BOM + csvContent], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `牛肉进口数据分析_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
    link.click()
    URL.revokeObjectURL(url)
  }

  // ==================== 初始化 ====================

  const cpiStore = useMacroAnalysisStore()

  onMounted(() => {
    fetchAllData()
  })

  // 日期变化 → 重新加载（market-insight API 本身按 Excel sheet 全量返回，前端日期裁剪见 chart 构建逻辑）
  watch(
    () => [cpiStore.displayDateStart, cpiStore.displayDateEnd] as const,
    () => {
      fetchAllData()
    }
  )

  return {
    loading,
    error,
    exportReady,
    matchedSheetNames,
    // 口径状态
    arrivalCaliber,
    shipmentCaliber,
    // 多口径图地区筛选
    multiArrivalRegion,
    multiShipmentRegion,
    arrivalMultiRegions,
    shipmentMultiRegions,
    // 口径标签映射（供模板使用）
    ARRIVAL_CALIBERS: ARRIVAL_CALIBERS as unknown as string[],
    SHIPMENT_CALIBERS: SHIPMENT_CALIBERS as unknown as string[],
    CALIBER_LABELS,
    // 图表 option
    mofcomArrivalOption,
    mofcomShipmentOption,
    mofcomArrivalMultiOption,
    mofcomShipmentMultiOption,
    huiyiDualAxisOption,
    huiyiDimension,
    huiyiShowAll,
    huiyiTopN,
    huiyiOtherNames,
    switchHuiyiDimension,
    getHuiyiOtherBreakdown,
    // ── 海关总署 4 类筛选项（单选 + 动态依赖） ──
    CUSTOMS_TOTAL_METRICS,
    customsTotalMetric,
    customsTradeModeProduct,
    customsCategoryProducts,
    PROVINCE_PRODUCT_OPTIONS,
    customsProvinceProduct,
    customsProvinceMetric,
    refetchCustoms,
    customsTotalOption,
    customsTradeModeOption,
    customsCategoryOption,
    customsProvinceOption,
    fetchAllData,
    exportToExcel
  }
}

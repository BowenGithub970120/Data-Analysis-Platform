/**
 * Argentina Dashboard — 数据加载与转换逻辑
 *
 * 从 ArgentinaDashboard.vue 外提的数据层：
 *   - ArgentinaDashboardData interface
 *   - loadArgentinaDataViaAggregator (主加载函数，通过 fetcher 层拉数据)
 *   - rowsToRecord / buildPriceSeries / buildFaoPriceSeries / buildComtradeSeries 辅助函数
 */

import type { PriceSeries } from '@/types/cattle-global'
import { fetchCountryTables, fetchCrossSourceData } from './fetcher'
import { resolveFaoItemName } from '@/utils/cattle-global/fao-item-dict'
import { resolveComtradeItemName } from '@/utils/cattle-global/comtrade-item-dict'
import { filterByDateRange, filterRecordByDateRange } from './date-filter'
import { normDate } from './helpers'
import { resolveMagCategoryLabel } from './argentina-labels'

// ── 类型 ──

/** 表格原始行（爬虫入库的宽表行） */
export interface TableRow {
  [column: string]: string | number | null | undefined
  id?: string | number
  row_hash?: string
  period?: string
  year?: string | number
  month?: string | number
  crawled_at?: string
  date?: string
  crawled_time?: string
  Periodo?: string
  /** FAO 相关字段 */
  element?: string
  item?: string
  item_name?: string
  value?: number | null
  /** Comtrade 相关字段 */
  hs_name?: string
  hs_code?: string
  value_usd?: number
  flow?: string
  /** IPCVA 相关字段 */
  peso_promedio?: number | null
}

/** 表数据字典（表名 → 行数组） */
export type TableData = Record<string, TableRow[]>

export interface ArgentinaDashboardData {
  // 上游
  faoPriceUsd: PriceSeries[]
  faoPricePpi: PriceSeries[]
  // 饲草与饲料
  foragePriceUsd: PriceSeries[]
  foragePricePpi: PriceSeries[]
  comtradeExport: PriceSeries[]
  comtradeImport: PriceSeries[]
  comtradeNetTrade: { name: string; data: { date: string; value: number }[] }[]
  // 中游
  industryIndicators: Record<string, number[]>
  slaughterData: Record<string, number[]>
  avgWeightData: { date: string; value: number }[]
  monthlySummaryData: Record<string, number[]>
  // 下游
  ipcvaGanchoData: Record<string, number[]>
  ipcvaPieData: Record<string, number[]>
  ipcvaConsumerData: Record<string, number[]>
  ipcvaProductionData: Record<string, number[]>
  ipcvaProductionFull: Record<string, number[]>
  mercosurPriceData: Record<string, number[]>
  intlPriceData: Record<string, number[]>
  // MAG data
  cattlePriceData: Record<string, number[]>
  magCategoriaData: Record<string, number[]>
  magCategoriaRows: TableRow[] // mag_precios_categoria: 原始行（含 fecha/categoría/precios_promedio，用于日度时间序列）
  magMovimientosData: Record<string, number[]>
  magTotalesCabezasData: Record<string, number[]>
  magIgmagData: Record<string, number[]>
  magEntradaProvinciaData: Record<string, number[]>
  // MAG 新增 5 表
  magPreciosRucaRows: TableRow[] // mag_precios_ruca: 按品类分组的原始行
  magAnaliticoPreciosRows: TableRow[] // mag_analitico_precios: 逐笔交易明细原始行
  magArrendamientosData: Record<string, number[]> // mag_arrendamientos
  magNovillitos401Data: Record<string, number[]> // mag_novillitos_401
  magResumenPreciosRows: TableRow[] // mag_resumen_precios: 品类×种族×体重段日度价格
  magEntradaConsignatarioRows: TableRow[] // mag_entrada_consignatario: 按委托商入场头数
  ipcvaConsumptionData: Record<string, number[]>
}

// ── 辅助函数 ──

/** 将行数组转为 { period: { col1: [v1,v2,...], col2: [...] } } 结构 */
export function rowsToRecord(rows: TableRow[], timeKey: string): Record<string, number[]> {
  const result: Record<string, number[]> = {}
  // 元数据列：不要转成 series（id/索引/时间戳/类别名等）
  // 注意：total_ton / pct / acum_pct 都是业务数值列（参与累计等计算），不放入 metaCols
  const metaCols = new Set([
    'id',
    'row_hash',
    'period',
    'year',
    'month',
    'crawled_at',
    'date',
    'crawled_time',
    'Periodo',
    'PeriodoMonth'
  ])

  // 先收集所有业务列名
  const allKeys = new Set<string>()
  for (const row of rows) {
    for (const key of Object.keys(row)) {
      if (!metaCols.has(key)) allKeys.add(key)
    }
  }

  for (const key of allKeys) {
    const arr: number[] = []
    for (const row of rows) {
      const v = row[key]
      arr.push(v === null || v === undefined || v === '' ? NaN : Number(v))
    }
    result[key] = arr
  }
  // 也存储时间列
  result[timeKey] = rows.map((r) => String(r[timeKey] || '')) as unknown as number[]
  return result
}

/** 从 Record 构建 PriceSeries 数组（按时间列过滤非NaN，支持翻译映射） */
export function buildPriceSeries(
  data: Record<string, number[]>,
  timeKey: string,
  seriesKeys: string[],
  labelMap?: Record<string, string>
): PriceSeries[] {
  const timeArrRaw: unknown[] = data[timeKey] || []
  const timeArr: string[] = timeArrRaw.map((t: unknown) => String(t || ''))
  return seriesKeys
    .filter((key) => data[key] !== undefined)
    .map((key) => ({
      name: labelMap?.[key] || key,
      data: timeArr
        .map((t, i) => ({ date: t, value: data[key][i] }))
        .filter((p) => !isNaN(p.value)),
      unit: ''
    }))
    .filter((s) => s.data.length > 0)
}

// ── 跨国数据构建 ──

/** 构建FAO价格序列（不过滤，保留所有品种）
 *  v2: 添加归一化匹配 —— 当精确匹配无结果时，尝试去除空格、括号等差异后匹配
 */
function buildFaoPriceSeriesRaw(rows: TableRow[], element: string): PriceSeries[] {
  // 归一化比较函数：去除多余空格、统一括号
  const norm = (s: string) => s.replace(/\s+/g, ' ').replace(/（/g, '(').replace(/）/g, ')').trim()
  const normElement = norm(element)
  const filtered = rows.filter((r: TableRow) => {
    if (r.element === element) return true
    // 回退：归一化后匹配（处理空格/括号差异）
    return norm(String(r.element || '')) === normElement
  })
  const itemMap = new Map<string, { date: string; value: number }[]>()
  for (const r of filtered) {
    if (r.value === null || r.value === undefined) continue
    const item = String(r.item || '')
    const year = String(r.year || '')
    if (!itemMap.has(item)) itemMap.set(item, [])
    itemMap.get(item)!.push({ date: normDate(year), value: Number(r.value) })
  }
  return Array.from(itemMap.entries())
    .map(([name, data]) => ({
      name: resolveFaoItemName(name),
      data: data.sort((a, b) => a.date.localeCompare(b.date)),
      unit: 'USD/tonne',
      frequency: '年度',
      source: 'FAO'
    }))
    .filter((s) => s.data.length > 0)
}

export function buildFaoPriceSeries(rows: TableRow[], element: string): PriceSeries[] {
  const filtered = rows.filter((r: TableRow) => r.element === element)
  const itemMap = new Map<string, { date: string; value: number }[]>()
  for (const r of filtered) {
    if (r.value === null || r.value === undefined) continue
    const item = String(r.item || '')
    const year = String(r.year || '')
    if (!itemMap.has(item)) itemMap.set(item, [])
    itemMap.get(item)!.push({ date: normDate(year), value: Number(r.value) })
  }
  return (
    Array.from(itemMap.entries())
      .map(([name, data]) => ({
        name: resolveFaoItemName(name),
        data: data.sort((a, b) => a.date.localeCompare(b.date)),
        unit: ''
      }))
      // 只保留牛相关的指标
      .filter((s) => {
        const n = s.name
        return n.includes('牛') || /cattle|beef|veal/i.test(n)
      })
  )
}

export function buildComtradeSeries(rows: TableRow[]): {
  exp: PriceSeries[]
  imp: PriceSeries[]
  net: { name: string; data: { date: string; value: number }[] }[]
} {
  const expMap = new Map<string, { date: string; value: number }[]>()
  const impMap = new Map<string, { date: string; value: number }[]>()
  const netMap = new Map<string, number>()

  for (const r of rows) {
    const year = String(r.year || '')
    const hsName = String(r.hs_name || r.hs_code || '')
    const val = Number(r.value_usd || 0) // 字段名是 value_usd，不是 trade_value_usd
    const flow = String(r.flow || '')

    if (flow === 'X' || flow === 'Export') {
      if (!expMap.has(hsName)) expMap.set(hsName, [])
      expMap.get(hsName)!.push({ date: year, value: val })
      netMap.set(year, (netMap.get(year) || 0) + val)
    } else if (flow === 'M' || flow === 'Import') {
      if (!impMap.has(hsName)) impMap.set(hsName, [])
      impMap.get(hsName)!.push({ date: year, value: val })
      netMap.set(year, (netMap.get(year) || 0) - val)
    }
  }

  const exp = Array.from(expMap.entries()).map(([name, data]) => ({
    name: resolveComtradeItemName(name),
    data: data.sort((a, b) => a.date.localeCompare(b.date)),
    unit: 'USD'
  }))
  const imp = Array.from(impMap.entries()).map(([name, data]) => ({
    name: resolveComtradeItemName(name),
    data: data.sort((a, b) => a.date.localeCompare(b.date)),
    unit: 'USD'
  }))
  const net = Array.from(netMap.entries())
    .map(([date, value]) => ({ date, value }))
    .sort((a, b) => a.date.localeCompare(b.date))

  return { exp, imp, net: [{ name: '贸易差额', data: net }] }
}

// ── 主加载函数（通过 fetcher 聚合器路径）──

export async function loadArgentinaDataViaAggregator(
  dateStart?: string | null,
  dateEnd?: string | null
): Promise<ArgentinaDashboardData> {
  const data: ArgentinaDashboardData = {
    faoPriceUsd: [],
    faoPricePpi: [],
    foragePriceUsd: [],
    foragePricePpi: [],
    comtradeExport: [],
    comtradeImport: [],
    comtradeNetTrade: [],
    industryIndicators: {},
    slaughterData: {},
    avgWeightData: [],
    monthlySummaryData: {},
    ipcvaGanchoData: {},
    ipcvaPieData: {},
    ipcvaConsumerData: {},
    ipcvaProductionData: {},
    ipcvaProductionFull: {},
    mercosurPriceData: {},
    intlPriceData: {},
    cattlePriceData: {},
    magCategoriaData: {},
    magCategoriaRows: [],
    magMovimientosData: {},
    magTotalesCabezasData: {},
    magIgmagData: {},
    magEntradaProvinciaData: {},
    magPreciosRucaRows: [],
    magAnaliticoPreciosRows: [],
    magArrendamientosData: {},
    magNovillitos401Data: {},
    magResumenPreciosRows: [],
    magEntradaConsignatarioRows: [],
    ipcvaConsumptionData: {}
  }

  // 并行拉取本国表 + 跨国表
  const dateRange = dateStart && dateEnd ? { start: dateStart, end: dateEnd } : undefined
  const [countryResult, crossResult] = await Promise.all([
    fetchCountryTables('argentina', dateRange),
    fetchCrossSourceData('argentina')
  ])

  // 合并所有表数据
  const allTables: TableData = {
    ...countryResult.data,
    ...crossResult.data
  }

  // ── 本国表映射 ──
  const countryRows = allTables['magyp_industry_indicators']
  if (countryRows?.length) data.industryIndicators = rowsToRecord(countryRows, 'period')

  const slaughterRows = allTables['magyp_cattle_slaughter']
  if (slaughterRows?.length) data.slaughterData = rowsToRecord(slaughterRows, 'period')

  const monthlyRows = allTables['magyp_monthly_summary']
  if (monthlyRows?.length) {
    // Periodo 字段只存年份（如 '2016'），需用 year+month 合成 YYYY-MM 供前端 x 轴使用
    const monthlyRowsWithDate = monthlyRows.map((r: TableRow) => ({
      ...r,
      PeriodoMonth: `${r.year}-${String(r.month).padStart(2, '0')}`
    }))
    data.monthlySummaryData = rowsToRecord(monthlyRowsWithDate, 'PeriodoMonth')
  }

  // ── 跨国对比表：单库直读 cattle_argentina.db（原始方案：MAGyP 工作簿全列表入库）──
  const mercosurRows = allTables['magyp_mercosur_price']
  if (mercosurRows?.length) data.mercosurPriceData = rowsToRecord(mercosurRows, 'period')

  const intlRows = allTables['magyp_international_price']
  if (intlRows?.length) data.intlPriceData = rowsToRecord(intlRows, 'period')

  const avgWeightRows = allTables['ipcva_avg_weights']
  if (avgWeightRows?.length) {
    data.avgWeightData = avgWeightRows
      .filter((r: TableRow) => r.peso_promedio !== null && r.peso_promedio !== undefined)
      .map((r: TableRow) => ({ date: String(r.period || ''), value: Number(r.peso_promedio) }))
  }

  const ganchoRows = allTables['ipcva_precios_gancho']
  if (ganchoRows?.length) data.ipcvaGanchoData = rowsToRecord(ganchoRows, 'date')

  const pieRows = allTables['ipcva_precios_pie']
  if (pieRows?.length) data.ipcvaPieData = rowsToRecord(pieRows, 'date')

  const consumerRows = allTables['ipcva_consumer_prices']
  if (consumerRows?.length) data.ipcvaConsumerData = rowsToRecord(consumerRows, 'period')

  const productionRows = allTables['ipcva_production']
  if (productionRows?.length) {
    data.ipcvaProductionData = rowsToRecord(productionRows, 'period')
    data.ipcvaProductionFull = rowsToRecord(productionRows, 'period')
  }

  // ── MAG 表映射 ──
  const cattlePriceRows = allTables['magyp_cattle_price']
  if (cattlePriceRows?.length) data.cattlePriceData = rowsToRecord(cattlePriceRows, 'period')

  const magCategoriaRows = allTables['mag_precios_categoria']
  if (magCategoriaRows?.length) {
    data.magCategoriaData = rowsToRecord(magCategoriaRows, 'fecha')
    data.magCategoriaRows = magCategoriaRows
  }

  const magMovRows = allTables['mag_movimientos']
  if (magMovRows?.length) data.magMovimientosData = rowsToRecord(magMovRows, 'fecha')

  const magTotalesRows = allTables['mag_totales_cabezas']
  if (magTotalesRows?.length) {
    // 排除 fecha="Totales" 的汇总行
    const cleanRows = magTotalesRows.filter(
      (r: TableRow) => String(r.fecha || '').toLowerCase() !== 'totales'
    )
    data.magTotalesCabezasData = rowsToRecord(cleanRows, 'fecha')
  }

  const magIgmagRows = allTables['mag_igmag']
  if (magIgmagRows?.length) {
    // 排除 fecha="Totales" 的汇总行
    const cleanRows = magIgmagRows.filter(
      (r: TableRow) => String(r.fecha || '').toLowerCase() !== 'totales'
    )
    data.magIgmagData = rowsToRecord(cleanRows, 'fecha')
  }

  const magProvRows = allTables['mag_entrada_provincia']
  if (magProvRows?.length) data.magEntradaProvinciaData = rowsToRecord(magProvRows, 'fecha')

  // ── MAG 新增 5 表映射 ──
  // P0: mag_precios_ruca — 保留原始行，前端按 categoria 分组
  const magRucaRows = allTables['mag_precios_ruca']
  if (magRucaRows?.length) data.magPreciosRucaRows = magRucaRows

  // P0: mag_analitico_precios — 保留原始行，前端聚合（37万行，不转 Record）
  const magAnaliticoRows = allTables['mag_analitico_precios']
  if (magAnaliticoRows?.length) data.magAnaliticoPreciosRows = magAnaliticoRows

  // P1: mag_arrendamientos — 标准 rowsToRecord
  const magArrenRows = allTables['mag_arrendamientos']
  if (magArrenRows?.length) data.magArrendamientosData = rowsToRecord(magArrenRows, 'fecha')

  // P1: mag_novillitos_401 — 标准 rowsToRecord
  const magNov401Rows = allTables['mag_novillitos_401']
  if (magNov401Rows?.length) data.magNovillitos401Data = rowsToRecord(magNov401Rows, 'fecha')

  // P2: mag_resumen_precios — 保留原始行，前端按 categoría 聚合
  const magResumenRows = allTables['mag_resumen_precios']
  if (magResumenRows?.length) data.magResumenPreciosRows = magResumenRows

  const magConsignatarioRows = allTables['mag_entrada_consignatario']
  if (magConsignatarioRows?.length) data.magEntradaConsignatarioRows = magConsignatarioRows

  // P2: ipcva_consumption — 年度人均消费量
  const consumptionRows = allTables['ipcva_consumption']
  if (consumptionRows?.length) data.ipcvaConsumptionData = rowsToRecord(consumptionRows, 'Año')

  // ── 跨国表映射 ──
  // fetchCrossSourceData 的 key 格式：cattle_{sourceDb}__{tableName}
  // Argentina 的跨国过滤配置：fao/fao_prices, comtrade/comtrade_trade, comtrade/comtrade_trade_by_partner

  const faoRows = allTables['cattle_fao__fao_prices']
  if (faoRows?.length) {
    data.faoPriceUsd = buildFaoPriceSeries(faoRows, 'Producer Price (USD/tonne)')
    data.faoPricePpi = buildFaoPriceSeries(faoRows, 'Producer Price Index (2014-2016 = 100)')

    // ═══ 合并同质牛肉 item：带骨鲜牛肉 与 (biological) 口径拼接为单线 ═══
    function _mergeCattleMeatSeries(series: PriceSeries[]): PriceSeries[] {
      const prefix = 'Meat of cattle with the bone, fresh or chilled'
      const plain = series.find((s) => s.name === resolveFaoItemName(prefix))
      const bio = series.find((s) => s.name === resolveFaoItemName(prefix + ' (biological)'))
      if (!plain && !bio) return series
      const merged: Record<string, number> = {}
      for (const p of plain?.data ?? []) merged[p.date] = p.value
      for (const p of bio?.data ?? []) merged[p.date] = p.value // (biological) 覆盖同年
      const data = Object.entries(merged)
        .map(([date, value]) => ({ date, value }))
        .sort((a, b) => a.date.localeCompare(b.date))
      const remaining = series.filter((s) => s.name !== plain?.name && s.name !== bio?.name)
      if (data.length > 1) {
        remaining.push({
          name: resolveFaoItemName(prefix),
          data,
          unit: ''
        } as PriceSeries)
      }
      return remaining
    }
    data.faoPriceUsd = _mergeCattleMeatSeries(data.faoPriceUsd)
    data.faoPricePpi = _mergeCattleMeatSeries(data.faoPricePpi)

    // ── 饲料原料价格（玉米/大豆/小麦/大麦/燕麦/高粱）──
    const FORAGE_ITEMS = ['Maize (corn)', 'Soya beans', 'Wheat', 'Barley', 'Oats', 'Sorghum']
    const forageRows = faoRows.filter((r: TableRow) => FORAGE_ITEMS.includes(r.item as string))

    // 诊断：当阿根廷FAO饲料价格数据为空时，打印实际可用的item名称
    if (forageRows.length === 0) {
      console.warn(
        '[Argentina Feed] No FAO forage price data for Argentina. Available items:',
        faoRows.map((r: TableRow) => r.item || r.item_name)
      )
    }
    data.foragePriceUsd = buildFaoPriceSeriesRaw(forageRows, 'Producer Price (USD/tonne)')
    data.foragePricePpi = buildFaoPriceSeriesRaw(
      forageRows,
      'Producer Price Index (2014-2016 = 100)'
    )
  }

  const comtradeRows = allTables['cattle_comtrade__comtrade_trade']
  if (comtradeRows?.length) {
    const { exp, imp, net } = buildComtradeSeries(comtradeRows)
    data.comtradeExport = exp
    data.comtradeImport = imp
    data.comtradeNetTrade = net
  }

  // ── 日期过滤 ──
  // 对 PriceSeries[] 类型字段应用 filterByDateRange（使用 'date' 字段）
  data.faoPriceUsd = data.faoPriceUsd.map((s) => ({
    ...s,
    data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
  }))
  data.faoPricePpi = data.faoPricePpi.map((s) => ({
    ...s,
    data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
  }))
  // 注意：foragePriceUsd / foragePricePpi 不进行日期过滤
  // FAO 饲料数据只到 2014 年，默认日期范围从 2020 起会过滤掉所有数据导致空数组
  data.comtradeExport = data.comtradeExport.map((s) => ({
    ...s,
    data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
  }))
  data.comtradeImport = data.comtradeImport.map((s) => ({
    ...s,
    data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
  }))
  data.comtradeNetTrade = data.comtradeNetTrade.map((s) => ({
    ...s,
    data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
  }))
  data.avgWeightData = filterByDateRange(data.avgWeightData, dateStart, dateEnd, 'date')

  // 对 Record<string, any[]> 类型字段应用 filterRecordByDateRange
  data.industryIndicators = filterRecordByDateRange(
    data.industryIndicators,
    dateStart,
    dateEnd,
    'period'
  )
  data.slaughterData = filterRecordByDateRange(data.slaughterData, dateStart, dateEnd, 'period')
  data.monthlySummaryData = filterRecordByDateRange(
    data.monthlySummaryData,
    dateStart,
    dateEnd,
    'Periodo'
  )
  data.mercosurPriceData = filterRecordByDateRange(
    data.mercosurPriceData,
    dateStart,
    dateEnd,
    'period'
  )
  data.intlPriceData = filterRecordByDateRange(data.intlPriceData, dateStart, dateEnd, 'period')
  data.ipcvaGanchoData = filterRecordByDateRange(data.ipcvaGanchoData, dateStart, dateEnd, 'date')
  data.ipcvaPieData = filterRecordByDateRange(data.ipcvaPieData, dateStart, dateEnd, 'date')
  data.ipcvaConsumerData = filterRecordByDateRange(
    data.ipcvaConsumerData,
    dateStart,
    dateEnd,
    'period'
  )
  data.ipcvaProductionData = filterRecordByDateRange(
    data.ipcvaProductionData,
    dateStart,
    dateEnd,
    'period'
  )
  data.ipcvaProductionFull = filterRecordByDateRange(
    data.ipcvaProductionFull,
    dateStart,
    dateEnd,
    'period'
  )
  // MAG data filtering
  data.magCategoriaData = filterRecordByDateRange(
    data.magCategoriaData,
    dateStart,
    dateEnd,
    'fecha'
  )
  data.magCategoriaRows = data.magCategoriaRows.filter((r) => {
    const d = String(r.fecha || '')
    if (!d) return true
    if (dateStart && d < dateStart) return false
    if (dateEnd && d > dateEnd) return false
    return true
  })
  data.magMovimientosData = filterRecordByDateRange(
    data.magMovimientosData,
    dateStart,
    dateEnd,
    'fecha'
  )
  data.magTotalesCabezasData = filterRecordByDateRange(
    data.magTotalesCabezasData,
    dateStart,
    dateEnd,
    'fecha'
  )
  data.magIgmagData = filterRecordByDateRange(data.magIgmagData, dateStart, dateEnd, 'fecha')
  data.magEntradaProvinciaData = filterRecordByDateRange(
    data.magEntradaProvinciaData,
    dateStart,
    dateEnd,
    'fecha'
  )

  // MAG 新增 5 表日期过滤
  data.magPreciosRucaRows = data.magPreciosRucaRows.filter((r) => {
    const d = String(r.fecha || '')
    if (!d) return true
    if (dateStart && d < dateStart) return false
    if (dateEnd && d > dateEnd) return false
    return true
  })
  data.magAnaliticoPreciosRows = data.magAnaliticoPreciosRows.filter((r) => {
    const d = String(r.fecha || '')
    if (!d) return true
    if (dateStart && d < dateStart) return false
    if (dateEnd && d > dateEnd) return false
    return true
  })
  data.magArrendamientosData = filterRecordByDateRange(
    data.magArrendamientosData,
    dateStart,
    dateEnd,
    'fecha'
  )
  data.magNovillitos401Data = filterRecordByDateRange(
    data.magNovillitos401Data,
    dateStart,
    dateEnd,
    'fecha'
  )

  // P2: mag_resumen_precios 日期过滤
  data.magResumenPreciosRows = data.magResumenPreciosRows.filter((r) => {
    const d = String(r.fecha || '')
    if (!d) return true
    if (dateStart && d < dateStart) return false
    if (dateEnd && d > dateEnd) return false
    return true
  })

  // P3: mag_entrada_consignatario 日期过滤
  data.magEntradaConsignatarioRows = data.magEntradaConsignatarioRows.filter((r) => {
    const d = String(r.fecha || '')
    if (!d) return true
    if (dateStart && d < dateStart) return false
    if (dateEnd && d > dateEnd) return false
    return true
  })

  // P2: ipcva_consumption 日期过滤
  data.ipcvaConsumptionData = filterRecordByDateRange(
    data.ipcvaConsumptionData,
    dateStart,
    dateEnd,
    'Año'
  )

  return data
}

/** 从 price/multi-series 数据构建单系列折线 */
export function buildSingleSeries(
  data: { date: string; value: number }[],
  name: string
): PriceSeries[] {
  if (!data.length) return []
  return [{ name, data, unit: '' }]
}

/**
 * 将含 categoria 列的行数组按品类分组，构建 PriceSeries 数组。
 *
 * 适用场景：mag_precios_ruca、mag_analitico_precios 等
 * 表结构为 {fecha, categoria, precio_promedio, total_cabezas, ...} 的表格。
 *
 * @param rows - 原始行数组（已含 fecha 列）
 * @param valueCol - 要提取的数值列名（如 'precio_promedio', 'total_cabezas')
 * @param labelMap - 品类翻译映射（可选，精确匹配优先）
 * @returns PriceSeries 数组，每个品类一条线
 */
export function buildCategorySeries(
  rows: TableRow[],
  valueCol: string,
  labelMap?: Record<string, string>
): PriceSeries[] {
  const categoryMap = new Map<string, { date: string; value: number }[]>()

  for (const r of rows) {
    const fecha = String(r.fecha || r.date || '')
    const categoria = String(r.categoria || r.categoría || r['categoria_'] || '')
    const val = Number(r[valueCol])
    if (!fecha || !categoria || isNaN(val)) continue

    if (!categoryMap.has(categoria)) {
      categoryMap.set(categoria, [])
    }
    categoryMap.get(categoria)!.push({ date: fecha, value: val })
  }

  return Array.from(categoryMap.entries())
    .map(([name, data]) => ({
      name: labelMap?.[name] || resolveMagCategoryLabel(name),
      data: data.sort((a, b) => a.date.localeCompare(b.date)),
      unit: ''
    }))
    .filter((s) => s.data.length > 0)
}

/**
 * 对 mag_analitico_precios 逐笔交易数据进行日度加权均价聚合。
 *
 * 按 (fecha, categoría) 分组，用 kgs 加权 precio，
 * 返回加权均价 PriceSeries。
 *
 * @param rows - 原始交易明细行
 * @param labelMap - 品类翻译映射（可选）
 * @returns 加权均价 PriceSeries 数组
 */
export function buildWeightedDailyAvgSeries(
  rows: TableRow[],
  labelMap?: Record<string, string>
): PriceSeries[] {
  // key: "fecha|categoria" → {sumPriceKgs, sumKgs}
  const aggMap = new Map<string, { sumPriceKgs: number; sumKgs: number }>()

  for (const r of rows) {
    const fecha = String(r.fecha || '')
    const categoria = String(r.categoria || r.categoría || '')
    const precio = Number(r.precio)
    const kgs = Number(r.kgs)
    if (!fecha || !categoria || isNaN(precio) || isNaN(kgs) || kgs <= 0) continue

    const key = `${fecha}|${categoria}`
    const prev = aggMap.get(key)
    if (prev) {
      prev.sumPriceKgs += precio * kgs
      prev.sumKgs += kgs
    } else {
      aggMap.set(key, { sumPriceKgs: precio * kgs, sumKgs: kgs })
    }
  }

  // 按品类分组
  const categoryMap = new Map<string, { date: string; value: number }[]>()
  for (const [key, agg] of aggMap.entries()) {
    const [fecha, categoria] = key.split('|')
    const weightedAvg = agg.sumKgs > 0 ? agg.sumPriceKgs / agg.sumKgs : NaN
    if (isNaN(weightedAvg)) continue

    if (!categoryMap.has(categoria)) {
      categoryMap.set(categoria, [])
    }
    categoryMap.get(categoria)!.push({ date: fecha, value: Math.round(weightedAvg * 100) / 100 })
  }

  return Array.from(categoryMap.entries())
    .map(([name, data]) => ({
      name: labelMap?.[name] || resolveMagCategoryLabel(name),
      data: data.sort((a, b) => a.date.localeCompare(b.date)),
      unit: 'ARS/kg'
    }))
    .filter((s) => s.data.length > 0)
}

/**
 * 对 mag_analitico_precios 逐笔交易数据进行日度总成交量聚合。
 *
 * 按 (fecha, categoría) 分组，汇总 cabezas，
 * 返回各品类日度总头数 PriceSeries。
 */
export function buildDailyVolumeSeries(
  rows: TableRow[],
  labelMap?: Record<string, string>
): PriceSeries[] {
  const aggMap = new Map<string, number>() // "fecha|categoria" → sumCabezas

  for (const r of rows) {
    const fecha = String(r.fecha || '')
    const categoria = String(r.categoria || r.categoría || '')
    const cabezas = Number(r.cabezas)
    if (!fecha || !categoria || isNaN(cabezas)) continue

    const key = `${fecha}|${categoria}`
    aggMap.set(key, (aggMap.get(key) || 0) + cabezas)
  }

  const categoryMap = new Map<string, { date: string; value: number }[]>()
  for (const [key, sum] of aggMap.entries()) {
    const [fecha, categoria] = key.split('|')
    if (!categoryMap.has(categoria)) {
      categoryMap.set(categoria, [])
    }
    categoryMap.get(categoria)!.push({ date: fecha, value: sum })
  }

  return Array.from(categoryMap.entries())
    .map(([name, data]) => ({
      name: labelMap?.[name] || resolveMagCategoryLabel(name),
      data: data.sort((a, b) => a.date.localeCompare(b.date)),
      unit: '头'
    }))
    .filter((s) => s.data.length > 0)
}

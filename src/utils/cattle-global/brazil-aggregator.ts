/**
 * 巴西专属聚合（BrazilDashboard 用）
 * ===================
 * 从 country-aggregator.ts 拆分而来。
 * 包含 ipeaMonthlySeries / ipeaCategorySeries / parsePtQuarter / parsePtQuarterEnd /
 * buildStateSlaughterSeries / toShareSeries / resampleStack /
 * buildB3ContractGroups / buildB3ContinuousByMonth / aggregateBrazilData
 */

import type { B3ContinuousByMonth } from '@/types/cattle-global'
import type {
  BrazilAggregatedData,
  B3ContractGroup,
  PricePoint,
  PriceSeries,
  OHLCPoint
} from '@/types/cattle-global'
import { tbl, num, sortByDate, normDate } from './helpers'
import { fetchCountryTables, fetchCrossSourceData } from './fetcher'
import { extractSecexVolumeByHs } from './secex-volume-extractor'
import { resolveFaoItemName } from './fao-item-dict'
import { filterByDateRange } from './date-filter'
import {
  getSecexTradeSummary,
  getSecexTradeDetail,
  getSecexTradeByTransport,
  getSecexTradeByCustoms,
  getSecexTradeFreightTrend
} from '@/api/market/cattle-global'

/** 巴西州名缩写 → 中文翻译 */
const BRAZIL_STATE_NAMES_ZH: Record<string, string> = {
  AC: '阿克里',
  AL: '阿拉戈斯',
  AP: '阿马帕',
  AM: '亚马逊',
  BA: '巴伊亚',
  CE: '塞阿拉',
  DF: '联邦区',
  ES: '圣埃斯皮里图',
  GO: '戈亚斯',
  MA: '马拉尼昂',
  MT: '马托格罗索',
  MS: '南马托格罗索',
  MG: '米纳斯吉拉斯',
  PA: '帕拉',
  PB: '帕拉伊巴',
  PR: '巴拉那',
  PE: '伯南布哥',
  PI: '皮奥伊',
  RJ: '里约热内卢',
  RN: '北里奥格兰德',
  RS: '南里奥格兰德',
  RO: '朗多尼亚',
  RR: '罗赖马',
  SC: '圣卡塔琳娜',
  SP: '圣保罗',
  SE: '塞尔希培',
  TO: '托坎廷斯',

  // 葡萄牙语全名映射（数据库中 ibge_slaughter_state.uf 字段的实际值）
  Acre: '阿克里',
  Alagoas: '阿拉戈斯',
  Amapá: '阿马帕',
  Amazonas: '亚马逊',
  Bahia: '巴伊亚',
  Ceará: '塞阿拉',
  'Distrito Federal': '联邦区',
  'Espírito Santo': '圣埃斯皮里图',
  Goiás: '戈亚斯',
  Maranhão: '马拉尼昂',
  'Mato Grosso': '马托格罗索',
  'Mato Grosso do Sul': '南马托格罗索',
  'Minas Gerais': '米纳斯吉拉斯',
  Pará: '帕拉',
  Paraíba: '帕拉伊巴',
  Paraná: '巴拉那',
  Pernambuco: '伯南布哥',
  Piauí: '皮奥伊',
  'Rio de Janeiro': '里约热内卢',
  'Rio Grande do Norte': '北里奥格兰德',
  'Rio Grande do Sul': '南里奥格兰德',
  Rondônia: '朗多尼亚',
  Roraima: '罗赖马',
  'Santa Catarina': '圣卡塔琳娜',
  'São Paulo': '圣保罗',
  Sergipe: '塞尔希培',
  Tocantins: '托坎廷斯'
}

/** CEPEA 指标名称 → 中文翻译 */
const CEPEA_INDICATOR_ZH: Record<string, string> = {
  'Boi Gordo CEPEA/ESALQ': '育肥牛价格（CEPEA/ESALQ）',
  'Boi Gordo SP A Prazo': '育肥牛远期价（圣保罗州）',
  'Bezerro MS Preço': '犊牛价格（南马托格罗索州）',
  'Bezerro MS Peso': '犊牛体重（南马托格罗索州）',
  'Bezerro SP': '犊牛价格（圣保罗州）'
}

/** SECEX HS6 编码 → 中文名称映射 */
const SECEX_HS6_LABELS: Record<string, string> = {
  '010221': '活牛(种用)',
  '010229': '活牛(非种用)',
  '010231': '活水牛(种用)',
  '010239': '活水牛(其他)',
  '010290': '活牛(其他品种)',
  '020110': '鲜冷牛肉(胴体)',
  '020120': '鲜冷牛肉(带骨)',
  '020130': '鲜冷牛肉(去骨)',
  '020210': '冻牛肉(胴体)',
  '020220': '冻牛肉(带骨)',
  '020230': '冻牛肉(去骨)',
  '020610': '鲜冷牛杂碎',
  '020621': '冻牛舌',
  '020622': '冻牛肝',
  '020629': '冻牛杂碎(其他)',
  '160250': '牛肉罐头/制品'
}

/** 取 IPEA 月度表数据（refdate, value）→ PricePoint[]，按日期升序 */
function ipeaMonthlySeries(tables: Record<string, unknown[]>, name: string): PricePoint[] {
  const t = tbl(tables, name)
  if (!t || !t.length) return []
  const out: PricePoint[] = []
  for (const r of t) {
    if (r.value == null) continue
    const d = String(r.refdate || '').slice(0, 10)
    if (!d) continue
    out.push({ date: d, value: num(r.value) })
  }
  return sortByDate(out)
}

/** 取 IPEA 月度表按品类拆分为多条 PriceSeries（共用 x 轴） */
function ipeaCategorySeries(
  tables: Record<string, unknown[]>,
  prefix: string,
  suffixMap: Record<string, string>
): PriceSeries[] {
  const series: PriceSeries[] = []
  for (const [suffix, name] of Object.entries(suffixMap)) {
    const t = ipeaMonthlySeries(tables, `${prefix}${suffix}`)
    if (t.length > 0) series.push({ name, data: t, unit: '', frequency: '日度', source: 'IPEA' })
  }
  return series
}

/** 解析 "1º trimestre 2024" → 2024-Q1 → 2024-03-01（季度末月） */
function parsePtQuarter(s: string): string {
  if (!s) return ''
  const m = String(s).match(/(\d+)[ºo°]?\s*trimestre\s*(\d{4})/i)
  if (!m) return String(s).slice(0, 10)
  const q = parseInt(m[1], 10)
  const y = m[2]
  const month = q * 3
  return normDate(`${y}-${String(month).padStart(2, '0')}`)
}

/** 解析 "1º trimestre 1997" → 季度末（用于按年排序时的截止） */
function _parsePtQuarterEnd(s: string): string {
  if (!s) return ''
  const m = String(s).match(/(\d+)[ºo°]?\s*trimestre\s*(\d{4})/i)
  if (!m) return ''
  const q = parseInt(m[1], 10)
  const y = m[2]
  const month = q * 3
  return normDate(`${y}-${String(month).padStart(2, '0')}-28`)
}

/** 从 ibge_slaughter_monthly 构建全国屠宰总量序列 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function buildNationalSlaughterSeries(raw: any[], variable: string): PriceSeries[] {
  // 仅取季度总计行，避免 2025 Q2 后月度明细/检疫分类行被重复累加

  const filtered = raw.filter(
    (r) =>
      r.variable === variable &&
      r.herd_type === 'Total' &&
      (r.inspection_type === 'Total do trimestre' || r.inspection_type == null)
  )
  if (!filtered.length) return []
  const data: PricePoint[] = []
  for (const r of filtered) {
    const date = parsePtQuarter(r.period)
    if (!date) continue
    data.push({ date, value: Number(r.value) || 0 })
  }
  data.sort((a, b) => a.date.localeCompare(b.date))
  return data.length
    ? [
        {
          name: '巴西',
          data,
          unit: variable === 'Animais abatidos' ? '头' : 'kg',
          frequency: '季度',
          source: 'IBGE'
        }
      ]
    : []
}

/** 从 IBGE 1088 牛生皮收购量行构建序列（period_norm 已是 YYYY-MM 季度末月） */

// prettier-ignore
function buildCattleHidesSeries(raw: any[], variablePortuguese: string): PriceSeries[] { // eslint-disable-line @typescript-eslint/no-explicit-any
  const filtered = raw.filter((r) => r.variable === variablePortuguese)
  if (!filtered.length) return []
  const data: PricePoint[] = []
  for (const r of filtered) {
    const date = normDate(r.period_norm)
    if (!date) continue
    data.push({ date, value: num(r.value) })
  }
  data.sort((a, b) => a.date.localeCompare(b.date))
  return data.length
    ? [
        {
          name: '巴西',
          data,
          unit: 'Unidades',
          frequency: '季度',
          source: 'IBGE'
        }
      ]
    : []
}

/** 从 IBGE slaughter_state 行构建"按州按品类"序列 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function buildStateSlaughterSeries(raw: any[], variavel: string, share: boolean): PriceSeries[] {
  // 过滤目标 variavel + tipo_rebanho='Total' + tipo_inspecao 季度总计（避免月度/检疫分类行重复累加）
  // DB 中旧数据为 'Total'，2025 Q2 后为 'Total do trimestre - Total'，均为正确的季度总计行
  const filtered = raw.filter(
    (r) =>
      r.variavel === variavel &&
      r.tipo_rebanho === 'Total' &&
      (r.tipo_inspecao === 'Total' ||
        r.tipo_inspecao === 'Total do trimestre - Total' ||
        r.tipo_inspecao == null)
  )
  if (!filtered.length) return []
  // 按 (uf, trimestre) 聚合
  const byUf = new Map<string, Map<string, number>>()
  for (const r of filtered) {
    const uf = r.uf || 'Unknown'
    const tri = parsePtQuarter(r.trimestre)
    if (!uf || !tri) continue
    if (!byUf.has(uf)) byUf.set(uf, new Map())
    const m = byUf.get(uf)!
    m.set(tri, (m.get(tri) || 0) + num(r.valor))
  }
  // 转 PriceSeries
  const series: PriceSeries[] = []
  for (const [uf, m] of byUf) {
    const data: PricePoint[] = []
    for (const [date, value] of m) data.push({ date, value })
    if (data.length) {
      series.push({
        name: BRAZIL_STATE_NAMES_ZH[uf] || uf, // 优先用中文名，未匹配则保留原值
        data: sortByDate(data),
        unit: share ? '%' : '',
        frequency: '季度',
        source: 'IBGE'
      })
    }
  }
  return series
}

/** 计算占比（每期总和归一化） */
function toShareSeries(series: PriceSeries[]): PriceSeries[] {
  if (!series.length) return []
  // 收集所有日期
  const dateMap = new Map<string, Map<string, number>>()
  for (const s of series) {
    for (const p of s.data) {
      if (!dateMap.has(p.date)) dateMap.set(p.date, new Map())
      dateMap.get(p.date)!.set(s.name, p.value)
    }
  }
  return series.map((s) => {
    const data = s.data.map((p) => {
      const total = Array.from(dateMap.get(p.date)?.values() || []).reduce((a, b) => a + b, 0)
      return { date: p.date, value: total > 0 ? (p.value / total) * 100 : 0 }
    })
    return { ...s, data, unit: '%' }
  })
}

/** 按半年/年度重采样（叠加） */
function resampleStack(series: PriceSeries[], mode: 'half' | 'year'): PriceSeries[] {
  if (!series.length) return []
  return series.map((s) => {
    const bucket = new Map<string, number>()
    for (const p of s.data) {
      const y = p.date.slice(0, 4)
      const m = parseInt(p.date.slice(5, 7), 10)
      let key: string
      if (mode === 'half') {
        const half = m <= 6 ? 'H1' : 'H2'
        key = `${y}-${half}-01`
      } else {
        key = `${y}-01-01`
      }
      if (mode === 'half') {
        // 半年叠加：H1 取该州上半年 3 季度值之和（粗略近似）
        bucket.set(key, (bucket.get(key) || 0) + p.value)
      } else {
        // 年度：4 季度累加
        bucket.set(key, (bucket.get(key) || 0) + p.value)
      }
    }
    const data = Array.from(bucket.entries()).map(([date, value]) => ({ date, value }))
    return { ...s, data: sortByDate(data) }
  })
}

/** B3 期货：按合约代码分组 OHLC + 成交量 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function buildB3ContractGroups(rows: any[]): { groups: B3ContractGroup[]; all: B3ContractGroup[] } {
  if (!rows.length) return { groups: [], all: [] }
  // 按 symbol 分组
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const bySymbol = new Map<string, any[]>()
  for (const r of rows) {
    const sym = r.symbol
    if (!sym) continue
    if (!bySymbol.has(sym)) bySymbol.set(sym, [])
    bySymbol.get(sym)!.push(r)
  }
  const monthNames = ['F', 'G', 'H', 'J', 'K', 'M', 'N', 'Q', 'U', 'V', 'X', 'Z']
  const groups: B3ContractGroup[] = []
  for (const [sym, rs] of bySymbol) {
    if (!sym.startsWith('BGI')) continue
    const monthChar = sym.charAt(3)
    const monthIdx = monthNames.indexOf(monthChar)
    const isNonStandard = monthIdx < 0
    // 非标准月份码（如 Investing.com BGIc1 连续合约）：仍纳入 groups，但 label 用原始 symbol
    const year2 = isNonStandard ? 0 : parseInt(sym.slice(4), 10)
    const year = 2000 + year2
    const label = isNonStandard ? sym : `${monthIdx + 1}月${year}`
    const ohlc: OHLCPoint[] = []
    const volume: PricePoint[] = []
    const contractPoints: { date: string; symbol: string }[] = []
    const sorted = [...rs].sort((a, b) => String(a.refdate).localeCompare(String(b.refdate)))
    for (const r of sorted) {
      const date = String(r.refdate).slice(0, 10)
      if (r.open != null && r.high != null && r.low != null && r.close != null) {
        ohlc.push({
          date,
          open: num(r.open),
          high: num(r.high),
          low: num(r.low),
          close: num(r.close)
        })
      }
      if (r.volume != null) volume.push({ date, value: num(r.volume) })
      contractPoints.push({ date, symbol: sym })
    }
    groups.push({ monthCode: sym, label, ohlc, volume, contractPoints })
  }
  // 按合约代码排序（BGI 字母序）
  groups.sort((a, b) => a.monthCode.localeCompare(b.monthCode))
  return { groups, all: groups }
}

/**
 * B3 同月连续合约：把同月份代码（F/G/H/...）的所有年份合约拼接为一条跨年 K 线。
 *
 * 设计目的：用户视角的"1月连续合约"= F22 + F23 + F24 + F25 + F26 + F27 6 个合约的拼接，
 * 而不是只看单个 BGIF25 合约（只能看 2025 年的 1 月数据）。
 *
 * 拼接策略：按 refdate 升序串联 ohlc/volume/contractPoints；contractPoints.symbol 保留原合约
 * 代码，tooltip 可显示当前段是哪个合约。
 */
function buildB3ContinuousByMonth(groups: B3ContractGroup[]): B3ContinuousByMonth[] {
  if (!groups.length) return []
  const monthNames = ['F', 'G', 'H', 'J', 'K', 'M', 'N', 'Q', 'U', 'V', 'X', 'Z']
  // 月份代码 → 数组（每个合约一组）
  const byMonth = new Map<string, B3ContractGroup[]>()
  for (const g of groups) {
    if (!g.monthCode.startsWith('BGI')) continue
    const monthChar = g.monthCode.charAt(3)
    if (monthChar === 'I') continue // 防御 BGI + I（非月份）
    if (!byMonth.has(monthChar)) byMonth.set(monthChar, [])
    byMonth.get(monthChar)!.push(g)
  }
  const result: B3ContinuousByMonth[] = []
  for (const monthChar of monthNames) {
    const gs = byMonth.get(monthChar) || []
    if (!gs.length) continue
    // 拼按合约代码升序（BGIF22 < BGIF23 < ...）
    gs.sort((a, b) => a.monthCode.localeCompare(b.monthCode))
    const monthIdx = monthNames.indexOf(monthChar)
    const ohlc: OHLCPoint[] = []
    const volume: PricePoint[] = []
    const contractPoints: { date: string; symbol: string }[] = []
    for (const g of gs) {
      ohlc.push(...g.ohlc)
      volume.push(...g.volume)
      contractPoints.push(...g.contractPoints)
    }
    // 拼接后可能存在 refdate 重复（交割月附近），按日期排序保留首次
    ohlc.sort((a, b) => a.date.localeCompare(b.date))
    volume.sort((a, b) => a.date.localeCompare(b.date))
    contractPoints.sort((a, b) => a.date.localeCompare(b.date))

    result.push({
      monthCode: monthChar,
      label: `${monthIdx + 1}月`,
      monthNum: monthIdx + 1,
      ohlc,
      volume,
      contractPoints
    })
  }
  // 非标准月份码（如 Investing.com BGIc1 连续合约）：直接透传，不参与按月拼接
  for (const g of groups) {
    if (!g.monthCode.startsWith('BGI')) continue
    const monthChar = g.monthCode.charAt(3)
    if (monthChar === 'I' || monthNames.includes(monthChar)) continue // 已处理或非月份
    // prepend 使非标准合约（如 BGIc1 连续合约）排在前面，作为默认选中
    result.unshift({
      monthCode: g.monthCode,
      label: g.label || g.monthCode,
      monthNum: 0, // 标记为非标准月份
      ohlc: [...g.ohlc],
      volume: [...g.volume],
      contractPoints: [...g.contractPoints]
    })
  }
  return result
}

/**
 * B3 近月连续合约（BGImc）：由真实逐月合约（BGI{月码}{yy}）按"最近到期"原则
 * 逐交易日选取主力合约，拼接为一条连续 K 线。
 *
 * 拼接策略：对每个有数据的交易日，选取到期月份最早（maturity 最小）且当日有 OHLC 的
 * 逐月合约作为该日主力；合约换月时自然滚动到下个合约。全部使用真实逐月 OHLC，
 * 不跨合约补值（满足"没有数据就没有"红线，与既往桥接 BGIc1 做法相反）。
 *
 * 该线为 rb3 从 B3 官方行情补回的 12 个逐月合约的近月滚动结果，与 BGIc1（Investing.com
 * 连续合约）并列构成"活牛期货两条线"。
 */
function buildB3ContinuousMonthly(groups: B3ContractGroup[]): B3ContinuousByMonth | null {
  const monthNames = ['F', 'G', 'H', 'J', 'K', 'M', 'N', 'Q', 'U', 'V', 'X', 'Z']
  const monthly = groups.filter(
    (g) => g.monthCode.startsWith('BGI') && /^BGI[FGHJKMNQUVXZ]\d\d$/.test(g.monthCode)
  )
  if (!monthly.length) return null
  // 合约到期月序（用于选最近到期主力）：year*12 + monthIdx
  const matOf = (sym: string): number => {
    const mc = sym.charAt(3)
    const yi = parseInt(sym.slice(4), 10) || 0
    return (2000 + yi) * 12 + monthNames.indexOf(mc)
  }
  // date -> { mat, o, sym }，保留到期最早且有数据的合约
  const byDate = new Map<string, { mat: number; o: OHLCPoint; sym: string }>()
  for (const g of monthly) {
    const mat = matOf(g.monthCode)
    for (const p of g.ohlc) {
      const ex = byDate.get(p.date)
      if (!ex || mat < ex.mat) byDate.set(p.date, { mat, o: p, sym: g.monthCode })
    }
  }
  const ohlc = sortByDate(Array.from(byDate.values()).map((x) => x.o))
  if (!ohlc.length) return null
  return {
    monthCode: 'BGImc',
    label: '月度拼接连续(近月)',
    monthNum: 0,
    ohlc,
    volume: [],
    contractPoints: ohlc.map((p) => ({ date: p.date, symbol: byDate.get(p.date)?.sym || 'BGImc' }))
  }
}

/**
 * 聚合 SECEX 月度贸易数据
 *
 * 从后端 API 获取按 period/hs6/flow 聚合后的数据，
 * 按 HS6 分组生成 PriceSeries[]（出口/进口/合并）。
 *
 * @param dateStart - 可选日期范围起始
 * @param dateEnd - 可选日期范围结束
 * @returns { secexExport, secexImport, secexCombined, secexExportHs8, secexImportHs8, secexCombinedHs8 }
 */
async function aggregateSecexData(
  dateStart?: string | null,
  dateEnd?: string | null
): Promise<{
  secexExport: PriceSeries[]
  secexImport: PriceSeries[]
  secexCombined: PriceSeries[]
  secexExportHs8: PriceSeries[]
  secexImportHs8: PriceSeries[]
  secexCombinedHs8: PriceSeries[]
  /** 净出口（出口-进口），按月聚合为单条 PriceSeries */
  secexNetExport: PriceSeries[]
  secexNetExportHs8: PriceSeries[]
}> {
  try {
    const rows = await getSecexTradeSummary({
      country: 'brazil',
      date_start: dateStart ?? undefined,
      date_end: dateEnd ?? undefined
    })

    if (!rows.length) {
      return {
        secexExport: [],
        secexImport: [],
        secexCombined: [],
        secexExportHs8: [],
        secexImportHs8: [],
        secexCombinedHs8: [],
        secexNetExport: [],
        secexNetExportHs8: []
      }
    }

    // 按 hs6_label + flow 分组
    const exportByHs6 = new Map<string, PricePoint[]>()
    const importByHs6 = new Map<string, PricePoint[]>()

    for (const row of rows) {
      const label = SECEX_HS6_LABELS[row.hs6] || row.hs6
      const point: PricePoint = { date: row.period, value: row.total_usd }

      if (row.flow === 'export') {
        if (!exportByHs6.has(label)) exportByHs6.set(label, [])
        exportByHs6.get(label)!.push(point)
      } else if (row.flow === 'import') {
        if (!importByHs6.has(label)) importByHs6.set(label, [])
        importByHs6.get(label)!.push(point)
      }
    }

    // 生成 PriceSeries（按 hs6 分组）
    const secexExport: PriceSeries[] = []
    for (const [name, data] of exportByHs6) {
      if (data.length > 0) {
        secexExport.push({
          name,
          data: sortByDate(data),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        })
      }
    }

    const secexImport: PriceSeries[] = []
    for (const [name, data] of importByHs6) {
      if (data.length > 0) {
        secexImport.push({
          name,
          data: sortByDate(data),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        })
      }
    }

    // ── HS6 合并数据：同一 HS 编码的出口和进口线放在一起 ──
    const secexCombined: PriceSeries[] = []
    const allHs6Names = new Set([...exportByHs6.keys(), ...importByHs6.keys()])
    for (const name of allHs6Names) {
      const expData = exportByHs6.get(name)
      const impData = importByHs6.get(name)
      if (expData?.length) {
        secexCombined.push({
          name: `${name}-出口`,
          data: sortByDate(expData),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        })
      }
      if (impData?.length) {
        secexCombined.push({
          name: `${name}-进口`,
          data: sortByDate(impData),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        })
      }
    }

    // ── HS8 (NCM 8位编码) 数据聚合 ──
    let secexExportHs8: PriceSeries[] = []
    let secexImportHs8: PriceSeries[] = []
    let secexCombinedHs8: PriceSeries[] = []
    try {
      const detailRes = await getSecexTradeDetail({
        start_date: dateStart ?? undefined,
        end_date: dateEnd ?? undefined,
        page: 1,
        page_size: 100000
      })
      const detailRows = detailRes.data ?? []

      // 按月 + ncm + flow 聚合
      const exportByNcm = new Map<string, Map<string, number>>() // ncm -> month -> usd
      const importByNcm = new Map<string, Map<string, number>>()

      for (const row of detailRows) {
        const month = (row.period || '').slice(0, 7) // YYYY-MM
        if (!month) continue
        const ncm = row.ncm || row.hs6 // ncm 是8位编码
        // NCM 前6位 = HS6，优先查中文映射表；找不到则 fallback 到 NCM 原始编码
        const label = SECEX_HS6_LABELS[ncm.slice(0, 6)] || ncm
        const map = row.flow === 'export' ? exportByNcm : importByNcm
        if (!map.has(label)) map.set(label, new Map())
        map.get(label)!.set(month, (map.get(label)!.get(month) || 0) + (row.value_usd || 0))
      }

      // 转成 PriceSeries[]
      const toPriceSeries = (map: Map<string, Map<string, number>>): PriceSeries[] => {
        const result: PriceSeries[] = []
        for (const [name, monthMap] of map) {
          const data: PricePoint[] = []
          for (const [date, value] of monthMap) {
            data.push({ date, value })
          }
          if (data.length > 0) {
            result.push({
              name,
              data: sortByDate(data),
              unit: 'USD',
              frequency: '月度',
              source: 'SECEX'
            })
          }
        }
        return result
      }

      secexExportHs8 = toPriceSeries(exportByNcm)
      secexImportHs8 = toPriceSeries(importByNcm)

      // ── HS8 合并数据 ──
      // 需要从原始分组 Map 构建合并数据
      const allNcmNames = new Set([...exportByNcm.keys(), ...importByNcm.keys()])
      for (const name of allNcmNames) {
        const expMap = exportByNcm.get(name)
        const impMap = importByNcm.get(name)
        if (expMap?.size) {
          const data: PricePoint[] = []
          for (const [date, value] of expMap) data.push({ date, value })
          secexCombinedHs8.push({
            name: `${name}-出口`,
            data: sortByDate(data),
            unit: 'USD',
            frequency: '月度',
            source: 'SECEX'
          })
        }
        if (impMap?.size) {
          const data: PricePoint[] = []
          for (const [date, value] of impMap) data.push({ date, value })
          secexCombinedHs8.push({
            name: `${name}-进口`,
            data: sortByDate(data),
            unit: 'USD',
            frequency: '月度',
            source: 'SECEX'
          })
        }
      }
    } catch {
      // HS8 数据获取失败时，返回空数组，视图层 fallback 到 HS6
      secexExportHs8 = []
      secexImportHs8 = []
      secexCombinedHs8 = []
    }

    // ── 计算净出口（HS6 和 HS8） ──
    const calcNetExport = (
      exportSeries: PriceSeries[],
      importSeries: PriceSeries[]
    ): PriceSeries[] => {
      // 按月聚合：exp 总和 - imp 总和
      const netByMonth = new Map<string, number>()
      for (const s of exportSeries) {
        for (const p of s.data) {
          netByMonth.set(p.date, (netByMonth.get(p.date) || 0) + p.value)
        }
      }
      for (const s of importSeries) {
        for (const p of s.data) {
          netByMonth.set(p.date, (netByMonth.get(p.date) || 0) - p.value)
        }
      }
      const data: PricePoint[] = []
      for (const [date, value] of netByMonth) data.push({ date, value })
      if (!data.length) return []
      return [
        {
          name: '净出口',
          data: sortByDate(data),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        }
      ]
    }

    const secexNetExport = calcNetExport(secexExport, secexImport)
    const secexNetExportHs8 = calcNetExport(secexExportHs8, secexImportHs8)

    return {
      secexExport,
      secexImport,
      secexCombined,
      secexExportHs8,
      secexImportHs8,
      secexCombinedHs8,
      secexNetExport,
      secexNetExportHs8
    }
  } catch {
    return {
      secexExport: [],
      secexImport: [],
      secexCombined: [],
      secexExportHs8: [],
      secexImportHs8: [],
      secexCombinedHs8: [],
      secexNetExport: [],
      secexNetExportHs8: []
    }
  }
}

/**
 * 聚合 SECEX 运输方式/海关口岸/运费趋势数据
 *
 * 调用 3 个新增 API，返回适合堆积折线图的 PriceSeries[]。
 *
 * @param dateStart - 可选日期范围起始
 * @param dateEnd - 可选日期范围结束
 * @returns { secexTransportByFlow, secexCustomsTop, secexFreightTrend }
 */
async function aggregateSecexTransportCustomsFreight(
  dateStart?: string | null,
  dateEnd?: string | null
): Promise<{
  secexTransportByFlow: PriceSeries[]
  secexCustomsTop: PriceSeries[]
  secexFreightTrend: PriceSeries[]
}> {
  const empty = {
    secexTransportByFlow: [] as PriceSeries[],
    secexCustomsTop: [] as PriceSeries[],
    secexFreightTrend: [] as PriceSeries[]
  }

  try {
    const [transportRows, customsRows, freightRows] = await Promise.all([
      getSecexTradeByTransport({
        country: 'brazil',
        date_start: dateStart ?? undefined,
        date_end: dateEnd ?? undefined
      }),
      getSecexTradeByCustoms({
        country: 'brazil',
        date_start: dateStart ?? undefined,
        date_end: dateEnd ?? undefined
      }),
      getSecexTradeFreightTrend({
        country: 'brazil',
        date_start: dateStart ?? undefined,
        date_end: dateEnd ?? undefined
      })
    ])

    // ── 运输方式×流向 → PriceSeries[] ──
    const TRANSPORT_MAP: Record<string, string> = {
      MARITIMA: '海运',
      RODOVIARIA: '公路',
      AEREA: '空运',
      FERROVIARIA: '铁路',
      'CONDUTO/REDE DE TRANSMISSAO': '管道',
      DUTOS: '管道',
      'EM MAOS': '随身携带',
      LACUSTRE: '湖运',
      'MEIOS PROPRIOS': '自有运输',
      'POR REBOQUE': '拖运',
      'VIA NAO DECLARADA': '未申报'
    }
    const transportByFlow = new Map<string, PricePoint[]>()
    for (const row of transportRows) {
      const transportZh = TRANSPORT_MAP[row.transport] || row.transport
      const key = `${transportZh}-${row.flow}` // e.g. "海运-出口"
      if (!transportByFlow.has(key)) transportByFlow.set(key, [])
      transportByFlow.get(key)!.push({ date: row.period, value: row.total_usd })
    }
    const secexTransportByFlow: PriceSeries[] = []
    for (const [name, data] of transportByFlow) {
      if (data.length > 0) {
        secexTransportByFlow.push({
          name,
          data: sortByDate(data),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        })
      }
    }

    // ── 海关口岸 Top 10 + Other → PriceSeries[] ──
    /** 巴西主要海关口岸英文/葡语名 → 中文映射 */
    const CUSTOMS_NAME_MAP: Record<string, string> = {
      'PORTO DE SANTOS': '桑托斯港',
      ITAJAI: '伊塔雅伊港',
      'PORTO DE PARANAGUA': '巴拉那瓜港',
      'PORTO DE RIO GRANDE': '里奥格兰德港',
      'PORTO DE SALVADOR': '萨尔瓦多港',
      'PORTO DE VITORIA': '维多利亚港',
      'PORTO DE SAO FRANCISCO DO SUL': '南圣弗朗西斯科港',
      'PORTO DE RIO DE JANEIRO': '里约热内卢港',
      'PORTO DE MANAUS': '马瑙斯港',
      'PORTO DE PECEM': '佩森港',
      'PORTO DE SUAPE': '苏阿佩港',
      'PORTO DE ITAPOA': '伊塔波阿港',
      'PORTO DE IMBITUBA': '因比图巴港',
      'PORTO DE FORTALEZA': '福塔莱萨港',
      'PORTO DE BELEM': '贝伦港',
      'AEROPORTO INTERNACIONAL DE VIRACOPOS': '维拉科波斯国际机场',
      'AEROPORTO INTERNACIONAL DE GUARULHOS': '瓜鲁柳斯国际机场',
      'PORTO DE SANTAREM': '圣塔伦港',
      'PORTO DE VILA DO CONDE': '维拉杜孔德港',
      'PORTO DE ARATU': '阿拉图港',
      'SAO SEBASTIAO': '圣塞巴斯蒂昂港',
      'ALF - FOZ DO IGUAÇU': '伊瓜苏海关',
      'ALF - DIONÍSIO CERQUEIRA': '迪奥尼西奥塞凯拉海关',
      'IRF - SÃO BORJA': '圣博尔哈海关',
      'ALF - BELÉM': '贝伦海关'
    }
    const customsByOffice = new Map<string, PricePoint[]>()
    for (const row of customsRows) {
      const rawName = row.customs_office || 'Unknown'
      let name: string
      if (rawName === 'Other') {
        name = '其他'
      } else {
        const cleaned = rawName.replace(/^\d+\s*-\s*/, '')
        name = CUSTOMS_NAME_MAP[cleaned] || cleaned
      }
      if (!customsByOffice.has(name)) customsByOffice.set(name, [])
      customsByOffice.get(name)!.push({ date: row.period, value: row.total_usd })
    }
    const secexCustomsTop: PriceSeries[] = []
    for (const [name, data] of customsByOffice) {
      if (data.length > 0) {
        secexCustomsTop.push({
          name,
          data: sortByDate(data),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        })
      }
    }

    // ── 运费 & 保险费趋势 → PriceSeries[] ──
    const secexFreightTrend: PriceSeries[] = []
    const freightData: PricePoint[] = []
    const insuranceData: PricePoint[] = []
    for (const row of freightRows) {
      freightData.push({ date: row.period, value: row.total_freight_usd })
      insuranceData.push({ date: row.period, value: row.total_insurance_usd })
    }
    if (freightData.length > 0) {
      secexFreightTrend.push({
        name: '运费(Freight)',
        data: sortByDate(freightData),
        unit: 'USD',
        frequency: '月度',
        source: 'SECEX'
      })
    }
    if (insuranceData.length > 0) {
      secexFreightTrend.push({
        name: '保险费(Insurance)',
        data: sortByDate(insuranceData),
        unit: 'USD',
        frequency: '月度',
        source: 'SECEX'
      })
    }

    return { secexTransportByFlow, secexCustomsTop, secexFreightTrend }
  } catch {
    return empty
  }
}

/**
 * 加载巴西 Dashboard 所需的全部数据
 *
 * 数据来源：
 *   - 本国 DB（cattle_brazil）：cepea_precos / b3_bgi_futures / ipea_* / ibge_slaughter_*
 *   - 跨国 DB（cattle_fao / cattle_comtrade）
 */
export async function aggregateBrazilData(
  dateStart?: string | null,
  dateEnd?: string | null
): Promise<BrazilAggregatedData> {
  const warnings: string[] = []

  // ── 1. 拉取巴西本国全部表 ──
  const dateRange = dateStart && dateEnd ? { start: dateStart, end: dateEnd } : undefined
  const { data: brTables, warnings: brWarnings } = await fetchCountryTables('brazil', dateRange)
  warnings.push(...brWarnings)

  // ── 2. 拉取跨国源（FAO + Comtrade）──
  const { data: crossData, errors: crossErrors } = await fetchCrossSourceData('brazil')
  warnings.push(...crossErrors)
  const allTables: Record<string, unknown[]> = { ...brTables, ...crossData }

  // ── 3. FAO Brazil 牛肉价格（USD/tonne + PPI）──
  // 接受的 item 列表：主项 + (biological) 子项 + Raw milk of cattle
  // (biological) 是 FAO 的子分类扩展，覆盖更晚的年份（2011-2016）；
  // Raw milk of cattle 反映奶业价格，可作为辅助参考线。
  const FAO_USD_ITEMS = [
    'Meat of cattle with the bone, fresh or chilled',
    'Meat of cattle with the bone, fresh or chilled (biological)',
    'Raw milk of cattle'
  ] as const
  const faoRaw = tbl(allTables, 'cattle_fao__fao_prices') || []
  const faoBrazilBeef = faoRaw.filter(
    (r) => r.area === 'Brazil' && FAO_USD_ITEMS.includes(r.item as (typeof FAO_USD_ITEMS)[number])
  )
  const faoPriceUsd: PriceSeries[] = []
  const faoPricePpi: PriceSeries[] = []
  // 按 item 拆分（一个 item 一条 series）
  const usdByItem = new Map<string, { date: string; value: number }[]>()
  const ppiByItem = new Map<string, { date: string; value: number }[]>()
  for (const r of faoBrazilBeef) {
    const y = String(r.year || '')
    if (!y) continue
    const date = normDate(y)
    const v = num(r.value)
    if (r.element === 'Producer Price (USD/tonne)') {
      if (!usdByItem.has(r.item)) usdByItem.set(r.item, [])
      usdByItem.get(r.item)!.push({ date, value: v })
    } else if (r.element === 'Producer Price Index (2014-2016 = 100)') {
      if (!ppiByItem.has(r.item)) ppiByItem.set(r.item, [])
      ppiByItem.get(r.item)!.push({ date, value: v })
    }
  }
  // 系列名称：统一从 fao-item-dict 解析（字典里没收录的 key 会被 resolveFaoItemName 原样回退）
  // USD/tonne 多条 series
  for (const [item, data] of usdByItem) {
    if (data.length > 1)
      faoPriceUsd.push({
        name: resolveFaoItemName(item),
        data: sortByDate(data),
        unit: '',
        frequency: '年度',
        source: 'FAO'
      })
  }
  // PPI 多条 series
  for (const [item, data] of ppiByItem) {
    if (data.length > 1)
      faoPricePpi.push({
        name: resolveFaoItemName(item),
        data: sortByDate(data),
        unit: '指数',
        frequency: '年度',
        source: 'FAO'
      })
  }

  // ── 3.5 FAO 饲料原料价格（玉米/大豆/小麦/大麦/燕麦/高粱）──
  const FORAGE_ITEMS = ['Maize (corn)', 'Soya beans', 'Wheat', 'Barley', 'Oats', 'Sorghum']
  const faoBrazilForage = faoRaw.filter(
    (r) => r.area === 'Brazil' && FORAGE_ITEMS.includes(r.item as string)
  )
  const foragePriceUsd: PriceSeries[] = []
  const foragePricePpi: PriceSeries[] = []
  const forageUsdByItem = new Map<string, { date: string; value: number }[]>()
  const foragePpiByItem = new Map<string, { date: string; value: number }[]>()
  for (const r of faoBrazilForage) {
    const y = String(r.year || '')
    if (!y) continue
    const date = normDate(y)
    const v = num(r.value)
    if (r.element === 'Producer Price (USD/tonne)') {
      if (!forageUsdByItem.has(r.item)) forageUsdByItem.set(r.item, [])
      forageUsdByItem.get(r.item)!.push({ date, value: v })
    } else if (r.element === 'Producer Price Index (2014-2016 = 100)') {
      if (!foragePpiByItem.has(r.item)) foragePpiByItem.set(r.item, [])
      foragePpiByItem.get(r.item)!.push({ date, value: v })
    }
  }
  for (const [item, data] of forageUsdByItem) {
    if (data.length > 0) {
      foragePriceUsd.push({
        name: resolveFaoItemName(item),
        data: sortByDate(data),
        unit: 'USD/tonne',
        frequency: '年度',
        source: 'FAO'
      })
    }
  }
  for (const [item, data] of foragePpiByItem) {
    if (data.length > 0) {
      foragePricePpi.push({
        name: resolveFaoItemName(item),
        data: sortByDate(data),
        unit: '指数',
        frequency: '年度',
        source: 'FAO'
      })
    }
  }

  // ── 4. Comtrade 巴西进出口（按品类）──
  // 使用 reporter_code=76 过滤巴西（更可靠：不受 reporter_name 翻译影响）
  const ctRaw = tbl(allTables, 'cattle_comtrade__comtrade_trade') || []
  const ctBrazil = ctRaw.filter((r) => Number(r.reporter_code) === 76)
  // 按 (year, flow::hs_name) 聚合 — flow 用于分组，但 series name 只用品类名
  const ctByCatYear = new Map<string, { date: string; categories: Record<string, number> }>()
  for (const r of ctBrazil) {
    const y = num(r.year)
    const cat = r.hs_name || '其他'
    const key = String(y)
    if (!ctByCatYear.has(key)) ctByCatYear.set(key, { date: normDate(key), categories: {} })
    const flow = r.flow === 'X' ? 'export' : r.flow === 'M' ? 'import' : 'other'
    const ck = `${flow}::${cat}` // 内部 key 带 flow 前缀避免同名覆盖
    ctByCatYear.get(key)!.categories[ck] =
      (ctByCatYear.get(key)!.categories[ck] || 0) + num(r.value_usd)
  }
  // 转 PriceSeries（多类别）— 按品类名聚合（不区分出口/进口流向，合并金额）
  const ctByCategory = new Map<string, { name: string; data: { date: string; value: number }[] }>()
  for (const entry of ctByCatYear.values()) {
    // 先按品类名把出口+进口求和，使每个 (年份, 品类) 仅产生一条数据点
    const yearSumByCat = new Map<string, number>()
    for (const [ck, val] of Object.entries(entry.categories)) {
      const cat = ck.split('::')[1] // 去掉 flow 前缀，按品类名合并出口+进口
      yearSumByCat.set(cat, (yearSumByCat.get(cat) || 0) + val)
    }
    for (const [cat, sum] of yearSumByCat) {
      if (!ctByCategory.has(cat)) ctByCategory.set(cat, { name: cat, data: [] })
      ctByCategory.get(cat)!.data.push({ date: entry.date, value: sum })
    }
  }
  const comtradeBeefCategory: PriceSeries[] = []
  for (const [, item] of ctByCategory) {
    if (item.data.length < 2) continue
    comtradeBeefCategory.push({
      name: item.name, // 只用品类名，合并出口+进口，不标 出口/进口
      data: sortByDate(item.data),
      unit: 'USD',
      frequency: '年度',
      source: 'UN Comtrade'
    })
  }
  let comtradeDataNote: string | null = null
  if (!comtradeBeefCategory.length) {
    comtradeDataNote =
      '巴西 Comtrade 品类数据缺失（仅 2000-2004 或为空），"巴西牛肉相关品类进出口金额"图暂无可显示数据。需后端重跑 Comtrade 爬虫补全 2005+ 年份。'
    warnings.push(comtradeDataNote)
  }
  // 净出口
  const comtradeBeefNetTrade: PriceSeries[] = []
  const netByDate = new Map<string, { exp: number; imp: number }>()
  for (const r of ctBrazil) {
    const y = num(r.year)
    if (!netByDate.has(String(y))) netByDate.set(String(y), { exp: 0, imp: 0 })
    const slot = netByDate.get(String(y))!
    if (r.flow === 'X') slot.exp += num(r.value_usd)
    else if (r.flow === 'M') slot.imp += num(r.value_usd)
  }
  const netData: PricePoint[] = []
  for (const [y, v] of netByDate) netData.push({ date: normDate(y), value: v.exp - v.imp })
  if (netData.length)
    comtradeBeefNetTrade.push({
      name: '净出口',
      data: sortByDate(netData),
      unit: 'USD',
      frequency: '年度',
      source: 'UN Comtrade'
    })

  // ── 5. IBGE slaughter_state ──
  const ibgeStateRaw = tbl(allTables, 'ibge_slaughter_state') || []
  // 全国 slaughter state 数据
  const stateSlaughterQuantity = buildStateSlaughterSeries(ibgeStateRaw, 'Animais abatidos', false)
  const stateSlaughterQuantityShare = toShareSeries(stateSlaughterQuantity)
  const stateSlaughterWeight = buildStateSlaughterSeries(
    ibgeStateRaw,
    'Peso total das carcaças',
    false
  )
  const stateSlaughterWeightShare = toShareSeries(stateSlaughterWeight)
  const stateSlaughterUnits = buildStateSlaughterSeries(
    ibgeStateRaw,
    'Número de informantes',
    false
  )
  const stateSlaughterUnitsShare = toShareSeries(stateSlaughterUnits)
  // 半年/年度重采样
  const stateSlaughterQuantityHalfYear = resampleStack(stateSlaughterQuantity, 'half')
  const stateSlaughterQuantityHalfYearShare = toShareSeries(stateSlaughterQuantityHalfYear)
  const stateSlaughterQuantityYear = resampleStack(stateSlaughterQuantity, 'year')
  const stateSlaughterQuantityYearShare = toShareSeries(stateSlaughterQuantityYear)
  const stateSlaughterWeightHalfYear = resampleStack(stateSlaughterWeight, 'half')
  const stateSlaughterWeightHalfYearShare = toShareSeries(stateSlaughterWeightHalfYear)
  const stateSlaughterWeightYear = resampleStack(stateSlaughterWeight, 'year')
  const stateSlaughterWeightYearShare = toShareSeries(stateSlaughterWeightYear)
  const stateSlaughterUnitsHalfYear = resampleStack(stateSlaughterUnits, 'half')
  const stateSlaughterUnitsHalfYearShare = toShareSeries(stateSlaughterUnitsHalfYear)
  const stateSlaughterUnitsYear = resampleStack(stateSlaughterUnits, 'year')
  const stateSlaughterUnitsYearShare = toShareSeries(stateSlaughterUnitsYear)

  // ── 5b. IBGE slaughter_monthly（全国汇总）──
  const ibgeMonthlyRaw = tbl(allTables, 'ibge_slaughter_monthly') || []
  const nationalSlaughterQuantity = buildNationalSlaughterSeries(ibgeMonthlyRaw, 'Animais abatidos')
  const nationalSlaughterWeight = buildNationalSlaughterSeries(
    ibgeMonthlyRaw,
    'Peso total das carcaças'
  )

  // ── 5c. IBGE 1088 牛生皮收购量（全国，季度）──
  const ibgeHidesRaw = tbl(allTables, 'ibge_cattle_hides') || []
  const cattleHides = buildCattleHidesSeries(
    ibgeHidesRaw,
    'Quantidade de couro cru inteiro de bovino adquirido para curtimento'
  )
  const cattleHidesInformants = buildCattleHidesSeries(ibgeHidesRaw, 'Número de informantes')

  // ── 6. IPEA 分品类屠宰量 + 重量（4 类）──
  const quantitySuffixes: Record<string, string> = {
    abqubo12: '阉牛（Bois）',
    abqubv12: '公牛（Novilhos）',
    abquva12: '母牛（Vacas）',
    abquno12: '母犊（Novilhas）'
  }
  const weightSuffixes: Record<string, string> = {
    abpebo12: '阉牛（Bois）',
    abpebv12: '公牛（Novilhos）',
    abpeva12: '母牛（Vacas）',
    abpeno12: '母犊（Novilhas）'
  }
  const categoryQuantity = ipeaCategorySeries(allTables, 'ipea_abate12_', quantitySuffixes)
  const categoryWeight = ipeaCategorySeries(allTables, 'ipea_abate12_', weightSuffixes)
  // 各品类屠宰均重 = 重量(千吨) / 数量(千头) * 1000 = kg/头
  const categoryAvgWeight: PriceSeries[] = []
  for (const qs of categoryQuantity) {
    const ws = categoryWeight.find((w) => w.name === qs.name)
    if (!ws) continue
    const qMap = new Map(qs.data.map((p) => [p.date, p.value]))
    const avgData: PricePoint[] = []
    for (const wp of ws.data) {
      const qv = qMap.get(wp.date)
      if (qv && qv > 0) avgData.push({ date: wp.date, value: (wp.value * 1000) / (qv * 1000) })
    }
    if (avgData.length)
      categoryAvgWeight.push({
        name: qs.name,
        data: sortByDate(avgData),
        unit: 'kg/头',
        frequency: '日度',
        source: 'IPEA'
      })
  }

  // ── 7. CEPEA / IPEA 双轴数据 ──
  // 本国表 fetchCountryTables 已拉全表（不分页），in-memory 中 indicator 分布不影响；
  // cepeaBoiRaw 仅取 Boi Gordo CEPEA/ESALQ（7201 行 BRL/USD 双值）。
  const cepeaRaw = tbl(allTables, 'cepea_precos') || []
  const cepeaBoi = tbl(allTables, 'cepea_precos', {
    column: 'indicador',
    value: 'Boi Gordo CEPEA/ESALQ'
  })
  const cepeaBrlData: PricePoint[] = []
  const cepeaUsdData: PricePoint[] = []
  for (const r of cepeaBoi) {
    const d = normDate(r.data)
    if (!d) continue
    if (r.brl_arroba != null) cepeaBrlData.push({ date: d, value: num(r.brl_arroba) })
    if (r.usd_arroba != null) cepeaUsdData.push({ date: d, value: num(r.usd_arroba) })
  }
  // IPEA 牛肉批发价指数（月度）
  const ipeaBeef = ipeaMonthlySeries(allTables, 'ipea_ifs12_beefb12')
  const cepeaIpeaDual = {
    cepea: sortByDate(cepeaBrlData),
    ipea: ipeaBeef
  }

  // CEPEA 多价格（BRL/USD）按 indicador 分组
  const cepeaMultiPriceBrl: PriceSeries[] = []
  const cepeaMultiPriceUsd: PriceSeries[] = []
  const cepeaBezerroPeso: PricePoint[] = []
  const brlByInd = new Map<string, PricePoint[]>()
  const usdByInd = new Map<string, PricePoint[]>()
  for (const r of cepeaRaw) {
    const ind = r.indicador || 'Unknown'
    const d = normDate(r.data)
    if (!d) continue
    if (r.brl_arroba != null) {
      if (!brlByInd.has(ind)) brlByInd.set(ind, [])
      brlByInd.get(ind)!.push({ date: d, value: num(r.brl_arroba) })
    }
    if (r.usd_arroba != null) {
      if (!usdByInd.has(ind)) usdByInd.set(ind, [])
      usdByInd.get(ind)!.push({ date: d, value: num(r.usd_arroba) })
    }
    if (ind === 'Bezerro MS Peso' && r.peso_kg != null) {
      cepeaBezerroPeso.push({ date: d, value: num(r.peso_kg) })
    }
  }
  // 向前填充：将值为0的数据点替换为前一个非零值，避免远期价等数据骤降骤升
  const forwardFillZeros = (points: PricePoint[]): PricePoint[] => {
    let lastNonZero: number | null = null
    return points.map((p) => {
      if (p.value === 0 && lastNonZero != null) {
        return { ...p, value: lastNonZero }
      }
      if (p.value !== 0) lastNonZero = p.value
      return p
    })
  }

  for (const [name, data] of brlByInd) {
    if (data.length > 30)
      cepeaMultiPriceBrl.push({
        name: CEPEA_INDICATOR_ZH[name] || name,
        data: forwardFillZeros(sortByDate(data)),
        unit: 'BRL/arroba',
        frequency: '日度',
        source: 'CEPEA'
      })
  }
  for (const [name, data] of usdByInd) {
    if (data.length > 30)
      cepeaMultiPriceUsd.push({
        name: CEPEA_INDICATOR_ZH[name] || name,
        data: forwardFillZeros(sortByDate(data)),
        unit: 'USD/arroba',
        frequency: '日度',
        source: 'CEPEA'
      })
  }

  // ── 7a. CEPEA 饲料谷物价格（玉米/大豆，巴西 S1 饲料段专用）──
  // 仅取 Milho / Soja Paranaguá / Soja Paraná 三个饲料指标，单独成系列，
  // 避免与 cepeaMultiPrice*（含牛/猪/鸡价格）混在同一张图。
  const CEPEA_FEED_INDICATORS_ZH: Record<string, string> = {
    'Milho CEPEA/ESALQ': '玉米（CEPEA/ESALQ）',
    'Soja Paranaguá CEPEA/ESALQ': '大豆（巴拉那瓜港）',
    'Soja Paraná CEPEA/ESALQ': '大豆（巴拉那州）'
  }
  const cepeaFeedBrl: PriceSeries[] = []
  const cepeaFeedUsd: PriceSeries[] = []
  for (const [name, data] of brlByInd) {
    if (name in CEPEA_FEED_INDICATORS_ZH && data.length > 30) {
      cepeaFeedBrl.push({
        name: CEPEA_FEED_INDICATORS_ZH[name],
        data: forwardFillZeros(sortByDate(data)),
        unit: 'BRL/arroba',
        frequency: '日度',
        source: 'CEPEA'
      })
    }
  }
  for (const [name, data] of usdByInd) {
    if (name in CEPEA_FEED_INDICATORS_ZH && data.length > 30) {
      cepeaFeedUsd.push({
        name: CEPEA_FEED_INDICATORS_ZH[name],
        data: forwardFillZeros(sortByDate(data)),
        unit: 'USD/arroba',
        frequency: '日度',
        source: 'CEPEA'
      })
    }
  }

  // ── 8. IPEA 牛肉/活牛价比 ──
  const ratioData = ipeaMonthlySeries(allTables, 'ipea_deral12_prbgo12')
  const beefCattleRatio: PriceSeries[] = ratioData.length
    ? [
        {
          name: 'IPEA 牛肉/活牛价比（PR 州）',
          data: ratioData,
          unit: '指数',
          frequency: '月度',
          source: 'IPEA / DERAL'
        }
      ]
    : []

  // ── 9. B3 期货 ──
  const b3Raw = tbl(allTables, 'b3_bgi_futures') || []
  const { groups: b3ContractGroups } = buildB3ContractGroups(b3Raw)
  // 旧主力合约（取第一个合约）
  const b3Futures: OHLCPoint[] = b3ContractGroups[0]?.ohlc || []
  // 同月连续合约（按月份代码聚合同月所有年份合约，拼接为一条跨年 K 线）
  const b3ContinuousByMonth = buildB3ContinuousByMonth(b3ContractGroups)
  // 近月连续合约 BGImc（由真实逐月合约近月滚动拼接；与 BGIc1 并列构成两条线）
  const bgimc = buildB3ContinuousMonthly(b3ContractGroups)
  if (bgimc) b3ContinuousByMonth.push(bgimc)

  // ── 10. SECEX 月度贸易数据 ──
  const secexPromise = aggregateSecexData(dateStart, dateEnd)
  const secexExtraPromise = aggregateSecexTransportCustomsFreight(dateStart, dateEnd)
  const [
    {
      secexExport,
      secexImport,
      secexCombined,
      secexExportHs8,
      secexImportHs8,
      secexCombinedHs8,
      secexNetExport,
      secexNetExportHs8
    },
    { secexTransportByFlow, secexCustomsTop, secexFreightTrend }
  ] = await Promise.all([secexPromise, secexExtraPromise])

  // ── GAP1：巴西牛肉出口量（吨，按 HS 编码）内存抽取（secex_trade 全量在 allTables 中）──
  const secexVolume = extractSecexVolumeByHs(allTables, dateStart, dateEnd)

  return {
    warnings,
    faoPriceUsd: faoPriceUsd.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    faoPricePpi: faoPricePpi.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    foragePriceUsd: foragePriceUsd.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    foragePricePpi: foragePricePpi.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cepeaFeedBrl: cepeaFeedBrl.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cepeaFeedUsd: cepeaFeedUsd.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    comtradeBeefCategory: comtradeBeefCategory.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    comtradeBeefNetTrade: comtradeBeefNetTrade.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    comtradeDataNote,
    secexExport,
    secexImport,
    secexNetExport,
    secexExportHs8,
    secexImportHs8,
    secexNetExportHs8,
    secexCombined,
    secexCombinedHs8,
    secexTransportByFlow,
    secexCustomsTop,
    secexFreightTrend,
    // ── GAP1：巴西牛肉出口量（吨，按 HS 编码）──
    secexVolumeByHs: secexVolume.hs6,
    secexVolumeByHs8: secexVolume.hs8,
    stateSlaughterQuantity: stateSlaughterQuantity.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterQuantityShare: stateSlaughterQuantityShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterQuantityHalfYear: stateSlaughterQuantityHalfYear.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterQuantityHalfYearShare: stateSlaughterQuantityHalfYearShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterQuantityYear: stateSlaughterQuantityYear.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterQuantityYearShare: stateSlaughterQuantityYearShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterWeight: stateSlaughterWeight.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterWeightShare: stateSlaughterWeightShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterWeightHalfYear: stateSlaughterWeightHalfYear.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterWeightHalfYearShare: stateSlaughterWeightHalfYearShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterWeightYear: stateSlaughterWeightYear.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterWeightYearShare: stateSlaughterWeightYearShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterUnits: stateSlaughterUnits.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterUnitsShare: stateSlaughterUnitsShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterUnitsHalfYear: stateSlaughterUnitsHalfYear.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterUnitsHalfYearShare: stateSlaughterUnitsHalfYearShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterUnitsYear: stateSlaughterUnitsYear.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterUnitsYearShare: stateSlaughterUnitsYearShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    categoryQuantity: categoryQuantity.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    categoryWeight: categoryWeight.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    categoryAvgWeight: categoryAvgWeight.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cepeaIpeaDual: {
      cepea: filterByDateRange(cepeaIpeaDual.cepea, dateStart, dateEnd, 'date'),
      ipea: filterByDateRange(cepeaIpeaDual.ipea, dateStart, dateEnd, 'date')
    },
    cepeaMultiPriceBrl: cepeaMultiPriceBrl.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cepeaMultiPriceUsd: cepeaMultiPriceUsd.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cepeaBezerroPeso: filterByDateRange(sortByDate(cepeaBezerroPeso), dateStart, dateEnd, 'date'),
    cepeaBoiGordo: [
      {
        name: '育肥牛现货（CEPEA/ESALQ）',
        data: filterByDateRange(sortByDate(cepeaBrlData), dateStart, dateEnd, 'date'),
        unit: 'BRL/arroba',
        frequency: '日度'
      }
    ],
    beefCattleRatio: beefCattleRatio.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    b3Futures: filterByDateRange(b3Futures, dateStart, dateEnd, 'date'),
    b3ContractGroups: b3ContractGroups.map((g) => ({
      ...g,
      ohlc: filterByDateRange(g.ohlc, dateStart, dateEnd, 'date'),
      volume: filterByDateRange(g.volume, dateStart, dateEnd, 'date'),
      contractPoints: filterByDateRange(g.contractPoints, dateStart, dateEnd, 'date')
    })),
    b3ContinuousByMonth: b3ContinuousByMonth.map((c) => ({
      ...c,
      ohlc: filterByDateRange(c.ohlc, dateStart, dateEnd, 'date'),
      volume: filterByDateRange(c.volume, dateStart, dateEnd, 'date'),
      contractPoints: filterByDateRange(c.contractPoints, dateStart, dateEnd, 'date')
    })),
    b3AvailableMonths: b3ContractGroups.map((g) => ({
      ...g,
      ohlc: filterByDateRange(g.ohlc, dateStart, dateEnd, 'date'),
      volume: filterByDateRange(g.volume, dateStart, dateEnd, 'date'),
      contractPoints: filterByDateRange(g.contractPoints, dateStart, dateEnd, 'date')
    })),
    nationalSlaughterQuantity: nationalSlaughterQuantity.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    nationalSlaughterWeight: nationalSlaughterWeight.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cattleHides: cattleHides.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cattleHidesInformants: cattleHidesInformants.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    }))
  }
}

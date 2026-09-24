/**
 * 贸易类抽取：贸易流、伙伴国、净贸易、HS 编码、按维度聚合贸易。
 *
 * 从 extractors-core.ts 拆分而来（该文件 2195 行，超出 1000 行门禁上限）。
 * 依赖方向单向：本模块只依赖 `../helpers` 与类型定义，不再回头依赖聚合层。
 */

import type {
  CountryId,
  PricePoint,
  PriceSeries,
  ProductionStackItem,
  TradeFlowItem,
  TradePartnerItem,
  NetTradeItem
} from '@/types/cattle-global'

import { tblR, num, sortByDate, normDate } from '../helpers'

import type { TradeDimension, TradeByDimensionSeries } from '@/types/cattle-global/country'
import { PER_COUNTRY_TRADE_META } from '../trade-dimension-meta'

export function extractTradeFlow(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): TradeFlowItem[] {
  const comtrade = tblR(tables, 'cattle_comtrade__comtrade_trade')

  // Japan 回退：comtrade 无数据时使用 japan_imports（月度进口，quantity_kg → 吨）
  if (!comtrade.length && countryId === 'japan') {
    const imports = tblR(tables, 'japan_imports')
    if (!imports.length) return []

    const byDate: Record<
      string,
      { importVolume: number; exportVolume: number; importValue: number; exportValue: number }
    > = {}
    for (const r of imports) {
      const d = normDate(String((r.date as string) || '').slice(0, 7))
      if (!d) continue
      if (!byDate[d])
        byDate[d] = { importVolume: 0, exportVolume: 0, importValue: 0, exportValue: 0 }
      byDate[d].importVolume += num(r.quantity_kg) / 1000 // kg → 吨
      byDate[d].importValue += num(r.value_jpy)
    }

    return Object.entries(byDate)
      .map(([date, v]) => ({ date, ...v }))
      .sort((a, b) => a.date.localeCompare(b.date))
  }

  if (!comtrade.length) return []

  const byYear: Record<
    number,
    { exportValue: number; importValue: number; exportVolume: number; importVolume: number }
  > = {}

  for (const r of comtrade) {
    const year = num(r.year)
    if (!byYear[year])
      byYear[year] = { exportValue: 0, importValue: 0, exportVolume: 0, importVolume: 0 }
    if (r.flow === 'X') {
      byYear[year].exportValue += num(r.value_usd)
      byYear[year].exportVolume += num(r.qty_kg)
    } else if (r.flow === 'M') {
      byYear[year].importValue += num(r.value_usd)
      byYear[year].importVolume += num(r.qty_kg)
    }
  }

  return Object.entries(byYear)
    .map(([year, v]) => ({ date: normDate(year), ...v }))
    .sort((a, b) => a.date.localeCompare(b.date))
}

// ── 12. extractTradePartners ──

/** 通用：从 comtrade_trade_by_partner 表按 reporter_name 提取出口目的国 Top 15 */

export function _extractComtradePartnersForReporter(
  tables: Record<string, unknown[]>,
  reporterName: string
): TradePartnerItem[] {
  const X = 'X'
  const t = tblR(tables, 'cattle_comtrade__comtrade_trade_by_partner')
  if (!t.length) return []
  // 关键修复：按 reporter_name 过滤，避免 5 国数据混在一起
  const t1 = t.filter(
    (r) =>
      r.flow === X &&
      r.reporter_name === reporterName &&
      // 2026-09-18 起 Comtrade 抓取改用牛专属 6 位码（原 4 位 0206/4101 已弃用），
      // 白名单同步升级为 6 位纯牛码；乳制品 040x 不在本 Top15 伙伴展示口径内（保持原行为）。
      ['0102', '0201', '0202', '020610', '020621', '020622', '020629', '160250', '410120'].includes(
        r.hs_code as string
      )
  )
  const byPartner: Record<string, number> = {}
  for (const r of t1) {
    const name =
      (r.partner_name_cn as string) ||
      (r.partner_name_en as string) ||
      `未识别 #${r.partner_code as string}`
    byPartner[name] = (byPartner[name] || 0) + num(r.value_usd)
  }
  return Object.entries(byPartner)
    .map(([name, value]) => ({ name, value }))
    .filter((p) => p.value > 0)
    .sort((a, b) => b.value - a.value)
    .slice(0, 15)
}

export function extractTradePartners(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): TradePartnerItem[] {
  switch (countryId) {
    // ── 阿根廷：回退到 UN Comtrade（senasa_carne_pais 表不存在于 Argentina DB）──
    case 'argentina': {
      return _extractComtradePartnersForReporter(tables, 'Argentina')
    }
    // ── 乌拉圭：保留本地 INAC 数据（更准确的官方数据源）──
    case 'uruguay': {
      const t = tblR(tables, 'inac_exportacion_destino')
      const byCountry: Record<string, number> = {}
      for (const r of t) {
        const c = (r.pais as string) || 'Unknown'
        byCountry[c] = (byCountry[c] || 0) + num(r.value)
      }
      return Object.entries(byCountry)
        .map(([name, value]) => ({ name, value }))
        .sort((a, b) => b.value - a.value)
        .slice(0, 15)
    }
    // ── 其余 6 国：按 reporter_name 走 UN Comtrade by_partner 管道（避免混数据） ──
    case 'canada':
      return _extractComtradePartnersForReporter(tables, '加拿大')
    case 'usa':
      return _extractComtradePartnersForReporter(tables, '美国')
    case 'brazil':
      return _extractComtradePartnersForReporter(tables, '巴西')
    case 'australia':
      return _extractComtradePartnersForReporter(tables, '澳大利亚')
    case 'new_zealand':
      return _extractComtradePartnersForReporter(tables, '新西兰')
    case 'europe':
      return _extractComtradePartnersForReporter(tables, 'EU27')
    // ── 6 国：按 reporter_name 走 UN Comtrade by_partner ──
    case 'mexico':
      return _extractComtradePartnersForReporter(tables, '墨西哥')
    case 'paraguay':
      return _extractComtradePartnersForReporter(tables, '巴拉圭')
    case 'japan':
      return _extractComtradePartnersForReporter(tables, '日本')
    case 'korea':
      return _extractComtradePartnersForReporter(tables, '韩国')
    case 'uk':
      return _extractComtradePartnersForReporter(tables, '英国')
  }

  return []
}

// ── 14. extractInventoryByCategory —— 存栏按畜种细分（用于 6 国切换面板） ──

export function extractNetTrade(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): NetTradeItem[] {
  const flow = extractTradeFlow(countryId, tables)
  return flow.map((r) => ({
    date: r.date as string,
    netExport: num(r.exportValue) - num(r.importValue)
  }))
}

// ── 12.5 AUS 出口按品类（HS 码 × 26 年）──

export function extractAusExportByHsCode(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ProductionStackItem[] {
  if (countryId !== 'australia') return []
  const X = 'X'
  const t = tblR(tables, 'cattle_comtrade__comtrade_trade').filter(
    (r) => r.reporter_name === '澳大利亚' && r.flow === X
  )
  const byYear: Record<string, Record<string, number>> = {}
  for (const r of t) {
    const yr = String((r.year as string) || '')
    if (!yr) continue
    if (!byYear[yr]) byYear[yr] = {}
    const cat = (r.hs_name as string) || (r.hs_code as string) || 'Other'
    byYear[yr][cat] = (byYear[yr][cat] || 0) + num(r.value_usd)
  }
  return sortByDate(
    Object.entries(byYear).map(([year, categories]) => ({
      date: normDate(year),
      categories
    }))
  )
}

// ISO2 缩写 → 英文全名（修复数据源中 AUS/Australia、CHL/Chile、CHN/China 等重复名称）
const COUNTRY_NAME_NORMALIZE: Record<string, string> = {
  AUS: 'Australia',
  CHL: 'Chile',
  CHN: 'China',
  NZL: 'New Zealand',
  BRA: 'Brazil',
  RUS: 'Russia',
  ISR: 'Israel',
  CAN: 'Canada',
  MEX: 'Mexico',
  USA: 'United States',
  JPN: 'Japan',
  KOR: 'Korea',
  ARE: 'UAE',
  KWT: 'Kuwait',
  QAT: 'Qatar',
  SAU: 'Saudi Arabia'
}

function normalizeCountryName(raw: string): string {
  return COUNTRY_NAME_NORMALIZE[raw] || raw
}

/**
 * 对五国（mexico/paraguay/korea/japan）贸易明细表
 * 按指定维度聚合贸易额（本地币种百万）和贸易量（吨），
 * 输出按维度值分组的堆叠序列。
 *
 * 数据语义修正：
 * - "Beef" 产品行是月度总额（非来源国/目的国拆分），归入 "合计"
 * - "Beef Frozen"/"Beef Fresh/Chilled" 是真实的按来源国/目的国拆分
 */

export function extractTradeByDimension(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): TradeByDimensionSeries[] {
  const meta = PER_COUNTRY_TRADE_META[countryId]
  if (!meta) return []

  const t = tblR(tables, meta.table)
  if (!t.length) return []

  const result: TradeByDimensionSeries[] = []

  for (const [dim, colName] of Object.entries(meta.dimensionColumns) as [
    TradeDimension,
    string
  ][]) {
    // 按 (date × dim_value) 聚合额+量
    const byDateDim: Record<string, Record<string, { value: number; volume: number }>> = {}

    for (const r of t) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
      const rawVal = String((r as any)[colName] || '').trim()
      if (!rawVal || rawVal === 'null' || rawVal === 'undefined') continue
      const d = String((r.date as string) || '').slice(0, 7)
      if (!d) continue

      // "Beef" 产品行是月度总额，不按来源国/目的国拆分 → 归入 "合计"
      // "Beef Frozen" / "Beef Fresh/Chilled" 是真实拆分 → 保留原始国家名（并标准化）
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const isTotal = (r as any).product === 'Beef'
      const dimVal = isTotal ? '合计' : normalizeCountryName(rawVal)

      if (!byDateDim[d]) byDateDim[d] = {}

      // 额：根据币种列名读取
      let value = 0
      if (meta.currency === 'USD') {
        value = num(r.value_usd) / 1_000_000
      } else if (meta.currency === 'JPY') {
        value = num((r.price_jpy_per_kg as string) || r.value_jpy) / 1_000_000
      } else if (meta.currency === 'ZAR') {
        value = num(r.value_zar) / 1_000_000
      }

      // 量：吨
      const volume =
        num((r.weight_kg as string) || (r.net_weight_kg as string) || r.quantity_kg) / 1000

      if (!byDateDim[d][dimVal]) byDateDim[d][dimVal] = { value: 0, volume: 0 }
      byDateDim[d][dimVal].value += value
      byDateDim[d][dimVal].volume += volume
    }

    // 按 dimVal 聚合为 PricePoint[]
    const byDimValue: Record<string, PricePoint[]> = {}
    const byDimVolume: Record<string, PricePoint[]> = {}
    for (const [date, dimMap] of Object.entries(byDateDim)) {
      for (const [dimVal, v] of Object.entries(dimMap)) {
        if (!byDimValue[dimVal]) byDimValue[dimVal] = []
        if (!byDimVolume[dimVal]) byDimVolume[dimVal] = []
        byDimValue[dimVal].push({ date: normDate(date), value: v.value })
        byDimVolume[dimVal].push({ date: normDate(date), value: v.volume })
      }
    }

    const byValue: PriceSeries[] = []
    const byVolume: PriceSeries[] = []
    for (const [dimVal, data] of Object.entries(byDimValue)) {
      if (data.length > 0) {
        byValue.push({
          name: dimVal,
          data: sortByDate(data),
          unit: meta.unitLabel,
          frequency: '月度',
          source: meta.source
        })
      }
    }
    for (const [dimVal, data] of Object.entries(byDimVolume)) {
      if (data.length > 0) {
        byVolume.push({
          name: dimVal,
          data: sortByDate(data),
          unit: '吨',
          frequency: '月度',
          source: meta.source
        })
      }
    }

    result.push({ dimension: dim, byValue, byVolume })
  }

  return result
}

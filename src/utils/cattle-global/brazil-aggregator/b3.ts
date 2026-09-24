/**
 * B3 期货合约构建器：按合约分组 / 同月连续合约 / 近月连续合约（BGImc）。
 *
 * 从 brazil-aggregator.ts（1527 行单体）拆分而来。
 */

import type {
  B3ContractGroup,
  PricePoint,
  OHLCPoint,
  B3ContinuousByMonth
} from '@/types/cattle-global'
import { num, sortByDate } from '../helpers'

/** B3 期货：按合约代码分组 OHLC + 成交量 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export function buildB3ContractGroups(rows: any[]): {
  groups: B3ContractGroup[]
  all: B3ContractGroup[]
} {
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
export function buildB3ContinuousByMonth(groups: B3ContractGroup[]): B3ContinuousByMonth[] {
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
export function buildB3ContinuousMonthly(groups: B3ContractGroup[]): B3ContinuousByMonth | null {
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

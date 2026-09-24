/**
 * 巴西聚合主流水线的各个阶段（module-private 语义，仅被 ./main.ts 编排调用）。
 *
 * 这些函数原本是 aggregateBrazilData（618 行单函数）里用 `// ── N. 阶段名 ──`
 * 注释分隔的内联段落。拆分时**按原注释的阶段边界**原样抽出，
 * 不改写任何计算逻辑；各阶段之间只通过入参/返回值传递，无共享可变局部状态
 * （唯一例外是 warnings 数组，保持原"边算边 push"的语义显式传入）。
 *
 * 编号沿用原函数内的阶段号：1-2 装载 / 3-3.5 FAO / 4 Comtrade /
 * 5-5c IBGE / 6 IPEA / 7-7a CEPEA / 8 价比 / 9 B3 / 10 SECEX。
 */

import type { PricePoint, PriceSeries, OHLCPoint } from '@/types/cattle-global'
import { tbl, num, sortByDate, normDate } from '../helpers'
import { fetchCountryTables, fetchCrossSourceData } from '../fetcher'
import { resolveFaoItemName } from '../fao-item-dict'
import { CEPEA_INDICATOR_ZH } from './dicts'
import { ipeaCategorySeries, ipeaMonthlySeries } from './helpers'
import {
  buildCattleHidesSeries,
  buildNationalSlaughterSeries,
  buildStateSlaughterSeries,
  resampleStack,
  toShareSeries
} from './slaughter'
import { buildB3ContinuousByMonth, buildB3ContinuousMonthly, buildB3ContractGroups } from './b3'
import { aggregateSecexData, aggregateSecexTransportCustomsFreight } from './secex'

export async function loadBrazilTables(dateStart?: string | null, dateEnd?: string | null) {
  const warnings: string[] = []

  // ── 1. 拉取巴西本国全部表 ──
  const dateRange = dateStart && dateEnd ? { start: dateStart, end: dateEnd } : undefined
  const { data: brTables, warnings: brWarnings } = await fetchCountryTables('brazil', dateRange)
  warnings.push(...brWarnings)

  // ── 2. 拉取跨国源（FAO + Comtrade）──
  const { data: crossData, errors: crossErrors } = await fetchCrossSourceData('brazil')
  warnings.push(...crossErrors)
  const allTables: Record<string, unknown[]> = { ...brTables, ...crossData }
  return { allTables, warnings }
}

export function buildFaoPrices(allTables: Record<string, unknown[]>) {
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
  return { faoPriceUsd, faoPricePpi, foragePriceUsd, foragePricePpi }
}

export function buildComtrade(allTables: Record<string, unknown[]>, warnings: string[]) {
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
  return { comtradeBeefCategory, comtradeBeefNetTrade, comtradeDataNote }
}

export function buildIbgeSlaughter(allTables: Record<string, unknown[]>) {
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
  return {
    stateSlaughterQuantity,
    stateSlaughterQuantityShare,
    stateSlaughterQuantityHalfYear,
    stateSlaughterQuantityHalfYearShare,
    stateSlaughterQuantityYear,
    stateSlaughterQuantityYearShare,
    stateSlaughterWeight,
    stateSlaughterWeightShare,
    stateSlaughterWeightHalfYear,
    stateSlaughterWeightHalfYearShare,
    stateSlaughterWeightYear,
    stateSlaughterWeightYearShare,
    stateSlaughterUnits,
    stateSlaughterUnitsShare,
    stateSlaughterUnitsHalfYear,
    stateSlaughterUnitsHalfYearShare,
    stateSlaughterUnitsYear,
    stateSlaughterUnitsYearShare,
    nationalSlaughterQuantity,
    nationalSlaughterWeight,
    cattleHides,
    cattleHidesInformants
  }
}

export function buildIpeaSlaughter(allTables: Record<string, unknown[]>) {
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
  return { categoryQuantity, categoryWeight, categoryAvgWeight }
}

export function buildCepea(allTables: Record<string, unknown[]>) {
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
  return {
    cepeaIpeaDual,
    cepeaMultiPriceBrl,
    cepeaMultiPriceUsd,
    cepeaBezerroPeso,
    cepeaBrlData,
    cepeaFeedBrl,
    cepeaFeedUsd
  }
}

export function buildBeefCattleRatio(allTables: Record<string, unknown[]>) {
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
  return beefCattleRatio
}

export function buildB3Futures(allTables: Record<string, unknown[]>) {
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
  return { b3Futures, b3ContractGroups, b3ContinuousByMonth }
}

export async function loadSecex(dateStart?: string | null, dateEnd?: string | null) {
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
  return {
    secexExport,
    secexImport,
    secexCombined,
    secexExportHs8,
    secexImportHs8,
    secexCombinedHs8,
    secexNetExport,
    secexNetExportHs8,
    secexTransportByFlow,
    secexCustomsTop,
    secexFreightTrend
  }
}

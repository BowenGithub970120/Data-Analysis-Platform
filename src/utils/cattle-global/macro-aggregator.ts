/**
 * 宏观经济数据聚合器 (Global Dashboard MacroSection 用)
 *
 * 从 cattle_global.db 的 3 张表提取并转换为图表友好格式:
 *   - wb_pink_sheet → 世界银行大宗商品价格多折线图
 *   - imf_weo       → IMF GDP 柱状图
 *   - fas_gats_beef_trade → FAS 牛肉贸易流表格
 *
 * 注意: oecd_meat_consumption 已由 OecdMeatConsumptionChart.vue 独立处理。
 */

import type {
  MacroCommodityRecord,
  MacroCommoditySeries,
  MacroImfRecord,
  MacroImfSeries,
  MacroImfCountryData,
  MacroFasGatsRecord,
  MacroFasGatsItem,
  MacroData
} from '@/types/cattle-global/macro'

// ── WB Pink Sheet 大宗商品价格 ──

/**
 * 世界银行大宗商品价格 → 按 commodity_code 分组的多折线图数据
 */
export function extractWbPinkSheet(records: MacroCommodityRecord[]): MacroCommoditySeries[] {
  if (!records?.length) return []

  const map = new Map<string, MacroCommoditySeries>()

  for (const r of records) {
    if (!map.has(r.commodity_code)) {
      map.set(r.commodity_code, {
        code: r.commodity_code,
        name: r.commodity_name || r.commodity_code,
        unit: r.unit || '',
        data: []
      })
    }
    map.get(r.commodity_code)!.data.push({ date: r.date, value: r.value })
  }

  // 每个 series 按日期排序
  for (const [, s] of map) {
    s.data.sort((a, b) => a.date.localeCompare(b.date))
  }

  return [...map.values()]
}

// ── IMF WEO 经济展望 ──

/**
 * IMF WEO → 按 indicator_code 分组，每个指标下按国家分组
 */
export function extractImfWeo(records: MacroImfRecord[]): MacroImfSeries[] {
  if (!records?.length) return []

  // indicator_code → country_code → { year, value }[]
  const indicatorMap = new Map<string, Map<string, MacroImfCountryData>>()

  for (const r of records) {
    if (!indicatorMap.has(r.indicator_code)) {
      indicatorMap.set(r.indicator_code, new Map())
    }
    const countryMap = indicatorMap.get(r.indicator_code)!
    if (!countryMap.has(r.country_code)) {
      countryMap.set(r.country_code, {
        country_code: r.country_code,
        country_name: r.country_name || r.country_code,
        data: []
      })
    }
    countryMap.get(r.country_code)!.data.push({ year: r.year, value: r.value })
  }

  const result: MacroImfSeries[] = []
  for (const [indicatorCode, countryMap] of indicatorMap) {
    const countries: MacroImfCountryData[] = []
    for (const [, countryData] of countryMap) {
      countryData.data.sort((a, b) => a.year - b.year)
      countries.push(countryData)
    }
    // indicator_name 取第一个 record 的
    const sample = records.find((r) => r.indicator_code === indicatorCode)
    result.push({
      indicator_code: indicatorCode,
      indicator_name: sample?.indicator_name || indicatorCode,
      countries
    })
  }

  return result
}

// ── FAS GATS 牛肉贸易流 ──

/**
 * FAS GATS 牛肉贸易流 → 扁平化列表用于表格渲染
 */
export function extractFasGatsBeefTrade(records: MacroFasGatsRecord[]): MacroFasGatsItem[] {
  if (!records?.length) return []

  return records
    .map((r) => ({
      year: r.year,
      reporter_name: r.reporter_name || r.reporter_code,
      partner_name: r.partner_name || r.partner_code,
      hs_desc: r.hs_desc || r.hs_code,
      value_usd: r.value_usd ?? 0,
      quantity_kg: r.quantity_kg ?? 0
    }))
    .sort((a, b) => b.year - a.year || b.value_usd - a.value_usd)
}

// ── 聚合入口 ──

export function aggregateMacroData(rawData: {
  wb_pink_sheet?: any[]
  imf_weo?: any[]
  fas_gats_beef_trade?: any[]
}): MacroData {
  const wbRaw = (rawData.wb_pink_sheet || []) as MacroCommodityRecord[]
  const imfRaw = (rawData.imf_weo || []) as MacroImfRecord[]
  const fasRaw = (rawData.fas_gats_beef_trade || []) as MacroFasGatsRecord[]

  return {
    wbPinkSheet: extractWbPinkSheet(wbRaw),
    imfWeo: extractImfWeo(imfRaw),
    fasGatsBeefTrade: extractFasGatsBeefTrade(fasRaw),
    lastUpdate: new Date().toISOString()
  }
}

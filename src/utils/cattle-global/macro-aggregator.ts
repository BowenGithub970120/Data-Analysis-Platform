/**
 * 宏观经济数据聚合器 (Global Dashboard MacroSection 用)
 *
 * 数据分散在多个源 DB 中（非全部在 cattle_global.db）：
 *   - wb_pink_sheet (cattle_climate.db)  → 世界银行大宗商品价格多折线图
 *   - imf_weo (cattle_global.db)         → IMF GDP 柱状图
 *   - fas_gats_beef_trade (cattle_usa.db) → FAS 牛肉贸易流表格
 *
 * 注意: oecd_meat_consumption 已由 OecdMeatConsumptionChart.vue 独立处理。
 * MacroSection.vue 直接调用 extractFasGatsBeefTrade，不经过 aggregateMacroData。
 */

import type {
  MacroCommodityRecord,
  MacroCommoditySeries,
  MacroImfRecord,
  MacroImfSeries,
  MacroImfCountryData,
  MacroFasGatsRecord,
  MacroFasGatsItem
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
 * FAS GATS 国家代码 → 中文名映射
 * 覆盖 fas_gats.py 中 BEEF_TRADE_FLOWS 定义的所有国家代码
 */
const FAS_GATS_COUNTRY_MAP: Record<string, string> = {
  BR: '巴西',
  AR: '阿根廷',
  AU: '澳大利亚',
  US: '美国',
  CA: '加拿大',
  NZ: '新西兰',
  UY: '乌拉圭',
  MX: '墨西哥',
  JP: '日本',
  KR: '韩国',
  CHN: '中国',
  EU: '欧盟',
  PY: '巴拉圭',
  ZA: '南非',
  GB: '英国',
  UK: '英国',
  IN: '印度',
  RU: '俄罗斯',
  CL: '智利',
  IL: '以色列',
  VN: '越南',
  MY: '马来西亚',
  EG: '埃及',
  ID: '印度尼西亚',
  SA: '沙特阿拉伯',
  AE: '阿联酋',
  KW: '科威特',
  QA: '卡塔尔'
}

/**
 * FAS GATS 牛肉贸易流 → 扁平化列表用于表格渲染
 *
 * DB 列: date / reporter_code / partner_code / hs_code / hs_desc / flow / value_usd / quantity_kg
 * 前端需要: year / reporter_name / partner_name / hs_desc / value_usd / quantity_kg
 * 此函数完成字段映射：date→year, code→中文名
 */
export function extractFasGatsBeefTrade(records: MacroFasGatsRecord[]): MacroFasGatsItem[] {
  if (!records?.length) return []

  return records
    .map((r) => ({
      year: r.year ?? (r.date ? new Date(r.date).getFullYear() : 0),
      reporter_name: r.reporter_name || FAS_GATS_COUNTRY_MAP[r.reporter_code] || r.reporter_code,
      partner_name: r.partner_name || FAS_GATS_COUNTRY_MAP[r.partner_code] || r.partner_code,
      hs_desc: r.hs_desc || r.hs_code,
      value_usd: r.value_usd ?? 0,
      quantity_kg: r.quantity_kg ?? 0
    }))
    .sort((a, b) => b.year - a.year || b.value_usd - a.value_usd)
}

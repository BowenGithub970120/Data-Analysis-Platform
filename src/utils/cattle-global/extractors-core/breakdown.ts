/**
 * 结构拆分抽取：按类别/国别/地区的多维分解与 breaks。
 *
 * 从 extractors-core.ts 拆分而来（该文件 2195 行，超出 1000 行门禁上限）。
 * 依赖方向单向：本模块只依赖 `../helpers` 与类型定义，不再回头依赖聚合层。
 */

import type { CountryId, RegionalBreakdownItem, CategoryBreakdownItem } from '@/types/cattle-global'

import { tblR, num, normDate } from '../helpers'

export function extractInventoryByCategory(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): Array<{ date: string; category: string; head: number }> {
  const result: Array<{ date: string; category: string; head: number }> = []
  switch (countryId) {
    case 'europe': {
      // Eurostat apro_mt_lscatl（25 国 × 23 动物分类 × 36 年 × 2 month 期）
      // month 维度取 May-June 期（年初）— 排除 2 月重复
      const t = tblR(tables, 'euro_cattle_herds_v2').filter(
        (r) =>
          r.animals &&
          (r.animals === 'Live bovine animals' ||
            r.animals === 'Cows' ||
            r.animals === 'Dairy cows' ||
            r.animals === 'Non dairy cows' ||
            r.animals === 'Bovine animals, less than 1 year old')
      )
      // 同一 (year, geo, animals) 取第 1 个 month
      const seen = new Set<string>()
      for (const r of t) {
        const yr = num(r.year)
        if (!yr) continue
        const k = `${yr}|${r.animals as string}|${r.geo as string}`
        if (seen.has(k)) continue
        seen.add(k)
        result.push({
          date: normDate(`${yr}-01-01`),
          category: r.animals as string,
          head: num(r.value) * 1000
        })
      }
      break
    }
    case 'usa': {
      // nass_cattle_data INVENTORY 行（NATIONAL 级别用 SURVEY，STATE 级别用 CENSUS）
      // 直接从原表取「national × class × year」
      const t = tblR(tables, 'nass_cattle_data').filter(
        (r) =>
          r.commodity_desc === 'CATTLE' &&
          r.statisticcat_desc === 'INVENTORY' &&
          r.agg_level_desc === 'NATIONAL'
      )
      for (const r of t) {
        const yr = String((r.year as string) || '').padStart(4, '0')
        if (!yr) continue
        // Value 是字符串如 "86,662,000" — 去掉逗号转数字
        const v = num(String(r.Value ?? r.value).replace(/,/g, ''))
        result.push({
          date: normDate(`${yr}-01-01`),
          category: (r.class_desc as string) || 'Unknown',
          head: v
        })
      }
      break
    }
    case 'uruguay': {
      // inac_faena_peso_categoria 字段: categoria（Novillos/Terneros/Toros/Vacas）
      // 数据是屠宰重量（kg），不是头数 → 标记 head=0 由 EmptyState 兜底
      break
    }
    case 'canada': {
      // 存栏分类：cattle_inventory（当前采集，~154k 行，11 类，已合并旧 statcan_cattle_inventory）
      // 修复：固定 Survey_date='At January 1' + Farm_type='On all cattle operations' → 1点/年/类
      const t = tblR(tables, 'cattle_inventory').filter(
        (r) =>
          r.GEO === 'Canada' &&
          r.Survey_date === 'At January 1' &&
          r.Farm_type === 'On all cattle operations'
      )
      for (const r of t) {
        result.push({
          date: normDate(r.REF_DATE as string),
          category: (r.Livestock as string) || 'Unknown',
          head: num(r.value)
        })
      }
      break
    }
    case 'australia': {
      // 存栏：report2_herd（MLA 牛群报告，财年 × 州 × 类别），estimate_value 单位=头
      // 该表每 (财年,州,类别) 有 ×7 完全重复行 → 必须按 (财年,州,类别) 去重
      // 只取「肉牛 / 奶牛」两类（metric='Total'），二者互斥、合计≈全国牛存栏
      const HERD_SUBCATS = new Set(['Meat cattle', 'Dairy cattle'])
      const seen = new Set<string>()
      const byFyCat = new Map<string, number>()
      for (const r of tblR(tables, 'mla__report2_herd')) {
        const sub = String(r.subcategory_desc || '').trim()
        if (!HERD_SUBCATS.has(sub)) continue
        if (String(r.metric_desc || '').trim() !== 'Total') continue
        const fy = String(r.financial_year || '').trim()
        if (!fy) continue
        const dedupKey = `${fy}|${String(r.region_desc || '')}|${sub}`
        if (seen.has(dedupKey)) continue
        seen.add(dedupKey)
        const k = `${fy}|${sub}`
        byFyCat.set(k, (byFyCat.get(k) || 0) + num(r.estimate_value))
      }
      for (const k of Array.from(byFyCat.keys()).sort()) {
        const idx = k.indexOf('|')
        result.push({
          date: k.slice(0, idx),
          category: k.slice(idx + 1),
          head: byFyCat.get(k) as number
        })
      }
      break
    }
    case 'new_zealand': {
      // nz_livestock 按 livestock 分类（排除羊/鹿/马 — 仅保留牛类）
      const t = tblR(tables, 'nz_livestock').filter(
        (r) =>
          r.area === 'Total New Zealand' &&
          /Beef|Steers|Heifers|Breeding bulls|Cattle|Dairy cows/i.test(
            (r.livestock as string) || ''
          )
      )
      for (const r of t) {
        const ym = String((r.year as string) || '').match(/(\d{4})/)
        if (!ym) continue
        result.push({
          date: normDate(`${ym[1]}-01-01`),
          category: (r.livestock as string) || 'Unknown',
          head: num(r.value)
        })
      }
      break
    }
  }
  return result
}

// ── 15. extractInventoryByCountry —— 存栏按国家分（25 国 / 50 州 / 13 省） ──

export function extractInventoryByCountry(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): Array<{ date: string; geo: string; head: number }> {
  const result: Array<{ date: string; geo: string; head: number }> = []
  switch (countryId) {
    case 'europe': {
      // Eurostat apro_mt_lscatl 25 国（排除 EU 汇总行）
      const t = tblR(tables, 'euro_cattle_herds_v2').filter(
        (r) =>
          r.animals === 'Live bovine animals' &&
          r.geo &&
          !(r.geo as string).startsWith('European Union') &&
          r.geo !== 'Euro area'
      )
      // 同一 (year, geo) 取 1 行（month 维度去重）
      const seen = new Set<string>()
      for (const r of t) {
        const yr = num(r.year)
        if (!yr) continue
        const k = `${yr}|${r.geo as string}`
        if (seen.has(k)) continue
        seen.add(k)
        result.push({
          date: normDate(`${yr}-01-01`),
          geo: r.geo as string,
          head: num(r.value) * 1000
        })
      }
      break
    }
    case 'usa': {
      // nass_cattle_data INVENTORY 50 州行（STATE + SURVEY + INCL CALVES 是 50 州年存栏）
      // CENSUS 行包含 COUNTY 维度（5963 行 = 49 州 × 122 县），需用 SURVEY 排除
      const t = tblR(tables, 'nass_cattle_data').filter(
        (r) =>
          r.commodity_desc === 'CATTLE' &&
          r.statisticcat_desc === 'INVENTORY' &&
          r.source_desc === 'SURVEY' &&
          r.agg_level_desc === 'STATE' &&
          r.class_desc === 'INCL CALVES' &&
          r.short_desc === 'CATTLE, INCL CALVES - INVENTORY' &&
          r.prodn_practice_desc === 'ALL PRODUCTION PRACTICES' &&
          r.util_practice_desc === 'ALL UTILIZATION PRACTICES'
      )
      for (const r of t) {
        const yr = String((r.year as string) || '').padStart(4, '0')
        if (!yr) continue
        // Value 是字符串如 "13,000,000" — 去掉逗号转数字
        const v = num(String(r.Value ?? r.value).replace(/,/g, ''))
        result.push({
          date: normDate(`${yr}-01-01`),
          geo: (r.state_alpha as string) || (r.location_desc as string) || 'Unknown',
          head: v
        })
      }
      break
    }
    case 'canada': {
      // 13 省存栏：cattle_inventory（当前采集，含全部省份，已合并旧 statcan_cattle_inventory）
      const t = tblR(tables, 'cattle_inventory').filter(
        (r) => r.Livestock === 'Total cattle' && r.GEO !== 'Canada'
      )
      for (const r of t) {
        result.push({
          date: normDate(r.REF_DATE as string),
          geo: (r.GEO as string) || 'Unknown',
          head: num(r.value)
        })
      }
      break
    }
    // 乌拉圭无“按省/州存栏”数据：inac_faena_establecimiento 是屠宰按场（已在
    // extractors-extended.ts 的 URU 屠宰按场卡中正确呈现），不可当作存栏分布，故略过。
    case 'australia': {
      // aus_slaughter_v2 state 维度（排除 Australia 全国总计行，避免与各州数据重复）
      // 含犊牛：Cattle (excl. calves)（大牛 = 公牛阉牛 + 母牛小母牛）+ Calves
      const cattleTypes = new Set(['Cattle (excl. calves)', 'Calves'])
      const t = tblR(tables, 'aus_slaughter_v2').filter(
        (r) => cattleTypes.has(r.lstock_slaught as string) && r.state !== 'Australia'
      )
      for (const r of t) {
        result.push({
          date: normDate(String(r.period)),
          geo: (r.state as string) || 'Unknown',
          head: num(r.value) * 1000
        })
      }
      break
    }
    case 'new_zealand': {
      // nz_livestock area 维度（区域）
      const t = tblR(tables, 'nz_livestock').filter((r) =>
        (r.livestock as string)?.includes('Beef')
      )
      for (const r of t) {
        const ym = String((r.year as string) || '').match(/(\d{4})/)
        if (!ym) continue
        result.push({
          date: normDate(`${ym[1]}-01-01`),
          geo: (r.area as string) || 'Unknown',
          head: num(r.value)
        })
      }
      break
    }
  }
  return result
}

// ── 13. extractNetTrade ──

export function extractRegionalBreakdown(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): RegionalBreakdownItem[] {
  const result: RegionalBreakdownItem[] = []
  switch (countryId) {
    case 'mexico': {
      const t = tblR(tables, 'mexico_slaughter')
      for (const r of t) {
        const region = r.state as string
        if (!region) continue
        result.push({ date: normDate(r.date as string), region, head: num(r.head_count) })
      }
      break
    }
  }
  return result
}

// ── 18. extractCategoryBreakdown —— 6 国按品类分解 ──

export function extractCategoryBreakdown(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): CategoryBreakdownItem[] {
  const result: CategoryBreakdownItem[] = []
  switch (countryId) {
    case 'mexico': {
      const t = tblR(tables, 'mexico_slaughter')
      for (const r of t) {
        const cat = (r.category as string) || (r.species as string) || '未分类'
        result.push({ date: normDate(r.date as string), category: cat, head: num(r.head_count) })
      }
      break
    }
    case 'paraguay': {
      const t = tblR(tables, 'paraguay_slaughter')
      for (const r of t) {
        const cat = (r.category as string) || (r.species as string) || '未分类'
        result.push({ date: normDate(r.date as string), category: cat, head: num(r.head_count) })
      }
      break
    }
    case 'japan': {
      const t = tblR(tables, 'japan_production')
      for (const r of t) {
        const cat = (r.category as string) || '和牛'
        result.push({ date: normDate(r.date as string), category: cat, head: num(r.head_count) })
      }
      break
    }
    case 'korea': {
      const t = tblR(tables, 'korea_hanwoo')
      for (const r of t) {
        const cat = (r.category as string) || '韩牛'
        result.push({ date: normDate(r.date as string), category: cat, head: num(r.head_count) })
      }
      break
    }
  }
  return result
}

// ════════════════════════════════════════════════════════════════
//  UK 专属 extractors（uk_retail_prices / uk_deadweight_prices / uk_slaughterings）
// ════════════════════════════════════════════════════════════════

/**
 * extractUKRetailPrices — 从 uk_retail_prices 表按 cut_name 分组，
 * 按月聚合 price_gbp_per_kg（简单平均），返回 PriceSeries[]。
 * 每个 cut_name 对应一条折线。
 */
/** cut_name → 中文名映射表 */

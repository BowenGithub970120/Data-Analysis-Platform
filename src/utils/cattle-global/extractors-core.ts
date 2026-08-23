/**
 * 核心 extractors（8 国核心图表，15 个函数）
 * ===================
 * 从 country-aggregator.ts 拆分而来。
 *
 * 职责边界：覆盖 8 个国家面板的 KPI / 价格趋势 / 屠宰 / 存栏 / 贸易等核心视图。
 *          CP5 / CP6 补全 + 国别专属 extractor 见 extractors-extended.ts。
 *
 * 包含 extractKpis / extractKpiSparkline / extractPriceTrend / extractSlaughterProduction /
 * extractInventory / extractMultiLinePrices / extractOhlc / extractCalendarHeatmap /
 * extractStackedSlaughter / extractProductionArea / extractDualLine / extractTradeFlow /
 * _extractComtradePartnersForReporter / extractTradePartners / extractInventoryByCategory /
 * extractInventoryByCountry / extractNetTrade / extractAusExportByHsCode /
 * extractUruguayWeeklyDressing
 *
 * @see extractors-extended.ts — CP5 / CP6 补全与国别专属 extractor
 */

import type {
  CountryId,
  PricePoint,
  PriceSeries,
  OHLCPoint,
  CalendarHeatmapPoint,
  ProductionItem,
  ProductionStackItem,
  TradeFlowItem,
  TradePartnerItem,
  NetTradeItem,
  KpiItem,
  ChartMeta,
  GradePriceSeries,
  RegionalBreakdownItem,
  CategoryBreakdownItem
} from '@/types/cattle-global'
import { tblR, num, sortByDate, normDate, yoy, type RawRow } from './helpers'

// ── 1. extractKpis ──

export function extractKpis(countryId: CountryId, tables: Record<string, unknown[]>): KpiItem[] {
  const kpis: KpiItem[] = []

  // OWID_DEPRECATED: 2026-07-08 已删除 - 数据源迁移至 FAO
  // 原 owidProd/owidStocks 优先逻辑（牛肉产量/牛存栏量 KPI）已废弃，
  // OWID 数据源不再加载，下面直接进入 comtrade + 国别 fallback。

  // 从 comtrade 提取出口额 KPI
  const comtrade = tblR(tables, 'cattle_comtrade__comtrade_trade')
  if (comtrade.length) {
    const exports = comtrade.filter((r) => r.flow === 'X')
    if (exports.length) {
      const byYear: Record<number, number> = {}
      for (const r of exports) {
        const y = num(r.year)
        byYear[y] = (byYear[y] || 0) + num(r.value_usd)
      }
      const years = Object.keys(byYear)
        .map(Number)
        .sort((a, b) => b - a)
      if (years.length >= 2) {
        const curr = byYear[years[0]]
        const prev = byYear[years[1]]
        const { yoy: y, trend } = yoy(curr, prev)
        kpis.push({
          label: '出口额',
          value: curr,
          unit: 'USD',
          yoy: y,
          yoyLabel: `vs ${years[1]}`,
          trend,
          source: 'UN Comtrade'
        })
      }
    }
  }

  // 国家专属 KPI
  switch (countryId) {
    case 'brazil': {
      const cepea = tblR(tables, 'cepea_precos')
      if (cepea.length) {
        const valid = cepea
          .filter((r) => r.brl_arroba != null)
          .sort((a, b) => (b.data as string)?.localeCompare((a.data as string) || '') || 0)
        if (valid.length)
          kpis.push({
            label: '活牛价格',
            value: num(valid[0].brl_arroba),
            unit: 'BRL/arroba',
            yoy: null,
            yoyLabel: null,
            trend: 'flat'
          })
      }
      break
    }
    case 'argentina': {
      const indicators = tblR(tables, 'magyp_industry_indicators')
      if (indicators.length) {
        const sorted = [...indicators].sort((a, b) =>
          ((b.period as string) || '').localeCompare((a.period as string) || '')
        )
        const latest = sorted[0]
        kpis.push({
          label: '屠宰量',
          value: num(latest['TRANSFORMACIÓN / Faena Total País (Cabezas)']),
          unit: '头',
          yoy: null,
          yoyLabel: null,
          trend: 'flat'
        })
        kpis.push({
          label: '牛肉产量',
          value: num(
            latest['TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)']
          ),
          unit: '千吨',
          yoy: null,
          yoyLabel: null,
          trend: 'flat'
        })
      }
      break
    }
  }

  // ── 6 国专属月度 KPI（替代 comtrade 年度单值，体现周期性）──
  // BR: 月度 CEPEA 价格 | AR: 月度 MAGYP 屠宰量
  // 全量 60+ 月，足够画出长期趋势 + 季节性
  if (countryId === 'brazil') {
    const spark = extractKpiSparkline(countryId, tables, 'price')
    if (spark.length >= 2) {
      const curr = spark[spark.length - 1].value
      const yoyTarget = spark[0]
      const { yoy: y, trend } = yoy(curr, yoyTarget.value)
      kpis.push({
        label: '活牛价格',
        value: curr,
        unit: 'BRL/arroba',
        yoy: y,
        yoyLabel: `vs ${yoyTarget.date}`,
        trend,
        sparkline: spark,
        source: 'CEPEA'
      })
    }
  } else if (countryId === 'argentina') {
    const spark = extractKpiSparkline(countryId, tables, 'slaughter')
    if (spark.length >= 2) {
      const curr = spark[spark.length - 1].value
      const yoyTarget = spark[0]
      const { yoy: y, trend } = yoy(curr, yoyTarget.value)
      kpis.push({
        label: '屠宰量',
        value: curr,
        unit: '头',
        yoy: y,
        yoyLabel: `vs ${yoyTarget.date}`,
        trend,
        sparkline: spark,
        source: 'MAGYP'
      })
    }
  }

  return kpis.slice(0, 6)
}

// ── 1b. extractKpiSparkline ── 6 国独立 sparkline 数据源
// 不再走 comtrade（年度），改为各国本地时序表（月度）—— 体现周期性
export function extractKpiSparkline(
  countryId: CountryId,
  tables: Record<string, unknown[]>,
  field: 'slaughter' | 'price'
): Array<{ date: string; value: number }> {
  const out: Array<{ date: string; value: number }> = []
  void field

  switch (countryId) {
    case 'uruguay': {
      // 月度屠宰量（近 5 年升序，长期趋势 + 季节性）
      const t = tblR(tables, 'inac_faena_bovinos_mensual')
        .filter((r) => num(r.year) >= new Date().getFullYear() - 4)
        .sort((a, b) => num(a.year) - num(b.year) || num(a.month) - num(b.month))
      for (const r of t) {
        out.push({
          date: normDate(`${r.year as string}-${String(r.month).padStart(2, '0')}`),
          value: num(r.total)
        })
      }
      break
    }
    case 'brazil': {
      const t = tblR(tables, 'cepea_precos')
        .filter((r) => r.brl_arroba != null)
        .sort((a, b) => ((a.data as string) || '').localeCompare((b.data as string) || ''))
        .slice(-60)
      for (const r of t) {
        out.push({ date: normDate(r.data as string), value: num(r.brl_arroba) })
      }
      break
    }
    case 'argentina': {
      const t = tblR(tables, 'magyp_industry_indicators')
        .filter((r) => r['TRANSFORMACIÓN / Faena Total País (Cabezas)'])
        .sort((a, b) => ((a.period as string) || '').localeCompare((b.period as string) || ''))
        .slice(-60)
      for (const r of t) {
        out.push({
          date: normDate(r.period as string),
          value: num(r['TRANSFORMACIÓN / Faena Total País (Cabezas)'])
        })
      }
      break
    }
  }

  return out
}

// ── 2. extractPriceTrend ──

export function extractPriceTrend(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PricePoint[] {
  let raw: { date: string; value: number }[] = []

  switch (countryId) {
    case 'brazil': {
      const t = tblR(tables, 'cepea_precos')
      raw = t
        .filter((r) => r.brl_arroba != null)
        .map((r) => ({ date: normDate(r.data as string), value: num(r.brl_arroba) }))
      break
    }
    case 'argentina': {
      const t = tblR(tables, 'magyp_cattle_price')
      raw = t.map((r) => ({
        date: normDate(r.period as string),
        value: num(r['NOVILLOS / Precio (KgVivo en Pesos)'])
      }))
      break
    }
    case 'uruguay': {
      const t = tblR(tables, 'inac_precios').filter(
        (r) => r.categoria === 'Novillos gordos' && r.tipo_precio === 'En pie'
      )
      raw = t.map((r) => ({
        date: normDate(`${r.year as string}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      }))
      break
    }
    case 'usa': {
      const t = tblR(tables, 'usda_livestock_prices').filter(
        (r) => r.commodity_desc === 'Cattle' && (r.attribute_desc as string)?.includes('Steers')
      )
      raw = t.map((r) => ({
        date: normDate(`${r.year_id as string}-${String(r.month_id).padStart(2, '0')}`),
        value: num(r.amount)
      }))
      break
    }
    case 'australia': {
      const t = tblR(tables, 'aus_export_price_idx').filter(
        (r) => r.index === 'Meat and edible meat offal' && r.measure === 'Index Number'
      )
      raw = t.map((r) => ({ date: normDate(r.period as string), value: num(r.value) }))
      break
    }
    case 'canada': {
      // 加拿大 FAO 肉牛生产者价格指数（年度，2014-2016=100）
      // fao_prices 表存于 cattle_fao db，由 fetchCrossSourceData 通过 filter area='Canada' 拉过来
      // key 格式: cattle_fao__fao_prices
      const faoRaw = tblR(tables, 'cattle_fao__fao_prices')
      const t = faoRaw.filter(
        (r) =>
          r.item === 'Meat of cattle with the bone, fresh or chilled' &&
          r.element === 'Producer Price Index (2014-2016 = 100)'
      )
      raw = t
        .map((r) => ({ date: normDate(String(r.year) + '-01-01'), value: num(r.value) }))
        .filter((r) => r.value > 0)
      // 兜底：FAO 拿不到时退回 statcan_livestock_value_per_head（年，仅2类）
      if (raw.length === 0) {
        const fallback = tblR(tables, 'statcan_livestock_value_per_head')
          .filter((r) => r.GEO === 'Canada' && (r.Livestock as string)?.includes('Total cattle'))
          .map((r) => ({ date: normDate(r.REF_DATE as string), value: num(r.value) }))
          .filter((r) => r.value > 0)
        raw = fallback
      }
      break
    }
    case 'new_zealand': {
      // 新西兰无价格数据源（无 nz_prices 表）→ 接受 EmptyState
      break
    }
    case 'europe': {
      // 欧盟无价格数据源（无 euro_prices 表）→ 接受 EmptyState
      break
    }
    // ── 5 国 + UK: 无价格数据，返回空 ──
    case 'mexico':
    case 'paraguay':
    case 'japan':
    case 'korea':
    case 'south_africa':
      break
    case 'uk': {
      // UK 胴体价格 (uk_deadweight_prices)，按 head_count 加权均价
      // weightedAvg = Σ(price_p_per_kg × head_count) / Σ(head_count)，按月聚合
      const t = tblR(tables, 'uk_deadweight_prices')
      const byDate: Record<string, { sumWeighted: number; sumHeads: number }> = {}
      for (const r of t) {
        const d = String((r.date as string) || '').slice(0, 7)
        if (!d) continue
        if (!byDate[d]) byDate[d] = { sumWeighted: 0, sumHeads: 0 }
        const price = num(r.price_p_per_kg)
        const heads = num(r.head_count)
        if (heads <= 0) continue
        byDate[d].sumWeighted += price * heads
        byDate[d].sumHeads += heads
      }
      raw = Object.entries(byDate).map(([date, vals]) => ({
        date: normDate(date),
        value: vals.sumHeads > 0 ? vals.sumWeighted / vals.sumHeads : 0
      }))
      break
    }
  }

  // 各国用独立数据源，不混用兜底：
  //   - brazil / argentina：本地 magyp / cepea 表
  //   - uruguay：本地 inac_precios 表
  //   - usa：本地 usda_livestock_prices 表
  //   - australia：本地 aus_export_price_idx 表
  //   - canada：本地 statcan_livestock_value_per_head 表
  //   - new_zealand：暂无本地表 → EmptyState
  //   - europe：暂无本地表 → EmptyState
  return sortByDate(raw.map((r) => ({ date: r.date as string, value: num(r.value) })))
} // ── 3. extractSlaughterProduction ──

export function extractSlaughterProduction(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ProductionItem[] {
  let raw: { date: string; slaughter: number; production: number; inventory: number }[] = []

  switch (countryId) {
    case 'brazil': {
      const t = tblR(tables, 'ipea_abate12_abqubo12')
      raw = t.map((r) => ({
        date: normDate(r.refdate as string),
        slaughter: num(r.value),
        production: 0,
        inventory: 0
      }))
      break
    }
    case 'argentina': {
      const t = tblR(tables, 'magyp_cattle_slaughter')
      raw = t.map((r) => ({
        date: normDate(r.period as string),
        slaughter: num(r['TRANSFORMACIÓN / Faena Total País (Cabezas)']),
        production:
          num(r['TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)']) * 1000,
        inventory: 0
      }))
      break
    }
    case 'uruguay': {
      // URU 没有官方"牛肉产量"字段，派生方式：
      // 月度产量(吨) = 当月 inac_faena_bovinos_mensual.total × inac_faena_peso_especie.Bovinos.kg_4ta ÷ 1000
      // （kg_4ta 为 4 段称重 = 行业标准胴体重）
      const heads = tblR(tables, 'inac_faena_bovinos_mensual')
      const peso = tblR(tables, 'inac_faena_peso_especie')
      // 按 (year, month) 索引 kg_4ta
      const kg4taByYM = new Map<string, number>()
      for (const r of peso) {
        if (r.especie !== 'Bovinos') continue
        const y = num(r.year)
        const m = num(r.month)
        if (!y || !m) continue
        const k = num(r.kg_4ta)
        if (!k) continue
        kg4taByYM.set(`${y}-${String(m).padStart(2, '0')}`, k)
      }
      raw = heads.map((r) => {
        const y = num(r.year)
        const m = num(r.month)
        const headsTotal = num(r.total)
        const k = y && m ? (kg4taByYM.get(`${y}-${String(m).padStart(2, '0')}`) ?? 0) : 0
        // 产量(吨) = 头数 × 胴体重(kg) ÷ 1000
        const productionTons = (headsTotal * k) / 1000
        return {
          date: normDate(`${y}-${String(m).padStart(2, '0')}`),
          slaughter: headsTotal,
          production: productionTons,
          inventory: 0
        }
      })
      break
    }
    case 'usa': {
      // 屠宰头数：nass_cattle_data SLAUGHTERED + HEAD + NATIONAL + CATTLE
      // 采样包含 SLAUGHTERED 类别（country-aggregator-midstream.ts 双采样）
      const sl = tblR(tables, 'nass_cattle_data').filter(
        (r) =>
          r.commodity_desc === 'CATTLE' &&
          r.statisticcat_desc === 'SLAUGHTERED' &&
          r.agg_level_desc === 'NATIONAL' &&
          r.unit_desc === 'HEAD' &&
          r.util_practice_desc === 'SLAUGHTER, COMMERCIAL, FI' &&
          r.class_desc === 'GE 500 LBS' &&
          r.freq_desc === 'ANNUAL'
      )
      const slByYear: Record<string, number> = {}
      for (const r of sl) {
        const yr = String((r.year as string) || '').padStart(4, '0')
        if (!yr) continue
        const v = num(String(r.Value).replace(/,/g, ''))
        slByYear[yr] = (slByYear[yr] || 0) + v
      }

      // 牛肉产量：usda_meat_supply（commodity_desc='Beef', attribute_desc='Commercial Production'）
      // 仅取年度数据（timeperiod_desc='Yr Jan-Dec'），避免季度+年度重复求和
      const t = tblR(tables, 'usda_meat_supply').filter(
        (r) =>
          r.commodity_desc === 'Beef' &&
          r.attribute_desc === 'Commercial Production' &&
          (r.timeperiod_desc === 'Yr Jan-Dec' || r.timeperiod_id === 17)
      )
      const prodByYear: Record<string, number> = {}
      for (const r of t)
        prodByYear[r.year_id as string] = (prodByYear[r.year_id as string] || 0) + num(r.amount)

      // 合并屠宰头数和牛肉产量
      const allYears = new Set([...Object.keys(slByYear), ...Object.keys(prodByYear)])
      raw = Array.from(allYears).map((year) => ({
        date: normDate(year),
        slaughter: slByYear[year] || 0,
        production: prodByYear[year] || 0,
        inventory: 0
      }))
      break
    }
    case 'australia': {
      // 屠宰：aus_slaughter_v2 'Cattle (excl. calves)' × state='Australia'（总大牛，不含 Bulls 子项）
      // 产量：aus_meat_prod_v2 'Beef' × state='Australia'（按 period 与 slaughter 对齐）
      const sl = tblR(tables, 'aus_slaughter_v2').filter(
        (r) => r.lstock_slaught === 'Cattle (excl. calves)' && r.state === 'Australia'
      )
      const mp = tblR(tables, 'aus_meat_prod_v2').filter(
        (r) => r.lstock_meat === 'Beef' && r.state === 'Australia'
      )
      // 按 period 聚合屠宰（季度多状态行已合并）
      const slByPeriod: Record<string, number> = {}
      for (const r of sl) {
        const k = String((r.period as string) || '')
        if (!k) continue
        slByPeriod[k] = (slByPeriod[k] || 0) + num(r.value) * 1000 // 千头 → 头
      }
      // 按 period 聚合产量（吨，本身就是吨）
      const mpByPeriod: Record<string, number> = {}
      for (const r of mp) {
        const k = String((r.period as string) || '')
        if (!k) continue
        mpByPeriod[k] = (mpByPeriod[k] || 0) + num(r.value)
      }
      // 屠宰-产量按 period 对齐；quarter date 用 normDate 标准化
      const allPeriods = new Set([...Object.keys(slByPeriod), ...Object.keys(mpByPeriod)])
      raw = Array.from(allPeriods)
        .map((period) => ({
          date: normDate(period),
          slaughter: slByPeriod[period] || 0,
          production: mpByPeriod[period] || 0,
          inventory: 0
        }))
        .filter((r) => r.date)
      break
    }
    case 'canada': {
      // AAFC 联邦屠宰月度数据（替换原 Total disposition 代理）
      const table = tables['canada_federal_slaughter_monthly'] as RawRow[]
      if (!table || !table.length) break
      // 只取 Cattle（成年牛），按月聚合总头数
      const monthlyMap = new Map<string, number>()
      for (const row of table) {
        if ((row.commodity_en as string) !== 'Cattle') continue
        const key = (row.month as string) + '-01' // YYYY-MM → YYYY-MM-01
        monthlyMap.set(key, (monthlyMap.get(key) || 0) + num(row.head_count))
      }
      // 存栏量：statcan_cattle_inventory 年度时点（Jan 1 / all operations），按月向前结转
      const invTable = tblR(tables, 'statcan_cattle_inventory').filter(
        (r) =>
          r.GEO === 'Canada' &&
          r.Livestock === 'Total cattle' &&
          r.Survey_date === 'At January 1' &&
          r.Farm_type === 'On all cattle operations'
      )
      const invByYear = new Map<number, number>()
      for (const r of invTable) {
        const y = Number(String(r.REF_DATE).slice(0, 4))
        if (!Number.isNaN(y)) invByYear.set(y, num(r.value))
      }
      raw = Array.from(monthlyMap.entries()).map(([date, head]) => {
        const year = Number(date.slice(0, 4))
        // 取该年及之前最近一年的存栏（年度数据向前结转）
        let inv = 0
        for (let y = year; y >= 1990; y--) {
          if (invByYear.has(y)) {
            inv = invByYear.get(y)!
            break
          }
        }
        return {
          date: normDate(date),
          slaughter: head,
          // 头数级牛肉产量 = 联邦检疫屠宰头数（meta production.unit='头'，无吨级胴体产量表）
          production: head,
          inventory: inv
        }
      })
      break
    }
    case 'new_zealand': {
      // FIX(GAP-1): nz_weekly_slaughter.type 无字面量 'Cattle'，按真实牛类集合过滤（与 extractNzSlaughterByType 口径一致）
      const cattleTypes = new Set([
        'Steer',
        'Heifer',
        'Cow',
        'Bull',
        'Calf',
        'Bobby Veal',
        'Total Beef'
      ])
      const t = tblR(tables, 'nz_weekly_slaughter').filter(
        (r) => r.area === 'National' && r.category === 'Main' && cattleTypes.has(r.type as string)
      )
      // 按屠宰季(起始年)对每类取累计最大值（最终周），再跨牛类求和 → 年度屠宰头数（避免 thisperiod/累计重复计数）
      const seasonTypeMax: Record<string, number> = {}
      for (const r of t) {
        const year = (r.season as string)?.split('-')[0] || ''
        const sk = `${year}|${r.type as string}`
        seasonTypeMax[sk] = Math.max(seasonTypeMax[sk] || 0, num(r.thiscumulative))
      }
      const bySeason: Record<string, number> = {}
      for (const [sk, val] of Object.entries(seasonTypeMax)) {
        const year = sk.split('|')[0]
        if (!year) continue
        bySeason[year] = (bySeason[year] || 0) + val
      }
      raw = Object.entries(bySeason)
        .filter(([year]) => !!year)
        .map(([year, val]) => ({
          date: normDate(year),
          slaughter: val,
          production: 0,
          inventory: 0
        }))
      break
    }
    case 'europe': {
      const t = tblR(tables, 'euro_slaughter').filter((r) =>
        (r.animals_zh as string)?.includes('活牛')
      )
      const seen = new Map<string, number>()
      for (const r of t) {
        const d = normDate(String(r.year))
        seen.set(d, (seen.get(d) || 0) + num(r.value))
      }
      // 产量：优先用 DB 层按年聚合的 EU27 牛肉总计（euro_beef_prod_yearly），
      // 规避 euro_meat_prod 515k 行采样截断导致近年产量归零；缺失时回退到采样表。
      const prodByYear = new Map<string, number>()
      const yearly = tblR(tables, 'euro_beef_prod_yearly')
      if (yearly.length) {
        for (const r of yearly) {
          const yr = String((r.year as string) || '')
          if (!yr) continue
          prodByYear.set(yr, num(r.value))
        }
      } else {
        const mp = tblR(tables, 'euro_meat_prod').filter((r) => r.meat_zh === '牛肉总计')
        for (const r of mp) {
          const yr = String((r.year as string) || '')
          if (!yr) continue
          prodByYear.set(yr, (prodByYear.get(yr) || 0) + num(r.value))
        }
      }
      raw = Array.from(seen.entries()).map(([date, slaughter]) => ({
        date,
        slaughter,
        production: prodByYear.get(date.slice(0, 4)) || 0,
        inventory: 0
      }))
      break
    }
    // ── 5 国 (mexico/paraguay/japan/korea/south_africa) ──
    // 每个国家有 2 张本国采集表（96 行/表），结构各异
    case 'mexico': {
      const t = tblR(tables, 'mexico_slaughter')
      raw = t.map((r) => ({
        date: normDate(String((r.date as string) || '').slice(0, 7)),
        slaughter: num(r.head_count),
        production: num(r.carcass_weight_kg) / 1000, // kg → 吨
        inventory: 0
      }))
      break
    }
    case 'paraguay': {
      const t = tblR(tables, 'paraguay_slaughter')
      raw = t.map((r) => ({
        date: normDate(String((r.date as string) || '').slice(0, 7)),
        slaughter: num(r.head_count),
        production: num(r.carcass_weight_kg) / 1000,
        inventory: 0
      }))
      break
    }
    case 'japan': {
      // 优先使用 e-Stat API 数据，降级使用 MAFF 页面数据
      const estat = tblR(tables, 'japan_estat_slaughter')
      if (estat.length) {
        raw = estat
          .filter((r) => r.area === '全国' || !r.area)
          .map((r) => ({
            date: normDate(String((r.date as string) || '').slice(0, 7)),
            slaughter: num(r.head_count),
            production: num(r.carcass_weight_kg) / 1000,
            inventory: 0
          }))
      } else {
        const t = tblR(tables, 'japan_production')
        raw = t.map((r) => ({
          date: normDate(String((r.date as string) || '').slice(0, 7)),
          slaughter: num(r.head_count),
          production: num(r.carcass_weight_kg) / 1000,
          inventory: 0
        }))
      }
      break
    }
    case 'korea': {
      const t = tblR(tables, 'korea_hanwoo')
      raw = t.map((r) => ({
        date: normDate(String((r.date as string) || '').slice(0, 7)),
        slaughter: num(r.head_count),
        production: num(r.carcass_weight_kg) / 1000,
        inventory: 0
      }))
      break
    }
    case 'south_africa': {
      const t = tblR(tables, 'south_africa_slaughter')
      raw = t.map((r) => ({
        date: normDate(String((r.date as string) || '').slice(0, 7)),
        slaughter: num(r.head_count),
        production: num(r.carcass_weight_kg) / 1000,
        inventory: 0
      }))
      break
    }
    // ── UK: uk_slaughterings 表（head_count 为当年累计值，需转为当月值）──
    case 'uk': {
      const t = tblR(tables, 'uk_slaughterings').filter(
        (r) =>
          (r.data_type === 'slaughter' || r.data_type === 'production' || !r.data_type) &&
          r.region === 'UK'
      )
      const byDate: Record<string, { slaughter: number; production: number }> = {}
      for (const r of t) {
        const d = String((r.date as string) || '').slice(0, 7)
        if (!d) continue
        if (!byDate[d]) byDate[d] = { slaughter: 0, production: 0 }
        byDate[d].slaughter += num(r.head_count)
        byDate[d].production += num(r.production_kt) * 1000 // kt → 吨（当月值，非累计）
      }
      // head_count 为当年累计 → 逐月差分转当月值（每年1月视为当月）
      const sorted = Object.keys(byDate).sort()
      let prevSlaughter = 0
      let prevYear = ''
      const processed = sorted.map((date) => {
        const vals = byDate[date]
        const year = date.slice(0, 4)
        const monthlySlaughter = year !== prevYear ? vals.slaughter : vals.slaughter - prevSlaughter
        prevSlaughter = vals.slaughter
        prevYear = year
        return {
          date: normDate(date),
          slaughter: monthlySlaughter,
          production: vals.production,
          inventory: 0
        }
      })
      raw = processed
      break
    }
  }

  return sortByDate(
    raw.map((r) => ({
      date: r.date as string,
      slaughter: num(r.slaughter),
      production: num(r.production),
      inventory: num(r.inventory)
    }))
  )
}

// ── 4. extractInventory ──

export function extractInventory(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ProductionItem[] {
  // OWID_DEPRECATED: 2026-07-08 已删除 - 数据源迁移至 FAO
  // 原 `cattle_owid__owid_cattle_stocks` 优先逻辑已废弃（OWID 表不再加载），
  // 直接进入国别 fallback。

  // 回退到本国表
  switch (countryId) {
    case 'usa': {
      // nass_cattle_data INVENTORY（342,124 行 × 50 州 × 22 class × 6 年）—— 真实数值
      const t = tblR(tables, 'nass_cattle_data').filter(
        (r) =>
          r.commodity_desc === 'CATTLE' &&
          r.statisticcat_desc === 'INVENTORY' &&
          r.agg_level_desc === 'NATIONAL' &&
          r.class_desc === 'ALL CLASSES' &&
          r.unit_desc === 'HEAD'
      )
      const byYear: Record<string, number> = {}
      for (const r of t) {
        const yr = String((r.year as string) || '').padStart(4, '0')
        if (!yr) continue
        // Value 是字符串如 "86,662,000" — 去掉逗号转数字
        const v = num(String(r.Value).replace(/,/g, ''))
        byYear[yr] = (byYear[yr] || 0) + v
      }
      return sortByDate(
        Object.entries(byYear).map(([year, inventory]) => ({
          date: normDate(`${year}-01-01`),
          slaughter: 0,
          production: 0,
          inventory
        }))
      )
    }
    case 'canada': {
      // statcan_cattle_inventory 每条 (年份, GEO, Livestock) 有多个 Survey_date（Jan 1 / Jul 1）
      // × 多个 Farm_type（all/dairy/beef/cow-calf/feeder/feeding），会导致同一年画 12 个跳点
      // 修复：固定 Survey_date='At January 1' + Farm_type='On all cattle operations' → 1点/年
      const t = tblR(tables, 'statcan_cattle_inventory').filter(
        (r) =>
          r.GEO === 'Canada' &&
          r.Livestock === 'Total cattle' &&
          r.Survey_date === 'At January 1' &&
          r.Farm_type === 'On all cattle operations'
      )
      return sortByDate(
        t.map((r) => ({
          date: normDate(r.REF_DATE as string),
          slaughter: 0,
          production: 0,
          inventory: num(r.value)
        }))
      )
    }
    case 'new_zealand': {
      // nz_livestock: Beef/Steers/Heifers/Breeding bulls 等 head count（年度）
      // 排除 sheep/deer/horse 无关畜种
      const t = tblR(tables, 'nz_livestock').filter(
        (r) =>
          r.area === 'Total New Zealand' &&
          /Beef|Steers|Heifers|Breeding bulls|Cattle|Dairy cows/i.test(
            (r.livestock as string) || ''
          )
      )
      const byYear: Record<string, number> = {}
      for (const r of t) {
        const ym = String((r.year as string) || '').match(/(\d{4})/)
        if (!ym) continue
        byYear[ym[1]] = (byYear[ym[1]] || 0) + num(r.value)
      }
      return sortByDate(
        Object.entries(byYear).map(([year, inventory]) => ({
          date: normDate(`${year}-01-01`),
          slaughter: 0,
          production: 0,
          inventory
        }))
      )
    }
    case 'europe': {
      // 欧盟独立数据源：euro_cattle_herds_v2 表（Eurostat apro_mt_lscatl 25 国活牛头数）
      // 其他数据源（euro_slaughter/euro_meat_prod/euro_milk）不混入
      const t = tblR(tables, 'euro_cattle_herds_v2').filter(
        (r) => r.animals === 'Live bovine animals'
      )
      const byYear: Record<string, number> = {}
      for (const r of t) {
        const yr = num(r.year)
        if (!yr) continue
        byYear[yr] = (byYear[yr] || 0) + num(r.value) * 1000 // 千头 → 头
      }
      return sortByDate(
        Object.entries(byYear).map(([year, inventory]) => ({
          date: normDate(`${year}-01-01`),
          slaughter: 0,
          production: 0,
          inventory
        }))
      )
    }
    case 'australia': {
      // 澳大利亚 cattle_australia.db 没有独立的存栏量表（aus_slaughter_v2 是屠宰数而非存栏数）
      // FAO / comtrade 也没有合适的 cattle stocks 字段
      // → 返回 [] 让 EmptyState 兜底（"存栏数据暂无"）
      return []
    }
    // ── 墨西哥/巴拉圭/韩国/南非：真实存栏来自 FAOSTAT Stocks（<country>_inventory 表）──
    // ── 日本：优先 e-Stat 真实存栏（见下方 case） ──
    case 'mexico': {
      const t = tblR(tables, 'mexico_inventory')
      const byYear: Record<string, number> = {}
      for (const r of t) {
        const yr = String((r.date as string) || '').slice(0, 4)
        if (!yr) continue
        byYear[yr] = (byYear[yr] || 0) + num(r.head_count)
      }
      return sortByDate(
        Object.entries(byYear).map(([year, inv]) => ({
          date: normDate(`${year}-01-01`),
          slaughter: 0,
          production: 0,
          inventory: inv
        }))
      )
    }
    case 'paraguay': {
      const t = tblR(tables, 'paraguay_inventory')
      const byYear: Record<string, number> = {}
      for (const r of t) {
        const yr = String((r.date as string) || '').slice(0, 4)
        if (!yr) continue
        byYear[yr] = (byYear[yr] || 0) + num(r.head_count)
      }
      return sortByDate(
        Object.entries(byYear).map(([year, inv]) => ({
          date: normDate(`${year}-01-01`),
          slaughter: 0,
          production: 0,
          inventory: inv
        }))
      )
    }
    case 'japan': {
      // 优先使用 e-Stat 存栏数据
      const estatInv = tblR(tables, 'japan_estat_inventory')
      if (estatInv.length) {
        const byYear: Record<string, number> = {}
        for (const r of estatInv) {
          if (r.area !== '全国' && r.area) continue
          const yr = String((r.date as string) || '').slice(0, 4)
          if (!yr) continue
          byYear[yr] = (byYear[yr] || 0) + num(r.head_count)
        }
        return sortByDate(
          Object.entries(byYear).map(([year, inv]) => ({
            date: normDate(`${year}-01-01`),
            slaughter: 0,
            production: 0,
            inventory: inv
          }))
        )
      }
      // 降级：MAFF 数据
      const t = tblR(tables, 'japan_production')
      const byYear: Record<string, number> = {}
      for (const r of t) {
        const yr = String((r.date as string) || '').slice(0, 4)
        if (!yr) continue
        byYear[yr] = (byYear[yr] || 0) + num(r.head_count)
      }
      return sortByDate(
        Object.entries(byYear).map(([year, inv]) => ({
          date: normDate(`${year}-01-01`),
          slaughter: 0,
          production: 0,
          inventory: inv
        }))
      )
    }
    case 'korea': {
      const t = tblR(tables, 'korea_inventory')
      const byYear: Record<string, number> = {}
      for (const r of t) {
        const yr = String((r.date as string) || '').slice(0, 4)
        if (!yr) continue
        byYear[yr] = (byYear[yr] || 0) + num(r.head_count)
      }
      return sortByDate(
        Object.entries(byYear).map(([year, inv]) => ({
          date: normDate(`${year}-01-01`),
          slaughter: 0,
          production: 0,
          inventory: inv
        }))
      )
    }
    case 'south_africa': {
      const t = tblR(tables, 'south_africa_inventory')
      const byYear: Record<string, number> = {}
      for (const r of t) {
        const yr = String((r.date as string) || '').slice(0, 4)
        if (!yr) continue
        byYear[yr] = (byYear[yr] || 0) + num(r.head_count)
      }
      return sortByDate(
        Object.entries(byYear).map(([year, inv]) => ({
          date: normDate(`${year}-01-01`),
          slaughter: 0,
          production: 0,
          inventory: inv
        }))
      )
    }
    // ── UK: 无独立存栏表，用 uk_slaughterings head_count 年度聚合近似 ──
    case 'uk': {
      const t = tblR(tables, 'uk_slaughterings').filter((r) => r.region === 'UK')
      const byYear: Record<string, number> = {}
      for (const r of t) {
        const yr = String((r.date as string) || '').slice(0, 4)
        if (!yr) continue
        byYear[yr] = (byYear[yr] || 0) + num(r.head_count)
      }
      return sortByDate(
        Object.entries(byYear).map(([year, inv]) => ({
          date: normDate(`${year}-01-01`),
          slaughter: 0,
          production: 0,
          inventory: inv
        }))
      )
    }
  }

  return []
}

// ── 5. extractMultiLinePrices ──
// 接受 meta 参数，为每个 PriceSeries 补充 frequency 和 source

export function extractMultiLinePrices(
  countryId: CountryId,
  tables: Record<string, unknown[]>,
  meta: ChartMeta
): PriceSeries[] {
  const series: PriceSeries[] = []

  switch (countryId) {
    case 'brazil': {
      const t = tblR(tables, 'cepea_precos')
      const byIndicador = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        if (r.brl_arroba == null) continue
        const key = (r.indicador as string) || 'Unknown'
        if (!byIndicador.has(key)) byIndicador.set(key, [])
        byIndicador.get(key)!.push({ date: normDate(r.data as string), value: num(r.brl_arroba) })
      }
      for (const [name, data] of byIndicador) {
        if (data.length >= 1)
          series.push({
            name,
            data: sortByDate(data),
            unit: 'BRL/arroba',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'argentina': {
      const t = tblR(tables, 'magyp_cattle_price')
      const cols = [
        'TERNERO / Precio (KgVivo en Pesos)',
        'NOVILLOS / Precio (KgVivo en Pesos)',
        'NOVILLOS / Precio (Kg Vivo en Dólares)'
      ]
      for (const col of cols) {
        const data = t
          .map((r) => ({ date: normDate(r.period as string), value: num(r[col]) }))
          .filter((r) => r.value > 0)
        if (data.length >= 1)
          series.push({
            name: col.split('/')[0].trim(),
            data: sortByDate(data),
            unit: col.includes('Dólares') ? 'USD/kg' : 'ARS/kg',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'uruguay': {
      const t = tblR(tables, 'inac_precios')
      const byCat = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const key = `${r.categoria as string} (${r.tipo_precio as string})`
        if (!byCat.has(key)) byCat.set(key, [])
        byCat.get(key)!.push({
          date: normDate(`${r.year as string}-${String(r.month).padStart(2, '0')}`),
          value: num(r.value)
        })
      }
      for (const [name, data] of byCat) {
        if (data.length >= 1)
          series.push({
            name,
            data: sortByDate(data),
            unit: 'USD/kg',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'usa': {
      const t = tblR(tables, 'usda_livestock_prices').filter((r) => r.commodity_desc === 'Cattle')
      const byAttr = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const key = (r.attribute_desc as string) || 'Unknown'
        if (!byAttr.has(key)) byAttr.set(key, [])
        byAttr.get(key)!.push({
          date: normDate(`${r.year_id as string}-${String(r.month_id).padStart(2, '0')}`),
          value: num(r.amount)
        })
      }
      for (const [name, data] of byAttr) {
        if (data.length >= 1)
          series.push({
            name,
            data: sortByDate(data),
            unit: 'USD/cwt',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'australia': {
      const t = tblR(tables, 'aus_export_price_idx')
      const byIdx = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        if (r.measure !== 'Index Number') continue
        const key = (r.index as string) || 'Unknown'
        if (!byIdx.has(key)) byIdx.set(key, [])
        byIdx.get(key)!.push({ date: normDate(r.period as string), value: num(r.value) })
      }
      for (const [name, data] of byIdx) {
        if (data.length >= 1)
          series.push({
            name,
            data: sortByDate(data),
            unit: '指数',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'canada': {
      // 加拿大 FAO 肉牛生产者价格多线（年度）
      // 4 条线：PPI(2014-2016=100) / USD/吨 / CAD/吨(LCU) / SLC/吨
      // 底层表：cattle_fao__fao_prices（由 fetchCrossSourceData 拉取）
      const faoRaw = tblR(tables, 'cattle_fao__fao_prices')
      const t = faoRaw.filter(
        (r) => r.item === 'Meat of cattle with the bone, fresh or chilled (biological)'
      )
      const byElement = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const elem = r.element as string
        if (!byElement.has(elem)) byElement.set(elem, [])
        byElement
          .get(elem)!
          .push({ date: normDate(String(r.year) + '-01-01'), value: num(r.value) })
      }
      const ELEM_MAP: Record<string, { name: string; unit: string }> = {
        'Producer Price Index (2014-2016 = 100)': {
          name: 'PPI 肉牛 (2014-2016=100)',
          unit: '指数'
        },
        'Producer Price (USD/tonne)': { name: 'PPI 肉牛 (USD/吨)', unit: 'USD/吨' },
        'Producer Price (LCU/tonne)': { name: 'PPI 肉牛 (CAD/吨)', unit: 'CAD/吨' },
        'Producer Price (SLC/tonne)': { name: 'PPI 肉牛 (SLC/吨)', unit: 'SLC/吨' }
      }
      for (const [elem, data] of byElement) {
        const cleaned = data.filter((d) => d.value > 0)
        if (cleaned.length === 0) continue
        const conf = ELEM_MAP[elem] || { name: elem, unit: '' }
        series.push({
          name: conf.name,
          data: sortByDate(cleaned),
          unit: conf.unit,
          frequency: meta.frequency,
          source: meta.source
        })
      }
      // 兜底：FAO 拿不到时退回 statcan_livestock_value_per_head（仅 2 类）
      if (series.length === 0) {
        const t2 = tblR(tables, 'statcan_livestock_value_per_head').filter(
          (r) => r.GEO === 'Canada'
        )
        const byGroup = new Map<string, { date: string; value: number }[]>()
        for (const r of t2) {
          const name = (r.Livestock as string) || 'Unknown'
          if (!byGroup.has(name)) byGroup.set(name, [])
          byGroup.get(name)!.push({ date: normDate(r.REF_DATE as string), value: num(r.value) })
        }
        for (const [name, data] of byGroup) {
          if (data.length >= 1)
            series.push({
              name,
              data: sortByDate(data),
              unit: 'CAD/头',
              frequency: meta.frequency,
              source: meta.source
            })
        }
      }
      break
    }
    case 'europe': {
      // 欧盟无多线价格数据源（仅 euro_meat_prod 单位产量，不是价格）→ 接受 EmptyState
      break
    }
    case 'new_zealand': {
      // 新西兰无价格数据源（无 nz_prices 表）→ 接受 EmptyState
      break
    }
    case 'uk': {
      // UK 胴体价格按品种分组（uk_deadweight_prices）
      const t = tblR(tables, 'uk_deadweight_prices')
      const byBreed = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const breed = (r.breed as string) || 'All'
        if (!byBreed.has(breed)) byBreed.set(breed, [])
        const d = String((r.date as string) || '').slice(0, 7)
        if (!d) continue
        byBreed.get(breed)!.push({ date: normDate(d), value: num(r.price_p_per_kg) })
      }
      // 只取数据最多的前 6 个品种
      const sorted = Array.from(byBreed.entries()).sort((a, b) => b[1].length - a[1].length)
      for (const [name, data] of sorted.slice(0, 6)) {
        if (data.length >= 1) {
          // 按月取平均
          const byMonth = new Map<string, { sum: number; count: number }>()
          for (const d of data) {
            if (!byMonth.has(d.date)) byMonth.set(d.date, { sum: 0, count: 0 })
            const m = byMonth.get(d.date)!
            m.sum += d.value
            m.count += 1
          }
          const avgData = Array.from(byMonth.entries()).map(([date, vals]) => ({
            date,
            value: vals.count > 0 ? vals.sum / vals.count : 0
          }))
          series.push({
            name,
            data: sortByDate(avgData),
            unit: 'GBP/kg',
            frequency: meta.frequency,
            source: meta.source
          })
        }
      }
      break
    }
  }

  return series.slice(0, 8)
}

// ── 6. extractOhlc ──
// 期货 K 线：仅巴西 B3 有数据，其他国家返回空 + EmptyState 走 insufficient-data
export function extractOhlc(countryId: CountryId, tables: Record<string, unknown[]>): OHLCPoint[] {
  switch (countryId) {
    case 'brazil': {
      const t = tblR(tables, 'b3_bgi_futures')
      return sortByDate(
        t
          .filter((r) => r.open != null && r.close != null)
          .map((r) => ({
            date: normDate(r.refdate as string),
            open: num(r.open),
            high: num(r.high),
            low: num(r.low),
            close: num(r.close)
          }))
      )
    }
    // 其他 6 国：无期货交易所数据 → 返回空（EmptyState 显示"数据量不足"）
  }
  return []
}

// ── 7. extractCalendarHeatmap ──

export function extractCalendarHeatmap(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): CalendarHeatmapPoint[] {
  switch (countryId) {
    case 'brazil': {
      const t = tblR(tables, 'cepea_precos')
      return t
        .filter((r) => r.brl_arroba != null && r.data)
        .map((r) => ({ date: normDate(r.data as string), value: num(r.brl_arroba) }))
        .sort((a, b) => a.date.localeCompare(b.date))
    }
  }
  // 全部 6 国：把月度价格扩展为月度热力图（每月15日），不过滤条数
  const priceTrend = extractPriceTrend(countryId, tables)
  return priceTrend.map((r) => ({
    date: (r.date as string).replace(/-01$/, '-15'),
    value: num(r.value)
  }))
}

// ── 8. extractStackedSlaughter ──

export function extractStackedSlaughter(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ProductionStackItem[] {
  let raw: { date: string; categories: Record<string, number> }[] = []

  switch (countryId) {
    case 'argentina': {
      const t = tblR(tables, 'magyp_cattle_slaughter')
      raw = t.map((r) => ({
        date: normDate(r.period as string),
        categories: {
          Vaquillonas: num(r['CLASIFICACIÓN POR SEXO Y EDAD / Vaquillonas']),
          Vacas: num(r['CLASIFICACIÓN POR SEXO Y EDAD / Vacas']),
          Novillitos: num(r['CLASIFICACIÓN POR SEXO Y EDAD / Novillitos']),
          Novillos: num(r['CLASIFICACIÓN POR SEXO Y EDAD / Novillos']),
          Toros: num(r['CLASIFICACIÓN POR SEXO Y EDAD / Toros'])
        }
      }))
      break
    }
    case 'uruguay': {
      const t = tblR(tables, 'inac_faena_bovinos_mensual')
      raw = t.map((r) => ({
        date: normDate(`${r.year as string}-${String(r.month).padStart(2, '0')}`),
        categories: {
          Novillos: num(r.novillos),
          Vacas: num(r.vacas),
          Terneros: num(r.terneros),
          Toros: num(r.toros)
        }
      }))
      break
    }
    case 'australia': {
      // aus_slaughter_v2 state='Australia' 牛类 4 类（按用户原则"不要猪羊"）
      const cattleTypes = new Set([
        'Cattle (excl. calves)',
        'Calves',
        'Bulls, bullocks and steers',
        'Cows and heifers'
      ])
      const t = tblR(tables, 'aus_slaughter_v2').filter(
        (r) => r.state === 'Australia' && cattleTypes.has(r.lstock_slaught as string)
      )
      const byPeriod = new Map<string, Record<string, number>>()
      for (const r of t) {
        const key = r.period as string
        if (!byPeriod.has(key)) byPeriod.set(key, {})
        const cat = (r.lstock_slaught as string) || 'Other'
        byPeriod.get(key)![cat] = (byPeriod.get(key)![cat] || 0) + num(r.value) * 1000
      }
      raw = Array.from(byPeriod.entries()).map(([period, categories]) => ({
        date: normDate(period),
        categories
      }))
      break
    }
    // USA 已移除：牛肉供需分类（产量/消费/库存）与全球供需平衡表数据重复
    case 'canada': {
      // AAFC 联邦屠宰月度数据，按 category_en 分组
      const table = tables['canada_federal_slaughter_monthly'] as RawRow[]
      if (!table || !table.length) break
      const CATEGORY_LABELS_CN: Record<string, string> = {
        Steers: '阉牛',
        Heifers: '小母牛',
        Cows: '母牛',
        Bulls: '公牛',
        Calves: '犊牛'
      }
      const byDate = new Map<string, Record<string, number>>()
      for (const row of table) {
        if ((row.commodity_en as string) !== 'Cattle') continue
        const date = (row.month as string) + '-01'
        if (!byDate.has(date)) byDate.set(date, {})
        const cat = CATEGORY_LABELS_CN[row.category_en as string] || (row.category_en as string)
        byDate.get(date)![cat] = (byDate.get(date)![cat] || 0) + num(row.head_count)
      }
      raw = Array.from(byDate.entries()).map(([date, categories]) => ({
        date: normDate(date),
        categories
      }))
      break
    }
    default: {
      // 新西兰/欧盟 无分类屠宰表 → 接受 EmptyState
      break
    }
  }

  return sortByDate(raw)
}

// ── 9. extractProductionArea ──

export function extractProductionArea(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PricePoint[] {
  // OWID_DEPRECATED: 2026-07-08 已删除 - 数据源迁移至 FAO
  // 原 `cattle_owid__owid_beef_production` 优先逻辑已废弃（OWID 表不再加载），
  // 直接进入国别 production fallback。

  // 美国 B15 周度 0 行 → 接受 EmptyState
  if (countryId === 'usa' && !tblR(tables, 'usda_meat_supply').length) return []

  // 全部 6 国：直接复用 slaughterProduction.production 字段，不过滤空
  const sp = extractSlaughterProduction(countryId, tables)
  return sp.map((r) => ({ date: r.date as string, value: num(r.production) }))
}

// ── 10. extractDualLine ──

export function extractDualLine(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): { name: string; data: PricePoint[] }[] {
  const sp = extractSlaughterProduction(countryId, tables)
  const inv = extractInventory(countryId, tables)

  const result: { name: string; data: PricePoint[] }[] = []

  const slaughterData = sp
    .map((r) => ({ date: r.date as string, value: num(r.slaughter) }))
    .filter((r) => r.value > 0)
  if (slaughterData.length) result.push({ name: '屠宰量', data: slaughterData })

  const prodData = sp
    .map((r) => ({ date: r.date as string, value: num(r.production) }))
    .filter((r) => r.value > 0)
  if (prodData.length) result.push({ name: '产量', data: prodData })

  const invData = inv
    .map((r) => ({ date: r.date as string, value: num(r.inventory) }))
    .filter((r) => r.value > 0)
  if (invData.length) result.push({ name: '存栏量', data: invData })

  return result.slice(0, 3)
}

// ── 11. extractTradeFlow ──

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
      ['0201', '0202', '0206', '160250', '4101', '0102'].includes(r.hs_code as string)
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
    case 'south_africa':
      return _extractComtradePartnersForReporter(tables, '南非')
    case 'uk':
      return _extractComtradePartnersForReporter(tables, '英国')
  }

  return []
}

// ── 14. extractInventoryByCategory —— 存栏按畜种细分（用于 6 国切换面板） ──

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
      // statcan_cattle_inventory 按 Livestock 分组（5 类: Total/Bulls/Beef cows/Steers/Calves）
      // 修复：固定 Survey_date='At January 1' + Farm_type='On all cattle operations' → 1点/年/类
      const t = tblR(tables, 'statcan_cattle_inventory').filter(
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
      // aus_slaughter_v2 state='Australia' 牛类 4 类（按用户原则"不要猪羊鸡"）
      const cattleTypes = new Set([
        'Cattle (excl. calves)',
        'Calves',
        'Bulls, bullocks and steers',
        'Cows and heifers'
      ])
      const t = tblR(tables, 'aus_slaughter_v2').filter(
        (r) => r.state === 'Australia' && cattleTypes.has(r.lstock_slaught as string)
      )
      for (const r of t) {
        result.push({
          date: normDate(String(r.period)),
          category: (r.lstock_slaught as string) || 'Unknown',
          head: num(r.value) * 1000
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
      // statcan_cattle_inventory 13 省
      const t = tblR(tables, 'statcan_cattle_inventory').filter(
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
      const t = tblR(tables, 'aus_slaughter_v2').filter(
        (r) => r.lstock_slaught === 'Cattle (excl. calves)' && r.state !== 'Australia'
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

// ── Uruguay Weekly Dressing（30K 行 weekly 出肉率） ──
export function extractUruguayWeeklyDressing(tables: Record<string, unknown[]>) {
  const t = tblR(tables, 'inac_weekly_dressing_dcp3_bdd').filter(
    (r) =>
      r.category && (r.category === 'Novillos' || r.category === 'Vacas') && num(r.head_count) > 0
  )
  // 按月聚合（简单平均 yield4th/yield3rd，保留原始数据语义）
  const byMonth: Record<string, { head: number; y4: number; y3: number; cnt: number }> = {}
  for (const r of t) {
    const yr = String((r.year as string) || '').padStart(4, '0')
    const mo = String((r.month as string) || '').padStart(2, '0')
    if (!yr || yr === '0000' || mo === '00') continue
    const k = `${yr}-${mo}`
    if (!byMonth[k]) byMonth[k] = { head: 0, y4: 0, y3: 0, cnt: 0 }
    byMonth[k].head += num(r.head_count)
    byMonth[k].y4 += num(r.yield_4th)
    byMonth[k].y3 += num(r.yield_3rd)
    byMonth[k].cnt += 1
  }
  const out = Object.entries(byMonth)
    .map(([date, v]) => ({
      date: normDate(date + '-01'),
      category: '全部',
      head: v.head,
      // 简单平均：保留每行原始值
      yield4th: v.cnt > 0 ? v.y4 / v.cnt : 0,
      yield3rd: v.cnt > 0 ? v.y3 / v.cnt : 0
    }))
    .sort((a, b) => a.date.localeCompare(b.date))
  return out
}

// ════════════════════════════════════════════════════════════════
//  6 国补全 extractor（MX/PY/IN/JP/KR/ZA）
// ════════════════════════════════════════════════════════════════

// ── 15. extractCountryPriceSeries —— JP/KR 本国价格多线 ──

export function extractCountryPriceSeries(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  const series: PriceSeries[] = []
  switch (countryId) {
    case 'japan': {
      // 优先使用 e-Stat 价格数据
      const estatPrice = tblR(tables, 'japan_estat_price')
      if (estatPrice.length) {
        const byCategory = new Map<string, { date: string; value: number }[]>()
        for (const r of estatPrice) {
          if (r.area !== '全国' && r.area) continue
          const cat = (r.category as string) || '和牛枝肉'
          if (!byCategory.has(cat)) byCategory.set(cat, [])
          const v = num(r.price_jpy_per_kg)
          if (v > 0) byCategory.get(cat)!.push({ date: normDate(r.date as string), value: v })
        }
        for (const [name, data] of byCategory) {
          data.sort((a, b) => a.date.localeCompare(b.date))
          series.push({ name, data, unit: 'JPY/kg', frequency: '月度', source: 'e-Stat/MAFF' })
        }
        break
      }
      // 降级：MAFF 数据
      const t = tblR(tables, 'japan_production')
      if (!t.length) return []
      // 按 category 分组（如 "Wagyu"），每条一个系列
      const byCategory = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const cat = (r.category as string) || '和牛'
        if (!byCategory.has(cat)) byCategory.set(cat, [])
        const v = num(r.price_jpy_per_kg)
        if (v > 0) byCategory.get(cat)!.push({ date: normDate(r.date as string), value: v })
      }
      for (const [name, data] of byCategory) {
        data.sort((a, b) => a.date.localeCompare(b.date))
        series.push({ name, data, unit: 'JPY/kg', frequency: '月度', source: 'MAFF' })
      }
      break
    }
    case 'korea': {
      const t = tblR(tables, 'korea_hanwoo')
      if (!t.length) return []
      const byCategory = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const cat = (r.category as string) || '韩牛'
        if (!byCategory.has(cat)) byCategory.set(cat, [])
        const v = num(r.price_krw_per_kg)
        if (v > 0) byCategory.get(cat)!.push({ date: normDate(r.date as string), value: v })
      }
      for (const [name, data] of byCategory) {
        data.sort((a, b) => a.date.localeCompare(b.date))
        series.push({ name, data, unit: 'KRW/kg', frequency: '月度', source: 'KREI' })
      }
      break
    }
  }
  return series
}

// ── 16. extractGradePrices —— KR 韩牛等级分解 ──

export function extractGradePrices(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): GradePriceSeries[] {
  if (countryId !== 'korea') return []
  const t = tblR(tables, 'korea_hanwoo')
  if (!t.length) return []

  const byGrade = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const grade = r.grade as string
    if (!grade) continue // 跳过无等级行
    if (!byGrade.has(grade)) byGrade.set(grade, [])
    const v = num(r.price_krw_per_kg)
    if (v > 0) byGrade.get(grade)!.push({ date: normDate(r.date as string), value: v })
  }

  const result: GradePriceSeries[] = []
  // 韩牛等级排序：1++ > 1+ > 1 > 2 > 3
  const gradeOrder = ['1++', '1+', '1', '2', '3']
  for (const grade of gradeOrder) {
    const data = byGrade.get(grade)
    if (!data?.length) continue
    data.sort((a, b) => a.date.localeCompare(b.date))
    result.push({ grade, data, unit: 'KRW/kg' })
  }
  // 追加不在预设排序中的等级
  for (const [grade, data] of byGrade) {
    if (!gradeOrder.includes(grade) && data.length) {
      data.sort((a, b) => a.date.localeCompare(b.date))
      result.push({ grade, data, unit: 'KRW/kg' })
    }
  }
  return result
}

// ── 17. extractRegionalBreakdown —— MX/IN/ZA 按地区分解 ──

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
    case 'south_africa': {
      const t = tblR(tables, 'south_africa_slaughter')
      for (const r of t) {
        const region = r.province as string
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
    case 'south_africa': {
      const t = tblR(tables, 'south_africa_slaughter')
      for (const r of t) {
        const cat = (r.category as string) || (r.species as string) || '未分类'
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
const CUT_NAME_CN: Record<string, string> = {
  'Beef braising steak': '牛腩（炖）',
  'Beef diced': '牛肉丁',
  'Beef fillet steak': '菲力牛排',
  'Beef lean mince': '瘦牛肉馅',
  'Beef roasting joint': '烤牛肉块',
  'Beef rump steak': '臀肉牛排',
  'Beef sirloin steak': '西冷牛排',
  'Beef standard mince': '标准牛肉馅'
}

export function extractUKRetailPrices(tables: Record<string, unknown[]>): PriceSeries[] {
  const t = tblR(tables, 'uk_retail_prices')
  if (!t.length) return []

  // 按 (cut_name, month) 聚合
  const byCutMonth: Record<string, Record<string, { sum: number; count: number }>> = {}
  for (const r of t) {
    const cut = String((r.cut_name as string) || '').trim()
    const d = String((r.date as string) || '').slice(0, 7)
    if (!cut || !d) continue
    if (!byCutMonth[cut]) byCutMonth[cut] = {}
    if (!byCutMonth[cut][d]) byCutMonth[cut][d] = { sum: 0, count: 0 }
    byCutMonth[cut][d].sum += num(r.price_gbp_per_kg)
    byCutMonth[cut][d].count += 1
  }

  const series: PriceSeries[] = []
  for (const [cut, byMonth] of Object.entries(byCutMonth)) {
    const data: PricePoint[] = Object.entries(byMonth).map(([date, vals]) => ({
      date: normDate(date),
      value: vals.count > 0 ? vals.sum / vals.count : 0
    }))
    if (data.length > 0) {
      series.push({
        name: CUT_NAME_CN[cut] || cut,
        data: sortByDate(data),
        unit: 'GBP/kg',
        frequency: '月度',
        source: 'AHDB/ONS'
      })
    }
  }
  return series
}

/**
 * extractUKDeadweightByDimension — 从 uk_deadweight_prices 表按指定维度
 * （europ_grade 或 region）分组，按月聚合均价（简单平均 price_p_per_kg），
 * 返回 PriceSeries[]。
 */
export function extractUKDeadweightByDimension(
  tables: Record<string, unknown[]>,
  dimension: 'europ_grade' | 'region'
): PriceSeries[] {
  const t = tblR(tables, 'uk_deadweight_prices')
  if (!t.length) return []

  // 按 (dimension_value, month) 聚合
  const byDimMonth: Record<string, Record<string, { sum: number; count: number }>> = {}
  for (const r of t) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
    const dimVal = String((r as any)[dimension] || '').trim()
    const d = String((r.date as string) || '').slice(0, 7)
    if (!dimVal || !d) continue
    if (!byDimMonth[dimVal]) byDimMonth[dimVal] = {}
    if (!byDimMonth[dimVal][d]) byDimMonth[dimVal][d] = { sum: 0, count: 0 }
    byDimMonth[dimVal][d].sum += num(r.price_p_per_kg)
    byDimMonth[dimVal][d].count += 1
  }

  const series: PriceSeries[] = []
  for (const [dimVal, byMonth] of Object.entries(byDimMonth)) {
    const data: PricePoint[] = Object.entries(byMonth).map(([date, vals]) => ({
      date: normDate(date),
      value: vals.count > 0 ? vals.sum / vals.count : 0
    }))
    if (data.length > 0) {
      series.push({
        name: dimVal,
        data: sortByDate(data),
        unit: 'GBP/kg',
        frequency: '月度',
        source: 'AHDB'
      })
    }
  }
  return series
}

/**
 * extractUKSlaughterByDimension — 从 uk_slaughterings 表按指定维度
 * （category 或 region）分组，按月聚合 head_count（求和），
 * 返回 PriceSeries[]（name 为分组值，value 为头数）。
 */
export function extractUKSlaughterByDimension(
  tables: Record<string, unknown[]>,
  dimension: 'category' | 'region'
): PriceSeries[] {
  const tAll = tblR(tables, 'uk_slaughterings')
  if (!tAll.length) return []
  // 按类别时仅取 UK 顶层数据，避免 GB/EW/SCT/NI 子区域重复求和
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const t = dimension === 'category' ? tAll.filter((r: any) => r.region === 'UK') : tAll

  // 按 (dimension_value, month) 聚合 head_count
  const byDimMonth: Record<string, Record<string, number>> = {}
  for (const r of t) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
    const dimVal = String((r as any)[dimension] || '').trim()
    const d = String((r.date as string) || '').slice(0, 7)
    if (!dimVal || !d) continue
    if (!byDimMonth[dimVal]) byDimMonth[dimVal] = {}
    byDimMonth[dimVal][d] = (byDimMonth[dimVal][d] || 0) + num(r.head_count)
  }

  const series: PriceSeries[] = []
  for (const [dimVal, byMonth] of Object.entries(byDimMonth)) {
    const data: PricePoint[] = Object.entries(byMonth).map(([date, total]) => ({
      date: normDate(date),
      value: total
    }))
    if (data.length > 0) {
      series.push({
        name: dimVal,
        data: sortByDate(data),
        unit: '头',
        frequency: '月度',
        source: 'Defra/AHDB'
      })
    }
  }
  return series
}

// ── GAP3：六国贸易维度抽取（按 destination/origin/product 聚合贸易额+量）──

import type { TradeDimension, TradeByDimensionSeries } from '@/types/cattle-global/country'
import { PER_COUNTRY_TRADE_META } from './trade-dimension-meta'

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
 * 对六国（mexico/paraguay/korea/japan/south_africa）贸易明细表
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

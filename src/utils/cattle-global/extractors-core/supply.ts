/**
 * 供给类抽取：屠宰/产量、存栏、堆叠屠宰、产区、双线对比、乌拉圭周度出栏率。
 *
 * 从 extractors-core.ts 拆分而来（该文件 2195 行，超出 1000 行门禁上限）。
 * 依赖方向单向：本模块只依赖 `../helpers` 与类型定义，不再回头依赖聚合层。
 */

import type {
  CountryId,
  PricePoint,
  ProductionItem,
  ProductionStackItem
} from '@/types/cattle-global'

import { tblR, num, sortByDate, normDate, type RawRow } from '../helpers'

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
        slaughter: num(r['transformacion / faena total pais (cabezas)']),
        production:
          num(r['transformacion / produccion    (en miles de toneladas res con hueso)']) * 1000,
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
        // P3 列名归一化（小写+NFD）：接口返回键为 value，兼容旧大写 Value
        const v = num(String(r.Value ?? r.value).replace(/,/g, ''))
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
      // 存栏量：cattle_inventory（当前采集，~154k 行，已合并旧 statcan_cattle_inventory）
      const invTable = tblR(tables, 'cattle_inventory').filter(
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
    // ── 4 国 (mexico/paraguay/japan/korea) ──
    // 每个国家有 2 张本国采集表（96 行/表），结构各异
    case 'mexico': {
      const t = tblR(tables, 'mexico_slaughter')
      raw = t.map((r) => ({
        date: normDate(String((r.date as string) || '').slice(0, 7)),
        slaughter: num(r.head_count),
        production: num(r.carcass_weight_kg) / 1000, // kg → 吨
        // 墨西哥无真实存栏源（FAOSTAT 已停采、本土 SIAP/SENASICA 无可用数据源），
        // 用 NaN 表示「无数据」，由 use-inventory-charts 过滤，避免展示误导性的 0 线。
        inventory: NaN
      }))
      break
    }
    case 'paraguay': {
      const t = tblR(tables, 'paraguay_slaughter')
      raw = t.map((r) => ({
        date: normDate(String((r.date as string) || '').slice(0, 7)),
        slaughter: num(r.head_count),
        production: num(r.carcass_weight_kg) / 1000,
        // 巴拉圭无真实存栏源（与墨西哥同理），用 NaN 表示「无数据」，
        // 由 use-inventory-charts 过滤，避免展示误导性的 0 线（单源诚实，不混用出口/他国兜底）。
        inventory: NaN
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
        // P3 列名归一化（小写+NFD）：接口返回键为 value，兼容旧大写 Value
        const v = num(String(r.Value ?? r.value).replace(/,/g, ''))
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
      // cattle_inventory 每条 (年份, GEO, Livestock) 有多个 Survey_date（Jan 1 / Jul 1）
      // × 多个 Farm_type（all/dairy/beef/cow-calf/feeder/feeding），会导致同一年画 12 个跳点
      // 修复：固定 Survey_date='At January 1' + Farm_type='On all cattle operations' → 1点/年
      // 优先用 cattle_inventory（当前采集，~154k 行，已合并旧 statcan_cattle_inventory）
      const t = tblR(tables, 'cattle_inventory').filter(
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
    // ── 日本：优先 e-Stat 真实存栏（japan_estat_inventory）──
    // 注：墨西哥/巴拉圭/韩国/南非的 <country>_inventory 表已从 cattle_* 库移除
    // （上游 FAOSTAT Stocks 未落库），其库存图由 EmptyState 兜底，不再引用不存在的表。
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
      return []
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
          Vaquillonas: num(r['clasificacion por sexo y edad / vaquillonas']),
          Vacas: num(r['clasificacion por sexo y edad / vacas']),
          Novillitos: num(r['clasificacion por sexo y edad / novillitos']),
          Novillos: num(r['clasificacion por sexo y edad / novillos']),
          Toros: num(r['clasificacion por sexo y edad / toros'])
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
      // aus_slaughter_v2 state='Australia' 牛类 3 类（互斥切分：剔除汇总类 'Cattle (excl. calves)'，避免与 Bulls+steers / Cows+heifers 重复计算）
      const cattleTypes = new Set(['Calves', 'Bulls, bullocks and steers', 'Cows and heifers'])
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

  // 系列名带单位标识（图例/标题可直接看出单位）；Australia 的产量为牛肉产量（吨）
  const isAu = countryId === 'australia'
  const slaughterLabel = isAu ? '屠宰量（头）' : '屠宰量'
  const productionLabel = isAu ? '牛肉产量（吨）' : '产量'
  const inventoryLabel = isAu ? '存栏量（头）' : '存栏量'

  const slaughterData = sp
    .map((r) => ({ date: r.date as string, value: num(r.slaughter) }))
    .filter((r) => r.value > 0)
  if (slaughterData.length) result.push({ name: slaughterLabel, data: slaughterData })

  const prodData = sp
    .map((r) => ({ date: r.date as string, value: num(r.production) }))
    .filter((r) => r.value > 0)
  if (prodData.length) result.push({ name: productionLabel, data: prodData })

  const invData = inv
    .map((r) => ({ date: r.date as string, value: num(r.inventory) }))
    .filter((r) => r.value > 0)
  if (invData.length) result.push({ name: inventoryLabel, data: invData })

  return result.slice(0, 3)
}

// ── 11. extractTradeFlow ──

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

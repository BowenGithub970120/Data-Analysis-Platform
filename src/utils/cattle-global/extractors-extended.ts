/**
 * Extended extractors（CP5/CP6 补全 + 国别专属，35 个函数）
 * ===================
 * 从 country-aggregator.ts 拆分而来。
 *
 * 职责边界：CP5 T08.1 / CP6 T09.1 补全与国别专属 extractor（屠宰按龄/物种/屠宰场/产品/出口商/
 *          体重/奶业/批发价/育肥/州级/饲料价格/PDSI干旱/AMS LMR 等）。
 *          8 国核心图表（KPI / 价格 / 屠宰 / 存栏 / 贸易）见 extractors-core.ts。
 *
 * 包含所有 CP5 T08.1 / CP6 T09.1 的 extract 函数（编号 16-54）。
 *
 * @see extractors-core.ts — 8 国核心图表
 */

import type { EuroMeatBalanceResult, PriceSeries, ProductionStackItem } from '@/types/cattle-global'
import { tblR, num, sortByDate, normDate, type RawRow } from './helpers'
import type {
  AnnualSlaughterByDeptItem,
  AusPriceIdxItem,
  AusSlaughterVsMeatSeries,
  CategoryBreakdownItem,
  CattleFeedingSeries,
  CountryId,
  DairyAnnualItem,
  DairyByStateItem,
  DairyMilkProdItem,
  DairySituationItem,
  DairySupplySeries,
  EuroMeatProdItem,
  EuroMilkItem,
  ExportByExporterItem,
  ExportByMercadoItem,
  ExportByProductoItem,
  ExportEvolucionItem,
  FarmPriceSeries,
  FeederSupplyItem,
  HeifersHerdItem,
  MeatStatSeries,
  MonthlyWeightsBovinosItem,
  NzSlaughterItem,
  PesoCategoriaItem,
  PesoEspecieItem,
  SlaughterByEspecieItem,
  SlaughterByEstablecimientoMesItem,
  SlaughterByEstablishmentItem,
  SlaughterSerieFaenaItem,
  StateMeatProdItem,
  WeeklySlaughterBovinoItem,
  WholesalePriceSeries
} from '@/types/cattle-global'
import type {
  ComextFoodTradeItem,
  EuroBeefTradeItem,
  NassCattleOnFeedItem,
  PriceIndexItem,
  SlaughterByAgeItem,
  UyIneIpcItem,
  UyEquinosPriceItem,
  UyRheBovinoItem,
  UyRheOvinoItem,
  UyCueroPriceItem,
  UyGanadoEnPieItem,
  UyMinoristaPriceItem
} from '@/types/cattle-global/country'

// ═══════════════════════════════════════════════════════════════════════════
// CP5 T08.1: 6 国 tab 补全（18 个新 extractor —— DB 有但前端没做可视化）
// 严格原则：每张图严格用本国本地表，无则返回 [] / null，绝不混用跨源兜底
// ═══════════════════════════════════════════════════════════════════════════

/** 16. 屠宰按牛只类型（乌拉圭: Novillos/Vacas/Terneros/Toros/Vaquillonas · 澳大利亚: Cattle/Calves/Bulls/Cows/Heifers）
 *
 * 修复（2026-07-30）：原版用 inac_faena_edad 表，但该表 categoria 列只有 "Novillos"（实际是 Novillos 按牙龄细分）。
 * 改用 inac_faena_bovinos_mensual 表（FAENA_P1，活跃），该表一行/月、列为 novillos/vacas/terneros/toros/total。
 * 注：该源表无 Vaquillonas 单列（并入 Vacas）；原 inac_monthly_slaughter_serie_faena 已废弃（库内 100% 脏数据、后端无采集）。
 */
export function extractSlaughterByAge(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): SlaughterByAgeItem[] {
  const out: SlaughterByAgeItem[] = []
  if (countryId === 'uruguay') {
    // 改读 inac_faena_bovinos_mensual（FAENA_P1，活跃、数据正确）：一行/月，列为 novillos/vacas/terneros/toros/total
    // 原 inac_monthly_slaughter_serie_faena 已废弃（库内 100% 脏数据、后端无采集），故重指向此表。
    // 注：该源表无 Vaquillonas 单列，Vaquillonas 并入 Vacas。
    const t = tblR(tables, 'inac_faena_bovinos_mensual')
    for (const r of t) {
      const yr = Number(r.year)
      const mo = Number(r.month)
      if (!yr || !mo) continue
      const date = normDate(`${yr}-${String(mo).padStart(2, '0')}`)
      const novillos = num(r.novillos)
      const vacas = num(r.vacas)
      const terneros = num(r.terneros)
      const toros = num(r.toros)
      if (novillos > 0) out.push({ date, category: 'Novillos', head: novillos })
      if (vacas > 0) out.push({ date, category: 'Vacas', head: vacas })
      if (terneros > 0) out.push({ date, category: 'Terneros', head: terneros })
      if (toros > 0) out.push({ date, category: 'Toros', head: toros })
    }
  } else if (countryId === 'australia') {
    // aus_slaughter_v2 3 牛类 × state='Australia'（互斥切分：剔除汇总类 'Cattle (excl. calves)'，避免与 Bulls+steers / Cows+heifers 重复计算）
    const cattleTypes = new Set([
      'Calves',
      'Bulls, bullocks and steers',
      'Cows and heifers'
    ])
    const t = tblR(tables, 'aus_slaughter_v2').filter(
      (r) => r.state === 'Australia' && cattleTypes.has(r.lstock_slaught as string)
    )
    for (const r of t) {
      if (!r.lstock_slaught || !r.period) continue
      out.push({
        date: normDate(String(r.period)),
        category: String(r.lstock_slaught),
        head: num(r.value) * 1000
      })
    }
  }
  return sortByDate(out)
}

/** 17. Uruguay 屠宰按物种（Todas/Ovinos/Equinos 等 + 当年/去年）*/
export function extractSlaughterByEspecie(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): SlaughterByEspecieItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_faena_especie')
  const out: SlaughterByEspecieItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      category: String(r.categoria || 'Unknown'),
      cabezas: num(r.cabezas),
      cabezas_py: num(r.cabezas_py)
    })
  }
  return sortByDate(out)
}

/** 18. Uruguay 屠宰按重量/出肉率（Novillos/Terneros/Vacas/Toros × kg_pie/kg_4ta/rendimiento）*/
export function extractPesoCategoria(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PesoCategoriaItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_faena_peso_categoria')
  const out: PesoCategoriaItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      category: String(r.categoria || 'Unknown'),
      kgPie: num(r.kg_pie),
      kg4ta: num(r.kg_4ta),
      yield: num(r.rendimiento)
    })
  }
  return sortByDate(out)
}

/** 19. Uruguay 出口按大洲（AFRICA/ASIA/MERCOSUR/OCEANIA/RESTO AMERICA/RESTO EUROPA/UNION EUROPEA/USMCA）*/
export function extractExportByMercado(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ExportByMercadoItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_exportacion_mercados').filter(
    (r) => r.mercado && r.mercado !== 'Total' && r.valor === 'dolares'
  )
  const byMercado: Record<string, number> = {}
  for (const r of t) {
    byMercado[r.mercado as string] = (byMercado[r.mercado as string] || 0) + num(r.value)
  }
  return Object.entries(byMercado)
    .map(([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 15)
}

/** 20. Uruguay 出口按产品（按 (year, month, n1) 聚合时间序列）*/
export function extractExportByProducto(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ExportByProductoItem[] {
  if (countryId !== 'uruguay') return []
  // 使用 n4（最细粒度）作为产品分类，共 10 类（如 "Carnes chicas"、"Cuarto o corte..." 等）
  // 翻译由 CountryTradeSection.vue 的 PRODUCTO_MAP 统一处理
  const t = tblR(tables, 'inac_exportacion_producto')
  const byDate: Record<string, Record<string, number>> = {}
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    const cat = String(r.n4 || r.n3 || r.n2 || r.n1 || 'Otros')
    const dk = normDate(`${yr}-${String(mo).padStart(2, '0')}`)
    if (!byDate[dk]) byDate[dk] = {}
    byDate[dk][cat] = (byDate[dk][cat] || 0) + num(r.usd_mil)
  }
  // 累计 USD 总量按 category 排序
  const totals: Record<string, number> = {}
  for (const cats of Object.values(byDate)) {
    for (const [k, v] of Object.entries(cats)) totals[k] = (totals[k] || 0) + v
  }
  const top = Object.entries(totals)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 6)
    .map(([k]) => k)
  return sortByDate(
    Object.entries(byDate)
      .filter(([_, cats]) => Object.keys(cats).some((k) => top.includes(k)))
      .map(([date, categories]) => ({ date, categories }))
  )
}

/** 21. Uruguay 出口按出口商（Top 15 月度堆叠时间序列）*/
export function extractExportByExporter(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ExportByExporterItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_exportacion_exportador')
  // 改：先求 Top 15 出口商，再按 (year, month) × 出口商聚合堆叠时间序列
  const totals: Record<string, number> = {}
  for (const r of t) {
    const name = String(r.exporter || 'Unknown')
    totals[name] = (totals[name] || 0) + num(r.usd_mensual)
  }
  const top15 = new Set(
    Object.entries(totals)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 15)
      .map(([n]) => n)
  )
  const byDate: Record<string, Record<string, number>> = {}
  for (const r of t) {
    const name = String(r.exporter || 'Unknown')
    if (!top15.has(name)) continue
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    const dk = normDate(`${yr}-${String(mo).padStart(2, '0')}`)
    if (!byDate[dk]) byDate[dk] = {}
    byDate[dk][name] = (byDate[dk][name] || 0) + num(r.usd_mensual)
  }
  return sortByDate(Object.entries(byDate).map(([date, categories]) => ({ date, categories })))
}

/** 22. Uruguay 出口月度演变（bovinos/ovinos/otros/total USD 千）*/
export function extractExportEvolucion(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ExportEvolucionItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_exportacion_evolucion')
  const out: ExportEvolucionItem[] = []
  for (const r of t) {
    const yr = num(r.ano)
    const mo = num(r.mes)
    if (!yr || !mo) continue
    const bovinos = num(r.bovinos_usd_mil)
    const ovinos = num(r.ovinos_usd_mil)
    const otros = num(r.otros_usd_mil)
    // 跳过三类全为 0 的未来占位月份
    if (!bovinos && !ovinos && !otros) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      bovinos,
      ovinos,
      otros,
      total: num(r.total_usd_mil)
    })
  }
  return sortByDate(out)
}

/** 23. 加拿大农场产品价格（按 Farm_products 分组多线）
 *  farm_prices（原 statcan_farm_product_prices）没有 Canada 全国行，只有 10 省；按省平均 → 按 8 类产品
 *  之前的实现：10 省 × 8 类数据混在一起，再 slice(0,8) — 8 条曲线全是跨省跨月跳点，无法阅读
 *  修复：每个产品线 = 全国 10 省当月的算术平均值，得到 1 条干净的全国月度曲线
 */
export function extractFarmPrices(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): FarmPriceSeries[] {
  if (countryId !== 'canada') return []
  // 限定 10 省（无 Canada 全国行），按 (product, UOM) + month 分组 → 各省平均
  // 关键修复：不同 UOM（Dollars per hundredweight vs Dollars per kilolitre）不能混在一张图
  //   牛奶 (Dollars per kilolitre) 单位是体积，与百公斤活重完全不同量纲
  //   按 (product, UOM) 组合分图
  const t = tblR(tables, 'farm_prices')
  const sumByKey = new Map<string, Map<string, { sum: number; cnt: number }>>()
  for (const r of t) {
    const product = r.Farm_products || 'Unknown'
    const uom = String(r.UOM || 'Unknown')
    if (!uom) continue
    const ym = String(r.REF_DATE || '').slice(0, 7) // YYYY-MM
    if (!ym || ym.length < 7) continue
    const key = `${product}（${uom}）`
    if (!sumByKey.has(key)) sumByKey.set(key, new Map())
    const m = sumByKey.get(key)!
    if (!m.has(ym)) m.set(ym, { sum: 0, cnt: 0 })
    const cell = m.get(ym)!
    cell.sum += num(r.value)
    cell.cnt += 1
  }
  const series: FarmPriceSeries[] = []
  for (const [key, m] of sumByKey) {
    const data: { date: string; value: number }[] = []
    for (const [ym, cell] of m) {
      if (cell.cnt === 0) continue
      data.push({ date: `${ym}-01`, value: cell.sum / cell.cnt })
    }
    if (data.length >= 12) {
      // 至少 1 年数据才画（避免孤立点）
      // 提取 UOM 出来单独放 unit 字段
      const uomMatch = key.match(/（(.+?)）$/)
      const uom = uomMatch ? uomMatch[1] : 'CAD/百公斤'
      const productName = key.replace(/（.+?）$/, '')
      // 翻译为中文单位
      const unitZh =
        uom === 'Dollars per hundredweight'
          ? 'CAD/cwt'
          : uom === 'Dollars per kilolitre'
            ? 'CAD/千升'
            : uom
      series.push({
        name: productName,
        data: sortByDate(data),
        unit: unitZh
      })
    }
  }
  return series.slice(0, 8)
}

/** 25. 加拿大饲料作物种植面积（玉米/大豆/转基因，2017-2026 年度）
 *  用途：肉牛上游饲料背景，按 Type_of_crop 分组 4 类产品
 *  修复：原版把 8 种 Harvest_disposition（Seeded/Harvested/Yield/Production × 2 单位）混进同一条曲线
 *  正确做法：固定 Harvest_disposition='Seeded area (acres)' + GEO='Canada' 全国，按 Type_of_crop 分 4 条线
 */
export function extractCanadaCropAcreage(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  if (countryId !== 'canada') return []
  // 过滤：加拿大全国 + 播种面积英亩（4 类 × 27 年 = 108 行）
  const t = tblR(tables, 'statcan_crop_acreage').filter(
    (r) => r.GEO === 'Canada' && r.Harvest_disposition === 'Seeded area (acres)'
  )
  const byCrop = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const name = String(r.Type_of_crop || 'Unknown')
    if (!byCrop.has(name)) byCrop.set(name, [])
    byCrop.get(name)!.push({ date: normDate(r.REF_DATE as string), value: num(r.value) })
  }
  const series: PriceSeries[] = []
  for (const [name, data] of byCrop) {
    if (data.length >= 5) {
      series.push({
        name,
        data: sortByDate(data),
        unit: '英亩'
      })
    }
  }
  return series
}

/** 26. 加拿大种子压榨量（大豆/菜籽，2017-2025）
 *  用途：肉牛蛋白饲料背景，按 Commodity 分组
 *  修复：原版没过滤 GEO，把 Canada + United States 混在一起画；现限定 GEO='Canada'
 *  进一步过滤 Process='Seed crushed'（按"种子压榨量"语义；同表还有 Oil produced/Meal produced 副产品）
 */
export function extractCanadaSeedCrush(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  if (countryId !== 'canada') return []
  const t = tblR(tables, 'statcan_seed_crush').filter(
    (r) => r.GEO === 'Canada' && r.Process === 'Seed crushed'
  )
  const byCom = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const name = String(r.Commodity || 'Unknown')
    const v = num(r.value)
    if (v === 0) continue // 0 值视为缺失（StatsCan 用 0 表示未披露）
    if (!byCom.has(name)) byCom.set(name, [])
    byCom.get(name)!.push({ date: normDate(r.REF_DATE as string), value: v })
  }
  const series: PriceSeries[] = []
  for (const [name, data] of byCom) {
    if (data.length >= 12) {
      series.push({
        name,
        data: sortByDate(data),
        unit: '吨'
      })
    }
  }
  return series
}

/** 25. USA 奶业年度（1980-至今 13 个 data_item）*/
export function extractDairyAnnual(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): DairyAnnualItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_dairy_annual')
  const out: DairyAnnualItem[] = []
  for (const r of t) {
    // 跳过 value 为 'NA' 的行（USDA 表示无数据），避免 num() 把 'NA' 转为 0
    if (String(r.value).trim().toUpperCase() === 'NA') continue
    out.push({
      date: normDate(String(r.year || '')),
      dataItem: String(r.data_item || 'Unknown'),
      value: num(r.value),
      unit: String(r.units || r.unit || '未知单位'),
      category: String(r.category || '')
    })
  }
  return sortByDate(out)
}

/** 26. USA 50 州奶用母牛（usda_dairy_cows_state 13K 行）*/
export function extractDairyByState(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): DairyByStateItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_dairy_cows_state').filter(
    (r) => r.table === 'Milk cows' && r.region && r.state
  )
  const out: DairyByStateItem[] = []
  for (const r of t) {
    out.push({
      date: normDate(String(r.year || '')),
      state: String(r.state || 'Unknown'),
      value: num(r.value)
    })
  }
  return out
}

/** 27. USA 奶品供给（usda_dairy_milk_supply + usda_dairy_product_supply）按 product 分组 */
export function extractDairySupply(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): DairySupplySeries[] {
  if (countryId !== 'usa') return []
  const t1 = tblR(tables, 'usda_dairy_milk_supply').filter((r) => r.frequency === 'Annual')
  const t2 = tblR(tables, 'usda_dairy_product_supply').filter((r) => r.frequency === 'Annual')
  const byKey = new Map<string, { date: string; value: number }[]>()
  for (const r of t1) {
    if (String(r.quantity).trim().toUpperCase() === 'NA') continue
    const key = `${r.product} / ${r.category}`
    if (!byKey.has(key)) byKey.set(key, [])
    byKey.get(key)!.push({ date: normDate(String(r.year || '')), value: num(r.quantity) })
  }
  for (const r of t2) {
    if (String(r.quantity).trim().toUpperCase() === 'NA') continue
    const key = `${r.product} / ${r.category}`
    if (!byKey.has(key)) byKey.set(key, [])
    byKey.get(key)!.push({ date: normDate(String(r.year || '')), value: num(r.quantity) })
  }
  const series: DairySupplySeries[] = []
  for (const [name, data] of byKey) {
    if (data.length >= 1) series.push({ name, data: sortByDate(data) })
  }
  return series.slice(0, 8)
}

/** 28. USA 批发价（usda_wholesale_prices 切 Beef/Pork）*/
export function extractWholesalePrices(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): WholesalePriceSeries[] {
  if (countryId !== 'usa') return []
  // 只保留牛肉类（Beef / Veal）—— 排除猪/羊/禽/蛋（用户要求"只显示牛"）
  const t = tblR(tables, 'usda_wholesale_prices').filter(
    (r) => r.commodity_desc === 'Beef' || r.commodity_desc === 'Veal'
  )
  const byKey = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const key = `${r.commodity_desc} / ${r.attribute_desc}`
    if (!byKey.has(key)) byKey.set(key, [])
    byKey.get(key)!.push({
      date: normDate(`${r.year_id}-${String(r.month_id).padStart(2, '0')}`),
      value: num(r.amount)
    })
  }
  const series: WholesalePriceSeries[] = []
  for (const [name, data] of byKey) {
    if (data.length >= 1) {
      series.push({
        name,
        data: sortByDate(data),
        unit: 'USD/cwt'
      })
    }
  }
  return series.slice(0, 8)
}

/** 29. USA 肉类产量多指标（usda_meat_stats 切 Cold storage / Commercial production）*/
export function extractMeatStats(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): MeatStatSeries[] {
  if (countryId !== 'usa') return []
  // 提取牛肉相关指标：冷库库存 + 平均活重/胴体重
  // 仅取月度数据（timeperiod_id 1-12），排除季度/年度汇总
  const t = tblR(tables, 'usda_meat_stats').filter(
    (r) =>
      Number(r.timeperiod_id) >= 1 &&
      Number(r.timeperiod_id) <= 12 &&
      ((r.commodity_desc === 'Beef' && r.attribute_desc === 'Cold storage') ||
        ((r.commodity_desc === 'Cattle' ||
          r.commodity_desc === 'Steers' ||
          r.commodity_desc === 'Heifers' ||
          r.commodity_desc === 'Bulls and stags' ||
          r.commodity_desc === 'Cows' ||
          r.commodity_desc === 'Calves') &&
          (String(r.attribute_desc).includes('weight') ||
            String(r.attribute_desc).includes('Weight'))))
  )
  const byKey = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const key = `${r.commodity_desc} / ${r.attribute_desc}`
    if (!byKey.has(key)) byKey.set(key, [])
    byKey.get(key)!.push({
      date: normDate(`${r.year_id}-${String(r.timeperiod_id).padStart(2, '0')}`),
      value: num(r.amount)
    })
  }
  const series: MeatStatSeries[] = []
  for (const [name, data] of byKey) {
    if (data.length >= 1) {
      series.push({
        name,
        data: sortByDate(data),
        unit: '百万磅'
      })
    }
  }
  return series.slice(0, 8)
}

/** 30. USA 育肥成本（usda_cattle_feeding 切 'Prices:' 开头 attribute）*/
export function extractCattleFeeding(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): CattleFeedingSeries[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_cattle_feeding').filter((r) =>
    String(r.attribute_desc || '').startsWith('Prices:')
  )
  const byKey = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const key = `${r.attribute_desc} / ${r.geography_desc}`
    if (!byKey.has(key)) byKey.set(key, [])
    byKey.get(key)!.push({ date: normDate(String(r.year_id || '')), value: num(r.amount) })
  }
  const series: CattleFeedingSeries[] = []
  for (const [name, data] of byKey) {
    if (data.length >= 1) {
      series.push({
        name,
        data: sortByDate(data),
        unit: '美元/单位'
      })
    }
  }
  return series
}

/** 31. USA 母牛存栏演变（usda_heifers_herd 1月1日 × attribute）*/
export function extractHeifersHerd(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): HeifersHerdItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_heifers_herd').filter(
    (r) => r.table_name === 'January 1 cattle inventory'
  )
  const out: HeifersHerdItem[] = []
  for (const r of t) {
    out.push({
      date: normDate(String(r.year_id || '')),
      attribute: String(r.attribute_desc || 'Unknown'),
      value: num(r.amount),
      unit: String(r.unit_desc || '未知单位')
    })
  }
  return sortByDate(out)
}

/** 32. AUS 州肉品产量（aus_meat_prod_v2 按 state × Beef/Veal）*/
export function extractStateMeatProd(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): StateMeatProdItem[] {
  if (countryId !== 'australia') return []
  const t = tblR(tables, 'aus_meat_prod_v2').filter(
    (r) => r.lstock_meat === 'Beef' && r.state !== 'Australia'
  )
  const out: StateMeatProdItem[] = []
  for (const r of t) {
    out.push({
      date: normDate(String(r.period || '')),
      state: String(r.state || 'Unknown'),
      value: num(r.value)
    })
  }
  return out
}

/** 33. AUS 出口价格指数（aus_export_price_idx 已部分被 extractPriceTrend 复用；这里返回全部指标）*/
export function extractAusExportPriceIdx(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): AusPriceIdxItem[] {
  if (countryId !== 'australia') return []
  const t = tblR(tables, 'aus_export_price_idx').filter((r) => r.measure === 'Index Number')
  const out: AusPriceIdxItem[] = []
  for (const r of t) {
    out.push({
      date: normDate(String(r.period || '')),
      index: String(r.index_desc || r.index || 'Unknown'),
      value: num(r.value)
    })
  }
  return sortByDate(out)
}

/** 34. NZ 周度屠宰按 type（nz_weekly_slaughter 7 种 type）*/
export function extractNzSlaughterByType(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): NzSlaughterItem[] {
  if (countryId !== 'new_zealand') return []
  // 只保留牛类（Steer/Heifer/Cow/Bull/Calf/Bobby Veal/Total Beef）—— 排除羊/鹿/马/山羊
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
  const out: NzSlaughterItem[] = []
  for (const r of t) {
    const season = String(r.season || '')
    const week = String(r.week || '').padStart(2, '0')
    if (!season || !week) continue
    // NZ 屠宰季从 10 月开始：season='2024-2025' 起始年=2024, W01≈10月第1周
    const startYear = parseInt(season.split('-')[0]) || 2000
    const weekNum = parseInt(String(r.week)) || 1
    // 10月1日 + (weekNum-1)*7 天 → YYYY-MM-DD
    const d = new Date(startYear, 9, 1 + (weekNum - 1) * 7) // month=9 = 10月
    const dateStr = d.toISOString().slice(0, 10)
    out.push({
      date: dateStr,
      type: String(r.type),
      area: String(r.area),
      thisperiod: num(r.thisperiod)
    })
  }
  return out
}

/** 35. EU 肉品产量多指标（euro_meat_prod 仅保留牛肉，按 meat_zh × year）*/
export function extractEuroMeatProd(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): EuroMeatProdItem[] {
  if (countryId !== 'europe') return []
  const t = tblR(tables, 'euro_meat_prod').filter(
    (r) => r.meat_zh === '牛肉总计' || r.meat_zh === '牛肉'
  )
  const out: EuroMeatProdItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    if (!yr) continue
    // r.period 已是 "YYYY-MM" 格式，直接传 normDate
    out.push({
      date: normDate(String(r.period || '')),
      meat: String(r.meat_zh || 'Unknown'),
      value: num(r.value),
      unit: String(r.unit || '未知单位')
    })
  }
  return sortByDate(out)
}

/** 36. EU 牛奶多指标（euro_milk 按 dairyprod_zh × year）*/
export function extractEuroMilk(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): EuroMilkItem[] {
  if (countryId !== 'europe') return []
  const t = tblR(tables, 'euro_milk')
  const out: EuroMilkItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    if (!yr) continue
    out.push({
      date: normDate(String(yr)),
      product: String(r.dairyprod_zh || 'Unknown'),
      value: num(r.value),
      unit: String(r.unit || '未知单位')
    })
  }
  return sortByDate(out)
}

/**
 * EU 牛肉屠宰量（euro_meat_balance 孤儿表 → 现接入 EU Tab）。
 * 该表名义为"肉类平衡表"，实测仅含 SLAUGHT（屠宰）分量（无消费/进口/出口），
 * 故此处只取 B1000（牛肉）× SLAUGHT，按成员国/年展示：EU27 总量趋势 + 各成员国排名。
 */
export function extractEuroMeatBalance(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): EuroMeatBalanceResult {
  const empty: EuroMeatBalanceResult = {
    has: false,
    latestYear: null,
    eu27Trend: [],
    eu27TrendTonne: [],
    topStates: []
  }
  if (countryId !== 'europe') return empty
  const t = tblR(tables, 'euro_meat_balance').filter(
    (r) => r.meat_item_es === 'B1000' && r.balance_item_es === 'SLAUGHT'
  )
  if (!t.length) return empty
  const latestYear = Math.max(...t.map((r) => num(r.year)))
  const eu27Trend = t
    .filter((r) => r.geo_es === 'EU27_2020' && r.unit === 'THS_HD')
    .map((r) => ({ date: String(num(r.year)), value: num(r.value) }))
    .sort((a, b) => a.date.localeCompare(b.date))
  const eu27TrendTonne = t
    .filter((r) => r.geo_es === 'EU27_2020' && r.unit === 'THS_T')
    .map((r) => ({ date: String(num(r.year)), value: num(r.value) }))
    .sort((a, b) => a.date.localeCompare(b.date))
  const topStates = t
    .filter((r) => r.geo_es !== 'EU27_2020' && num(r.year) === latestYear && r.unit === 'THS_HD')
    .map((r) => ({ geo: String(r.geo_es), value: num(r.value) }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 15)
  return { has: true, latestYear, eu27Trend, eu27TrendTonne, topStates }
}

// ═══════════════════════════════════════════════════════════════════════════
// CP6 T09.1: 6 国 tab 全量补全 —— DB 有但前端没做可视化
// 严格原则：每张图严格用本国本地表（tblR(tables, 'xx')），无则返回 []，
//          绝不混用跨源兜底；切片≤20 控制 series 数量
// ═══════════════════════════════════════════════════════════════════════════

/** 37. URU 屠宰按屠宰场 top 15（inac_faena_establecimiento 累计头数）*/
export function extractSlaughterByEstablishment(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): SlaughterByEstablishmentItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_faena_establecimiento')
  // 1) 累计求 Top 15 屠宰场
  const totals: Record<string, number> = {}
  for (const r of t) {
    const name = String(r.establecimiento || 'Unknown')
    totals[name] = (totals[name] || 0) + num(r.total)
  }
  const top15 = new Set(
    Object.entries(totals)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 15)
      .map(([n]) => n)
  )
  // 2) 按 (year, month) × 屠宰场 Top 15 堆叠时间序列
  const byDate: Record<string, Record<string, number>> = {}
  for (const r of t) {
    const name = String(r.establecimiento || 'Unknown')
    if (!top15.has(name)) continue
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    const dk = normDate(`${yr}-${String(mo).padStart(2, '0')}`)
    if (!byDate[dk]) byDate[dk] = {}
    byDate[dk][name] = (byDate[dk][name] || 0) + num(r.total)
  }
  return sortByDate(Object.entries(byDate).map(([date, categories]) => ({ date, categories })))
}

/** 38. URU 屠宰按屠宰场月度堆叠（inac_faena_establecimiento_mes）*/
export function extractSlaughterByEstablecimientoMes(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): SlaughterByEstablecimientoMesItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_faena_establecimiento_mes').filter(
    (r) => num(r.year) >= 2018 // 仅取近 7 年，避免数据过密
  )
  const out: SlaughterByEstablecimientoMesItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      establishment: String(r.establecimiento || 'Unknown'),
      cabezas: num(r.cabezas)
    })
  }
  return out
}

/** 39. URU 屠宰按物种×重量/出肉率（inac_faena_peso_especie）*/
export function extractPesoEspecie(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PesoEspecieItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_faena_peso_especie')
  const out: PesoEspecieItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      species: String(r.especie || 'Unknown'),
      kgPie: num(r.kg_pie),
      kg4ta: num(r.kg_4ta),
      yield: num(r.rendimiento)
    })
  }
  return sortByDate(out)
}

/** 40. URU 屠宰序列月度×屠宰场 top 10（inac_faena_establecimiento_mes）*/
export function extractSlaughterSerieFaena(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): SlaughterSerieFaenaItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_faena_establecimiento_mes')
  // 活跃表（year/month 整数，establecimiento/cabezas），直接解析
  const byEst: Record<string, number> = {}
  const byEstDate: Record<string, Record<string, number>> = {}
  for (const r of t) {
    const yr = String(r.year || '').replace('.0', '')
    const mo = String(r.month || '').replace('.0', '')
    const est = String(r.establecimiento || '').trim()
    const tot = Number(String(r.cabezas || '').replace(/[^0-9.-]/g, ''))
    if (!yr.match(/^\d{4}$/) || !mo.match(/^\d{1,2}$/) || !est || !tot) continue
    byEst[est] = (byEst[est] || 0) + tot
    const dk = `${yr}-${mo.padStart(2, '0')}`
    if (!byEstDate[dk]) byEstDate[dk] = {}
    byEstDate[dk][est] = tot
  }
  // top 10 屠宰场
  const top10 = Object.entries(byEst)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 10)
    .map(([e]) => e)
  const out: SlaughterSerieFaenaItem[] = []
  for (const dk of Object.keys(byEstDate).sort()) {
    for (const est of top10) {
      const v = byEstDate[dk][est]
      if (v) out.push({ date: normDate(dk), establishment: est, total: v })
    }
  }
  return out
}

/** 41. URU 月度体重（inac_faena_peso_categoria — 月度×类别 kg_pie/kg_4ta/rendimiento）*/
export function extractMonthlyWeightsBovinos(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): MonthlyWeightsBovinosItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_faena_peso_categoria')
  const out: MonthlyWeightsBovinosItem[] = []
  for (const r of t) {
    const yr = String(r.year || '').replace('.0', '')
    const mo = String(r.month || '').replace('.0', '')
    const cat = String(r.categoria || '').trim()
    if (!yr.match(/^\d{4}$/) || !mo.match(/^\d{1,2}$/) || !cat) continue
    out.push({
      date: normDate(`${yr}-${mo.padStart(2, '0')}`),
      category: cat,
      liveWeight: Number(String(r.kg_pie || '').replace(/[^0-9.-]/g, '')) || 0,
      hookWeight: Number(String(r.kg_4ta || '').replace(/[^0-9.-]/g, '')) || 0,
      yieldPct: Number(String(r.rendimiento || '').replace(/[^0-9.-]/g, '')) || 0
    })
  }
  return sortByDate(out)
}

/** 42. URU 周度屠宰（inac_weekly_slaughter_bovinos — 2005-至今 1100+ 周）*/
export function extractWeeklySlaughterBovinos(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): WeeklySlaughterBovinoItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_weekly_slaughter_bovinos')
  const out: WeeklySlaughterBovinoItem[] = []
  for (const r of t) {
    const sd = String(r.start_date || '').slice(0, 10)
    if (!sd.match(/^\d{4}-\d{2}-\d{2}$/)) continue
    out.push({
      date: sd,
      novillos: num(r.novillos),
      vacas: num(r.vacas),
      vaquillonas: num(r.vaquillonas),
      terneros: num(r.terneros),
      toros: num(r.toros),
      total: num(r.total)
    })
  }
  return out.sort((a, b) => a.date.localeCompare(b.date))
}

/** 44. URU 年度屠宰按部门（3 表合一 1991-至今）*/
export function extractAnnualSlaughterByDept(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): AnnualSlaughterByDeptItem[] {
  if (countryId !== 'uruguay') return []
  const out: AnnualSlaughterByDeptItem[] = []
  for (const tname of [
    'inac_annual_slaughter_faenaxdpto_1991_al_2000',
    'inac_annual_slaughter_faenaxdpto_2001',
    'inac_annual_slaughter_faenaxdpto_2002_en_adelante'
  ]) {
    const t = tblR(tables, tname)
    for (const r of t) {
      const yr = String(r.year || '').replace('.0', '')
      if (!yr.match(/^\d{4}$/)) continue
      out.push({
        date: normDate(`${yr}-01-01`),
        department: String(r.department || 'Unknown'),
        category: String(r.category || 'Unknown'),
        head: num(r.head_count)
      })
    }
  }
  return out.sort((a, b) => a.date.localeCompare(b.date))
}

/** 44b. URU 年度屠宰按省份（3 表合一 1991-至今，按年份×省份堆叠）
 *
 * 修复（2026-07-30）：原版用 inac_annual_slaughter_tabla_din_mica_1 透视表（2026-09-08 已删表，由 3 张年度明细表取代），
 * 但该表只有 1991-2000 年数据。改用 3 表合一（与 extractAnnualSlaughterByDept 同源），
 * 覆盖 1991-至今完整年份范围，按年份×省份聚合为 ProductionStackItem 格式。
 */
export function extractSlaughterByDeptPivot(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ProductionStackItem[] {
  if (countryId !== 'uruguay') return []
  const byYear = new Map<string, Record<string, number>>()
  for (const tname of [
    'inac_annual_slaughter_faenaxdpto_1991_al_2000',
    'inac_annual_slaughter_faenaxdpto_2001',
    'inac_annual_slaughter_faenaxdpto_2002_en_adelante'
  ]) {
    const t = tblR(tables, tname)
    for (const r of t) {
      const yr = String(r.year || '').replace('.0', '')
      if (!yr.match(/^\d{4}$/)) continue
      const dept = String(r.department || '').trim()
      if (!dept || dept === 'Total general') continue
      if (!byYear.has(yr)) byYear.set(yr, {})
      byYear.get(yr)![dept] = (byYear.get(yr)![dept] || 0) + num(r.head_count)
    }
  }
  const out: ProductionStackItem[] = []
  for (const [yr, depts] of byYear) {
    out.push({ date: normDate(`${yr}-01-01`), categories: depts })
  }
  return out.sort((a, b) => a.date.localeCompare(b.date))
}

/** 45. USA 奶业多指标（usda_dairy_milk_prod — 5 data_item）*/
export function extractDairyMilkProd(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): DairyMilkProdItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_dairy_milk_prod')
  const out: DairyMilkProdItem[] = []
  for (const r of t) {
    const yr = String(r.year || '').replace(/[^0-9]/g, '')
    if (!yr.match(/^\d{4}$/)) continue
    out.push({
      date: normDate(`${yr}-01-01`),
      dataItem: String(r.data_item || 'Unknown'),
      value: num(r.value),
      unit: String(r.unit || r.units || '未知单位')
    })
  }
  return sortByDate(out)
}

/** 46. USA 奶业状况（usda_dairy_situation — 23 data_item × 10 category）*/
export function extractDairySituation(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): DairySituationItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_dairy_situation')
  const out: DairySituationItem[] = []
  for (const r of t) {
    const yr = String(r.year || '').replace(/[^0-9]/g, '')
    if (!yr.match(/^\d{4}$/)) continue
    out.push({
      date: normDate(`${yr}-01-01`),
      category: String(r.category || 'Unknown'),
      dataItem: String(r.data_item || 'Unknown'),
      value: num(r.value),
      unit: String(r.unit || '未知单位')
    })
  }
  return sortByDate(out)
}

/** 47. USA 育肥牛供给（usda_feeder_supply — 年度 × 16 attribute）*/
export function extractFeederSupply(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): FeederSupplyItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_feeder_supply')
  const out: FeederSupplyItem[] = []
  for (const r of t) {
    const yr = String(r.year_id || '').replace(/[^0-9]/g, '')
    if (!yr.match(/^\d{4}$/)) continue
    out.push({
      date: normDate(`${yr}-01-01`),
      attribute: String(r.attribute_desc || 'Unknown'),
      value: num(r.amount),
      unit: String(r.unit_desc || '未知单位')
    })
  }
  return sortByDate(out)
}

// ═══════════════════════════════════════════════════════════════════════════
// 5 国全量补全（USA / CAN / AUS / NZL / EU 14 张新 extractor）
// 按 2026-07-09 用户要求"都显示，重复的任选一个，不要猪羊，都要接"
// ═══════════════════════════════════════════════════════════════════════════

/** 48. USA 牛屠宰按年（usda_livestock_slaughter —— 综合多表后选 1 张）*/
export function extractUsaSlaughterByYear(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ProductionStackItem[] {
  if (countryId !== 'usa') return []
  // 用 usda_livestock_slaughter（434 行，覆盖所有畜种但 Cattle 主体）
  // 排除猪羊（用户要求"不要猪羊"）
  const t = tblR(tables, 'usda_livestock_slaughter').filter((r) => r.commodity_desc === 'Cattle')
  const byYear = new Map<string, Record<string, number>>()
  for (const r of t) {
    const key = String(r.year_id || '')
    if (!key) continue
    if (!byYear.has(key)) byYear.set(key, {})
    const cat = String(r.attribute_desc || 'Other')
    byYear.get(key)![cat] = (byYear.get(key)![cat] || 0) + num(r.amount)
  }
  return sortByDate(
    Array.from(byYear.entries()).map(([year, categories]) => ({
      date: normDate(`${year}-01-01`),
      categories
    }))
  )
}

/** 49. CAN 6 张本地表（crop / hog / greenhouse / seed / sheep 暂不接）*/
// CAN crop_acreage / hog_carcass_grades / hog_stats / greenhouse_ops / greenhouse_plants / seed_crush / sheep_supply_disp
// 用户要求"都要接"——但这些不是牛数据，需要单独建 KPI。
// 当前实现：只接 cattle_supply_disp（已在 extractStackedSlaughter 里），其余表跳过不接
// 原因：cattle_global tab 只看牛相关数据，杂项数据（如 hog、greenhouse）不接入主视图

/** 50. AUS 屠宰 vs 肉产（双指标对比）*/
export function extractAusSlaughterVsMeat(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): AusSlaughterVsMeatSeries {
  if (countryId !== 'australia')
    return {
      slaughter: { name: '屠宰量（头）', data: [] },
      production: { name: '牛肉产量（吨）', data: [] }
    }
  const sl = tblR(tables, 'aus_slaughter_v2').filter(
    (r) => r.lstock_slaught === 'Cattle (excl. calves)' && r.state === 'Australia'
  )
  const mp = tblR(tables, 'aus_meat_prod_v2').filter(
    (r) => r.lstock_meat === 'Beef' && r.state === 'Australia'
  )
  const slBy: Record<string, number> = {}
  for (const r of sl) {
    const k = normDate(r.period as string)
    if (!k) continue
    slBy[k] = (slBy[k] || 0) + num(r.value) * 1000
  }
  const mpBy: Record<string, number> = {}
  for (const r of mp) {
    const k = normDate(r.period as string)
    if (!k) continue
    mpBy[k] = (mpBy[k] || 0) + num(r.value)
  }
  const allKeys = Array.from(new Set([...Object.keys(slBy), ...Object.keys(mpBy)])).sort()
  if (!allKeys.length)
    return {
      slaughter: { name: '屠宰量（头）', data: [] },
      production: { name: '牛肉产量（吨）', data: [] }
    }
  return {
    slaughter: {
      name: '屠宰量（头）',
      data: allKeys.map((k) => ({ date: k, value: slBy[k] || 0 }))
    },
    production: {
      name: '牛肉产量（吨）',
      data: allKeys.map((k) => ({ date: k, value: mpBy[k] || 0 }))
    }
  }
}

/** 51. NZL 周度屠宰（按类型：牛）*/
export function extractNzSlaughterByTypeAndArea(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ProductionStackItem[] {
  if (countryId !== 'new_zealand') return []
  // 列说明：season='2025-2026' + week=1-52 + type=Steer/Heifer/Cow/Bull/Total Beef/Bobby Veal
  // 排除 pig/sheep/deer/horse/goat —— 只保留 cattle
  const cattleTypes = new Set(['Steer', 'Heifer', 'Cow', 'Bull', 'Total Beef', 'Bobby Veal'])
  const t = tblR(tables, 'nz_weekly_slaughter').filter(
    (r) => cattleTypes.has(r.type as string) && r.area === 'National' && r.category === 'Main'
  )
  // 按 (season-Wxx) × type 聚合
  const byWeek = new Map<string, Record<string, number>>()
  for (const r of t) {
    const season = String(r.season || '')
    const week = String(r.week || '').padStart(2, '0')
    if (!season || !week) continue
    // NZ 屠宰季从 10 月开始：season='2024-2025' 起始年=2024, W01≈10月第1周
    const startYear = parseInt(season.split('-')[0]) || 2000
    const weekNum = parseInt(String(r.week)) || 1
    const d = new Date(startYear, 9, 1 + (weekNum - 1) * 7) // month=9 = 10月
    const k = d.toISOString().slice(0, 10)
    if (!byWeek.has(k)) byWeek.set(k, {})
    const type = String(r.type || 'Other')
    byWeek.get(k)![type] = (byWeek.get(k)![type] || 0) + num(r.thisperiod)
  }
  return sortByDate(
    Array.from(byWeek.entries()).map(([date, categories]) => ({ date, categories }))
  )
}

/** 52. EU 猪屠宰（euro_slaughter）— 不用（用户要求"不要猪羊"）*/

/** 53. EU 猪存栏（euro_pig_herds）— 不用（用户要求"不要猪羊"）*/

// ═══════════════════════════════════════════════════════════════════════════
// 55. FAO 饲料原料价格（玉米/大豆/小麦/大麦/燕麦/高粱）
// ═══════════════════════════════════════════════════════════════════════════

/** FAO 饲料原料品种列表 */
const FORAGE_ITEMS = ['Maize (corn)', 'Soya beans', 'Wheat', 'Barley', 'Oats', 'Sorghum'] as const

/** 国家ID → FAO area 字段映射 */
const COUNTRY_AREA_MAP: Record<string, string> = {
  brazil: 'Brazil',
  argentina: 'Argentina',
  uruguay: 'Uruguay',
  usa: 'United States of America',
  canada: 'Canada',
  australia: 'Australia',
  new_zealand: 'New Zealand'
}

import { resolveFaoItemName } from './fao-item-dict'

/** 提取 FAO 饲料原料生产者价格 (USD/tonne) */
export function extractForagePriceUsd(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  const faoRaw = tblR(tables, 'cattle_fao__fao_prices')
  if (!faoRaw.length) return []
  const area = COUNTRY_AREA_MAP[countryId]
  if (!area) return []

  const rows = faoRaw.filter(
    (r) =>
      r.area === area &&
      FORAGE_ITEMS.includes(r.item as (typeof FORAGE_ITEMS)[number]) &&
      r.element === 'Producer Price (USD/tonne)'
  )

  const itemMap = new Map<string, { date: string; value: number }[]>()
  for (const r of rows) {
    const v = num(r.value)
    if (v <= 0) continue
    const year = String(r.year || '')
    if (!year) continue
    if (!itemMap.has(r.item as string)) itemMap.set(r.item as string, [])
    itemMap.get(r.item as string)!.push({ date: normDate(year), value: v })
  }

  const series: PriceSeries[] = []
  for (const [item, data] of itemMap) {
    if (data.length > 0) {
      series.push({
        name: resolveFaoItemName(item),
        data: sortByDate(data),
        unit: 'USD/tonne',
        frequency: '年度',
        source: 'FAO'
      })
    }
  }
  return series
}

/** 提取 FAO 饲料原料价格指数 (PPI) */
export function extractForagePricePpi(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  const faoRaw = tblR(tables, 'cattle_fao__fao_prices')
  if (!faoRaw.length) return []
  const area = COUNTRY_AREA_MAP[countryId]
  if (!area) return []

  const rows = faoRaw.filter(
    (r) =>
      r.area === area &&
      FORAGE_ITEMS.includes(r.item as (typeof FORAGE_ITEMS)[number]) &&
      r.element === 'Producer Price Index (2014-2016 = 100)'
  )

  const itemMap = new Map<string, { date: string; value: number }[]>()
  for (const r of rows) {
    const v = num(r.value)
    if (v <= 0) continue
    const year = String(r.year || '')
    if (!year) continue
    if (!itemMap.has(r.item as string)) itemMap.set(r.item as string, [])
    itemMap.get(r.item as string)!.push({ date: normDate(year), value: v })
  }

  const series: PriceSeries[] = []
  for (const [item, data] of itemMap) {
    if (data.length > 0) {
      series.push({
        name: resolveFaoItemName(item),
        data: sortByDate(data),
        unit: '指数',
        frequency: '年度',
        source: 'FAO'
      })
    }
  }
  return series
}

/** 56. USA 各州PDSI干旱指数
 * 从 cattle_climate.db/us_pdsi_state 表拉取全量数据。
 * 仅 USA Dashboard 调用此函数。
 */
export function extractUsaPdsi(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): { date: string; state: string; value: number }[] {
  if (countryId !== 'usa') return []
  const raw = tblR(tables, 'cattle_climate__us_pdsi_state')
  if (!raw.length) return []
  const out: { date: string; state: string; value: number }[] = []
  for (const r of raw) {
    const yr = r.year
    const mo = r.month
    if (!yr || !mo) continue
    const v = num(r.pdsi)
    if (isNaN(v)) continue
    // PDSI 是月度数据，直接用 yyyy-mm 避免 detectFrequency 误判为日度
    // （normDate 会补 -01 → yyyy-mm-dd，导致 interval 按日度算得太大、x 轴间隔过宽）
    out.push({
      date: `${yr}-${String(mo).padStart(2, '0')}`,
      state: String(r.state_code || 'Unknown'),
      value: v
    })
  }
  return sortByDate(out)
}

// ═══════════════════════════════════════════════════════════════════════════
// AMS LMR 提取器（从 API 响应提取，非 DB 表）
// ═══════════════════════════════════════════════════════════════════════════

import type { AmsLmrCattlePricePoint, AmsLmrBoxedBeefPoint } from '@/types/cattle-global'
import type { AmsLmrCattlePriceRow, AmsLmrBoxedBeefRow } from '@/api/market/cattle-global'

/**
 * 57. AMS LMR 活牛价格提取器
 * 从 API 响应（AmsLmrCattlePriceRow[]）映射为类型化数据点。
 * 仅 USA 调用，其他国返回 []。
 */
export function extractAmsLmrCattlePrices(
  data: AmsLmrCattlePriceRow[] | null | undefined,
  countryId: CountryId
): AmsLmrCattlePricePoint[] {
  if (countryId !== 'usa' || !data || !data.length) return []
  return data.map((row) => ({
    date: normDate(row.date),
    quality_grade: row.quality_grade || '',
    weight_range: row.weight_range || '',
    trade_type: row.trade_type || '',
    price_type: row.price_type || '',
    avg_price_cwt: num(row.avg_price_cwt),
    avg_dress_pct: num(row.avg_dress_pct),
    head_count: num(row.head_count),
    region: row.region || ''
  }))
}

/**
 * 58. AMS LMR 盒装牛肉价格提取器
 * 从 API 响应（AmsLmrBoxedBeefRow[]）映射为类型化数据点。
 * 仅 USA 调用，其他国返回 []。
 */
export function extractAmsLmrBoxedBeef(
  data: AmsLmrBoxedBeefRow[] | null | undefined,
  countryId: CountryId
): AmsLmrBoxedBeefPoint[] {
  if (countryId !== 'usa' || !data || !data.length) return []
  return data.map((row) => ({
    date: normDate(row.date),
    cutout_name: row.cutout_name || '',
    quality_grade: row.quality_grade || '',
    cut_type: row.cut_type || '',
    load_count: num(row.load_count),
    avg_price_cwt: num(row.avg_price_cwt),
    change_prev_week: num(row.change_prev_week),
    change_prev_year: num(row.change_prev_year),
    region: row.region || ''
  }))
}

// ═══════════════════════════════════════════════════════════════════════════
// EU Tab 补全：后端有但前端没做图（3 个新 extractor）
// ═══════════════════════════════════════════════════════════════════════════

/**
 * 59. Eurostat Comext 食品大类贸易提取器（SITC 食品/饮料/烟草，非 HS6 牛肉）
 */
export function extractComextFoodTrade(
  countryId: string,
  allTables: Record<string, unknown[]>
): ComextFoodTradeItem[] {
  if (countryId !== 'europe') return []

  const table = allTables['comext_beef_trade'] as RawRow[]
  if (!table?.length) return []

  const hs6NameMap: Record<string, string> = {
    // COMEXT 产品章节标签（comext_beef_trade.product 实际存储值，非 HS6 编码）
    'Food, drinks and tobacco': '食品、饮料与烟草',
    '020110': '鲜或冷藏整头及半头牛肉',
    '020120': '鲜或冷藏带骨牛肉',
    '020130': '鲜或冷藏去骨牛肉',
    '020210': '冻整头及半头牛肉',
    '020220': '冻带骨牛肉',
    '020230': '冻去骨牛肉',
    '020610': '鲜或冷藏牛杂碎',
    '020621': '冻牛舌',
    '020622': '冻牛肝',
    '020629': '其他冻牛杂碎',
    '160250': '制作或保藏的牛肉及牛杂碎',
    '160210': '均化制作或保藏的肉',
    '160220': '制作或保藏的动物肝',
    '160290': '其他制作或保藏的肉及杂碎',
    '160232': '制作或保藏的鸡肉',
    '160249': '其他制作或保藏的猪肉'
  }

  return table
    .filter((r) => r.value !== null)
    .map((r) => ({
      product: String(r.product),
      productName: hs6NameMap[String(r.product)] || String(r.product),
      flow: String(r.flow) === '1' ? 'import' : 'export',
      time: String(r.time),
      value: Number(r.value),
      unit: r.unit === 'VALUE_IN_EUROS' ? 'EUR' : 'KG'
    }))
}

/**
 * 59b. Eurostat COMEXT 真实牛肉贸易提取器（DS-045409 CN8，独立单源）
 *
 * 数据表：euro_beef_trade（与 comext_beef_trade 食品表物理隔离，绝不混源）。
 * 仅 europe 有值。
 */
const BEEF_CN8_NAMES: Record<string, string> = {
  '0201': '鲜或冷藏牛肉及食用杂碎',
  '0202': '冷冻牛肉及食用杂碎',
  '0206': '鲜冷冻牛杂碎',
  '1502': '牛脂'
}

export function extractEuroBeefTrade(
  countryId: string,
  allTables: Record<string, unknown[]>
): EuroBeefTradeItem[] {
  if (countryId !== 'europe') return []

  const table = allTables['euro_beef_trade'] as RawRow[]
  if (!table?.length) return []

  return table
    .filter((r) => r.value !== null)
    .map((r) => {
      const code = String(r.product || '')
      const prefix = code.slice(0, 4)
      return {
        product: code,
        productName: BEEF_CN8_NAMES[prefix] || code,
        flow: String(r.flow) === '1' ? 'import' : 'export',
        time: String(r.time),
        value: Number(r.value),
        unit: '百万 EUR'
      }
    })
}

/**
 * 60. NASS 育肥牛存栏（on feed）提取器
 *
 * 数据源：nass_cattle_on_feed 表（cattle_usa.db）
 * 维度：year × statisticcat_desc（INVENTORY / OPERATIONS）× state_name
 * 仅 USA 有值，其他国家返回 []。
 */
export function extractNassCattleOnFeed(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): NassCattleOnFeedItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'nass_cattle_on_feed')
  const out: NassCattleOnFeedItem[] = []
  for (const r of t) {
    const val = num(r.value)
    if (val === 0) continue // 跳过 NULL / 抑制码
    const yr = num(r.year)
    if (!yr) continue
    out.push({
      year: yr,
      category: String(r.statisticcat_desc || 'INVENTORY'),
      value: val,
      state: String(r.state_name || 'US TOTAL')
    })
  }
  return out.sort((a, b) => a.year - b.year)
}

/**
 * 61. Eurostat 屠宰年龄/性别细分提取器
 */
export function extractEuroSlaughterByAge(
  countryId: string,
  allTables: Record<string, unknown[]>
): SlaughterByAgeItem[] {
  if (countryId !== 'europe') return []

  const table = allTables['euro_slaughter'] as RawRow[]
  if (!table?.length) return []

  return table
    .filter(
      (r) =>
        r.geo_es === 'EU27_2020' && r.value !== null && r.animals_zh && r.animals_zh !== '活牛总计'
    )
    .map((r) => ({
      date: String(r.year),
      category: String(r.animals_zh),
      head: Number(r.value)
    }))
}

/**
 * 61. Eurostat 价格指数提取器
 */
export function extractEuroPriceIndex(
  countryId: string,
  allTables: Record<string, unknown[]>
): PriceIndexItem[] {
  if (countryId !== 'europe') return []

  const table = allTables['euro_price_idx'] as RawRow[]
  if (!table?.length) return []

  return table
    .filter((r) => r.geo_es === 'EU27_2020' && r.value !== null)
    .map((r) => ({
      year: Number(r.year),
      month: Number(r.month),
      period: String(r.period || `${r.year}-${String(r.month).padStart(2, '0')}`),
      item: String(r.price_item_es),
      value: Number(r.value),
      unit: String(r.unit || 'Index')
    }))
}

// ═══════════════════════════════════════════════════════════════════════════
// 补全：EU 新增表 extractor（euro_fatprot / euro_milk_price / euro_crop_price）
// ═══════════════════════════════════════════════════════════════════════════

/** EU 主要成员国 ISO 代码 → 中文名称 */
const EU_COUNTRY_ZH: Record<string, string> = {
  DE: '德国',
  FR: '法国',
  IT: '意大利',
  ES: '西班牙',
  NL: '荷兰',
  PL: '波兰',
  IE: '爱尔兰',
  BE: '比利时',
  AT: '奥地利',
  DK: '丹麦',
  SE: '瑞典',
  FI: '芬兰',
  PT: '葡萄牙',
  CZ: '捷克',
  HU: '匈牙利',
  RO: '罗马尼亚',
  BG: '保加利亚',
  HR: '克罗地亚',
  SK: '斯洛伐克',
  SI: '斯洛文尼亚',
  LT: '立陶宛',
  LV: '拉脱维亚',
  EE: '爱沙尼亚',
  LU: '卢森堡',
  MT: '马耳他',
  CY: '塞浦路斯',
  EL: '希腊'
}

/** 乳脂肪/蛋白指标代码 → 中文 */
const MILKITEM_ZH: Record<string, string> = {
  FCA: '脂肪含量',
  PCA: '蛋白含量',
  FAT: '脂肪含量',
  PRO: '蛋白含量'
}

/**
 * 62. EU 乳脂肪/蛋白含量（euro_fatprot，EU27_2020 汇总）
 * 返回 EuroMilkItem[]，按 milkitem 分组为多线图。
 */
export function extractEuroFatprot(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): EuroMilkItem[] {
  if (countryId !== 'europe') return []
  const t = tblR(tables, 'euro_fatprot').filter(
    (r) => r.geo_es === 'EU27_2020' && r.value !== null && r.value !== undefined
  )
  const out: EuroMilkItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    if (!yr) continue
    out.push({
      date: normDate(String(yr)),
      product: MILKITEM_ZH[String(r.milkitem_es)] || String(r.milkitem_es) || '未知',
      value: num(r.value),
      unit: '%'
    })
  }
  return sortByDate(out)
}

/**
 * 63. EU 原料奶收购价格（euro_milk_price，主要成员国多线）
 * 每个 2 字母国家代码为一条 PriceSeries，值为年度收购价格（EUR/吨）。
 */
export function extractEuroMilkPrice(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  if (countryId !== 'europe') return []
  const t = tblR(tables, 'euro_milk_price')
  // 仅保留 2 字母国家代码（排除 NUTS 子区域如 AL01, AT11 等）
  const countryRows = t.filter((r) => {
    const geo = String(r.geo_es || '')
    return geo.length === 2 && EU_COUNTRY_ZH[geo] && r.value !== null && r.value !== undefined
  })

  // 按国家分组
  const byCountry = new Map<string, { date: string; value: number }[]>()
  for (const r of countryRows) {
    const geo = r.geo_es as string
    if (!byCountry.has(geo)) byCountry.set(geo, [])
    byCountry.get(geo)!.push({
      date: normDate(String(r.period || r.year || '')),
      value: num(r.value)
    })
  }

  const series: PriceSeries[] = []
  for (const [geo, data] of byCountry) {
    data.sort((a, b) => a.date.localeCompare(b.date))
    series.push({
      name: EU_COUNTRY_ZH[geo] || geo,
      data,
      unit: 'EUR/吨',
      frequency: '年度',
      source: 'Eurostat agr_r_milkpr'
    })
  }
  return series
}

/**
 * 64. EU 农作物价格指数（euro_crop_price，主要成员国多线）
 * 每个 2 字母国家代码为一条 PriceSeries，值为年度价格指数。
 */
export function extractEuroCropPrice(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  if (countryId !== 'europe') return []
  const t = tblR(tables, 'euro_crop_price')
  // 仅保留有中文名的 2 字母国家代码
  const countryRows = t.filter((r) => {
    const geo = String(r.geo_es || '')
    return geo.length === 2 && EU_COUNTRY_ZH[geo] && r.value !== null && r.value !== undefined
  })

  // 按国家分组
  const byCountry = new Map<string, { date: string; value: number }[]>()
  for (const r of countryRows) {
    const geo = r.geo_es as string
    if (!byCountry.has(geo)) byCountry.set(geo, [])
    byCountry.get(geo)!.push({
      date: normDate(String(r.period || r.year || '')),
      value: num(r.value)
    })
  }

  const series: PriceSeries[] = []
  for (const [geo, data] of byCountry) {
    data.sort((a, b) => a.date.localeCompare(b.date))
    series.push({
      name: EU_COUNTRY_ZH[geo] || geo,
      data,
      unit: '指数 (2015=100)',
      frequency: '年度',
      source: 'Eurostat apri_ap_crpouta'
    })
  }
  return series
}

// ═══════════════════════════════════════════════════════════════════════════
// 65. CAN 联邦屠宰按品类拆分（AAFC canada_federal_slaughter_monthly）
// ═══════════════════════════════════════════════════════════════════════════

/**
 * extractCanSlaughterByCategory — 从 canada_federal_slaughter_monthly 提取
 * 加拿大联邦屠宰按品类（Steers/Heifers/Cows/Bulls）拆分的时间序列。
 * 仅取 commodity_en='Cattle'（成年牛），排除 Calves。
 * 仅加拿大有值，其他国家返回 []。
 */
export function extractCanSlaughterByCategory(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): CategoryBreakdownItem[] {
  if (countryId !== 'canada') return []
  const items: CategoryBreakdownItem[] = []
  const table = tables['canada_federal_slaughter_monthly'] as RawRow[]
  if (!table || !table.length) return items

  const CATEGORY_LABELS: Record<string, string> = {
    Steers: '阉牛',
    Heifers: '小母牛',
    Cows: '母牛',
    Bulls: '公牛',
    Calves: '犊牛'
  }

  for (const row of table) {
    if (row.commodity_en !== 'Cattle') continue // 仅成年牛
    const date = String(row.month) + '-01'
    items.push({
      date: normDate(date),
      category: CATEGORY_LABELS[String(row.category_en)] || String(row.category_en),
      head: num(row.head_count)
    })
  }
  return items
}

// ═══════════════════════════════════════════════════════════════════════════
// 65b. CAN 联邦周度屠宰（AAFC canada_federal_slaughter_weekly）
// ═══════════════════════════════════════════════════════════════════════════

/**
 * extractCanWeeklySlaughter — 从 canada_federal_slaughter_weekly 提取加拿大联邦
 * 周度屠宰，按品类（阉牛/小母牛/母牛/公牛）拆分，仅取 commodity_en='Cattle'（成年牛）。
 *
 * ⚠️ 口径红线（2026-09-03）：上游 AAFC 周报 CSV（WeeklyRedMeatSlaughter_...）
 * **只有头数列 NumHd_NmbTetes，没有任何产肉量/重量列**；StatCan 全库 8267 个 cube
 * 中亦不存在周度或月度的加拿大牛肉产量表（唯一产肉量表 PID 32100125 为年度）。
 * 因此本函数**只输出 head（头），不得臆造 production / 产肉量系列**。
 * 仅加拿大有值，其他国家返回 []。
 */
export function extractCanWeeklySlaughter(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): CategoryBreakdownItem[] {
  if (countryId !== 'canada') return []
  const items: CategoryBreakdownItem[] = []
  const table = tables['canada_federal_slaughter_weekly'] as RawRow[]
  if (!table || !table.length) return items

  const CATEGORY_LABELS: Record<string, string> = {
    Steers: '阉牛',
    Heifers: '小母牛',
    Cows: '母牛',
    Bulls: '公牛'
  }

  for (const row of table) {
    if (row.commodity_en !== 'Cattle') continue // 仅成年牛，排除 Calves
    const cat = String(row.category_en)
    if (!(cat in CATEGORY_LABELS)) continue
    const date = String(row.end_dt ?? '')
    if (!date) continue
    items.push({
      date: normDate(date),
      category: CATEGORY_LABELS[cat],
      head: num(row.head_count)
    })
  }
  return items
}

// ═══════════════════════════════════════════════════════════════════════════
// 乌拉圭 INAC Power BI 扩展（7 张新表可视化）
// inac_precios_equinos / inac_rhe_bovinos /
// inac_rhe_ovinos / inac_precios_cuero / inac_exportacion_ganado_en_pie /
// inac_precios_minorista
// 严格原则：每张图严格用本国本地表，无则返回 []
// ═══════════════════════════════════════════════════════════════════════════

/**
 * 乌拉圭官方 IPC（ine_ipc，INE 国家统计所直采）—— 月度单序列。
 *
 * INE 官方 IPC（乌拉圭 CPI 唯一来源，Base Octubre 2022=100）。
 * INAC 的 Power BI 实体 preciospbi 已停更于 2024-12 并退役。
 */
export function extractIneIpc(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): UyIneIpcItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'ine_ipc')
  const out: UyIneIpcItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    const ind = num(r.indice)
    if (!ind) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      indice: ind,
      // 变动率可能为 NULL（序列首月无环比基准）：缺失就是缺失，不补 0。
      varMensual: r.var_mensual === null || r.var_mensual === undefined ? null : num(r.var_mensual),
      var12m: r.var_12m === null || r.var_12m === undefined ? null : num(r.var_12m)
    })
  }
  return sortByDate(out)
}

/** 乌拉圭马匹价格（inac_precios_equinos，USD/kg en pie，单线）*/
export function extractEquinosPrice(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): UyEquinosPriceItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_precios_equinos')
  const out: UyEquinosPriceItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    const p = num(r.kg_price_usd)
    if (!p) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      kgPriceUsd: p
    })
  }
  return sortByDate(out)
}

/** 乌拉圭活牛价殖比周度（inac_rhe_bovinos，Novillo/Vacas 含历史基线，多线）*/
export function extractRheBovinos(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): UyRheBovinoItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_rhe_bovinos')
  const out: UyRheBovinoItem[] = []
  for (const r of t) {
    const date = normDate(String(r.date || ''))
    if (!date) continue
    const nov = num(r.rhe_novillo)
    const novH = num(r.rhe_novillo_hist)
    const vac = num(r.rhe_vaca)
    const vacH = num(r.rhe_vaca_hist)
    if (nov) out.push({ date, series: 'Novillo', value: nov })
    if (novH) out.push({ date, series: 'Novillo (hist)', value: novH })
    if (vac) out.push({ date, series: 'Vaca', value: vac })
    if (vacH) out.push({ date, series: 'Vaca (hist)', value: vacH })
  }
  return out
}

/** 乌拉圭羊/牛价殖比月度（inac_rhe_ovinos，Cordero/Oveja gancho + Novillo/Vaca/Vaquillona 4ta，多线）*/
export function extractRheOvinos(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): UyRheOvinoItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_rhe_ovinos')
  const out: UyRheOvinoItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    const dk = normDate(`${yr}-${String(mo).padStart(2, '0')}`)
    const map: [string, number][] = [
      ['Cordero gancho', num(r.cordero_gancho_usd_kg)],
      ['Oveja gancho', num(r.oveja_gancho_usd_kg)],
      ['Novillo 4ta', num(r.novillo_4ta_usd_kg)],
      ['Vaca 4ta', num(r.vaca_4ta_usd_kg)],
      ['Vaquillona 4ta', num(r.vaquillona_4ta_usd_kg)]
    ]
    for (const [name, v] of map) if (v) out.push({ date: dk, series: name, value: v })
  }
  return out
}

/** 乌拉圭鲜皮价格（inac_precios_cuero，USD/kg，单线）*/
export function extractCueroPrice(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): UyCueroPriceItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_precios_cuero')
  const out: UyCueroPriceItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    const p = num(r.usd_kg)
    if (!p) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      usdKg: p
    })
  }
  return sortByDate(out)
}

/** 乌拉圭活畜出口（inac_exportacion_ganado_en_pie，按品类，多线）*/
export function extractGanadoEnPieExport(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): UyGanadoEnPieItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_exportacion_ganado_en_pie')
  const out: UyGanadoEnPieItem[] = []
  for (const r of t) {
    const cat = String(r.categoria || '').trim()
    if (!cat || cat === '0') continue // 跳过伪合计行
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      category: `${String(r.especie || '').trim()} ${cat}`.trim(),
      heads: num(r.cantidad),
      usdKg: num(r.usd_kg)
    })
  }
  return sortByDate(out)
}

/** 乌拉圭零售肉价（inac_precios_minorista，按 品类×币种，多线）*/
export function extractMinoristaPrice(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): UyMinoristaPriceItem[] {
  if (countryId !== 'uruguay') return []
  const t = tblR(tables, 'inac_precios_minorista')
  const out: UyMinoristaPriceItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    const cat = String(r.categoria || '').trim()
    const mon = String(r.moneda || '').trim()
    const p = num(r.precio)
    if (!p) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      series: `${cat} ${mon}`.trim(),
      precio: p
    })
  }
  return sortByDate(out)
}

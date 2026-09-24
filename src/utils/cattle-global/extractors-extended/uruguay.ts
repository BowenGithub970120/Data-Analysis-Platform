/**
 * 乌拉圭 INAC 屠宰与出口 extractor（CP5 T08.1 编号 16-22 + CP6 T09.1 编号 37-44b）
 *
 * 从 extractors-extended.ts（1941 行单体）按国别/主题拆分而来，对外 API 不变：
 * 原文件已退化为 barrel，下游 import 无需改动。
 */

import type {
  AnnualSlaughterByDeptItem,
  CountryId,
  ExportByExporterItem,
  ExportByMercadoItem,
  ExportByProductoItem,
  ExportEvolucionItem,
  MonthlyWeightsBovinosItem,
  PesoCategoriaItem,
  PesoEspecieItem,
  ProductionStackItem,
  SlaughterByEspecieItem,
  SlaughterByEstablecimientoMesItem,
  SlaughterByEstablishmentItem,
  SlaughterSerieFaenaItem,
  WeeklySlaughterBovinoItem
} from '@/types/cattle-global'
import type { SlaughterByAgeItem } from '@/types/cattle-global/country'
import { normDate, num, sortByDate, tblR } from '../helpers'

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
    const cattleTypes = new Set(['Calves', 'Bulls, bullocks and steers', 'Cows and heifers'])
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

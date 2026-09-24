/**
 * 乌拉圭 INAC Power BI 扩展价格表（INE IPC / 马匹价 / RHE / 皮革 / 活牛出口 / 零售价）
 *
 * 从 extractors-extended.ts（1941 行单体）按国别/主题拆分而来，对外 API 不变：
 * 原文件已退化为 barrel，下游 import 无需改动。
 */

import type { CountryId } from '@/types/cattle-global'
import type {
  UyCueroPriceItem,
  UyEquinosPriceItem,
  UyGanadoEnPieItem,
  UyIneIpcItem,
  UyMinoristaPriceItem,
  UyRheBovinoItem,
  UyRheOvinoItem
} from '@/types/cattle-global/country'
import { normDate, num, sortByDate, tblR } from '../helpers'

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

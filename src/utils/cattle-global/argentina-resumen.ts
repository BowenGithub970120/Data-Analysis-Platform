/**
 * mag_resumen_precios 聚合：把孤儿数据接到「日度品类价格汇总」多线图。
 *
 * 数据来源：data.magResumenPreciosRows（表 mag_resumen_precios，字段逐字对应 DB 列名：
 * categoría / raza_cotas / p_r_e_c_i_o_s_prom / p_r_e_c_i_o_s_med / fecha 等）。
 *
 * 序列键（seriesKey）规则：
 *  - raza_cotas 匹配体重段正则 ^\d+/\d+$（如 431/460）→ 序列名 = `${categoría} ${raza_cotas}`
 *    （例：NOVILLOS 431/460、NOVILLOS 461/490、NOVILLOS 491/520）。
 *  - 否则（Totales 聚合行，raza_cotas 为占位值如 'None'/'-500.0'）→ 序列名 = categoría
 *    （例：NOVILLOS、VACAS…），仅纳入实际有数据的品类。
 *
 * 严格使用 DB 列原值作为序列标识，不做音译/转写（参考 #4.5 教训：标签键必须与 DB 列名逐字一致，
 * 直接用 categoría / raza_cotas 原值，不做翻译键转换）。
 */
import type { PriceSeries } from '@/types/cattle-global'
import type { TableRow } from '@/utils/cattle-global/argentina-data'

/** 体重段正则：形如 431/460 */
const WEIGHT_SEGMENT_RE = /^\d+\/\d+$/

/**
 * 将任意列值转为数值。
 * 注意：Number(null) === 0、Number('') === 0，必须显式把 null/undefined/空串判为 NaN，
 * 否则「空值回退 med、再无效则跳过」的判定会失效（把 null 当成 0 价）。
 */
function toNumber(value: string | number | null | undefined): number {
  if (value === null || value === undefined || value === '') return NaN
  const n = Number(value)
  return isNaN(n) ? NaN : n
}

/**
 * 将 mag_resumen_precios 原始行聚合为多线图 series。
 *
 * @param rows magResumenPreciosRows（TableRow[]，列名与 DB 逐字一致）
 * @returns PriceSeries[]；无有效行时返回空数组（此时 resumenPreciosOption 应为 null）
 */
export function buildResumenSeries(rows: TableRow[]): PriceSeries[] {
  if (!rows?.length) return []

  // key -> (fecha -> 累加器)。同一 (key, fecha) 可能因品种/品种细分存在多行，
  // 按日期取均值，避免重复日期点（buildMultiLineChart 用 Map 兜底会静默丢弃重复日期）。
  const acc = new Map<string, Map<string, { sum: number; count: number }>>()

  for (const r of rows) {
    const fecha = String(r['fecha'] ?? '').trim()
    if (!fecha) continue // 过滤 fecha 为空的行

    const cat = String(r['categoría'] ?? r['categoria'] ?? '').trim()
    if (!cat) continue

    const razaCotas = String(r['raza_cotas'] ?? '').trim()

    const prom = toNumber(r['p_r_e_c_i_o_s_prom'])
    const med = toNumber(r['p_r_e_c_i_o_s_med'])
    let value: number
    if (!isNaN(prom)) value = prom
    else if (!isNaN(med)) value = med
    else continue // prom 与 med 均无效 → 跳过该行

    const key = WEIGHT_SEGMENT_RE.test(razaCotas) ? `${cat} ${razaCotas}` : cat

    if (!acc.has(key)) acc.set(key, new Map())
    const dateMap = acc.get(key)!
    const prev = dateMap.get(fecha)
    if (prev) {
      prev.sum += value
      prev.count += 1
    } else {
      dateMap.set(fecha, { sum: value, count: 1 })
    }
  }

  const series: PriceSeries[] = []
  for (const [name, dateMap] of acc) {
    const data = Array.from(dateMap.entries())
      .map(([date, { sum, count }]) => ({ date, value: count > 0 ? sum / count : NaN }))
      .filter((p) => !isNaN(p.value))
      .sort((a, b) => a.date.localeCompare(b.date)) // x 轴按字符串排序
    if (data.length === 0) continue
    series.push({ name, data, unit: 'ARS/kg' })
  }
  return series
}

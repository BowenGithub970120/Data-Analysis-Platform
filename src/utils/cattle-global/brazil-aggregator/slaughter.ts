/**
 * IBGE 屠宰序列构建器（全国月度 / 生皮收购量 / 分州堆叠 + 占比 + 半年年度重采样）。
 *
 * 从 brazil-aggregator.ts（1527 行单体）拆分而来。
 */

import type { PricePoint, PriceSeries } from '@/types/cattle-global'
import { num, sortByDate, normDate } from '../helpers'
import { BRAZIL_STATE_NAMES_ZH } from './dicts'
import { parsePtQuarter } from './helpers'

/** 从 ibge_slaughter_monthly 构建全国屠宰总量序列 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export function buildNationalSlaughterSeries(raw: any[], variable: string): PriceSeries[] {
  // 仅取季度总计行，避免 2025 Q2 后月度明细/检疫分类行被重复累加

  const filtered = raw.filter(
    (r) =>
      r.variable === variable &&
      r.herd_type === 'Total' &&
      (r.inspection_type === 'Total do trimestre' || r.inspection_type == null)
  )
  if (!filtered.length) return []
  const data: PricePoint[] = []
  for (const r of filtered) {
    const date = parsePtQuarter(r.period)
    if (!date) continue
    data.push({ date, value: Number(r.value) || 0 })
  }
  data.sort((a, b) => a.date.localeCompare(b.date))
  return data.length
    ? [
        {
          name: '巴西',
          data,
          unit: variable === 'Animais abatidos' ? '头' : 'kg',
          frequency: '季度',
          source: 'IBGE'
        }
      ]
    : []
}

/** 从 IBGE 1088 牛生皮收购量行构建序列（period_norm 已是 YYYY-MM 季度末月） */

// prettier-ignore
export function buildCattleHidesSeries(raw: any[], variablePortuguese: string): PriceSeries[] { // eslint-disable-line @typescript-eslint/no-explicit-any
  const filtered = raw.filter((r) => r.variable === variablePortuguese)
  if (!filtered.length) return []
  const data: PricePoint[] = []
  for (const r of filtered) {
    const date = normDate(r.period_norm)
    if (!date) continue
    data.push({ date, value: num(r.value) })
  }
  data.sort((a, b) => a.date.localeCompare(b.date))
  return data.length
    ? [
        {
          name: '巴西',
          data,
          unit: 'Unidades',
          frequency: '季度',
          source: 'IBGE'
        }
      ]
    : []
}

/** 从 IBGE slaughter_state 行构建"按州按品类"序列 */

export function buildStateSlaughterSeries(
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  raw: any[],
  variavel: string,
  share: boolean
): PriceSeries[] {
  // 过滤目标 variavel + tipo_rebanho='Total' + tipo_inspecao 季度总计（避免月度/检疫分类行重复累加）
  // DB 中旧数据为 'Total'，2025 Q2 后为 'Total do trimestre - Total'，均为正确的季度总计行
  const filtered = raw.filter(
    (r) =>
      r.variavel === variavel &&
      r.tipo_rebanho === 'Total' &&
      (r.tipo_inspecao === 'Total' ||
        r.tipo_inspecao === 'Total do trimestre - Total' ||
        r.tipo_inspecao == null)
  )
  if (!filtered.length) return []
  // 按 (uf, trimestre) 聚合
  const byUf = new Map<string, Map<string, number>>()
  for (const r of filtered) {
    const uf = r.uf || 'Unknown'
    const tri = parsePtQuarter(r.trimestre)
    if (!uf || !tri) continue
    if (!byUf.has(uf)) byUf.set(uf, new Map())
    const m = byUf.get(uf)!
    m.set(tri, (m.get(tri) || 0) + num(r.valor))
  }
  // 转 PriceSeries
  const series: PriceSeries[] = []
  for (const [uf, m] of byUf) {
    const data: PricePoint[] = []
    for (const [date, value] of m) data.push({ date, value })
    if (data.length) {
      series.push({
        name: BRAZIL_STATE_NAMES_ZH[uf] || uf, // 优先用中文名，未匹配则保留原值
        data: sortByDate(data),
        unit: share ? '%' : '',
        frequency: '季度',
        source: 'IBGE'
      })
    }
  }
  return series
}

/** 计算占比（每期总和归一化） */
export function toShareSeries(series: PriceSeries[]): PriceSeries[] {
  if (!series.length) return []
  // 收集所有日期
  const dateMap = new Map<string, Map<string, number>>()
  for (const s of series) {
    for (const p of s.data) {
      if (!dateMap.has(p.date)) dateMap.set(p.date, new Map())
      dateMap.get(p.date)!.set(s.name, p.value)
    }
  }
  return series.map((s) => {
    const data = s.data.map((p) => {
      const total = Array.from(dateMap.get(p.date)?.values() || []).reduce((a, b) => a + b, 0)
      return { date: p.date, value: total > 0 ? (p.value / total) * 100 : 0 }
    })
    return { ...s, data, unit: '%' }
  })
}

/** 按半年/年度重采样（叠加） */
export function resampleStack(series: PriceSeries[], mode: 'half' | 'year'): PriceSeries[] {
  if (!series.length) return []
  return series.map((s) => {
    const bucket = new Map<string, number>()
    for (const p of s.data) {
      const y = p.date.slice(0, 4)
      const m = parseInt(p.date.slice(5, 7), 10)
      let key: string
      if (mode === 'half') {
        const half = m <= 6 ? 'H1' : 'H2'
        key = `${y}-${half}-01`
      } else {
        key = `${y}-01-01`
      }
      if (mode === 'half') {
        // 半年叠加：H1 取该州上半年 3 季度值之和（粗略近似）
        bucket.set(key, (bucket.get(key) || 0) + p.value)
      } else {
        // 年度：4 季度累加
        bucket.set(key, (bucket.get(key) || 0) + p.value)
      }
    }
    const data = Array.from(bucket.entries()).map(([date, value]) => ({ date, value }))
    return { ...s, data: sortByDate(data) }
  })
}

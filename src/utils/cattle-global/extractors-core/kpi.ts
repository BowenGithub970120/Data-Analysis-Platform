/**
 * KPI 抽取：面板顶部指标卡与迷你走势。
 *
 * 从 extractors-core.ts 拆分而来（该文件 2195 行，超出 1000 行门禁上限）。
 * 依赖方向单向：本模块只依赖 `../helpers` 与类型定义，不再回头依赖聚合层。
 */

import type { CountryId, KpiItem } from '@/types/cattle-global'

import { tblR, num, normDate, yoy } from '../helpers'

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
          value: num(latest['transformacion / faena total pais (cabezas)']),
          unit: '头',
          yoy: null,
          yoyLabel: null,
          trend: 'flat'
        })
        kpis.push({
          label: '牛肉产量',
          value: num(
            latest['transformacion / produccion    (en miles de toneladas res con hueso)']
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
        .filter((r) => r['transformacion / faena total pais (cabezas)'])
        .sort((a, b) => ((a.period as string) || '').localeCompare((b.period as string) || ''))
        .slice(-60)
      for (const r of t) {
        out.push({
          date: normDate(r.period as string),
          value: num(r['transformacion / faena total pais (cabezas)'])
        })
      }
      break
    }
  }

  return out
}

// ── 2. extractPriceTrend ──

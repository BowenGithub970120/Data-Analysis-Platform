/**
 * use-production-charts.ts — 产量/加工量相关图表卡片构建
 *
 * 从 use-midstream-cards.ts 拆分，包含产量、加工量、奶业、价格相关图表逻辑。
 */

import { computed, type ComputedRef } from 'vue'
import type { CountryAggregatedData, CountryId } from '@/types/cattle-global'
import { buildMultiLineChart, buildStackedBarChart } from '@/utils/cattle-global/echarts-builder'
import { type MidstreamCard, t, M, groupBy } from './use-midstream-shared'

export function useProductionCards(
  countryId: CountryId,
  data: CountryAggregatedData
): { cards: ComputedRef<MidstreamCard[]> } {
  const cards = computed(() => {
    const d = data
    const c = (k: keyof typeof d.extended): boolean => (d.extended[k] as any[]).length > 0

    const o: MidstreamCard[] = []

    // u3a: 屠宰按重量（活重 kg）
    o.push({
      k: 'u3a',
      has: c('pesoCategoria'),
      t: '屠宰按重量（Bovinos，活重 kg）',
      m: M.UYW,
      h: '360px',
      o: computed(() => {
        const it = d.extended.pesoCategoria
        const m = groupBy(
          it,
          (r) => t(r.category),
          (r) => ({ date: r.date, value: r.kgPie })
        )
        const series: { name: string; data: { date: string; value: number }[]; unit: string }[] = []
        for (const [c, dd] of m) {
          series.push({ name: `${c} 活重`, data: dd, unit: 'kg' })
        }
        return buildMultiLineChart(series, '屠宰按重量（活重 kg）')
      })
    })

    // u3b: 出肉率
    o.push({
      k: 'u3b',
      has: c('pesoCategoria'),
      t: '出肉率（Bovinos 按类别，%）',
      m: M.UYW,
      h: '360px',
      o: computed(() => {
        const it = d.extended.pesoCategoria
        return buildMultiLineChart(
          [{ name: '出肉率', data: it.map((r) => ({ date: r.date, value: r.yield })), unit: '%' }],
          '出肉率'
        )
      })
    })

    // u8: 月度牛只体重
    o.push({
      k: 'u8',
      has: c('monthlyWeightsBovinos'),
      t: '月度牛只体重（阉牛/母牛/犊牛/公牛，活重）',
      m: M.UYW,
      h: '360px',
      o: computed(() => {
        const m = groupBy(
          d.extended.monthlyWeightsBovinos,
          (r) => t(r.category),
          (r) => ({ date: r.date, value: r.liveWeight })
        )
        const s = []
        for (const [c, dd] of m) s.push({ name: c, data: dd, unit: 'kg' })
        return buildMultiLineChart(s.slice(0, 6), '月度牛只体重（按类别，活重 kg）')
      })
    })

    // a3: 育肥成本（High Plains）
    o.push({
      k: 'a3',
      has: c('cattleFeeding'),
      t: '育肥成本（High Plains）',
      m: M.USAF,
      h: '360px',
      o: computed(() =>
        buildMultiLineChart(
          d.extended.cattleFeeding.map((s) => ({ name: t(s.name), data: s.data, unit: s.unit })),
          '育肥成本（High Plains）'
        )
      )
    })

    // a5: 关联市场：奶业 — 生产
    o.push({
      k: 'a5',
      has: c('dairyMilkProd'),
      t: '关联市场：奶业 — 生产（按 dataItem × unit 分组）',
      m: M.USAD,
      h: '360px',
      o: computed(() => {
        const groups = new Map<string, { date: string; value: number }[]>()
        for (const r of d.extended.dairyMilkProd) {
          const unit = (r as any).unit || '未知单位'
          const key = `${t(r.dataItem)}（${unit}）`
          if (!groups.has(key)) groups.set(key, [])
          groups.get(key)!.push({ date: r.date, value: r.value })
        }
        const entries = Array.from(groups.entries()).slice(0, 5)
        const s = entries.map(([name, data]) => ({ name, data, unit: '数量' }))
        return buildMultiLineChart(s, '关联市场：奶业 — 生产多指标（按单位分组）')
      })
    })

    // a6: 关联市场：奶业 — 状况
    o.push({
      k: 'a6',
      has: c('dairySituation'),
      t: '关联市场：奶业 — 状况（按 (category, dataItem) 组合分组）',
      m: M.USAD,
      h: '400px',
      o: computed(() => {
        const groups = new Map<string, { date: string; value: number }[]>()
        for (const r of d.extended.dairySituation) {
          const key = `${t(r.category)} / ${t(r.dataItem)}`
          if (!groups.has(key)) groups.set(key, [])
          groups.get(key)!.push({ date: r.date, value: r.value })
        }
        const entries = Array.from(groups.entries()).slice(0, 8)
        const s = entries.map(([name, data]) => ({
          name,
          data,
          unit: (entries[0] as any)?.[1]?.[0] ? '数量' : '数量'
        }))
        return buildMultiLineChart(s, '关联市场：奶业 — 状况（按类别×指标分组）')
      })
    })

    // a7: 育肥牛供给
    o.push({
      k: 'a7',
      has: c('feederSupply'),
      t: '育肥牛供给（按 attribute × unit 分组）',
      m: M.USAFE,
      h: '360px',
      o: computed(() => {
        const groups = new Map<string, { date: string; value: number }[]>()
        for (const r of d.extended.feederSupply) {
          const unit = (r as any).unit || '未知单位'
          const key = `${t(r.attribute)}（${unit}）`
          if (!groups.has(key)) groups.set(key, [])
          groups.get(key)!.push({ date: r.date, value: r.value })
        }
        const entries = Array.from(groups.entries()).slice(0, 6)
        const s = entries.map(([name, data]) => ({ name, data, unit: '千头' }))
        return buildMultiLineChart(s, '育肥牛供给（按 attribute × unit 分组）')
      })
    })

    // ca1: 农场产品价格
    o.push({
      k: 'ca1',
      has: c('farmPrices'),
      t: '农场产品价格（10 省平均）',
      m: M.CA,
      h: '360px',
      o: computed(() =>
        buildMultiLineChart(
          d.extended.farmPrices.map((s) => ({ name: t(s.name), data: s.data, unit: s.unit })),
          '农场产品价格（10 省平均，CAD/百公斤）'
        )
      )
    })

    // ca2: 周度产量（production.weekly）
    o.push({
      k: 'ca2',
      has: d.production.weekly.length > 0,
      t: '周度产量（屠宰/产肉/存栏）',
      m: (d.production as any).weeklyMeta ?? { frequency: '周度', source: '', unit: '头/吨' },
      h: '360px',
      o: computed(() =>
        buildMultiLineChart(
          [
            {
              name: '屠宰量',
              data: d.production.weekly.map((r) => ({ date: r.date, value: r.slaughter })),
              unit: '头'
            },
            {
              name: '产量',
              data: d.production.weekly.map((r) => ({ date: r.date, value: r.production })),
              unit: '吨'
            },
            {
              name: '存栏量',
              data: d.production.weekly.map((r) => ({ date: r.date, value: r.inventory })),
              unit: '头'
            }
          ].filter((s) => s.data.some((d) => d.value > 0)),
          '周度产量'
        )
      )
    })

    // au1: 州肉品产量
    o.push({
      k: 'au1',
      has: c('stateMeatProd'),
      t: '州肉品产量',
      m: M.AUSM,
      h: '360px',
      o: computed(() => {
        const m: Record<string, Record<string, number>> = {}
        for (const r of d.extended.stateMeatProd) {
          m[r.date] ||= {}
          const s = t(r.state)
          m[r.date][s] = (m[r.date][s] || 0) + r.value
        }
        return buildStackedBarChart(
          Object.entries(m).map(([date, cats]) => ({ date, categories: cats }))
        )
      })
    })

    // au2: 出口价格指数
    o.push({
      k: 'au2',
      has: c('ausExportPriceIdx'),
      t: '出口价格指数（多指标）',
      m: M.AUSP,
      h: '360px',
      o: computed(() => {
        const m = groupBy(
          d.extended.ausExportPriceIdx,
          (r) => t(r.index),
          (r) => ({ date: r.date, value: r.value })
        )
        const s = []
        for (const [i, dd] of m) s.push({ name: i, data: dd, unit: '指数' })
        return buildMultiLineChart(s.slice(0, 6), '出口价格指数')
      })
    })

    // eu1: EU 肉品产量
    o.push({
      k: 'eu1',
      has: c('euroMeatProd'),
      t: 'EU 肉品产量',
      m: M.EUM,
      h: '360px',
      o: computed(() => {
        const UNIT_LABEL_MAP: Record<string, string> = {
          THS_T: '千吨',
          KG_HD: '公斤/头',
          T: '吨',
          PC: '%'
        }
        const groups = new Map<string, { date: string; value: number }[]>()
        for (const r of d.extended.euroMeatProd) {
          const unit = (r as any).unit || '未知单位'
          const unitLabel = UNIT_LABEL_MAP[unit] || unit
          const key = `${r.meat}（${unitLabel}）`
          if (!groups.has(key)) groups.set(key, [])
          groups.get(key)!.push({ date: r.date, value: r.value })
        }
        const entries = Array.from(groups.entries()).slice(0, 6)
        const s = entries.map(([name, data]) => ({ name, data, unit: '数量' }))
        return buildMultiLineChart(s, 'EU 牛肉产量（按单位分组）')
      })
    })

    // eu2: EU 牛奶产量
    o.push({
      k: 'eu2',
      has: c('euroMilk'),
      t: 'EU 牛奶产量',
      m: M.EUMK,
      h: '360px',
      o: computed(() => {
        const UNIT_LABEL_MAP: Record<string, string> = {
          THS_T: '千吨',
          KG_HD: '公斤/头',
          T: '吨',
          PC: '%'
        }
        const groups = new Map<string, { date: string; value: number }[]>()
        for (const r of d.extended.euroMilk) {
          const unit = (r as any).unit || '未知单位'
          const unitLabel = UNIT_LABEL_MAP[unit] || unit
          const key = `${r.product}（${unitLabel}）`
          if (!groups.has(key)) groups.set(key, [])
          groups.get(key)!.push({ date: r.date, value: r.value })
        }
        const entries = Array.from(groups.entries()).slice(0, 6)
        const s = entries.map(([name, data]) => ({ name, data, unit: '数量' }))
        return buildMultiLineChart(s, 'EU 牛奶产量（按 product × unit 分组）')
      })
    })

    return o
  })

  return { cards }
}

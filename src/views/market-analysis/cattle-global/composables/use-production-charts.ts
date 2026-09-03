/**
 * use-production-charts.ts — 产量/加工量相关图表卡片构建
 *
 * 从 use-midstream-cards.ts 拆分，包含产量、加工量、奶业、价格相关图表逻辑。
 */

import { computed, type ComputedRef } from 'vue'
import type { CountryAggregatedData, CountryId } from '@/types/cattle-global'
import { buildMultiLineChart, buildStackedBarChart } from '@/utils/cattle-global/echarts-builder'
import { type MidstreamCard, t, M, groupBy } from './use-midstream-shared'
import { ABS_PRICE_IDX_LABELS } from '@/utils/cattle-global/australia-labels'

/** USDA cattle_feeding 育肥成本系列名中文翻译 */
const CATTLE_FEEDING_LABELS: Record<string, string> = {
  'Cost per 100 pounds gain: Feed costs / High Plains': '每百磅增重饲料成本 / 高原地区',
  'Cost per 100 pounds gain: Total costs / High Plains': '每百磅增重总成本 / 高原地区',
  'Cost per 100 pounds gain: Variable cost less interest / High Plains':
    '每百磅增重可变成本(除利息) / 高原地区',
  'Expenses: 750 pound feeder steer / High Plains': '750磅架子牛费用 / 高原地区',
  'Expenses: Death loss (1 percent of purchase) / High Plains': '死淘损失(购入价1%) / 高原地区',
  'Expenses: Interest on feeder and 1/2 feed / High Plains': '架子牛及半数饲料利息 / 高原地区',
  'Expenses: Total expenses / High Plains': '总费用 / 高原地区',
  'Expenses: Total feed, handling, and management charge / High Plains':
    '饲料管理与操作费合计 / 高原地区',
  'Marketing / High Plains': '营销费 / 高原地区',
  'Prices: Alfalfa hay / High Plains': '苜蓿干草价格 / 高原地区',
  'Prices: Choice feeder steer 750-800 pounds / OK City':
    '特级架子牛(750-800磅)价格 / 俄克拉荷马城',
  'Prices: Cottonseed meal (41 percent) / High Plains': '棉籽粕(41%)价格 / 高原地区',
  'Prices: Feed, Prices, High Plains Corn / High Plains': '玉米价格 / 高原地区',
  'Prices: Feed, Prices, High Plains Milo / High Plains': '高粱价格 / 高原地区',
  'Prices: Feed, Prices, High Plains Wheat / High Plains': '小麦价格 / 高原地区',
  'Prices: Interest, annual rate / High Plains': '年利率 / 高原地区',
  'Selling price required to cover: All costs / High Plains': '覆盖全部成本所需售价 / 高原地区',
  'Selling price required to cover: Feed and feeder cost / High Plains':
    '覆盖饲料与架子牛成本所需售价 / 高原地区',
  'Selling price required to cover: Net margin / High Plains': '覆盖净利润所需售价 / 高原地区',
  'Selling price required to cover: Selling price / High Plains': '覆盖售价所需售价 / 高原地区'
}

/** 翻译育肥成本系列名 */
function translateFeedingName(name: string): string {
  return CATTLE_FEEDING_LABELS[name] || t(name)
}

export function useProductionCards(
  countryId: CountryId,
  data: CountryAggregatedData
): { cards: ComputedRef<MidstreamCard[]> } {
  const cards = computed(() => {
    const d = data
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
    const c = (k: keyof typeof d.extended): boolean => (d.extended[k] as any[]).length > 0

    const o: MidstreamCard[] = []

    // u3a: 屠宰按重量（活重 kg）
    o.push({
      k: 'u3a',
      has: c('pesoCategoria'),
      t: '牛屠宰（按重量）',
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
      t: '出肉率（ 按类别）',
      m: M.UYW,
      h: '360px',
      o: computed(() => {
        const it = d.extended.pesoCategoria
        const m = groupBy(
          it,
          (r) => t(r.category),
          (r) => ({ date: r.date, value: r.yield })
        )
        const series: { name: string; data: { date: string; value: number }[]; unit: string }[] = []
        for (const [c, dd] of m) {
          series.push({ name: `${c} 出肉率`, data: dd, unit: '%' })
        }
        return buildMultiLineChart(series, '出肉率（按类别，%）')
      })
    })

    // u8: 月度牛只体重
    o.push({
      k: 'u8',
      has: c('monthlyWeightsBovinos'),
      t: '月度牛只体重（活重）',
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
      t: '育肥成本',
      m: M.USAF,
      h: '360px',
      o: computed(() =>
        buildMultiLineChart(
          d.extended.cattleFeeding.map((s) => ({
            name: translateFeedingName(s.name),
            data: s.data,
            unit: s.unit
          })),
          '育肥成本'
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
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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

    // ca2: 加拿大联邦周度屠宰（按品类）
    // 2026-09-03 重绑：原绑定美国 USDA MARS production.weekly —— 加拿大 DB 无该表
    // （fetcher 按 COUNTRY_DB_MAP 只加载本国库），卡片在加拿大页长期静默缺失。
    // 真实加拿大周度源为 AAFC canada_federal_slaughter_weekly；
    // 口径红线：上游周报 CSV 只有头数列、无产肉量列，故本卡**只画头数**，
    // 不再臆造「牛肉产量（百万磅）」系列。
    o.push({
      k: 'ca2',
      has: c('canadaWeeklySlaughter'),
      t: '联邦周度屠宰（成年牛，按品类）',
      m: {
        frequency: '周度',
        source: 'AAFC 联邦屠宰周报（canada_federal_slaughter_weekly）',
        unit: '头',
        updateFrequency: '每周'
      },
      h: '360px',
      o: computed(() => {
        const byCat = new Map<string, { date: string; value: number }[]>()
        for (const r of d.extended.canadaWeeklySlaughter ?? []) {
          const arr = byCat.get(r.category)
          const point = { date: r.date, value: r.head }
          if (arr) arr.push(point)
          else byCat.set(r.category, [point])
        }
        const series = [...byCat.entries()].map(([name, data]) => ({ name, data, unit: '头' }))
        return buildMultiLineChart(series, '联邦周度屠宰（成年牛，按品类，头）')
      })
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
          (r) => ABS_PRICE_IDX_LABELS[r.index] || t(r.index),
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
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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

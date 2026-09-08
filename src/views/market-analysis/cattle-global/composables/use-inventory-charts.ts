/**
 * use-inventory-charts.ts — 存栏/库存相关图表卡片构建
 *
 * 从 use-midstream-cards.ts 拆分，包含存栏、库存、供需分类相关图表逻辑。
 */

import { computed, type ComputedRef } from 'vue'
import type { CountryAggregatedData, CountryId } from '@/types/cattle-global'
import {
  buildAreaChart,
  buildDualLineChart,
  buildMultiLineChart,
  buildStackedBarChart
} from '@/utils/cattle-global/echarts-builder'
import { type MidstreamCard, t, M } from './use-midstream-shared'

export function useInventoryCards(
  countryId: CountryId,
  data: CountryAggregatedData
): { cards: ComputedRef<MidstreamCard[]> } {
  const cards = computed(() => {
    const d = data

    const o: MidstreamCard[] = []

    // b2: 存栏趋势
    // 仅当存在有限(非 NaN)存栏值时展示，避免无数据源国家(如墨西哥)显示误导性的 0 线
    if (d.overview.inventory.some((r) => Number.isFinite(r.inventory))) {
      o.push({
        k: 'b2',
        has: true,
        t: '存栏趋势',
        m: d.overview.inventoryMeta,
        h: '360px',
        o: computed(() =>
          buildAreaChart(
            d.overview.inventory.map((r) => ({
              date: r.date,
              value: Number.isFinite(r.inventory) ? r.inventory : NaN
            })),
            '存栏趋势'
          )
        )
      })
    }

    // b5: 三线交叉验证
    o.push({
      k: 'b5',
      has: d.production.dualLine.length >= 1 && countryId !== 'uruguay',
      t:
        d.production.dualLine.length === 3
          ? '屠宰量 / 产量 / 存栏量'
          : d.production.dualLine.length === 2
            ? `${d.production.dualLine[0].name} / ${d.production.dualLine[1].name}（双线对比）`
            : `${d.production.dualLine[0]?.name || '屠宰量'}`,
      m: d.production.dualLineMeta,
      h: '360px',
      o: computed(() => {
        const dl = d.production.dualLine
        if (dl.length === 0) return {}
        if (dl.length === 1) return buildDualLineChart(dl[0], { name: '', data: [] })
        if (dl.length === 2) return buildDualLineChart(dl[0], dl[1])
        return buildMultiLineChart(
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          dl.map((s) => ({ name: s.name, data: s.data, unit: (s as any).unit || '头' })),
          '屠宰量/产量/存栏量'
        )
      })
    })

    // b3: 分类屠宰量（USA 已移除，数据与全球供需平衡表重复）
    if (countryId !== 'usa') {
      o.push({
        k: 'b3',
        has: d.production.stacked.length > 0,
        t: '分类屠宰量',
        m: d.production.stackedMeta,
        h: '360px',
        o: computed(() =>
          buildStackedBarChart(
            d.production.stacked.map((r) => ({
              date: r.date,
              categories: Object.fromEntries(
                Object.entries(r.categories).map(([k, v]) => [t(k), v])
              )
            }))
          )
        )
      })
    }

    // ca3: 各省/州存栏（midstream.inventoryByCountry）
    const invByCty = d.midstream.inventoryByCountry
    if (invByCty && invByCty.length > 0) {
      o.push({
        k: 'ca3',
        has: true,
        t: '各省存栏分布',
        m:
          countryId === 'australia'
            ? {
                frequency: '季度',
                source: 'ABS',
                unit: '头',
                updateFrequency: '每季度（ABS 发布后）'
              }
            : { frequency: '年度', source: 'StatCan', unit: '头', updateFrequency: '每月20-25号' },
        h: '360px',
        o: computed(() => {
          const m: Record<string, Record<string, number>> = {}
          for (const r of invByCty) {
            m[r.date] ||= {}
            m[r.date][t(r.geo)] = (m[r.date][t(r.geo)] || 0) + r.head
          }
          return buildStackedBarChart(
            Object.entries(m).map(([date, categories]) => ({ date, categories }))
          )
        })
      })
    }

    // ca4: 按类别存栏（NZ 专用；US/AU 已在各自专属组件渲染，避免重复）
    const invByCat = d.midstream.inventoryByCategory
    if (countryId === 'new_zealand' && invByCat && invByCat.length > 0) {
      o.push({
        k: 'ca4',
        has: true,
        t: '按类别存栏（牛只构成）',
        m: { frequency: '年度', source: 'NZ Stats', unit: '头', updateFrequency: '年度' },
        h: '360px',
        o: computed(() => {
          const m: Record<string, Record<string, number>> = {}
          for (const r of invByCat) {
            m[r.date] ||= {}
            m[r.date][t(r.category)] = (m[r.date][t(r.category)] || 0) + r.head
          }
          return buildStackedBarChart(
            Object.entries(m).map(([date, categories]) => ({ date, categories }))
          )
        })
      })
    }

    // a4: 年初牛只存栏
    o.push({
      k: 'a4',
      has: data.extended.heifersHerd?.length > 0,
      t: '年初牛只存栏（按类目，绝对值）',
      m: M.USAI,
      h: '360px',
      o: computed(() => {
        const groups = new Map<string, { date: string; value: number }[]>()
        for (const r of d.extended.heifersHerd) {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          const unit = (r as any).unit || '未知单位'
          if (!unit.includes('head') && !unit.includes('Head')) continue
          const key = `${t(r.attribute)}（${unit}）`
          if (!groups.has(key)) groups.set(key, [])
          groups.get(key)!.push({ date: r.date, value: r.value })
        }
        const entries = Array.from(groups.entries()).slice(0, 6)
        const s = entries.map(([name, data]) => ({ name, data, unit: '千头' }))
        return buildMultiLineChart(s, '年初牛只存栏（按类目）')
      })
    })

    return o
  })

  return { cards }
}

/**
 * useB3StructureCharts — B3 期现结构图（D9）与价格季节性图（D10）
 *
 * 从 BrazilLiveCattleSection 抽出：两张图都是「按交易日/合约切换的派生视图」，
 * 各自只有 1 个 ref 状态 + 1 个 option computed + 1 个默认值 watch，合成一个 composable 足够内聚。
 */

import { ref, computed, watch, toValue } from 'vue'
import type { MaybeRefOrGetter } from 'vue'
import type { BrazilAggregatedData, B3ContinuousByMonth } from '@/types/cattle-global'
import {
  buildB3TermStructureChart,
  buildSeasonalityChart
} from '@/utils/cattle-global/echarts-builder'

export function useB3StructureCharts(
  data: MaybeRefOrGetter<BrazilAggregatedData | null>,
  matrixDates: MaybeRefOrGetter<string[]>
) {
  // ── D9：期现结构图 ──
  // 横轴固定 12 个连续交割月合约（近月→最远，按真实到期顺序）：09合约、10合约、11合约、12合约、01合约…
  // 每个合约取 selectedDate 当日价；当日无成交则取 ≤date 最近交易日收盘价（仍无数据则 null）。
  // 叠加 CEPEA Boi Gordo 现货基准线。切换 = 交易日（复用 b3MatrixDates）。
  const b3TsDate = ref<string>('')
  const b3TsOption = computed(() => {
    const d = toValue(data)
    if (!d || !b3TsDate.value) return null
    const date = b3TsDate.value
    const MONTH_LETTERS = ['F', 'G', 'H', 'J', 'K', 'M', 'N', 'Q', 'U', 'V', 'X', 'Z']
    const groups = (d.b3ContractGroups || []).filter((g) =>
      /^BGI[FGHJKMNQUVXZ]\d\d$/.test(g.monthCode)
    )
    if (!groups.length) return null
    const matOf = (sym: string): number => {
      const letter = sym.charAt(3)
      const yy = parseInt(sym.slice(4, 6), 10)
      const month = MONTH_LETTERS.indexOf(letter) + 1
      return (2000 + yy) * 12 + month
    }
    // 近月 = 在 selectedDate 或之前有数据、且未到期（到期月 ≥ selectedDate 所在月）的合约中到期最早者
    const dy = parseInt(date.slice(0, 4), 10)
    const dm = parseInt(date.slice(5, 7), 10)
    const dateMaturity = dy * 12 + dm
    let near: number | null = null
    for (const g of groups) {
      if (!g.ohlc.some((o) => o.date <= date)) continue
      const m = matOf(g.monthCode)
      if (m < dateMaturity) continue // 跳过已到期（历史）合约
      if (near === null || m < near) near = m
    }
    if (near === null) return null
    const items: { label: string; close: number | null }[] = []
    for (let i = 0; i < 12; i++) {
      const mat = near + i
      const m = mat % 12
      const year = m === 0 ? Math.floor(mat / 12) - 1 : Math.floor(mat / 12)
      const month = m === 0 ? 12 : m
      const letter = MONTH_LETTERS[month - 1]
      const yy = year - 2000
      const sym = `BGI${letter}${String(yy).padStart(2, '0')}`
      const g = groups.find((x) => x.monthCode === sym)
      let close: number | null = null
      if (g) {
        const pts = g.ohlc
          .filter((o) => o.date <= date)
          .sort((a, b) => b.date.localeCompare(a.date))
        if (pts.length && pts[0].close != null) close = pts[0].close
      }
      items.push({ label: `${String(month).padStart(2, '0')}合约`, close })
    }
    // 现货基准（CEPEA Boi Gordo，精确匹配或取 ≤date 最近）
    let spot: number | null = null
    const spotData = d.cepeaBoiGordo?.[0]?.data || []
    const exact = spotData.find((p) => p.date === date)
    if (exact) spot = exact.value
    else {
      const prev = spotData
        .filter((p) => p.date <= date)
        .sort((a, b) => b.date.localeCompare(a.date))[0]
      if (prev) spot = prev.value
    }
    return buildB3TermStructureChart(items, spot, {
      frequency: '日度（交易日快照）',
      source: 'B3 + CEPEA Boi Gordo',
      unit: 'BRL/arroba',
      updateFrequency: '每日（交易日），滞后1天'
    })
  })
  watch(
    () => toValue(matrixDates),
    (dates) => {
      if (b3TsDate.value || !dates || !dates.length) return
      b3TsDate.value = dates[0]
    },
    { immediate: true }
  )

  // ── D10：价格季节性图 ──
  // 仅取 12 个单月合约（monthNum>0，排除 BGImc/BGIc1）。选定「同月连续合约」（如 9月合约）的历史
  // 逐日收盘价按自然年拆分成多条线，每条线 = 一个年份，X = 日历月 1…12月，叠加对比季节性。
  const b3SeasonOptions = computed<B3ContinuousByMonth[]>(() => {
    const d = toValue(data)
    if (!d || !d.b3ContinuousByMonth?.length) return []
    return d.b3ContinuousByMonth.filter((m) => m.monthNum > 0)
  })
  const b3SeasonContract = ref<string>('')
  const b3SeasonOption = computed(() => {
    const d = toValue(data)
    if (!d || !b3SeasonContract.value) return null
    const grp = (d.b3ContinuousByMonth || []).find((m) => m.monthCode === b3SeasonContract.value)
    if (!grp || !grp.ohlc.length) return null
    // 按自然年分桶：year -> { month(1-12) -> {sum,n} }
    const byYear = new Map<string, Record<number, { sum: number; n: number }>>()
    for (const o of grp.ohlc) {
      const yr = o.date.slice(0, 4)
      const mm = Number(o.date.slice(5, 7))
      if (!byYear.has(yr)) byYear.set(yr, {})
      const cells = byYear.get(yr)!
      if (!cells[mm]) cells[mm] = { sum: 0, n: 0 }
      if (o.close != null) {
        cells[mm].sum += o.close
        cells[mm].n++
      }
    }
    const years = [...byYear.keys()].sort() // 升序：旧→新，新线画在最上层
    const series = years.map((yr) => {
      const cells = byYear.get(yr)!
      const data: (number | null)[] = []
      for (let m = 1; m <= 12; m++) {
        const c = cells[m]
        data.push(c && c.n ? c.sum / c.n : null)
      }
      return { name: `${yr}年`, data }
    })
    if (!series.length) return null
    return buildSeasonalityChart(series, {
      frequency: '按自然年拆分（每根线=一个年份，X=日历月）',
      source: 'B3',
      unit: 'BRL/arroba',
      updateFrequency: '每日（交易日），滞后1天'
    })
  })
  watch(
    () => toValue(data),
    (d) => {
      if (!d) return
      if (!b3SeasonContract.value) {
        const opts = (d.b3ContinuousByMonth || []).filter((m) => m.monthNum > 0)
        if (opts.length) {
          // 默认活跃月 = 最新数据日期最大者
          let best = opts[0]
          let bestDate = ''
          for (const m of opts) {
            for (const o of m.ohlc) {
              if (o.date > bestDate) {
                bestDate = o.date
                best = m
              }
            }
          }
          b3SeasonContract.value = best.monthCode
        }
      }
    },
    { immediate: true }
  )

  return {
    b3TsDate,
    b3TsOption,
    b3SeasonOptions,
    b3SeasonContract,
    b3SeasonOption
  }
}

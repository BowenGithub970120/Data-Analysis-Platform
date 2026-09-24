/**
 * useB3FuturesContracts — B3 活牛期货合约选择 + 主图（D6）
 *
 * 从 BrazilLiveCattleSection 抽出：月份/连续合约下拉选项、当前选中合约、可选交易日列表，
 * 以及主图 option 与「默认月」初始化（对外经 defineExpose 暴露 initB3DefaultMonth）。
 */

import { ref, computed, toValue } from 'vue'
import type { MaybeRefOrGetter } from 'vue'
import type { BrazilAggregatedData, B3ContinuousByMonth } from '@/types/cattle-global'
import {
  buildCandlestickChart,
  buildB3ContinuousChart,
  buildB3ContinuousDualChart,
  getFuturesMatrixDates
} from '@/utils/cattle-global/echarts-builder'

export function useB3FuturesContracts(data: MaybeRefOrGetter<BrazilAggregatedData | null>) {
  const b3SelectedMonth = ref<string>('')

  // 月份下拉：标准月份合约（monthNum>0）+ 连续合约 BGIc1（monthNum=0）。
  // 连续合约作为独立「连续」可选项保留在列表中（2026-09-05 用户要求可在下拉框选中 BGIc1）。
  const b3MonthOptions = computed<B3ContinuousByMonth[]>(() => {
    const d = toValue(data)
    if (!d || !d.b3ContinuousByMonth?.length) return []
    return d.b3ContinuousByMonth.filter((m) => m.monthNum >= 0)
  })

  const b3SelectedContinuous = computed<B3ContinuousByMonth | null>(() => {
    const d = toValue(data)
    if (!d || !d.b3ContinuousByMonth?.length) return null
    if (b3SelectedMonth.value) {
      return d.b3ContinuousByMonth.find((m) => m.monthCode === b3SelectedMonth.value) || null
    }
    // 默认显示主力连续合约（BGIc1，自动换月）；若无则取第一个标准月份
    return d.b3ContinuousByMonth[0] || null
  })

  /** 矩阵/期现结构共用的交易日列表（近 120 个） */
  const b3MatrixDates = computed<string[]>(() => getFuturesMatrixDates(b3MonthOptions.value, 120))

  // D6：B3 活牛期货
  const chart8Title = computed(() => {
    if (b3SelectedContinuous.value) return `活牛期货 — ${b3SelectedContinuous.value.label}连续合约`
    return '活牛期货'
  })

  const chart8Option = computed(() => {
    const d = toValue(data)
    if (!d) return null
    const byMonth = d.b3ContinuousByMonth || []
    const sel = b3SelectedContinuous.value
    // 连续视图（选中 BGIc1 或 BGImc）：叠加两条连续线（BGIc1 + BGImc），
    // 构成本节「活牛期货两条线」；两条都可用时优先双线对比，否则退回单 K 线。
    if (sel && sel.monthNum === 0 && sel.ohlc.length) {
      const bgic1 = byMonth.find((m) => m.monthCode === 'BGIc1')
      const bgimc = byMonth.find((m) => m.monthCode === 'BGImc')
      if (bgic1 && bgimc && bgic1.ohlc.length && bgimc.ohlc.length) {
        return buildB3ContinuousDualChart(
          bgic1,
          bgimc,
          {
            frequency: '日度',
            source: 'B3（BGIc1=Investing.com 连续 / BGImc=rb3 近月拼接）',
            unit: 'BRL/arroba',
            updateFrequency: '每日（交易日）'
          },
          'BRL/arroba'
        )
      }
      // 仅一条连续合约可用 → 单 K 线
      return buildB3ContinuousChart(
        sel,
        {
          frequency: '日度',
          source: 'B3',
          unit: 'BRL/arroba',
          updateFrequency: '每日（交易日）'
        },
        'BRL/arroba',
        '合约数'
      )
    }
    if (sel && sel.ohlc.length) {
      // 具体月份合约：单 K 线
      return buildB3ContinuousChart(
        sel,
        {
          frequency: '日度',
          source: 'B3',
          unit: 'BRL/arroba',
          updateFrequency: '每日（交易日）'
        },
        'BRL/arroba',
        '合约数'
      )
    }
    if (d.b3Futures.length) {
      return buildCandlestickChart(
        d.b3Futures,
        undefined,
        {
          frequency: '日度',
          source: 'B3',
          unit: 'BRL',
          updateFrequency: '每日（交易日），滞后1天'
        },
        'BRL',
        '合约'
      )
    }
    return null
  })

  /**
   * 默认落地 B3 合约月份（父组件经 ref 调用）
   * 优先 BGImc（近月拼接连续），其次 BGIc1（Investing.com 连续）；均无则退回「数据末端最新」的月份合约。
   */
  function initB3DefaultMonth(raw: BrazilAggregatedData | null) {
    if (!raw) return
    const all = raw.b3ContinuousByMonth ?? []
    const bgimc = all.find((m) => m.monthCode === 'BGImc')
    const bgic1 = all.find((m) => m.monthCode === 'BGIc1')
    if (bgimc && bgimc.ohlc.length) {
      b3SelectedMonth.value = 'BGImc'
      return
    }
    if (bgic1 && bgic1.ohlc.length) {
      b3SelectedMonth.value = 'BGIc1'
      return
    }
    const months = all.filter((m) => m.monthNum > 0)
    if (months.length > 0) {
      let best = months[0]
      let bestLast = best.ohlc.length ? best.ohlc[best.ohlc.length - 1].date : ''
      for (const m of months) {
        const last = m.ohlc.length ? m.ohlc[m.ohlc.length - 1].date : ''
        if (last > bestLast) {
          bestLast = last
          best = m
        }
      }
      b3SelectedMonth.value = best.monthCode
    }
  }

  return {
    b3MonthOptions,
    b3SelectedMonth,
    b3SelectedContinuous,
    b3MatrixDates,
    chart8Title,
    chart8Option,
    initB3DefaultMonth
  }
}

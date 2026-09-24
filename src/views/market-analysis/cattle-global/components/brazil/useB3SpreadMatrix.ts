/**
 * useB3SpreadMatrix — B3 价差矩阵热力图 + 两月合约价差分析弹窗（D6 matrix / D6b）
 *
 * 从 BrazilLiveCattleSection 抽出：矩阵需要手动 echarts.init（点击格子要解析行列），
 * 弹窗内的价差图同理，两块状态与渲染生命周期绑定在一起，故合成一个 composable。
 */

import { ref, computed, nextTick, onBeforeUnmount, watch, toValue } from 'vue'
import type { MaybeRefOrGetter } from 'vue'
import type { B3ContinuousByMonth } from '@/types/cattle-global'
import {
  buildFuturesMatrixHeatmap,
  buildFuturesSpreadChart
} from '@/utils/cattle-global/echarts-builder'
import { echarts } from '@/plugins/echarts'

export function useB3SpreadMatrix(
  monthOptions: MaybeRefOrGetter<B3ContinuousByMonth[]>,
  matrixDates: MaybeRefOrGetter<string[]>
) {
  const b3MatrixDate = ref<string>('')
  const matrixOption = computed(() => {
    const months = toValue(monthOptions)
    if (!months.length || !b3MatrixDate.value) return null
    return buildFuturesMatrixHeatmap(
      months,
      b3MatrixDate.value,
      {
        frequency: '日度',
        source: 'B3',
        unit: 'BRL/arroba',
        updateFrequency: '每日（交易日），滞后1天'
      },
      'BRL/arroba'
    )
  })
  // 矩阵默认取「当日活跃合约数最多」的交易日（矩阵最饱满；最新日期可能只有少数远月合约在交易）
  watch(
    () => toValue(matrixDates),
    () => {
      const dates = toValue(matrixDates)
      if (b3MatrixDate.value || !dates.length) return
      const months = toValue(monthOptions)
      let best = dates[0]
      let bestCount = -1
      for (const d of dates) {
        const cnt = months.filter(
          (m) => m.monthNum > 0 && m.ohlc.some((pt) => pt.date === d)
        ).length
        if (cnt > bestCount) {
          bestCount = cnt
          best = d
        }
      }
      b3MatrixDate.value = best
    },
    { immediate: true }
  )
  // 矩阵标签（供点击事件解析行列，与 matrixOption 内部排序一致：monthNum 升序）
  const matrixLabels = computed(() => {
    if (!b3MatrixDate.value) return []
    return toValue(monthOptions)
      .filter((m) => m.monthNum > 0 && m.ohlc.some((d) => d.date === b3MatrixDate.value))
      .sort((a, b) => a.monthNum - b.monthNum)
      .map((m) => m.label)
  })

  // ── D6b：两月合约价差分析弹窗 ──
  const spreadDialogVisible = ref(false)
  const spreadMonthA = ref<string>('')
  const spreadMonthB = ref<string>('')

  // 矩阵手动渲染 + 点击格子 → 弹出两月价差走势
  const matrixChartRef = ref<HTMLDivElement | null>(null)
  let matrixChartInstance: echarts.ECharts | null = null
  watch(
    [matrixOption, b3MatrixDate],
    async () => {
      if (!matrixOption.value) return
      await nextTick()
      if (!matrixChartRef.value) return
      if (!matrixChartInstance) {
        matrixChartInstance = echarts.init(matrixChartRef.value)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        matrixChartInstance.on('click', (params: any) => {
          if (!params || !Array.isArray(params.data)) return
          const x = params.data[0]
          const y = params.data[1]
          if (x === y || y <= x) return // 仅下三角（近月 − 远月）可点
          const labels = matrixLabels.value
          if (!labels || x >= labels.length || y >= labels.length) return
          const opts = toValue(monthOptions)
          const nearGroup = opts.find((m) => m.label === labels[y])
          const farGroup = opts.find((m) => m.label === labels[x])
          if (!nearGroup || !farGroup) return
          spreadMonthA.value = nearGroup.monthCode
          spreadMonthB.value = farGroup.monthCode
          spreadDialogVisible.value = true
        })
      }
      matrixChartInstance.setOption(matrixOption.value, true)
      matrixChartInstance.resize()
    },
    { immediate: true }
  )
  onBeforeUnmount(() => {
    matrixChartInstance?.dispose()
    matrixChartInstance = null
  })

  function openSpreadDialog() {
    const opts = toValue(monthOptions)
    if (opts.length >= 2) {
      spreadMonthA.value = spreadMonthA.value || opts[0].monthCode
      spreadMonthB.value = spreadMonthB.value || opts[1].monthCode
    }
    spreadDialogVisible.value = true
  }

  const spreadMonthAOpt = computed(() => {
    const opts = toValue(monthOptions)
    if (!spreadMonthA.value && opts.length) return opts[0] ?? null
    return opts.find((m) => m.monthCode === spreadMonthA.value) ?? null
  })
  const spreadMonthBOpt = computed(() => {
    const opts = toValue(monthOptions)
    if (!spreadMonthB.value && opts.length > 1) return opts[1] ?? null
    return opts.find((m) => m.monthCode === spreadMonthB.value) ?? null
  })
  const spreadOption = computed(() => {
    const a = spreadMonthAOpt.value
    const b = spreadMonthBOpt.value
    if (!a || !b || a.monthCode === b.monthCode) return null
    return buildFuturesSpreadChart(
      a,
      b,
      {
        frequency: '日度',
        source: 'B3',
        unit: 'BRL/arroba',
        updateFrequency: '每日（交易日），滞后1天'
      },
      'BRL/arroba'
    )
  })
  // 弹窗内手动渲染价差图
  const spreadChartRef = ref<HTMLDivElement | null>(null)
  let spreadChartInstance: echarts.ECharts | null = null
  watch(
    [spreadDialogVisible, spreadOption, spreadMonthA, spreadMonthB],
    async () => {
      if (!spreadDialogVisible.value || !spreadOption.value) return
      await nextTick()
      if (!spreadChartRef.value) return
      if (!spreadChartInstance) {
        spreadChartInstance = echarts.init(spreadChartRef.value)
      }
      spreadChartInstance.setOption(spreadOption.value, true)
      spreadChartInstance.resize()
    },
    { immediate: true }
  )
  onBeforeUnmount(() => {
    spreadChartInstance?.dispose()
    spreadChartInstance = null
  })

  return {
    b3MatrixDate,
    matrixOption,
    matrixChartRef,
    spreadDialogVisible,
    spreadMonthA,
    spreadMonthB,
    openSpreadDialog,
    spreadOption,
    spreadChartRef
  }
}

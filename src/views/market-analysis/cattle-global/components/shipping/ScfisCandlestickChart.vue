<!--
  ScfisCandlestickChart — SCFIS 欧线期货蜡烛图子组件

  数据源: ScfisFuturesPoint[]（来自 ShippingSectionData.scfisFutures）
  图表: K线(OHLC) + 成交量柱状图（右轴），复用 buildB3ContinuousChart 模式
-->
<template>
  <ChartTableCard
    v-if="chartOption"
    title="SCFIS 欧线期货"
    :option="chartOption"
    :meta="{
      frequency: '日度',
      source: 'SCFIS',
      unit: '指数点',
      updateFrequency: '每周五（上海航交所）'
    }"
    height="420px"
  />
  <div v-else class="scfis-empty">
    <span>暂无 SCFIS 期货数据</span>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ScfisCandlestickChart' })

  import { computed } from 'vue'
  import type { ScfisFuturesPoint } from '@/types/shipping'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildB3ContinuousChart } from '@/utils/cattle-global/echarts-builder'
  import type { B3ContractGroup } from '@/utils/cattle-global/echarts/common'
  import type { OHLCPoint, PricePoint } from '@/types/cattle-global'

  const props = defineProps<{
    futures: ScfisFuturesPoint[]
  }>()

  /**
   * 将 ScfisFuturesPoint[] 转换为 B3ContractGroup，
   * 复用 buildB3ContinuousChart（K线 + 成交量柱状图右轴）
   */
  const chartOption = computed(() => {
    if (!props.futures || props.futures.length === 0) return null

    const sorted = [...props.futures].sort((a, b) => a.tradeDate.localeCompare(b.tradeDate))

    const ohlc: OHLCPoint[] = sorted.map((p) => ({
      date: p.tradeDate,
      open: p.open,
      close: p.close,
      low: p.low,
      high: p.high
    }))

    const volume: PricePoint[] = sorted.map((p) => ({
      date: p.tradeDate,
      value: p.volume
    }))

    const contractPoints = sorted.map((p) => ({
      date: p.tradeDate,
      symbol: p.contractType
    }))

    const group: B3ContractGroup = {
      monthCode: 'scfis-active',
      label: 'SCFIS 欧线',
      ohlc,
      volume,
      contractPoints
    }

    const baseOption = buildB3ContinuousChart(
      group,
      { frequency: '日度', source: 'SCFIS', unit: '指数点' },
      '指数点',
      '手'
    )

    if (!baseOption) return null

    // 叠加 settle（结算价）虚线
    const settleData = sorted
      .filter((p) => p.settle != null)
      .map((p) => [p.tradeDate, p.settle as number] as [string, number])

    const openInterestData = sorted
      .filter((p) => p.openInterest != null)
      .map((p) => [p.tradeDate, p.openInterest] as [string, number])

    if (settleData.length > 0 || openInterestData.length > 0) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const seriesArr = Array.isArray((baseOption as any).series)
        ? // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          [...(baseOption as any).series]
        : []

      if (settleData.length > 0) {
        seriesArr.push({
          name: '结算价',
          type: 'line',
          data: settleData,
          smooth: false,
          lineStyle: { type: 'dashed', width: 1.5, color: '#e6b422' },
          itemStyle: { color: '#e6b422' },
          symbol: 'none',
          yAxisIndex: 0,
          z: 1
        })
      }

      if (openInterestData.length > 0) {
        seriesArr.push({
          name: '持仓量(手)',
          type: 'line',
          data: openInterestData,
          smooth: false,
          lineStyle: { width: 1.5, color: '#67c23a' },
          itemStyle: { color: '#67c23a' },
          symbol: 'none',
          yAxisIndex: 2,
          z: 1
        })

        // 确保第三根 y 轴存在
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const yAxisArr = Array.isArray((baseOption as any).yAxis)
          ? // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            [...(baseOption as any).yAxis]
          : // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            [(baseOption as any).yAxis]
        if (yAxisArr.length < 3) {
          yAxisArr.push({
            type: 'value',
            name: '持仓量(手)',
            nameTextStyle: { color: '#67c23a' },
            axisLabel: { color: '#67c23a' },
            splitLine: { show: false },
            position: 'right',
            offset: 60
          })
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          ;(baseOption as any).yAxis = yAxisArr
        }
      }

      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(baseOption as any).series = seriesArr
    }

    return baseOption
  })
</script>

<style scoped lang="scss">
  .scfis-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    padding: 24px;
    font-size: 14px;
    color: var(--text-muted, #909399);
    background: var(--default-box-color, #fff);
    border: 1px solid var(--default-border, #ebeef5);
    border-radius: var(--radius-lg, 12px);
  }
</style>

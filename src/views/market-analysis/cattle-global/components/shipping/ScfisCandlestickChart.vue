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
    :meta="{ frequency: '日度', source: 'SCFIS', unit: '指数点' }"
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

    const sorted = [...props.futures].sort(
      (a, b) => a.tradeDate.localeCompare(b.tradeDate)
    )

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

    return buildB3ContinuousChart(
      group,
      { frequency: '日度', source: 'SCFIS', unit: '指数点' },
      '指数点',
      '手'
    )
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

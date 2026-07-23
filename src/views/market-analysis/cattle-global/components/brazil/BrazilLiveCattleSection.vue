<!--
  BrazilLiveCattleSection — 巴西上游活牛与原材料段
  从原 BrazilDownstream 移入：D1(CEPEA活牛价+IPEA双轴)/D2(CEPEA BRL多指标)/D3(CEPEA USD多指标)/D6(B3活牛期货)
-->
<template>
  <ChainSection
    chain="live-cattle"
    title="S2 养殖"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- D1：CEPEA 活牛价格 + IPEA 牛肉批发价指数 双轴图 -->
    <ChartTableCard
      v-if="chart6DualOption"
      title="活牛价格（Boi Gordo）"
      :option="chart6DualOption"
      :meta="{ frequency: '日度/月度', source: 'CEPEA / IPEA', unit: 'BRL/arroba + 指数' }"
      height="360px"
    />
    <!-- D2：CEPEA BRL 多指标 -->
    <ChartTableCard
      v-if="cepeaPrecosBrlOption"
      title="CEPEA 活牛价格（BRL/arroba）"
      :option="cepeaPrecosBrlOption"
      :meta="{ frequency: '日度', source: 'CEPEA', unit: 'BRL/arroba' }"
      height="360px"
    />
    <!-- D3：CEPEA USD 多指标 -->
    <ChartTableCard
      v-if="cepeaPrecosUsdOption"
      title="CEPEA 活牛价格（USD/arroba）"
      :option="cepeaPrecosUsdOption"
      :meta="{ frequency: '日度', source: 'CEPEA', unit: 'USD/arroba' }"
      height="360px"
    />
    <!-- D6：B3 活牛期货 -->
    <ChartTableCard
      v-if="chart8Option"
      :title="chart8Title"
      :option="chart8Option"
      :meta="{ frequency: '日度', source: 'B3', unit: 'BRL/arroba' }"
      height="420px"
    >
      <template v-if="b3MonthOptions.length" #actions>
        <el-select
          v-model="b3SelectedMonth"
          size="small"
          placeholder="选择月份"
          style="width: 110px"
          clearable
        >
          <el-option
            v-for="m in b3MonthOptions"
            :key="m.monthCode"
            :label="m.label"
            :value="m.monthCode"
          />
        </el-select>
      </template>
    </ChartTableCard>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BrazilLiveCattleSection' })

  import { ref, computed } from 'vue'
  import type { BrazilAggregatedData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import {
    buildMultiLineChart,
    buildCandlestickChart,
    buildB3ContinuousChart
  } from '@/utils/cattle-global/echarts-builder'
  import { makeTooltipFormatter, formatXAxisDate } from '@/utils/cattle-global/date-format'

  const props = defineProps<{
    data: BrazilAggregatedData | null
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const b3SelectedMonth = ref<string>('')

  const b3MonthOptions = computed(() => {
    const d = props.data
    if (!d || !d.b3ContinuousByMonth?.length) return []
    return d.b3ContinuousByMonth
  })

  const b3SelectedContinuous = computed(() => {
    const d = props.data
    if (!d || !d.b3ContinuousByMonth?.length) return null
    if (b3SelectedMonth.value) {
      return d.b3ContinuousByMonth.find((m) => m.monthCode === b3SelectedMonth.value) || null
    }
    return d.b3ContinuousByMonth[0] || null
  })

  // D1：CEPEA 活牛价格 + IPEA 牛肉批发价指数 双轴
  const chart6DualOption = computed(() => {
    const d = props.data
    if (!d) return null
    const cepeaData = d.cepeaIpeaDual.cepea || []
    const ipeaData = d.cepeaIpeaDual.ipea || []
    if (!cepeaData.length && !ipeaData.length) return null

    const sortedCepea = [...cepeaData].sort((a, b) => a.date.localeCompare(b.date))
    const cepeaDates = sortedCepea.map((p) => p.date)
    const ipeaMap = new Map(ipeaData.map((p) => [p.date, p.value]))
    const ipeaAligned: (number | null)[] = cepeaDates.map((dt) => {
      if (ipeaMap.has(dt)) return ipeaMap.get(dt)!
      const monthKey = dt.slice(0, 7)
      for (const [k, v] of ipeaMap) {
        if (k.startsWith(monthKey)) return v
      }
      return null
    })

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: makeTooltipFormatter(cepeaDates)
      },
      legend: {
        data: ['CEPEA 活牛价格', 'IPEA 批发价指数'],
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      xAxis: {
        type: 'category',
        data: cepeaDates,
        axisLabel: {
          rotate: cepeaDates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, cepeaDates)
        }
      },
      yAxis: [
        {
          type: 'value',
          name: 'BRL/arroba',
          axisLabel: {
            formatter: (v: number) => v.toLocaleString('en-US', { maximumFractionDigits: 0 })
          }
        },
        {
          type: 'value',
          name: '指数',
          axisLabel: {
            formatter: (v: number) => v.toLocaleString('en-US', { maximumFractionDigits: 2 })
          }
        }
      ],
      series: [
        {
          name: 'CEPEA 活牛价格',
          type: 'line',
          data: sortedCepea.map((p) => p.value),
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          areaStyle: { opacity: 0.1, color: '#5B8FF9' },
          lineStyle: { width: 2, color: '#5B8FF9' }
        },
        {
          name: 'IPEA 批发价指数',
          type: 'line',
          yAxisIndex: 1,
          data: ipeaAligned,
          smooth: true,
          connectNulls: false,
          symbol: 'none',
          lineStyle: { width: 2, color: '#F6903D', type: 'dashed' }
        }
      ],
      grid: { top: 40, right: 80, bottom: 60, left: 60, containLabel: true },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 30, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ]
    }
  })

  // D2：CEPEA BRL 多指标
  const cepeaPrecosBrlOption = computed(() => {
    const d = props.data
    if (!d || !d.cepeaMultiPriceBrl.length) return null
    return buildMultiLineChart(d.cepeaMultiPriceBrl, 'CEPEA 活牛价格（BRL/arroba）', {
      frequency: '日度',
      source: 'CEPEA',
      unit: 'BRL/arroba'
    })
  })

  // D3：CEPEA USD 多指标
  const cepeaPrecosUsdOption = computed(() => {
    const d = props.data
    if (!d || !d.cepeaMultiPriceUsd.length) return null
    return buildMultiLineChart(d.cepeaMultiPriceUsd, 'CEPEA 活牛价格（USD/arroba）', {
      frequency: '日度',
      source: 'CEPEA',
      unit: 'USD/arroba'
    })
  })

  // D6：B3 活牛期货
  const chart8Title = computed(() => {
    if (b3SelectedContinuous.value)
      return `B3 活牛期货 — ${b3SelectedContinuous.value.label}连续合约`
    return 'B3 活牛期货'
  })

  const chart8Option = computed(() => {
    const d = props.data
    if (!d) return null
    if (b3SelectedContinuous.value && b3SelectedContinuous.value.ohlc.length) {
      return buildB3ContinuousChart(
        b3SelectedContinuous.value,
        { frequency: '日度', source: 'B3', unit: 'BRL/arroba' },
        'BRL/arroba',
        '合约数'
      )
    }
    if (d.b3Futures.length) {
      return buildCandlestickChart(
        d.b3Futures,
        undefined,
        { frequency: '日度', source: 'B3', unit: 'BRL' },
        'BRL',
        '合约'
      )
    }
    return null
  })

  const chartCount = computed(() => {
    let n = 0
    if (chart6DualOption.value) n++
    if (cepeaPrecosBrlOption.value) n++
    if (cepeaPrecosUsdOption.value) n++
    if (chart8Option.value) n++
    return n
  })

  defineExpose({
    initB3DefaultMonth(data: BrazilAggregatedData | null) {
      if (!data) return
      if (data.b3ContinuousByMonth?.length > 0) {
        let best = data.b3ContinuousByMonth[0]
        let bestVol = best.volume.reduce((sum: number, p: any) => sum + p.value, 0)
        for (const m of data.b3ContinuousByMonth) {
          const vol = m.volume.reduce((sum: number, p: any) => sum + p.value, 0)
          if (vol > bestVol) {
            bestVol = vol
            best = m
          }
        }
        b3SelectedMonth.value = best.monthCode
      }
    }
  })
</script>

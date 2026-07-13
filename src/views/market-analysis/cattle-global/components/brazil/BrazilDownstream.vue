<template>
  <ChainSection
    chain="downstream"
    title="下游 — 价格与期货"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 图6：CEPEA 活牛价格 + IPEA 牛肉批发价指数 双轴图 -->
    <ChartTableCard
      v-if="chart6DualOption"
      title="活牛价格（Boi Gordo）"
      :option="chart6DualOption"
      :meta="{ frequency: '日度/月度', source: 'CEPEA / IPEA', unit: 'BRL/arroba + 指数' }"
      height="360px"
    />

    <!-- CEPEA Preços BRL：BRL/arroba 单轴 -->
    <ChartTableCard
      v-if="cepeaPrecosBrlOption"
      title="牛肉产业价格"
      :option="cepeaPrecosBrlOption"
      :meta="{ frequency: '日度', source: 'CEPEA', unit: 'BRL/arroba' }"
      height="360px"
    />

    <!-- CEPEA Preços USD：USD/arroba 单轴 -->
    <ChartTableCard
      v-if="cepeaPrecosUsdOption"
      title="牛肉产业价格"
      :option="cepeaPrecosUsdOption"
      :meta="{ frequency: '日度', source: 'CEPEA', unit: 'USD/arroba' }"
      height="360px"
    />

    <!-- CEPEA 犊牛 MS 体重 -->
    <ChartTableCard
      v-if="cepeaBezerroPesoOption"
      title="犊牛 MS 体重"
      :option="cepeaBezerroPesoOption"
      :meta="{ frequency: '日度', source: 'CEPEA', unit: 'kg' }"
      height="360px"
    />

    <!-- 图7：IPEA 牛肉/活牛价比（面积折线图） -->
    <ChartTableCard
      v-if="chart7Option"
      title="牛肉/活牛价比（PR 州）"
      :option="chart7Option"
      :meta="{ frequency: '日度', source: 'IPEA / DERAL', unit: '指数' }"
      height="360px"
    />

    <!-- 图8：B3 活牛期货（连续合约K线 + 成交量） -->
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
  defineOptions({ name: 'BrazilDownstream' })

  import { ref, computed } from 'vue'
  import type { BrazilAggregatedData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import {
    buildAreaChart,
    buildMultiLineChart,
    buildCandlestickChart,
    buildB3ContinuousChart
  } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: BrazilAggregatedData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── B3 同月连续合约月份选择（月份代码 F/G/H/...） ──

  const b3SelectedMonth = ref<string>('')

  /** 可选月份列表 */
  const b3MonthOptions = computed(() => {
    const d = props.data
    if (!d || !d.b3ContinuousByMonth?.length) return []
    return d.b3ContinuousByMonth
  })

  /** 当前选中的 B3 同月连续合约（拼接 F22-F27 等同月所有年份） */
  const b3SelectedContinuous = computed(() => {
    const d = props.data
    if (!d || !d.b3ContinuousByMonth?.length) return null
    if (b3SelectedMonth.value) {
      return d.b3ContinuousByMonth.find((m) => m.monthCode === b3SelectedMonth.value) || null
    }
    // 默认选交易量最大的月份（最活跃合约的拼接）
    return d.b3ContinuousByMonth[0] || null
  })

  // ── 图6：CEPEA 活牛价格 + IPEA 牛肉批发价指数 双轴图 ──

  const chart6DualOption = computed(() => {
    const d = props.data
    if (!d) return null
    const cepeaData = d.cepeaIpeaDual.cepea || []
    const ipeaData = d.cepeaIpeaDual.ipea || []
    if (!cepeaData.length && !ipeaData.length) return null

    const sortedCepea = [...cepeaData].sort((a, b) => a.date.localeCompare(b.date))
    const isMultiYear = sortedCepea.length > 24

    // 以 CEPEA 日期为主轴，IPEA 月度数据按月份前缀对齐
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
        formatter: (params: any) => {
          if (!Array.isArray(params) || !params.length) return ''
          const date = params[0].axisValue ?? ''
          const lines = [`<strong>${date}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            const unit = p.seriesName === 'CEPEA 活牛价格' ? ' BRL/arroba' : ''
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${Number(p.value).toLocaleString('en-US', { maximumFractionDigits: 2 })}${unit}</strong>`
            )
          }
          return lines.join('<br/>')
        }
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
        axisLabel: { rotate: cepeaDates.length > 30 ? 45 : 0 }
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
          lineStyle: { width: 2, color: '#5B8FF9' },
          itemStyle: { color: '#5B8FF9' },
          emphasis: { focus: 'series' }
        },
        {
          name: 'IPEA 批发价指数',
          type: 'line',
          yAxisIndex: 1,
          data: ipeaAligned,
          smooth: true,
          connectNulls: false,
          symbol: 'none',
          lineStyle: { width: 2, color: '#F6903D', type: 'dashed' },
          itemStyle: { color: '#F6903D' },
          emphasis: { focus: 'series' }
        }
      ],
      grid: isMultiYear
        ? { top: 40, right: 80, bottom: 80, left: 60, containLabel: true }
        : { left: 60, right: 80, top: 40, bottom: 60, containLabel: true },
      ...(isMultiYear
        ? {
            dataZoom: [
              { type: 'slider', start: 0, end: 100, bottom: 30, height: 16 },
              { type: 'inside', start: 0, end: 100 }
            ]
          }
        : {})
    }
  })

  // ── CEPEA Preços BRL：BRL/arroba 单轴 ──

  const cepeaPrecosBrlOption = computed(() => {
    const d = props.data
    if (!d || !d.cepeaMultiPriceBrl.length) return null
    return buildMultiLineChart(d.cepeaMultiPriceBrl, 'CEPEA 牛肉产业价格（BRL/arroba）', {
      frequency: '日度',
      source: 'CEPEA',
      unit: 'BRL/arroba'
    })
  })

  // ── CEPEA Preços USD：USD/arroba 单轴 ──

  const cepeaPrecosUsdOption = computed(() => {
    const d = props.data
    if (!d || !d.cepeaMultiPriceUsd.length) return null
    return buildMultiLineChart(d.cepeaMultiPriceUsd, 'CEPEA 牛肉产业价格（USD/arroba）', {
      frequency: '日度',
      source: 'CEPEA',
      unit: 'USD/arroba'
    })
  })

  // ── CEPEA 犊牛 MS 体重 ──

  const cepeaBezerroPesoOption = computed(() => {
    const d = props.data
    if (!d || !d.cepeaBezerroPeso.length) return null
    return buildAreaChart(d.cepeaBezerroPeso, 'CEPEA 犊牛 MS 体重', undefined, {
      frequency: '日度',
      source: 'CEPEA',
      unit: 'kg'
    })
  })

  // ── 图7：IPEA 牛肉/活牛价比（面积折线图） ──

  const chart7Option = computed(() => {
    const d = props.data
    if (!d || !d.beefCattleRatio.length || !d.beefCattleRatio[0]?.data.length) return null
    const series = d.beefCattleRatio[0]
    return buildAreaChart(series.data, series.name || 'IPEA 牛肉/活牛价比（PR 州）', undefined, {
      frequency: series.frequency || '日度',
      source: series.source || 'IPEA / DERAL',
      unit: series.unit || '指数'
    })
  })

  // ── 图8：B3 活牛期货（同月连续合约K线 + 成交量右轴） ──

  const chart8Title = computed(() => {
    if (b3SelectedContinuous.value) {
      return `B3 活牛期货 — ${b3SelectedContinuous.value.label}连续合约`
    }
    return 'B3 活牛期货'
  })

  const chart8Option = computed(() => {
    const d = props.data
    if (!d) return null
    // 优先使用同月连续合约图（拼接 F22-F27 等）
    if (b3SelectedContinuous.value && b3SelectedContinuous.value.ohlc.length) {
      return buildB3ContinuousChart(
        b3SelectedContinuous.value,
        { frequency: '日度', source: 'B3', unit: 'BRL/arroba' },
        'BRL/arroba',
        '合约数'
      )
    }
    // 回退到旧的主力合约图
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

  // ── 图表数量 ──

  const chartCount = computed(() => {
    let n = 0
    if (chart6DualOption.value) n++
    if (cepeaPrecosBrlOption.value) n++
    if (cepeaPrecosUsdOption.value) n++
    if (cepeaBezerroPesoOption.value) n++
    if (chart7Option.value) n++
    if (chart8Option.value) n++
    return n
  })

  // ── 暴露给父组件：初始化默认选中月份 ──

  defineExpose({
    initB3DefaultMonth(data: BrazilAggregatedData) {
      if (data.b3ContinuousByMonth?.length > 0) {
        let best = data.b3ContinuousByMonth[0]
        let bestVol = best.volume.reduce((sum, p) => sum + p.value, 0)
        for (const m of data.b3ContinuousByMonth) {
          const vol = m.volume.reduce((sum, p) => sum + p.value, 0)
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

<template>
  <ChainSection
    chain="downstream"
    title="下游 — 价格与期货"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 图6：CEPEA 活牛价格（Boi Gordo CEPEA/ESALQ）— 日度 -->
    <ChartTableCard
      v-if="chart6Option"
      title="CEPEA 活牛价格（Boi Gordo CEPEA/ESALQ）"
      :option="chart6Option"
      :meta="{ frequency: '日度', source: 'CEPEA', unit: 'BRL/arroba' }"
      height="360px"
    />

    <!-- 图6b：IPEA 牛肉批发价指数 — 月度（独立图表，避免与日度 CEPEA 共享 x 轴被压缩） -->
    <ChartTableCard
      v-if="ipeaBeefIndexOption"
      title="IPEA 牛肉批发价指数"
      :option="ipeaBeefIndexOption"
      :meta="{ frequency: '月度', source: 'IPEA', unit: '指数' }"
      height="360px"
    />

    <!-- CEPEA Preços BRL：BRL/arroba 单轴 -->
    <ChartTableCard
      v-if="cepeaPrecosBrlOption"
      title="CEPEA 牛肉产业价格（BRL/arroba）"
      :option="cepeaPrecosBrlOption"
      :meta="{ frequency: '日度', source: 'CEPEA', unit: 'BRL/arroba' }"
      height="360px"
    />

    <!-- CEPEA Preços USD：USD/arroba 单轴 -->
    <ChartTableCard
      v-if="cepeaPrecosUsdOption"
      title="CEPEA 牛肉产业价格（USD/arroba）"
      :option="cepeaPrecosUsdOption"
      :meta="{ frequency: '日度', source: 'CEPEA', unit: 'USD/arroba' }"
      height="360px"
    />

    <!-- CEPEA 犊牛 MS 体重 -->
    <ChartTableCard
      v-if="cepeaBezerroPesoOption"
      title="CEPEA 犊牛 MS 体重"
      :option="cepeaBezerroPesoOption"
      :meta="{ frequency: '日度', source: 'CEPEA', unit: 'kg' }"
      height="360px"
    />

    <!-- 图7：IPEA 牛肉/活牛价比（面积折线图） -->
    <ChartTableCard
      v-if="chart7Option"
      title="IPEA 牛肉/活牛价比（PR 州）"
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
    buildSimpleLineChart,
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

  // ── 图6：CEPEA 活牛价格（Boi Gordo CEPEA/ESALQ）— 日度 ──

  const chart6Option = computed(() => {
    const d = props.data
    if (!d || !d.cepeaIpeaDual.cepea.length) return null
    return buildAreaChart(
      d.cepeaIpeaDual.cepea,
      'CEPEA 活牛价格（Boi Gordo CEPEA/ESALQ）',
      undefined,
      { frequency: '日度', source: 'CEPEA', unit: 'BRL/arroba' }
    )
  })

  // ── 图6b：IPEA 牛肉批发价指数 — 月度（独立折线图） ──

  const ipeaBeefIndexOption = computed(() => {
    const d = props.data
    if (!d || !d.cepeaIpeaDual.ipea.length) return null
    return buildSimpleLineChart(d.cepeaIpeaDual.ipea, 'IPEA 牛肉批发价指数', {
      frequency: '月度',
      source: 'IPEA',
      unit: '指数'
    })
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
    if (chart6Option.value) n++
    if (ipeaBeefIndexOption.value) n++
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

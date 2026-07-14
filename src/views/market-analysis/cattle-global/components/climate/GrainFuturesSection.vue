<!--
  GrainFuturesSection — 谷物期货（气候Tab新增段）

  数据来源：cattle_climate.db / grain_futures（由GrainFuturesCollector采集）
  图表：2张（玉米/大豆/小麦收盘价 + 玉米/大豆价比）

  行情含义：
    期货价格是饲料原料的前瞻信号
    玉米/大豆价比<2.0=蛋白饲料便宜→育肥利润改善
-->
<template>
  <ChainSection
    chain="monitor"
    title="谷物期货（饲料原料前瞻）"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- G1: 谷物期货收盘价 -->
    <ChartTableCard
      v-if="futuresPriceOption"
      title="CBOT谷物期货收盘价"
      :meta="{ frequency: '日度', source: 'yfinance', unit: 'USD/蒲式耳' }"
      :option="futuresPriceOption"
      height="360px"
    />

    <!-- G2: 玉米/大豆价比 -->
    <ChartTableCard
      v-if="cornSoyRatioOption"
      title="玉米/大豆期货价比"
      :meta="{ frequency: '日度', source: 'yfinance', unit: '价比' }"
      :option="cornSoyRatioOption"
      height="300px"
    >
      <template #actions>
        <span class="futures-hint">价比&lt;2.0=蛋白饲料便宜 → 育肥利润改善</span>
      </template>
    </ChartTableCard>

    <!-- 无数据时显示提示 -->
    <EmptyState
      v-if="chartCount === 0"
      type="empty"
      title="谷物期货数据暂未采集"
      description="请在爬虫控制台执行 GrainFutures 采集后刷新"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'GrainFuturesSection' })

  import { computed } from 'vue'
  import type { ClimateData, PriceSeries } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import EmptyState from '../../../_shared/EmptyState.vue'
  import { buildMultiLineChart, buildSimpleLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: ClimateData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // 期货中文名映射
  const SYMBOL_NAMES_ZH: Record<string, string> = {
    'ZC=F': 'CBOT玉米',
    'ZS=F': 'CBOT大豆',
    'ZM=F': 'CBOT豆粕',
    'ZL=F': 'CBOT豆油',
    'ZW=F': 'CBOT小麦',
    'KE=F': 'KC硬红冬小麦',
    'ZO=F': 'CBOT燕麦',
    'LE=F': 'CME活牛',
    'GF=F': 'CME育肥牛',
    'HE=F': 'CME瘦肉猪',
    'DC=F': 'CME三级牛奶'
  }

  // G1: 谷物期货收盘价多折线
  const futuresPriceOption = computed(() => {
    const raw = props.data?.grainFutures ?? []
    if (!raw.length) return null

    // 按 symbol 分组
    const bySymbol = new Map<string, { date: string; value: number }[]>()
    for (const p of raw) {
      if (p.close == null || p.close <= 0) continue
      if (!bySymbol.has(p.symbol)) bySymbol.set(p.symbol, [])
      bySymbol.get(p.symbol)!.push({ date: p.date, value: p.close })
    }

    const series: PriceSeries[] = []
    for (const [symbol, points] of bySymbol) {
      if (points.length > 0) {
        series.push({
          name: SYMBOL_NAMES_ZH[symbol] || symbol,
          data: points.sort((a, b) => a.date.localeCompare(b.date)),
          unit: 'USD/蒲式耳',
          frequency: '日度',
          source: 'yfinance'
        })
      }
    }

    if (!series.length) return null
    return buildMultiLineChart(series, 'CBOT谷物期货收盘价', {
      frequency: '日度',
      source: 'yfinance',
      unit: 'USD/蒲式耳'
    })
  })

  // G2: 玉米/大豆价比
  const cornSoyRatioOption = computed(() => {
    const raw = props.data?.grainFutures ?? []
    if (!raw.length) return null

    const cornMap = new Map<string, number>()
    const soyMap = new Map<string, number>()
    for (const p of raw) {
      if (p.close == null || p.close <= 0) continue
      if (p.symbol === 'ZC=F') cornMap.set(p.date, p.close)
      else if (p.symbol === 'ZS=F') soyMap.set(p.date, p.close)
    }

    const ratioData: { date: string; value: number }[] = []
    for (const [date, cornPrice] of cornMap) {
      const soyPrice = soyMap.get(date)
      if (soyPrice && soyPrice > 0) {
        ratioData.push({ date, value: Number((cornPrice / soyPrice).toFixed(4)) })
      }
    }

    if (ratioData.length < 2) return null
    ratioData.sort((a, b) => a.date.localeCompare(b.date))
    return buildSimpleLineChart(ratioData, '玉米/大豆期货价比', {
      frequency: '日度',
      source: 'yfinance',
      unit: '价比'
    })
  })

  const chartCount = computed(() => {
    let n = 0
    if (futuresPriceOption.value) n++
    if (cornSoyRatioOption.value) n++
    return n
  })
</script>

<style scoped lang="scss">
  .futures-hint {
    font-size: 11px;
    color: var(--text-muted);
    white-space: nowrap;
  }
</style>

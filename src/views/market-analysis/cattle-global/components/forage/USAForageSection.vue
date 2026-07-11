<!--
  USAForageSection — 美国专属上游饲草与饲料段

  7张图：
  US-F1: 饲料原料价格(5种) — 多折线
  US-F2: 育肥成本结构 — 堆积柱状图
  US-F3: 每百磅增重成本 — 多折线
  US-F4: 育肥利润(保本vs实际售价) — 双折线+阴影
  US-F5: FAO饲料原料价格对比 — 多折线
  US-F6: 玉米/大豆价比 — 单折线
  US-F7: 干草价格 — 多折线

  数据来源：cattle_usa.db / usda_cattle_feeding + cattle_fao.db / fao_prices
-->
<template>
  <ChainSection
    chain="upstream"
    title="上游 — 饲草与饲料（美国）"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- US-F1: 饲料原料价格(5种) -->
    <ChartTableCard
      v-if="feedPricesOption"
      title="饲料原料价格（High Plains）"
      :meta="{ frequency: '月度滚动', source: 'USDA', unit: 'USD/英担 或 USD/吨' }"
      :option="feedPricesOption"
      height="360px"
    />

    <!-- US-F2: 育肥成本结构 -->
    <ChartTableCard
      v-if="costStructureOption"
      title="育肥成本结构"
      :meta="{ frequency: '月度滚动', source: 'USDA', unit: 'USD/头' }"
      :option="costStructureOption"
      height="360px"
    />

    <!-- US-F3: 每百磅增重成本 -->
    <ChartTableCard
      v-if="costPerCwtOption"
      title="每百磅增重成本"
      :meta="{ frequency: '月度滚动', source: 'USDA', unit: 'USD/英担' }"
      :option="costPerCwtOption"
      height="360px"
    />

    <!-- US-F4: 育肥利润(保本vs实际售价) -->
    <ChartTableCard
      v-if="profitOption"
      title="育肥利润（保本售价 vs 实际售价）"
      :meta="{ frequency: '月度滚动', source: 'USDA', unit: 'USD/英担' }"
      :option="profitOption"
      height="360px"
    />

    <!-- US-F5: FAO饲料原料价格对比 -->
    <ChartTableCard
      v-if="faoForageOption"
      title="FAO 饲料原料价格对比"
      :meta="{ frequency: '年度', source: 'FAO', unit: 'USD/tonne' }"
      :option="faoForageOption"
      height="360px"
    />

    <!-- US-F6: 玉米/大豆价比 -->
    <ChartTableCard
      v-if="cornSoyRatioOption"
      title="玉米/大豆价比趋势"
      :meta="{ frequency: '年度', source: 'FAO', unit: '价比' }"
      :option="cornSoyRatioOption"
      height="300px"
    >
      <template #actions>
        <span class="forage-hint">价比&lt;2.0=蛋白饲料便宜 → 育肥利润改善</span>
      </template>
    </ChartTableCard>

    <!-- US-F7: 干草价格（含在feedPrices中，若usda_livestock_prices有Hay则额外展示） -->
    <ChartTableCard
      v-if="hayPriceOption"
      title="干草价格"
      :meta="{ frequency: '月度', source: 'USDA', unit: 'USD/吨' }"
      :option="hayPriceOption"
      height="300px"
    />

    <!-- US-F8: 美国各州PDSI干旱指数 -->
    <ChartTableCard
      v-if="pdsiOption"
      title="美国主要养牛州PDSI干旱指数"
      :meta="{ frequency: '月度', source: 'NCEI', unit: 'PDSI' }"
      :option="pdsiOption"
      height="360px"
    >
      <template #actions>
        <span class="forage-hint">PDSI&lt;-3=极端干旱→牧草减产→存栏下降</span>
      </template>
    </ChartTableCard>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'USAForageSection' })

  import { computed } from 'vue'
  import type { PriceSeries } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import {
    buildMultiLineChart,
    buildSimpleLineChart,
    buildStackedBarChart,
    buildDualLineChart
  } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: any
    countryId?: string
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 从 data.extended 中提取 cattleFeeding 数据 ──
  const cattleFeeding = computed(() => props.data?.extended?.cattleFeeding ?? [])

  // ── US-F1: 饲料原料价格(5种 Prices: 开头) ──
  const feedPricesOption = computed(() => {
    const series = cattleFeeding.value.filter((s: any) => s.name.startsWith('Prices:'))
    if (!series.length) return null
    // 转换为 PriceSeries 格式
    const ps: PriceSeries[] = series.map((s: any) => ({
      name: s.name.replace('Prices: ', ''),
      data: s.data,
      unit: s.unit,
      frequency: '月度滚动',
      source: 'USDA'
    }))
    return buildMultiLineChart(ps, '饲料原料价格', {
      frequency: '月度滚动',
      source: 'USDA',
      unit: 'USD/英担'
    })
  })

  // ── US-F2: 育肥成本结构(Expenses: 开头) ──
  const costStructureOption = computed(() => {
    const series = cattleFeeding.value.filter((s: any) => s.name.startsWith('Expenses:'))
    if (!series.length) return null
    // 转换为堆积柱状图格式
    const byDate: Record<string, Record<string, number>> = {}
    for (const s of series) {
      const name = s.name.replace('Expenses: ', '')
      for (const p of s.data) {
        if (!byDate[p.date]) byDate[p.date] = {}
        byDate[p.date][name] = (byDate[p.date][name] || 0) + p.value
      }
    }
    const stackedData = Object.entries(byDate)
      .map(([date, categories]) => ({ date, categories }))
      .sort((a, b) => a.date.localeCompare(b.date))
    if (!stackedData.length) return null
    return buildStackedBarChart(stackedData, {
      frequency: '月度滚动',
      source: 'USDA',
      unit: 'USD/头'
    })
  })

  // ── US-F3: 每百磅增重成本(Cost per 100 pounds 开头) ──
  const costPerCwtOption = computed(() => {
    const series = cattleFeeding.value.filter((s: any) => s.name.startsWith('Cost per 100'))
    if (!series.length) return null
    const ps: PriceSeries[] = series.map((s: any) => ({
      name: s.name.replace('Cost per 100 pounds gain: ', ''),
      data: s.data,
      unit: 'USD/英担',
      frequency: '月度滚动',
      source: 'USDA'
    }))
    return buildMultiLineChart(ps, '每百磅增重成本', {
      frequency: '月度滚动',
      source: 'USDA',
      unit: 'USD/英担'
    })
  })

  // ── US-F4: 育肥利润(保本vs实际售价) ──
  const profitOption = computed(() => {
    const breakeven = cattleFeeding.value.find(
      (s: any) => s.name === 'Selling price required to cover: All costs'
    )
    const actual = cattleFeeding.value.find(
      (s: any) => s.name === 'Selling price required to cover: Selling price'
    )
    if (!breakeven || !actual) return null
    return buildDualLineChart(
      { name: '保本售价', data: breakeven.data },
      { name: '实际售价', data: actual.data },
      undefined,
      undefined,
      { frequency: '月度滚动', source: 'USDA', unit: 'USD/英担' }
    )
  })

  // ── US-F5: FAO饲料原料价格对比 ──
  const faoForageOption = computed(() => {
    const series = props.data?.extended?.foragePriceUsd ?? []
    if (!series.length) return null
    return buildMultiLineChart(series, 'FAO饲料原料价格', {
      frequency: '年度',
      source: 'FAO',
      unit: 'USD/tonne'
    })
  })

  // ── US-F6: 玉米/大豆价比 ──
  const cornSoyRatioOption = computed(() => {
    const series = props.data?.extended?.foragePriceUsd ?? []
    if (!series.length) return null
    const corn = series.find((s: PriceSeries) => s.name === '玉米')
    const soy = series.find((s: PriceSeries) => s.name === '大豆')
    if (!corn || !soy) return null

    const soyMap = new Map<string, number>()
    for (const p of soy.data) {
      if (p.value > 0) soyMap.set(p.date, p.value)
    }
    const ratioData: { date: string; value: number }[] = []
    for (const p of corn.data) {
      const soyPrice = soyMap.get(p.date)
      if (soyPrice && soyPrice > 0 && p.value > 0) {
        ratioData.push({ date: p.date, value: Number((p.value / soyPrice).toFixed(4)) })
      }
    }
    if (ratioData.length < 2) return null
    return buildSimpleLineChart(ratioData, '玉米/大豆价比', {
      frequency: '年度',
      source: 'FAO',
      unit: '价比'
    })
  })

  // ── US-F7: 干草价格(从feedPrices中提取Alfalfa hay) ──
  const hayPriceOption = computed(() => {
    const haySeries = cattleFeeding.value.filter(
      (s: any) => s.name.toLowerCase().includes('hay') || s.name.toLowerCase().includes('alfalfa')
    )
    if (!haySeries.length) return null
    const ps: PriceSeries[] = haySeries.map((s: any) => ({
      name: s.name.replace('Prices: ', ''),
      data: s.data,
      unit: 'USD/吨',
      frequency: '月度滚动',
      source: 'USDA'
    }))
    return buildMultiLineChart(ps, '干草价格', {
      frequency: '月度滚动',
      source: 'USDA',
      unit: 'USD/吨'
    })
  })

  // ── US-F8: 美国各州PDSI干旱指数（从climate.db获取，需后端API支持）──
  // PDSI数据存在cattle_climate.db/us_pdsi_state表，通过extended字段传递
  const pdsiOption = computed(() => {
    const pdsiData = props.data?.extended?.usaPdsi ?? []
    if (!pdsiData.length) return null
    // 按state分组构建多折线
    const byState = new Map<string, { date: string; value: number }[]>()
    for (const p of pdsiData) {
      if (!byState.has(p.state)) byState.set(p.state, [])
      byState.get(p.state)!.push({ date: p.date, value: p.value })
    }
    const ps: PriceSeries[] = []
    for (const [state, points] of byState) {
      if (points.length > 0) {
        ps.push({
          name: state,
          data: points.sort((a, b) => a.date.localeCompare(b.date)),
          unit: 'PDSI',
          frequency: '月度',
          source: 'NCEI'
        })
      }
    }
    if (!ps.length) return null
    return buildMultiLineChart(ps, '美国各州PDSI', {
      frequency: '月度',
      source: 'NCEI',
      unit: 'PDSI'
    })
  })

  // ── 图表数量 ──
  const chartCount = computed(() => {
    let n = 0
    if (feedPricesOption.value) n++
    if (costStructureOption.value) n++
    if (costPerCwtOption.value) n++
    if (profitOption.value) n++
    if (faoForageOption.value) n++
    if (cornSoyRatioOption.value) n++
    if (hayPriceOption.value) n++
    if (pdsiOption.value) n++
    return n
  })
</script>

<style scoped lang="scss">
  .forage-hint {
    font-size: 11px;
    color: var(--text-muted);
    white-space: nowrap;
  }
</style>

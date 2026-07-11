<!--
  ForageSection — 上游饲草与饲料段（通用）

  展示FAO饲料原料价格(玉米/大豆/小麦/大麦/高粱等)，
  以及玉米/大豆价比趋势。

  数据来源：cattle_fao.db / fao_prices（已通过 aggregator 提取为 PriceSeries[]）
  图表：2-3张（饲料原料价格多折线 + PPI多折线 + 玉米/大豆价比单折线）

  用法：
    - 巴西/阿根廷：在专属Dashboard的chain-sections.ts中注册
    - 6国通用：在COUNTRY_CHAIN_SECTIONS中注册
-->
<template>
  <ChainSection
    chain="upstream"
    title="上游 — 饲草与饲料"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 图1：饲料原料生产者价格 (USD/tonne) -->
    <ChartTableCard
      v-if="foragePriceOption"
      :title="`${countryLabel}饲料原料生产者价格`"
      :meta="{ frequency: '年度', source: 'FAO', unit: 'USD/tonne' }"
      :option="foragePriceOption"
      height="360px"
    />

    <!-- 图2：饲料原料生产者价格指数 (PPI) -->
    <ChartTableCard
      v-if="foragePpiOption"
      :title="`${countryLabel}饲料原料价格指数 (PPI)`"
      :meta="{ frequency: '年度', source: 'FAO', unit: 'PPI (2014-2016=100)' }"
      :option="foragePpiOption"
      height="360px"
    />

    <!-- 图3：玉米/大豆价比趋势 -->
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

    <!-- 图4（加拿大专属）：玉米/大豆播种面积 -->
    <ChartTableCard
      v-if="canadaCropAcreageOption"
      title="饲料作物播种面积（加拿大）"
      :meta="{ frequency: '年度', source: 'StatCan', unit: '英亩' }"
      :option="canadaCropAcreageOption"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ForageSection' })

  import { computed } from 'vue'
  import type { PriceSeries } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildMultiLineChart, buildSimpleLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    /** 聚合后的数据（含 foragePriceUsd / foragePricePpi） */
    data: any
    /** 国家ID，用于显示标签 */
    countryId?: string
    /** 段折叠状态 */
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 国家标签 ──
  const COUNTRY_LABELS: Record<string, string> = {
    brazil: '巴西',
    argentina: '阿根廷',
    uruguay: '乌拉圭',
    usa: '美国',
    canada: '加拿大',
    australia: '澳大利亚',
    new_zealand: '新西兰',
    europe: '欧盟'
  }
  const countryLabel = computed(() => COUNTRY_LABELS[props.countryId || ''] || '')

  // ── 从 data 中提取已聚合的饲料原料价格 ──
  // 兼容两种数据结构：
  //   巴西: data.foragePriceUsd (BrazilAggregatedData)
  //   阿根廷: data.foragePriceUsd (ArgentinaDashboardData)
  //   6国通用: data.extended.foragePriceUsd (CountryAggregatedData)
  const foragePriceUsd = computed<PriceSeries[]>(() => {
    if (props.data?.foragePriceUsd) return props.data.foragePriceUsd
    if (props.data?.extended?.foragePriceUsd) return props.data.extended.foragePriceUsd
    return []
  })
  const foragePricePpi = computed<PriceSeries[]>(() => {
    if (props.data?.foragePricePpi) return props.data.foragePricePpi
    if (props.data?.extended?.foragePricePpi) return props.data.extended.foragePricePpi
    return []
  })

  // ── 图1：饲料原料 USD/tonne ──
  const foragePriceOption = computed(() => {
    const series = foragePriceUsd.value
    if (!series.length) return null
    return buildMultiLineChart(series, '饲料原料价格', {
      frequency: '年度',
      source: 'FAO',
      unit: 'USD/tonne'
    })
  })

  // ── 图2：饲料原料 PPI ──
  const foragePpiOption = computed(() => {
    const series = foragePricePpi.value
    if (!series.length) return null
    return buildMultiLineChart(series, '饲料原料PPI', {
      frequency: '年度',
      source: 'FAO',
      unit: '指数'
    })
  })

  // ── 图3：玉米/大豆价比 ──
  const cornSoyRatioOption = computed(() => {
    const series = foragePriceUsd.value
    if (!series.length) return null

    // 找到玉米和大豆的 PriceSeries
    const corn = series.find((s) => s.name === '玉米' || s.name === 'Maize (corn)')
    const soy = series.find((s) => s.name === '大豆' || s.name === 'Soya beans')
    if (!corn || !soy) return null

    // 按年份对齐计算价比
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

  // ── 图4（加拿大专属）：玉米/大豆播种面积 ──
  const canadaCropAcreageOption = computed(() => {
    if (props.countryId !== 'canada') return null
    const series = props.data?.extended?.canadaCropAcreage ?? []
    if (!series.length) return null
    // 转为多折线图（按作物分线）
    return buildMultiLineChart(series, '饲料作物播种面积', {
      frequency: '年度',
      source: 'StatCan',
      unit: '英亩'
    })
  })

  // ── 图表数量 ──
  const chartCount = computed(() => {
    let n = 0
    if (foragePriceOption.value) n++
    if (foragePpiOption.value) n++
    if (cornSoyRatioOption.value) n++
    if (canadaCropAcreageOption.value) n++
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

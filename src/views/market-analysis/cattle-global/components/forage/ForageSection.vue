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
  <div v-if="embedded" class="forage-embedded">
    <!-- 图1：饲料原料生产者价格 (USD/tonne) -->
    <ChartTableCard
      v-if="foragePriceOption"
      :title="`${countryLabel}饲料原料生产者价格`"
      :meta="{
        frequency: '年度',
        source: 'FAO',
        unit: 'USD/tonne',
        updateFrequency: '每年3月（FAOSTAT 年鉴）'
      }"
      :option="foragePriceOption"
      height="360px"
      :hide-interpretation="true"
    />

    <!-- 图2：饲料原料生产者价格指数 (PPI) -->
    <ChartTableCard
      v-if="foragePpiOption"
      :title="`${countryLabel}饲料原料价格指数 (PPI)`"
      :meta="{
        frequency: '年度',
        source: 'FAO',
        unit: 'PPI (2014-2016=100)',
        updateFrequency: '每年3月（FAOSTAT 年鉴）'
      }"
      :option="foragePpiOption"
      height="360px"
      :hide-interpretation="true"
    />

    <!-- 图4（加拿大专属）：玉米/大豆播种面积 -->
    <ChartTableCard
      v-if="canadaCropAcreageOption"
      title="饲料作物播种面积（加拿大）"
      :meta="{
        frequency: '年度',
        source: 'StatCan',
        unit: '英亩',
        updateFrequency: '每年3月（FAOSTAT 年鉴）'
      }"
      :option="canadaCropAcreageOption"
      height="360px"
      :hide-interpretation="true"
    />

    <!-- 图5（EU专属）：Agridata 谷物价格 — 按品种分线 -->
    <ChartTableCard
      v-if="euCerealOption"
      title="EU 谷物价格"
      :meta="{
        frequency: '周度',
        source: 'Agridata EU',
        unit: '€/tonne',
        updateFrequency: '每年3月（FAOSTAT 年鉴）'
      }"
      :option="euCerealOption"
      height="400px"
      :hide-interpretation="true"
    />
  </div>
  <ChainSection
    v-else
    chain="feed"
    title="S1 饲料"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 图1：饲料原料生产者价格 (USD/tonne) -->
    <ChartTableCard
      v-if="foragePriceOption"
      :title="`${countryLabel}饲料原料生产者价格`"
      :meta="{
        frequency: '年度',
        source: 'FAO',
        unit: 'USD/tonne',
        updateFrequency: '每年3月（FAOSTAT 年鉴）'
      }"
      :option="foragePriceOption"
      height="360px"
    />

    <!-- 图2：饲料原料生产者价格指数 (PPI) -->
    <ChartTableCard
      v-if="foragePpiOption"
      :title="`${countryLabel}饲料原料价格指数 (PPI)`"
      :meta="{
        frequency: '年度',
        source: 'FAO',
        unit: 'PPI (2014-2016=100)',
        updateFrequency: '每年3月（FAOSTAT 年鉴）'
      }"
      :option="foragePpiOption"
      height="360px"
    />

    <!-- 图4（加拿大专属）：玉米/大豆播种面积 -->
    <ChartTableCard
      v-if="canadaCropAcreageOption"
      title="饲料作物播种面积（加拿大）"
      :meta="{
        frequency: '年度',
        source: 'StatCan',
        unit: '英亩',
        updateFrequency: '每年3月（FAOSTAT 年鉴）'
      }"
      :option="canadaCropAcreageOption"
      height="360px"
    />

    <!-- 图5（EU专属）：Agridata 谷物价格 — 按品种分线 -->
    <ChartTableCard
      v-if="euCerealOption"
      title="EU 谷物价格"
      :meta="{
        frequency: '周度',
        source: 'Agridata EU',
        unit: '€/tonne',
        updateFrequency: '每年3月（FAOSTAT 年鉴）'
      }"
      :option="euCerealOption"
      height="400px"
      :hide-interpretation="true"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ForageSection' })

  import { computed } from 'vue'
  import type { PriceSeries } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    /** 聚合后的数据（含 foragePriceUsd / foragePricePpi） */
    data: any
    /** 国家ID，用于显示标签 */
    countryId?: string
    /** 段折叠状态 */
    open: boolean
    /** 嵌入模式：不包裹 ChainSection */
    embedded?: boolean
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

  // ── 图4（加拿大专属）：玉米/大豆播种面积 ──
  const CROP_NAME_MAP: Record<string, string> = {
    Barley: '大麦',
    'Canola (including rapeseed)': '油菜籽（含菜籽）',
    'Corn for grain': '籽粒玉米',
    Soybeans: '大豆'
  }
  const canadaCropAcreageOption = computed(() => {
    if (props.countryId !== 'canada') return null
    const series = props.data?.extended?.canadaCropAcreage ?? []
    if (!series.length) return null
    // 转为多折线图（按作物分线，翻译作物名）
    return buildMultiLineChart(
      series.map((s: PriceSeries) => ({ ...s, name: CROP_NAME_MAP[s.name] || s.name })),
      '饲料作物播种面积',
      {
        frequency: '年度',
        source: 'StatCan',
        unit: '英亩'
      }
    )
  })

  // ── 图5（EU专属）：Agridata 谷物价格 ──
  const EU_MAJOR_STATES = ['德国', '法国', '意大利', '西班牙', '荷兰', '波兰']
  const euCerealOption = computed(() => {
    if (props.countryId !== 'europe') return null
    const cereals = props.data?.extended?.agridataCereals as PriceSeries[] | undefined
    if (!cereals || !cereals.length) return null
    // Filter to major member states only for readability
    const filtered = cereals.filter((s) => EU_MAJOR_STATES.includes(s.name))
    if (!filtered.length) return null
    return buildMultiLineChart(filtered, 'EU 谷物价格（主要成员国）', {
      frequency: '周度',
      source: 'Agridata EU',
      unit: '€/tonne'
    })
  })

  // ── 图表数量 ──
  const chartCount = computed(() => {
    let n = 0
    if (foragePriceOption.value) n++
    if (foragePpiOption.value) n++
    if (canadaCropAcreageOption.value) n++
    if (euCerealOption.value) n++
    return n
  })
</script>

<style scoped lang="scss">
  // 嵌入模式：使用 display: contents 让子 ChartTableCard 穿透到父 grid
  .forage-embedded {
    display: contents;
  }

  .forage-hint {
    font-size: 11px;
    color: var(--text-muted);
    white-space: nowrap;
  }
</style>

<!--
  BrazilFeedSection — 巴西 S1 饲料段（专属）

  展示巴西本土饲料谷物价格：
    - 图1：CEPEA 饲料谷物价格（玉米/大豆，BRL/arroba ↔ USD/arroba 切换，日度）
    - 图2：FAO 饲料原料价格（玉米/大豆/小麦等，USD/tonne ↔ PPI 切换，年度）

  数据来源：
    - 图1：cattle_brazil.db / cepea_precos（经 aggregator 提取为 cepeaFeedBrl / cepeaFeedUsd）
    - 图2：cattle_fao.db / fao_prices（经 aggregator 提取为 foragePriceUsd / foragePricePpi）

  用法：在 chain-sections.ts 的 BRAZIL_CHAIN_SECTIONS 中注册为 FEED 段组件。
-->
<template>
  <ChainSection
    chain="feed"
    title="S1 饲料"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 图1：CEPEA 饲料谷物价格（BRL/USD 切换） -->
    <ChartTableCard
      v-if="cepeaFeedOption"
      title="CEPEA 饲料谷物价格（玉米 / 大豆）"
      :meta="cepeaFeedMeta"
      :option="cepeaFeedOption"
      height="360px"
    >
      <template #title-extra>
        <el-radio-group v-model="cepeaFeedMode" size="small">
          <el-radio-button value="brl">雷亚尔/阿里巴</el-radio-button>
          <el-radio-button value="usd">美元/阿里巴</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- 图2：FAO 饲料原料价格（USD/tonne ↔ PPI 切换） -->
    <ChartTableCard
      v-if="forageChartOption"
      :title="`${countryLabel}饲料原料生产者价格`"
      :meta="forageChartMeta"
      :option="forageChartOption"
      height="360px"
    >
      <template #title-extra>
        <el-radio-group v-model="forageMode" size="small">
          <el-radio-button value="usd">美元/吨</el-radio-button>
          <el-radio-button value="ppi">PPI 指数</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BrazilFeedSection' })

  import { computed, ref } from 'vue'
  import type { PriceSeries } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    /** 巴西聚合数据（含 cepeaFeedBrl / cepeaFeedUsd / foragePriceUsd / foragePricePpi） */

    // prettier-ignore
    data: any // eslint-disable-line @typescript-eslint/no-explicit-any
    /** 国家ID（巴西固定为 brazil） */
    countryId?: string
    /** 段折叠状态 */
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const COUNTRY_LABELS: Record<string, string> = {
    brazil: '巴西',
    argentina: '阿根廷',
    uruguay: '乌拉圭',
    usa: '美国',
    canada: '加拿大',
    australia: '澳大利亚',
    new_zealand: '新西兰',
    europe: '欧盟',
    uk: '英国'
  }
  const countryLabel = computed(() => COUNTRY_LABELS[props.countryId || ''] || '')

  // ── 图1：CEPEA 饲料谷物价格（BRL/USD 切换）──
  const cepeaFeedMode = ref<'brl' | 'usd'>('brl')
  const cepeaFeedBrl = computed<PriceSeries[]>(() => props.data?.cepeaFeedBrl ?? [])
  const cepeaFeedUsd = computed<PriceSeries[]>(() => props.data?.cepeaFeedUsd ?? [])

  const cepeaFeedBrlOption = computed(() => {
    const series = cepeaFeedBrl.value
    if (!series.length) return null
    return buildMultiLineChart(series, 'CEPEA 饲料谷物价格', {
      frequency: '日度',
      source: 'CEPEA',
      unit: 'BRL/arroba'
    })
  })
  const cepeaFeedUsdOption = computed(() => {
    const series = cepeaFeedUsd.value
    if (!series.length) return null
    return buildMultiLineChart(series, 'CEPEA 饲料谷物价格', {
      frequency: '日度',
      source: 'CEPEA',
      unit: 'USD/arroba'
    })
  })
  const cepeaFeedOption = computed(() =>
    cepeaFeedMode.value === 'brl' ? cepeaFeedBrlOption.value : cepeaFeedUsdOption.value
  )
  const cepeaFeedMeta = computed(() =>
    cepeaFeedMode.value === 'brl'
      ? {
          frequency: '日度',
          source: 'CEPEA（桌面 XLS 解析）',
          unit: '雷亚尔/阿里巴 (R$/arroba)',
          updateFrequency: '每日（官网导出）'
        }
      : {
          frequency: '日度',
          source: 'CEPEA（桌面 XLS 解析）',
          unit: '美元/阿里巴 (US$/arroba)',
          updateFrequency: '每日（官网导出）'
        }
  )

  // ── 图2：FAO 饲料原料价格（USD/tonne ↔ PPI 切换）──
  const forageMode = ref<'usd' | 'ppi'>('usd')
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
  const foragePriceUsdOption = computed(() => {
    const series = foragePriceUsd.value
    if (!series.length) return null
    return buildMultiLineChart(series, '饲料原料价格', {
      frequency: '年度',
      source: 'FAO',
      unit: '美元/吨'
    })
  })
  const foragePricePpiOption = computed(() => {
    const series = foragePricePpi.value
    if (!series.length) return null
    return buildMultiLineChart(series, '饲料原料PPI', {
      frequency: '年度',
      source: 'FAO',
      unit: '指数'
    })
  })
  const forageChartOption = computed(() =>
    forageMode.value === 'usd' ? foragePriceUsdOption.value : foragePricePpiOption.value
  )
  const forageChartMeta = computed(() =>
    forageMode.value === 'usd'
      ? {
          frequency: '年度',
          source: 'FAO',
          unit: '美元/吨',
          updateFrequency: '每年3月（FAOSTAT 年鉴）'
        }
      : {
          frequency: '年度',
          source: 'FAO',
          unit: '生产者价格指数 (2014-2016=100)',
          updateFrequency: '每年3月（FAOSTAT 年鉴）'
        }
  )

  // ── 图表数量 ──
  const chartCount = computed(() => {
    let n = 0
    if (cepeaFeedOption.value) n++
    if (forageChartOption.value) n++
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

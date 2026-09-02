<!--
  ForageSection — 上游饲草与饲料段（通用）

  展示FAO饲料原料价格(玉米/大豆/小麦/大麦/高粱等)，
  以及玉米/大豆价比趋势。

  数据来源：cattle_fao.db / fao_prices（已通过 aggregator 提取为 PriceSeries[]）
  图表：USD/PPI 合并为单图 radio 切换

  用法：
    - 巴西/阿根廷：在专属Dashboard的chain-sections.ts中注册
    - 6国通用：在COUNTRY_CHAIN_SECTIONS中注册
-->
<template>
  <div v-if="embedded" class="forage-embedded">
    <!-- 图1：饲料原料价格 / PPI（el-radio-button 切换） -->
    <ChartTableCard
      v-if="forageChartOption"
      :title="`${countryLabel}饲料原料生产者价格`"
      :meta="forageChartMeta"
      :option="forageChartOption"
      height="360px"
      :hide-interpretation="true"
    >
      <template #title-extra>
        <el-radio-group v-model="forageMode" size="small">
          <el-radio-button value="usd">美元/吨</el-radio-button>
          <el-radio-button value="ppi">PPI 指数</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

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
        unit: '欧元/吨',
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
    :title="title || 'S1 饲料'"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 图1：饲料原料价格 / PPI（el-radio-button 切换） -->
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
        unit: '欧元/吨',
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

  import { computed, ref } from 'vue'
  import type { PriceSeries } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    /** 聚合后的数据（含 foragePriceUsd / foragePricePpi） */
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    data: any
    /** 国家ID，用于显示标签 */
    countryId?: string
    /** 段标题覆盖（欧盟内嵌英国段时显示「S1 饲料（英国）」） */
    title?: string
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
    europe: '欧盟',
    uk: '英国'
  }
  const countryLabel = computed(() => COUNTRY_LABELS[props.countryId || ''] || '')

  const forageMode = ref<'usd' | 'ppi'>('usd')

  // ── 从 data 中提取已聚合的饲料原料价格 ──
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

  // ── 图1：饲料原料 USD/吨 ──
  const foragePriceUsdOption = computed(() => {
    const series = foragePriceUsd.value
    if (!series.length) return null
    return buildMultiLineChart(series, '饲料原料价格', {
      frequency: '年度',
      source: 'FAO',
      unit: '美元/吨'
    })
  })

  // ── 图2：饲料原料 PPI ──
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
    const filtered = cereals.filter((s) => EU_MAJOR_STATES.includes(s.name))
    if (!filtered.length) return null
    return buildMultiLineChart(filtered, 'EU 谷物价格（主要成员国）', {
      frequency: '周度',
      source: 'Agridata EU',
      unit: '欧元/吨'
    })
  })

  // ── 图表数量 ──
  const chartCount = computed(() => {
    let n = 0
    if (forageChartOption.value) n++
    if (canadaCropAcreageOption.value) n++
    if (euCerealOption.value) n++
    return n
  })

  // 供欧盟 Tab 合并 composite 通过 ref 读取图表数量
  defineExpose({ chartCount })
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

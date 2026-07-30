<template>
  <ChainSection
    chain="upstream"
    :title="chainTitle || '上游 · 国际基准与贸易'"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="cgv2-cs-upstream">
      <ChartTableCard
        v-if="hasPriceTrend && countryId !== 'new_zealand'"
        title="国际价格趋势（牛肉指数）"
        :option="priceTrendOption"
        :meta="priceTrendMetaWithoutUnit"
        :loading="loading"
        height="360px"
      />
      <!-- EU 专属：Agridata 活牛价格堆积图（27 成员国）替代国际价格趋势 -->
      <ChartTableCard
        v-if="countryId === 'europe' && hasAgridataLivePrices"
        title="EU 活牛价格（Agridata 周度）"
        :option="agridataLivePricesOption"
        :meta="agridataLivePricesMeta"
        :loading="loading"
        height="360px"
      />
      <CountryEmptyState
        v-else-if="countryId === 'new_zealand'"
        :variant="priceTrendEmptyVariant"
      />
      <ChartTableCard
        v-if="
          hasTrade &&
          countryId !== 'uruguay' &&
          countryId !== 'usa' &&
          countryId !== 'canada' &&
          countryId !== 'australia' &&
          countryId !== 'new_zealand' &&
          countryId !== 'europe'
        "
        title="进出口贸易流"
        :option="tradeMixedOption"
        :meta="data.trade.mixedMeta"
        :loading="loading"
        height="360px"
      />
      <ChartTableCard
        v-if="
          hasNet &&
          countryId !== 'uruguay' &&
          countryId !== 'usa' &&
          countryId !== 'canada' &&
          countryId !== 'australia' &&
          countryId !== 'new_zealand' &&
          countryId !== 'europe'
        "
        title="净出口额"
        :option="netTradeOption"
        :meta="data.trade.netTradeMeta"
        :loading="loading"
        height="360px"
      />
      <!-- 加拿大上游：饲料作物 + 种子压榨（仅 Canada 显示） -->
      <ChartTableCard
        v-if="hasCropAcreage"
        title="饲料作物播种面积"
        :option="cropAcreageOption"
        :meta="canadaUpstreamMeta"
        :loading="loading"
        height="360px"
      />
      <ChartTableCard
        v-if="hasSeedCrush"
        title="油籽压榨量"
        :option="seedCrushOption"
        :meta="canadaUpstreamMeta"
        :loading="loading"
        height="360px"
      />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * CountryUpstreamSection — 上游段（国际基准与贸易）
   * 3 张图：FAO 价格趋势 / 进出口贸易流 / 净出口额
   */
  defineOptions({ name: 'CountryUpstreamSection' })

  import { computed } from 'vue'
  import type { CountrySectionProps } from './country-section-types'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import CountryEmptyState from '@/views/market-analysis/cattle-global/components/empty/CountryEmptyState.vue'
  import {
    buildAreaChart,
    buildDivergingBarChart,
    buildMultiLineChart
  } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<CountrySectionProps & { open: boolean; chainTitle?: string }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // 上游价格系列名翻译映射（DB 原文 → 中文）
  const PRICE_LABEL_MAP: Record<string, string> = {
    'Boi Gordo CEPEA/ESALQ': '育肥牛 CEPEA/ESALQ',
    Bezerro: '犊牛',
    Novilho: '小公牛',
    Vaca: '母牛',
    // INAC Uruguay
    'Novillos gordos': '育肥公牛',
    'Vaca Media Res': '母牛半胴',
    'Vacas gordas': '育肥母牛',
    Corderos: '羊羔',
    Equinos: '马',
    Cuero: '牛皮',
    // USDA 牛肉
    'Steers 35-65 percent Choice': '公牛 35-65% Choice 级',
    'Steers 65-80 percent Choice': '公牛 65-80% Choice 级',
    'Heifers: medium and large #1 450-500 pounds': '母牛 中大号 #1 450-500 磅',
    'Heifers: medium and large #1 700-750 pounds': '母牛 中大号 #1 700-750 磅',
    // 加拿大饲料作物
    Barley: '大麦',
    'Canola (including rapeseed)': '油菜籽（含菜籽）',
    'Corn for grain': '籽粒玉米',
    Soybeans: '大豆'
  }

  function tPrice(s: string): string {
    return PRICE_LABEL_MAP[s] || s
  }

  // 图1：FAO 价格趋势（面积折线）— EU/NZ 等无本地价格表的国家返回空数组
  const hasPriceTrend = computed(() => props.data.overview.priceTrend.length > 0)
  // EU/NZ 没有价格数据是设计上无独立采集计划（不是采集失败/未覆盖）
  // EU 现在通过 Agridata 提供活牛价格堆积图，不再显示空态
  const priceTrendEmptyVariant = computed(() =>
    props.countryId === 'new_zealand' ? 'no-plan' : 'db-missing'
  )
  // NZ 上游价格趋势不显示单位（设计决策：无独立价格数据源）
  const priceTrendMetaWithoutUnit = computed(() => {
    const meta = props.data.overview.priceTrendMeta
    if (props.countryId === 'new_zealand' && meta) {
      return { ...meta, unit: '' }
    }
    return meta
  })
  const priceTrendOption = computed(() =>
    buildAreaChart(props.data.overview.priceTrend, '国际价格趋势')
  )

  // EU 专属：Agridata 活牛价格堆积图（S2 养殖段，27 成员国）
  const hasAgridataLivePrices = computed(
    () => (props.data.extended?.agridataLivePrices?.length ?? 0) > 0
  )
  const agridataLivePricesOption = computed(() =>
    buildMultiLineChart(props.data.extended?.agridataLivePrices ?? [], 'EU 活牛价格（Agridata）')
  )
  const agridataLivePricesMeta = { frequency: '周度', source: 'Agridata EU', unit: '€/100Kg' }

  // 图2/3：贸易流（无过滤条数，series 拼接）
  const hasTrade = computed(() => props.data.trade.mixed.length > 0)
  const tradeMixedOption = computed(() =>
    buildMultiLineChart(
      [
        {
          name: '出口金额',
          data: props.data.trade.mixed.map((r) => ({ date: r.date, value: r.exportValue })),
          unit: 'USD'
        },
        {
          name: '进口金额',
          data: props.data.trade.mixed.map((r) => ({ date: r.date, value: r.importValue })),
          unit: 'USD'
        }
      ],
      '进出口贸易流'
    )
  )

  const hasNet = computed(() => props.data.trade.netTrade.length > 0)
  const netTradeOption = computed(() => buildDivergingBarChart(props.data.trade.netTrade))

  // 加拿大上游：饲料作物 + 种子压榨（只有 canada 数据时才有值）
  const hasCropAcreage = computed(() => (props.data.extended?.canadaCropAcreage?.length ?? 0) > 0)
  const cropAcreageOption = computed(() =>
    buildMultiLineChart(
      (props.data.extended?.canadaCropAcreage ?? []).map((s) => ({
        ...s,
        name: tPrice(s.name)
      })),
      '饲料作物种植面积'
    )
  )
  const hasSeedCrush = computed(() => (props.data.extended?.canadaSeedCrush?.length ?? 0) > 0)
  const seedCrushOption = computed(() =>
    buildMultiLineChart(props.data.extended?.canadaSeedCrush ?? [], '种子压榨量')
  )
  const canadaUpstreamMeta = { frequency: '年度/月度', source: 'StatCan', unit: '英亩/吨' }

  // 图表数量（与模板 v-if 条件保持一致：hasXxx + countryId 过滤）
  const chartCount = computed(() => {
    let n = 0
    // 图1：国际价格趋势 — 排除 NZ
    if (hasPriceTrend.value && props.countryId !== 'new_zealand') n++
    // 图1b：EU Agridata 活牛价格堆积图
    if (props.countryId === 'europe' && hasAgridataLivePrices.value) n++
    // 图2：进出口贸易流 — 排除 URU/USA/CAN/AUS/NZ/EU
    if (
      hasTrade.value &&
      props.countryId !== 'uruguay' &&
      props.countryId !== 'usa' &&
      props.countryId !== 'canada' &&
      props.countryId !== 'australia' &&
      props.countryId !== 'new_zealand' &&
      props.countryId !== 'europe'
    )
      n++
    // 图3：净出口额 — 排除 URU/USA/CAN/AUS/NZ/EU
    if (
      hasNet.value &&
      props.countryId !== 'uruguay' &&
      props.countryId !== 'usa' &&
      props.countryId !== 'canada' &&
      props.countryId !== 'australia' &&
      props.countryId !== 'new_zealand' &&
      props.countryId !== 'europe'
    )
      n++
    // 图4：饲料作物 — Canada only
    if (hasCropAcreage.value) n++
    // 图5：油籽压榨 — Canada only
    if (hasSeedCrush.value) n++
    return n
  })
</script>

<style scoped lang="scss">
  .cgv2-cs-upstream {
    // CRITICAL: contents 让子卡片直接进入父 grid，不影响 2 列布局
    display: contents;
  }

  .cgv2-cs-upstream__empty-cell {
    min-height: 360px;
    background: var(--default-box-color);
    border: 1px dashed var(--default-border);
    border-radius: 8px;
  }
</style>

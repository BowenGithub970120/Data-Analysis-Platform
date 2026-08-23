<!--
  AustraliaBeefPriceComposite — S4 消费（通用 + MLA）

  合并：CountryDownstreamSection 的分类价格对比 + AustraliaGlobalCattleSection 的全球牛价对比
  在一个 ChainSection 下按顺序放置。
-->
<template>
  <ChainSection
    chain="beef-price"
    title="S4 消费"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <div style="display: contents">
      <!-- 通用部分：分类价格对比（按 unit 分组） -->
      <template v-for="(group, unit) in multiLineUnitGroups" :key="unit">
        <ChartTableCard
          v-if="group.length > 0"
          :title="'分类价格对比'"
          :option="multiLineGroupOptions.get(unit)"
          :meta="{
            ...data?.price?.multiLineMeta,
            unit,
            updateFrequency: '每周/每月混合（MLA周度+ABS月度）'
          }"
          height="360px"
        />
      </template>

      <!-- MLA 部分：全球牛价对比 -->
      <AustraliaGlobalCattleSection v-if="mlaData" :data="mlaData" />

      <!-- MLA 部分：US 国内市场 -->
      <ChartTableCard
        v-if="usDomesticOption"
        title="美国国内市场"
        :option="usDomesticOption"
        :meta="US_DOMESTIC_META"
        height="360px"
      />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaBeefPriceComposite' })

  import { computed } from 'vue'
  import type { PriceSeries, CountryAggregatedData } from '@/types/cattle-global'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import AustraliaGlobalCattleSection from './AustraliaGlobalCattleSection.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
  import { MLA_US_DOMESTIC_LABELS } from '@/utils/cattle-global/australia-labels'

  const MULTILINE_LABEL_MAP: Record<string, string> = {
    'Boi Gordo CEPEA/ESALQ': '育肥牛 CEPEA/ESALQ',
    Bezerro: '犊牛',
    Novilho: '小公牛',
    Vaca: '母牛',
    TERNERO: '犊牛',
    NOVILLOS: '阉牛 / 育肥牛',
    'Novillos gordos (En pie)': '育肥公牛（活体价）',
    'Novillos gordos (Cuarta balanza)': '育肥公牛（4 段称重）',
    'Vacas gordas (Cuarta balanza)': '育肥母牛（4 段称重）',
    'Vaca Media Res (En gancho de carniceria)': '母牛半胴（胴体价）',
    'Novillo Media Res (En gancho de carniceria)': '公牛半胴（胴体价）',
    'Corderos (En gancho)': '羊羔（胴体价）',
    'Meat and edible meat offal': '肉类及可食用杂碎',
    'Meat and meat preparations': '肉及肉制品',
    'Live animals': '活动物',
    'Live animals, animal products (01)': '活动物及动物产品 (01)',
    'Steers 35-65 percent Choice': '公牛 35-65% Choice',
    'Steers 65-80 percent Choice': '公牛 65-80% Choice',
    'Heifers: medium and large #1 450-500 pounds': '母牛 中大号 #1 450-500磅',
    'Heifers: medium and large #1 700-750 pounds': '母牛 中大号 #1 700-750磅',
    'Terneros (En pie)': '犊牛（活体价）',
    'Toros (En pie)': '公牛（活体价）',
    'Vaquillonas (En pie)': '青年母牛（活体价）',
    'Terneros (Cuarta balanza)': '犊牛（4段称重）',
    'Toros (Cuarta balanza)': '公牛（4段称重）',
    'Vaquillonas (Cuarta balanza)': '青年母牛（4段称重）'
  }

  function tMulti(s: string): string {
    return MULTILINE_LABEL_MAP[s] || s
  }

  const props = defineProps<{
    data: CountryAggregatedData & { mlaData?: AustraliaDashboardData | null }
    countryId: string
    loading?: boolean
    open: boolean
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 通用部分：分类价格对比 ──
  const multiLineUnitGroups = computed(() => {
    const groups: Record<string, PriceSeries[]> = {}
    for (const s of props.data?.price?.multiLine || []) {
      const unit = s.unit || '未知单位'
      if (!groups[unit]) groups[unit] = []
      groups[unit].push(s)
    }
    return groups
  })

  const multiLineGroupOptions = computed(() => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const map = new Map<string, any>()
    for (const [unit, group] of Object.entries(multiLineUnitGroups.value)) {
      if (group.length > 0) {
        map.set(
          unit,
          buildMultiLineChart(
            group.map((s) => ({ name: tMulti(s.name), data: s.data, unit: s.unit })),
            '分类价格对比'
          )
        )
      }
    }
    return map
  })

  // ── MLA 数据 ──
  const mlaData = computed<AustraliaDashboardData | null>(() => props.data?.mlaData ?? null)

  // ── MLA US 国内市场 ──
  const US_DOMESTIC_META = {
    frequency: '周度',
    source: 'MLA',
    unit: '美分/磅',
    updateFrequency: '每周/每月混合（MLA周度+ABS月度）'
  }

  const usDomesticOption = computed(() => {
    const series = mlaData.value?.usDomesticSeries
    if (!series?.length) return null
    return buildMultiLineChart(
      series.map((s) => ({
        name: MLA_US_DOMESTIC_LABELS[s.name] || s.name,
        data: s.data,
        unit: s.unit
      })),
      '美国国内市场'
    )
  })

  // ── 图表计数 ──
  const chartCount = computed(() => {
    let n = 0
    n += Object.values(multiLineUnitGroups.value).filter((g) => g.length > 0).length
    if (mlaData.value?.globalCattle?.series?.length) n++
    if (mlaData.value?.usDomesticSeries?.length) n++
    return n
  })
</script>

<!--
  AustraliaSlaughterComposite — S3 屠宰（通用 + MLA）

  合并：CountryMidstreamSection 的中游卡片 + AustraliaSlaughterProdSection + AustraliaNlrsSlaughterSection
  在一个 ChainSection 下按顺序放置。
-->
<template>
  <ChainSection
    chain="slaughter"
    title="S3 屠宰"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <div style="display: contents">
      <!-- 通用部分：CountryMidstreamSection 的卡片（通过 useMidstreamCards composable） -->
      <template v-for="c in midstreamCards" :key="c.k">
        <ChartTableCard v-if="c.has" :title="c.t" :option="c.o.value" :meta="c.m" :height="c.h" />
      </template>

      <!-- MLA 部分：屠宰量与产量 -->
      <AustraliaSlaughterProdSection v-if="mlaData" :data="mlaData" />

      <!-- MLA 部分：NLRS 屠宰 -->
      <AustraliaNlrsSlaughterSection v-if="mlaData" :data="mlaData" />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaSlaughterComposite' })

  import { computed } from 'vue'
  import type { CountryId, CountryAggregatedData } from '@/types/cattle-global'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import AustraliaSlaughterProdSection from './AustraliaSlaughterProdSection.vue'
  import AustraliaNlrsSlaughterSection from './AustraliaNlrsSlaughterSection.vue'
  import { useMidstreamCards } from '../../composables/use-midstream-cards'

  const props = defineProps<{
    data: CountryAggregatedData & { mlaData?: AustraliaDashboardData | null }
    countryId: string
    loading?: boolean
    open: boolean
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 通用部分：中游卡片（CountryMidstreamSection 逻辑）──
  const { cards: midstreamCards } = useMidstreamCards(
    props.countryId as CountryId,
    props.data,
    props.loading || false
  )

  // ── MLA 数据 ──
  const mlaData = computed<AustraliaDashboardData | null>(() => props.data?.mlaData ?? null)

  // ── 图表计数 ──
  const chartCount = computed(() => {
    let n = midstreamCards.value.filter((c: any) => c.has).length
    if (mlaData.value) n += 4 // slaughterProd(2) + nlrs(2)
    return n
  })
</script>

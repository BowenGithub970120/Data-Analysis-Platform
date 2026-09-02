<!--
  EuropeSlaughterComposite — S3 屠宰（欧盟 + 英国合并）
  在一个 ChainSection 内嵌 EU（CountryMidstreamSection）与 UK（UKSlaughterSection）的屠宰图表。
  EU 与 UK 数据分别来自顶层 data 与 data.ukData，互不混淆。
-->
<template>
  <ChainSection
    chain="slaughter"
    title="S3 屠宰"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 欧盟：屠宰/产量/存栏 + Eurostat/USDA 专属图 -->
    <CountryMidstreamSection
      ref="euRef"
      :data="euData"
      country-id="europe"
      :embedded="true"
      :loading="loading"
      :open="open"
    />
    <!-- 英国：Defra/AHDB 屠宰趋势 + 产量趋势 -->
    <UKSlaughterSection
      ref="ukRef"
      :data="ukData"
      country-id="uk"
      :embedded="true"
      :loading="loading"
      :open="open"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'EuropeSlaughterComposite' })

  import { computed, ref } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import CountryMidstreamSection from '../sections/CountryMidstreamSection.vue'
  import UKSlaughterSection from '../uk/UKSlaughterSection.vue'

  const props = defineProps<{
    data?: any // eslint-disable-line @typescript-eslint/no-explicit-any
    countryId?: string
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  const euData = computed(() => props.data)

  const ukData = computed(() => props.data?.ukData ?? null)

  const euRef = ref<any>(null) // eslint-disable-line @typescript-eslint/no-explicit-any

  const ukRef = ref<any>(null) // eslint-disable-line @typescript-eslint/no-explicit-any

  const chartCount = computed(() => (euRef.value?.chartCount ?? 0) + (ukRef.value?.chartCount ?? 0))
</script>

<!--
  EuropeBeefPriceComposite — S4 消费（欧盟 + 英国合并）
  在一个 ChainSection 内嵌 EU（CountryDownstreamSection）与 UK（UKBeefPriceSection）的消费/价格图表。
  EU 与 UK 数据分别来自顶层 data 与 data.ukData，互不混淆。
-->
<template>
  <ChainSection
    chain="beef-price"
    title="S4 消费"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 欧盟：Agridata 胴体价格 + 各国分类价格等 -->
    <CountryDownstreamSection
      ref="euRef"
      :data="euData"
      country-id="europe"
      :embedded="true"
      :loading="loading"
      :open="open"
    />
    <!-- 英国：AHDB/ONS 牛肉零售价格趋势 -->
    <UKBeefPriceSection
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
  defineOptions({ name: 'EuropeBeefPriceComposite' })

  import { computed, ref } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import CountryDownstreamSection from '../sections/CountryDownstreamSection.vue'
  import UKBeefPriceSection from '../uk/UKBeefPriceSection.vue'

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

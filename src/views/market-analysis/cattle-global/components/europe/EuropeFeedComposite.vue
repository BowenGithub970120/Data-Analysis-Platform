<!--
  EuropeFeedComposite — S1 饲料（欧盟 + 英国合并）
  在一个 ChainSection 内嵌 EU 与 UK 的饲草/饲料图表。
  EU 与 UK 数据分别来自顶层 data 与 data.ukData，互不混淆。
-->
<template>
  <ChainSection
    chain="feed"
    title="S1 饲料"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 欧盟：FAO 饲料原料价格 + Agridata 谷物价格 -->
    <ForageSection
      ref="euRef"
      :data="euData"
      country-id="europe"
      :embedded="true"
      :loading="loading"
      :open="open"
    />
    <!-- 英国：AHDB 饲料原料价格 -->
    <ForageSection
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
  defineOptions({ name: 'EuropeFeedComposite' })

  import { computed, ref } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import ForageSection from '../forage/ForageSection.vue'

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

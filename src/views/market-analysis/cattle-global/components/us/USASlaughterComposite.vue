<!--
  USASlaughterComposite — 美国 S3 屠宰段 Composite
  合并3个子图：CountryMidstreamSection + WeeklySlaughterChart + PackerMarginsChart
-->
<template>
  <ChainSection
    chain="slaughter"
    title="S3 屠宰 — 屠宰量/胴体/利润率"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <div class="usa-slaughter-composite">
      <!-- 中游屠宰/产量/存栏（通用组件） -->
      <CountryMidstreamSection
        v-if="data"
        :data="data"
        :country-id="(countryId as any) || 'usa'"
        :sub-tab="'midstream' as any"
        :loading="loading"
        :open="true"
      />

      <!-- 周度屠宰 -->
      <WeeklySlaughterChart
        v-if="data?.usaExtended?.marketDepth?.weeklySlaughter?.length"
        :data="data.usaExtended.marketDepth.weeklySlaughter"
      />

      <!-- 包装厂利润 -->
      <PackerMarginsChart
        v-if="data?.usaExtended?.marketDepth?.packerMargins?.length"
        :data="data.usaExtended.marketDepth.packerMargins"
      />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import ChainSection from '../charts/ChainSection.vue'
  import CountryMidstreamSection from '../sections/CountryMidstreamSection.vue'
  import WeeklySlaughterChart from '../../sections/us/WeeklySlaughterChart.vue'
  import PackerMarginsChart from '../../sections/us/PackerMarginsChart.vue'

  defineOptions({ name: 'USASlaughterComposite' })

  defineProps<{
    data?: any
    countryId?: string
    loading?: boolean
    open?: boolean
  }>()

  defineEmits<{
    'update:open': [value: boolean]
  }>()
</script>

<style scoped lang="scss">
  .usa-slaughter-composite {
    display: contents;
  }
</style>

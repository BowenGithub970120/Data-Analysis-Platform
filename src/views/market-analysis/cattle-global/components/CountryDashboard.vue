<!--
  CountryDashboard — 6 国（URU/USA/CAN/AUS/NZL/EUR）通用产业仪表盘（重构版 · chain-sections 配置驱动）

  使用 BaseDashboard + COUNTRY_CHAIN_SECTIONS 配置。
  USA 专属：通过 #section-forage 插槽替换为 USAForageSection（7张图含USDA饲料成本）。
-->
<template>
  <BaseDashboard
    :data="data"
    :loading="loading"
    :error="error"
    :sections="COUNTRY_CHAIN_SECTIONS"
    :country-id="countryId"
    :skeleton-rows="6"
    :empty-title="emptyTitle"
    :empty-description="emptyDescription"
    @retry="$emit('retry')"
  >
    <!-- USA 专属 forage 段（7张图含USDA饲料成本） -->
    <template v-if="countryId === 'usa'" #section-forage="{ data, open, updateOpen }">
      <USAForageSection
        :data="data"
        :country-id="countryId"
        :open="open"
        @update:open="updateOpen"
      />
    </template>
  </BaseDashboard>
</template>

<script setup lang="ts">
  /**
   * CountryDashboard — 6 国通用产业仪表盘（重构版）
   *
   * 4 状态 + 链段渲染 全部由 BaseDashboard + COUNTRY_CHAIN_SECTIONS 接管。
   * 6 段（keyMetric/upstream/forage/midstream/downstream/trade）由配置数组声明。
   * USA 的 forage 段通过插槽覆盖为 USAForageSection（含USDA饲料成本7张图）。
   */
  import { computed } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import { COUNTRY_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import USAForageSection from './forage/USAForageSection.vue'

  defineOptions({ name: 'CountryDashboard' })

  const props = defineProps<{
    data: any
    countryId: string
    loading: boolean
    error: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()

  // 各国空态文案
  const emptyTitle = computed(() => {
    const map: Record<string, string> = {
      uruguay: '乌拉圭暂无数据',
      usa: '美国暂无数据',
      canada: '加拿大暂无数据',
      australia: '澳大利亚暂无数据',
      new_zealand: '新西兰暂无数据',
      europe: '欧盟暂无数据',
      uk: '英国暂无数据'
    }
    return map[props.countryId] || '暂无数据'
  })
  const emptyDescription = computed(() => '该国产业数据暂不可用')
</script>

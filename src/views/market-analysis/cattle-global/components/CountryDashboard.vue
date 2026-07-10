<!--
  CountryDashboard — 6 国（URU/USA/CAN/AUS/NZL/EUR）通用仪表盘

  重构后：4 状态通过 BaseDashboard 统一渲染；段折叠状态由 SubTabContent 内部管理。
-->
<template>
  <BaseDashboard
    :data="data"
    :loading="loading"
    :error="error"
    :skeleton-rows="6"
    empty-title="暂无数据"
    empty-description="该国数据暂不可用"
    @retry="onRetry"
  >
    <template v-if="data" #default>
      <SubTabContent :data="data" :loading="false" />
    </template>
  </BaseDashboard>
</template>

<script setup lang="ts">
  /**
   * CountryDashboard — 6 国 tab 通用入口（重构后）
   *
   * 数据/状态/重试 全部上提至 DashboardForTab 注入；本组件只负责内容渲染。
   * 段折叠状态由 SubTabContent 内部维护。
   */
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import SubTabContent from './charts/SubTabContent.vue'

  defineOptions({ name: 'CountryDashboard' })

  defineProps<{
    data: any
    loading: boolean
    error: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()
</script>

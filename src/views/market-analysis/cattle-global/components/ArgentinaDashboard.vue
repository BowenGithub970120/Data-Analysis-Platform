<!--
  ArgentinaDashboard — 阿根廷专属产业仪表盘（重构版）

  4 状态通过 BaseDashboard 统一渲染；
  段折叠状态由本组件管理（downstream 默认折叠）。
-->
<template>
  <BaseDashboard
    :data="data"
    :loading="loading"
    :error="error"
    :skeleton-rows="8"
    empty-title="暂无数据"
    empty-description="阿根廷产业数据暂不可用"
    @retry="$emit('retry')"
  >
    <template v-if="data" #default>
      <ArgentinaUpstream
        :data="data"
        :open="chainOpen.upstream"
        @update:open="(v) => (chainOpen.upstream = v)"
      />
      <ArgentinaMidstream
        :data="data"
        :open="chainOpen.midstream"
        @update:open="(v) => (chainOpen.midstream = v)"
      />
      <ArgentinaDownstream
        :data="data"
        :open="chainOpen.downstream"
        @update:open="(v) => (chainOpen.downstream = v)"
      />
    </template>
  </BaseDashboard>
</template>

<script setup lang="ts">
  /**
   * ArgentinaDashboard — 阿根廷专属产业仪表盘（重构版）
   *
   * 4 状态 + 重试已上提至 DashboardForTab；本组件只负责内容渲染。
   * 段折叠状态由本组件维护（downstream 默认折叠）。
   */
  import { reactive } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import ArgentinaUpstream from './argentina/ArgentinaUpstream.vue'
  import ArgentinaMidstream from './argentina/ArgentinaMidstream.vue'
  import ArgentinaDownstream from './argentina/ArgentinaDownstream.vue'

  defineOptions({ name: 'ArgentinaDashboard' })

  defineProps<{
    data: any
    loading: boolean
    error: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()

  // ── 段折叠状态（downstream 默认折叠，避免初始 ChartTableCard 同时初始化） ──
  const chainOpen = reactive({
    upstream: true,
    midstream: true,
    downstream: false
  })
</script>

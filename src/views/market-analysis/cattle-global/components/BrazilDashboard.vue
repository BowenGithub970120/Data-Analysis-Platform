<!--
  BrazilDashboard — 巴西专属产业仪表盘（重构版）

  4 状态通过 BaseDashboard 统一渲染；
  段折叠状态由本组件管理（downstream 默认折叠，其余展开）；
  B3 默认月通过 downstreamRef.initB3DefaultMonth(data) 初始化。
-->
<template>
  <BaseDashboard
    :data="data"
    :loading="loading"
    :error="error"
    :skeleton-rows="8"
    empty-title="暂无数据"
    empty-description="巴西产业数据暂不可用"
    @retry="$emit('retry')"
  >
    <template v-if="data" #default>
      <BrazilUpstream
        :data="data"
        :open="chainOpen.upstream"
        @update:open="(v) => (chainOpen.upstream = v)"
      />
      <BrazilMidstream
        :data="data"
        :open="chainOpen.midstream"
        @update:open="(v) => (chainOpen.midstream = v)"
      />
      <BrazilDownstream
        ref="downstreamRef"
        :data="data"
        :open="chainOpen.downstream"
        @update:open="(v) => (chainOpen.downstream = v)"
      />
    </template>
  </BaseDashboard>
</template>

<script setup lang="ts">
  /**
   * BrazilDashboard — 巴西专属产业仪表盘（重构版）
   *
   * 4 状态 + 重试已上提至 DashboardForTab；本组件只负责内容渲染。
   * 段折叠状态由本组件维护（downstream 默认折叠）。
   * B3 默认月由 downstreamRef.initB3DefaultMonth(data) 在数据变化时初始化。
   */
  import { ref, reactive, watch, nextTick } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import BrazilUpstream from './brazil/BrazilUpstream.vue'
  import BrazilMidstream from './brazil/BrazilMidstream.vue'
  import BrazilDownstream from './brazil/BrazilDownstream.vue'

  defineOptions({ name: 'BrazilDashboard' })

  const props = defineProps<{
    data: any
    loading: boolean
    error: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()

  // ── 段折叠状态（downstream 默认折叠，PR-2 避免初始 17 个 ChartTableCard 同时初始化） ──
  const chainOpen = reactive({
    upstream: true,
    midstream: true,
    downstream: false
  })

  // ── B3 默认月 ref ──
  const downstreamRef = ref<InstanceType<typeof BrazilDownstream> | null>(null)

  // ── 数据变化时初始化 B3 默认月（替代原 onMounted + watch loadData 流程） ──
  watch(
    () => props.data,
    async (newData) => {
      if (newData) {
        await nextTick()
        downstreamRef.value?.initB3DefaultMonth(newData)
      }
    }
  )
</script>

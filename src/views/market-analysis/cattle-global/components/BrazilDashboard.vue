<!--
  BrazilDashboard — 巴西专属产业仪表盘（重构版 · chain-sections 配置驱动）

  使用 BaseDashboard + BRAZIL_CHAIN_SECTIONS 配置。
  B3 默认月份特殊逻辑：#section-live-cattle 插槽注入 ref，监听 data 变化初始化月份。
-->
<template>
  <div class="brazil-dashboard">
    <ChainNavBar :sections="BRAZIL_CHAIN_SECTIONS" />
    <BaseDashboard
      :data="data"
      :loading="loading"
      :error="error"
      :sections="BRAZIL_CHAIN_SECTIONS"
      country-id="brazil"
      :skeleton-rows="8"
      empty-title="暂无数据"
      empty-description="巴西产业数据暂不可用"
      @retry="$emit('retry')"
    >
      <!-- B3 期货默认月份：BaseDashboard 透过插槽注入 ref，让父组件能调用 liveCattleRef.initB3DefaultMonth -->
      <template #section-live-cattle="{ open, updateOpen }">
        <BrazilLiveCattleSection
          ref="liveCattleRef"
          :data="props.data"
          :open="open"
          @update:open="updateOpen"
        />
      </template>
    </BaseDashboard>
  </div>
</template>

<script setup lang="ts">
  /**
   * BrazilDashboard — 巴西专属产业仪表盘（重构版）
   *
   * 重构点：
   *   - 4 状态 + 链段渲染全部由 BaseDashboard + BRAZIL_CHAIN_SECTIONS 接管
   *   - B3 默认月通过 #section-live-cattle 插槽注入 downstreamRef，
   *     在 watch(() => props.data) 时调用 initB3DefaultMonth(data) 初始化
   */
  import { ref, watch, nextTick } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import ChainNavBar from './dashboard/ChainNavBar.vue'
  import { BRAZIL_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import BrazilLiveCattleSection from './brazil/BrazilLiveCattleSection.vue'
  import type { BrazilAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'BrazilDashboard' })

  const props = defineProps<{
    data: BrazilAggregatedData | null
    loading: boolean
    error: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()

  // ── B3 默认月 ref（透过插槽向下传递） ──
  const liveCattleRef = ref<InstanceType<typeof BrazilLiveCattleSection> | null>(null)

  // ── 数据变化时初始化 B3 默认月 ──
  watch(
    () => props.data,
    async (newData) => {
      if (newData) {
        await nextTick()
        liveCattleRef.value?.initB3DefaultMonth(newData)
      }
    }
  )
</script>

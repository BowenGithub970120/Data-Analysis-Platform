<!--
  ShippingDashboard — 海运运价仪表盘（cattle-global 海运 Tab）

  V2 数据结构: { sections: Record<SectionKey, ShippingSectionData>, lastUpdate: string }
  BaseDashboard 默认把整个 data 传给每个 section 组件，但 Shipping 的 section
  组件期望各自对应的 ShippingSectionData（而非顶层 ShippingDashboardDataV2）。
  因此通过 #section-{key} 插槽逐个传递正确的子数据。
-->
<template>
  <div class="shipping-dashboard">
    <ChainNavBar :sections="SHIPPING_CHAIN_SECTIONS" />
    <BaseDashboard
      :data="data"
      :loading="loading"
      :error="error"
      :sections="SHIPPING_CHAIN_SECTIONS"
      :skeleton-rows="3"
      empty-title="暂无海运运价数据"
      empty-description="请先上传Excel数据或检查数据源连接"
      @retry="$emit('retry')"
    >
      <template
        v-for="sec in SHIPPING_CHAIN_SECTIONS"
        :key="sec.key"
        #[`section-${sec.key}`]="{ open, updateOpen }"
      >
        <component
          :is="sec.component"
          :data="(data?.sections as Record<string, unknown>)?.[sec.key]"
          :open="open"
          @update:open="updateOpen"
        />
      </template>
    </BaseDashboard>
  </div>
</template>

<script setup lang="ts">
  /**
   * ShippingDashboard — 海运运价仪表盘
   *
   * 数据源：dashboard-loaders.ts 的 loadShippingDashboardData
   *   → getShippingSectionData() × 4
   *   → 合并为 ShippingDashboardDataV2
   */
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import ChainNavBar from './dashboard/ChainNavBar.vue'
  import { SHIPPING_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import type { ShippingDashboardDataV2 } from '@/types/shipping'

  defineOptions({ name: 'ShippingDashboard' })

  defineProps<{
    data?: ShippingDashboardDataV2
    loading?: boolean
    error?: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()
</script>

<style scoped lang="scss">
  .shipping-dashboard {
    position: relative;
  }
</style>

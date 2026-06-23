<template>
  <ElCard
    shadow="never"
    class="art-custom-card diagnostic-chart-card"
    :class="{ 'diagnostic-chart-card--full-width': fullWidth }"
  >
    <template #header>
      <div class="card-header">
        <div>
          <span class="card-title">{{ title }}</span>
          <p class="card-subtitle">{{ subtitle }}</p>
        </div>
        <span class="card-badge">{{ badge }}</span>
      </div>
    </template>
    <div v-show="!isEmpty" class="echarts-wrapper">
      <slot />
    </div>
    <div v-if="isEmpty" class="empty-placeholder">
      <ElEmpty :description="emptyDescription" :image-size="60" />
    </div>
  </ElCard>
</template>

<script setup lang="ts">
  import { ElCard, ElEmpty } from 'element-plus'

  defineProps<{
    title: string
    subtitle: string
    badge: string
    emptyDescription: string
    isEmpty: boolean
    fullWidth?: boolean
  }>()
</script>

<style lang="scss" scoped>
  @use '@/views/market-analysis/insight/styles/diagnostic-charts' as *;
</style>

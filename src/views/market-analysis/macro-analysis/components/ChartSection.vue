<template>
  <div class="chart-section">
    <div v-if="title" class="chart-section__header">
      <h3 class="chart-section__title">{{ title }}</h3>
    </div>
    <div class="chart-section__body">
      <slot />
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ChartSection' })
  defineProps<{ title?: string }>()
</script>

<style scoped lang="scss">
  .chart-section {
    padding: 16px;
    margin-bottom: 16px;
    background: var(--el-bg-color, #fff);
    border: 1px solid var(--el-border-color-lighter, var(--art-gray-300));
    border-radius: var(--radius-lg);

    &__header {
      margin-bottom: 8px;
    }

    &__title {
      padding-bottom: 8px;
      margin: 0;
      font-size: 13px;
      font-weight: 600;
      color: var(--el-text-color-primary, var(--art-gray-900));
      border-bottom: 1px solid var(--el-border-color-lighter, var(--art-gray-300));
    }

    &__body {
      position: relative;
    }
  }
</style>

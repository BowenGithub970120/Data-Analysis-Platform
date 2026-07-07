<template>
  <div class="chart-card">
    <!-- 标题栏 -->
    <div class="chart-card__header">
      <h3 class="chart-card__title">{{ title }}</h3>
      <div v-if="$slots.actions" class="chart-card__actions">
        <slot name="actions" />
      </div>
    </div>

    <!-- Loading 骨架屏 -->
    <div v-if="loading" class="chart-card__skeleton">
      <ElSkeleton animated>
        <template #template>
          <div :style="{ height: computedHeight }" class="chart-card__skeleton-inner">
            <el-skeleton-item variant="rect" style="width: 100%; height: 100%; border-radius: 6px" />
          </div>
        </template>
      </ElSkeleton>
    </div>

    <!-- Error 状态 -->
    <div v-else-if="error" class="chart-card__error">
      <ElEmpty :description="error" />
    </div>

    <!-- 图表区域 -->
    <div
      v-else
      ref="chartRef"
      class="chart-card__body"
      :style="{ height: computedHeight }"
    >
      <slot />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * ChartCard - 通用图表卡片容器
   *
   * 对齐 macro-analysis 的 .macro-section 样式：
   * padding 16px / 背景 / 边框 / 圆角
   */
  defineOptions({ name: 'ChartCard' })

  import { computed, ref } from 'vue'

  const props = withDefaults(defineProps<{
    title: string
    loading?: boolean
    error?: string
    height?: string
  }>(), {
    loading: false,
    error: undefined,
    height: '360px'
  })

  const chartRef = ref<HTMLElement>()
  defineExpose({ chartRef })

  const computedHeight = computed(() => props.height)
</script>

<style scoped lang="scss">
  .chart-card {
    display: flex;
    flex-direction: column;
    padding: 16px;
    background: var(--el-bg-color, var(--default-box-color));
    border: 1px solid var(--el-border-color-lighter, var(--default-border));
    border-radius: var(--radius-lg, 12px);

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 8px;
    }

    &__title {
      margin: 0;
      font-size: 15px;
      font-weight: 600;
      color: var(--el-text-color-primary, var(--text-primary));
    }

    &__actions {
      display: flex;
      align-items: center;
      gap: 6px;
    }

    &__skeleton {
      padding: 4px 0;
    }

    &__skeleton-inner {
      width: 100%;
      border-radius: 6px;
      overflow: hidden;
    }

    &__error {
      display: flex;
      align-items: center;
      justify-content: center;
      min-height: 200px;
    }

    &__body {
      position: relative;
      width: 100%;
    }
  }

  // ── 响应式图表高度 ──
  @media (max-width: 767.98px) {
    .chart-card {
      padding: 12px;
    }

    .chart-card__title {
      font-size: 14px;
    }

    .chart-card__body {
      min-height: 260px;
    }
  }
</style>

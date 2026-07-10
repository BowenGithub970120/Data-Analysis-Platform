<!--
  BaseDashboard — 4 状态通用壳（loading / error / empty / data）

  4 个 dashboard（Brazil/Argentina/Country/Climate）统一通过 BaseDashboard 渲染：
  - loading: 骨架屏
  - error:   EmptyState + 重试
  - empty:   EmptyState
  - data:    默认 slot 渲染内容（各 dashboard 自行组合 ChainSection）

  Props:
    data:        聚合数据（可空）
    loading:     是否加载中
    error:       错误信息（null/'' 表示无错）
    skeletonRows: 骨架屏行数（默认 6）
    emptyTitle/emptyDescription: 空态文案
    errorTitle/errorDescription:  错误态文案

  Slots:
    default:     数据态内容（必需传入；data 为空时不渲染）
    impact:      可选 — Climate 速查卡专用插槽
    retry:       可选 — 错误态自定义内容

  Events:
    retry:       用户点击"重试"时触发
-->
<template>
  <div class="cgv2-base-dashboard">
    <!-- 加载中 -->
    <div v-if="loading" class="cgv2-base-dashboard__skeleton">
      <el-skeleton :rows="skeletonRows" animated />
    </div>

    <!-- 加载出错 -->
    <div v-else-if="error" class="cgv2-base-dashboard__error">
      <slot name="retry">
        <EmptyState
          type="error"
          :title="errorTitle || error"
          :description="errorDescription || '数据加载失败，请稍后重试'"
          action-text="重试"
          @action="emit('retry')"
        />
      </slot>
    </div>

    <!-- 数据为空 -->
    <div v-else-if="!data" class="cgv2-base-dashboard__empty">
      <EmptyState
        type="empty"
        :title="emptyTitle || '暂无数据'"
        :description="emptyDescription || ''"
      />
    </div>

    <!-- 数据内容 -->
    <template v-else>
      <slot name="impact" :data="data" />
      <slot :data="data" />
    </template>
  </div>
</template>

<script setup lang="ts">
  /**
   * BaseDashboard — 4 状态通用壳
   *
   * 重构后 4 个 dashboard（Brazil/Argentina/Country/Climate）统一通过本组件渲染。
   * 数据加载/缓存由调用方通过 Pinia store 调度，本组件只关心 4 状态。
   */
  import EmptyState from '@/views/market-analysis/_shared/EmptyState.vue'

  defineOptions({ name: 'BaseDashboard' })

  withDefaults(
    defineProps<{
      /** 聚合数据；null/'' 视为无数据 */
      data?: any
      /** 是否加载中 */
      loading?: boolean
      /** 错误信息（null/'' 表示无错） */
      error?: string | null
      /** 骨架屏行数 */
      skeletonRows?: number
      /** 空态标题 */
      emptyTitle?: string
      /** 空态描述 */
      emptyDescription?: string
      /** 错误态标题（默认用 error 字符串） */
      errorTitle?: string
      /** 错误态描述 */
      errorDescription?: string
    }>(),
    {
      data: null,
      loading: false,
      error: null,
      skeletonRows: 6,
      emptyTitle: '',
      emptyDescription: '',
      errorTitle: '',
      errorDescription: ''
    }
  )

  const emit = defineEmits<{
    (e: 'retry'): void
  }>()
</script>

<style lang="scss" scoped>
  .cgv2-base-dashboard {
    display: flex;
    flex-direction: column;
    gap: 20px;

    @media (width <= 767.98px) {
      gap: 14px;
    }
  }

  .cgv2-base-dashboard__skeleton,
  .cgv2-base-dashboard__error,
  .cgv2-base-dashboard__empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 400px;
    padding: 24px;
  }
</style>

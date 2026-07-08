<template>
  <div class="mac-toolbar" :class="{ 'mac-toolbar--compact': compact }">
    <div class="mac-toolbar__left">
      <slot name="left" />
    </div>
    <div class="mac-toolbar__center">
      <slot name="center" />
    </div>
    <div class="mac-toolbar__right">
      <slot name="right" />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * MarketToolbar — 统一市场分析页面顶部工具栏
   *
   * 用法：
   *   <MarketToolbar>
   *     <template #left>
   *       <ElTabs v-model="tab" type="card">...</ElTabs>
   *     </template>
   *     <template #right>
   *       <ElDatePicker ... />
   *       <span class="mac-toolbar__timestamp">更新于 5 分钟前</span>
   *     </template>
   *   </MarketToolbar>
   */
  defineOptions({ name: 'MarketToolbar' })

  withDefaults(defineProps<{ compact?: boolean }>(), { compact: false })
</script>

<style lang="scss">
  .mac-toolbar {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 16px;
    margin-bottom: 16px;
    background: var(--default-box-color, #fff);
    border-radius: var(--radius-lg, 12px);
    box-shadow: var(--shadow-xs, 0 1px 2px rgba(0, 0, 0, 0.04));
    flex-wrap: wrap;
  }
  .mac-toolbar--compact {
    padding: 8px 12px;
  }

  .mac-toolbar__left,
  .mac-toolbar__center,
  .mac-toolbar__right {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }
  .mac-toolbar__left {
    flex: 1 1 auto;
  }
  .mac-toolbar__center {
    flex: 0 0 auto;
  }
  .mac-toolbar__right {
    flex: 0 0 auto;
    margin-left: auto;
  }

  .mac-toolbar__timestamp {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    font-size: 12px;
    color: var(--text-muted, #909399);
    background: var(--bg-secondary, #f5f7fa);
    border-radius: var(--radius-sm, 6px);
    white-space: nowrap;
  }
  .mac-toolbar__timestamp--stale {
    color: var(--art-warning, #f59e0b);
    background: rgba(245, 158, 11, 0.08);
  }
  .mac-toolbar__timestamp--loading::before {
    content: '';
    display: inline-block;
    width: 6px;
    height: 6px;
    background: var(--text-muted, #909399);
    border-radius: 50%;
    animation: mac-pulse 1.5s ease-in-out infinite;
  }
  @keyframes mac-pulse {
    0%,
    100% {
      opacity: 1;
    }
    50% {
      opacity: 0.4;
    }
  }

  @media (max-width: 1023.98px) {
    .mac-toolbar {
      flex-direction: column;
      align-items: stretch;
    }
    .mac-toolbar__right {
      margin-left: 0;
    }
  }
  @media (max-width: 767.98px) {
    .mac-toolbar {
      padding: 8px 12px;
    }
  }
</style>

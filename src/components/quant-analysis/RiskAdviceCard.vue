<template>
  <div class="glass-card risk-advice-card">
    <div class="advice-header">
      <i :class="icon"></i>
      <span>{{ title }}</span>
      <slot name="header-extra" />
    </div>
    <div class="advice-content">
      <slot />
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'RiskAdviceCard' })

  defineProps<{
    /** 标题左侧图标 class（remixicon） */
    icon: string
    /** 卡片标题 */
    title: string
  }>()
</script>

<style scoped lang="scss">
  /* 建议卡外壳：卡片本体样式归本组件，条目（.advice-item）由插槽方定义 */
  .risk-advice-card {
    padding: 18px;
    background: var(--risk-surface);
    border: 1px solid color-mix(in srgb, var(--art-gray-0) 72%, transparent);
    border-radius: var(--radius-xl);
    box-shadow: var(--shadow-lg);
  }

  .advice-header {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-bottom: 14px;
    font-size: 13px;
    font-weight: 800;
    color: var(--risk-ink);

    i {
      font-size: 16px;
      color: var(--el-color-warning);
    }
  }

  .advice-content {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
  }

  /* 暗黑主题适配 */
  :global(html.dark) {
    .risk-advice-card {
      border-color: color-mix(in srgb, var(--art-gray-700) 50%, transparent);
      box-shadow: var(--shadow-lg);
    }
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .advice-content {
      flex-direction: column;
    }
  }
</style>

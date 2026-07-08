<template>
  <section :class="['cgv2-chain-section', { 'cgv2-chain-section--collapsed': !open }]">
    <header
      class="cgv2-chain-section__header"
      role="button"
      tabindex="0"
      @click="toggle"
      @keydown.enter.prevent="toggle"
      @keydown.space.prevent="toggle"
    >
      <span class="cgv2-chain-section__icon" :aria-hidden="true">{{ icon }}</span>
      <span class="cgv2-chain-section__title">{{ title }}</span>
      <span class="cgv2-chain-section__count">{{ count }} 张图</span>
      <span class="cgv2-chain-section__toggle" :aria-hidden="true">
        {{ open ? '▼' : '▶' }}
      </span>
    </header>

    <Transition name="cgv2-chain-fade">
      <!-- C2 (PR-2): v-if 折叠时不渲染子节点，避免 ECharts 实例被一次性创建 17 次 -->
      <div v-if="open" class="cgv2-chain-section__body">
        <slot />
      </div>
    </Transition>
  </section>
</template>

<script setup lang="ts">
  /**
   * ChainSection - 产业链分段折叠容器
   *
   * 用法：
   *   <ChainSection chain="upstream" :count="5" :open="true">
   *     <ChartTableCard ... />
   *   </ChainSection>
   */
  defineOptions({ name: 'ChainSection' })

  interface Props {
    chain: 'upstream' | 'midstream' | 'downstream'
    title: string
    count: number
    /** 是否展开（默认 true） */
    open?: boolean
    icon?: string
  }

  const props = withDefaults(defineProps<Props>(), {
    open: true,
    icon: ''
  })

  const emit = defineEmits<{
    'update:open': [value: boolean]
  }>()

  const iconMap: Record<string, string> = {
    upstream: '🔼',
    midstream: '⛓',
    downstream: '⛓'
  }

  const icon = props.icon || iconMap[props.chain] || '⛓'

  function toggle() {
    emit('update:open', !props.open)
  }
</script>

<style lang="scss" scoped>
  .cgv2-chain-section {
    --chain-color: #3b82f6;
    --chain-bg: rgba(59, 130, 246, 0.06);
    margin-top: 16px;
    border-radius: 8px;
    overflow: hidden;
    background: var(--default-box-color);
    box-shadow: var(--shadow-xs);

    &[data-chain='upstream'] {
      --chain-color: #10b981;
      --chain-bg: rgba(16, 185, 129, 0.06);
    }
    &[data-chain='midstream'] {
      --chain-color: #3b82f6;
      --chain-bg: rgba(59, 130, 246, 0.06);
    }
    &[data-chain='downstream'] {
      --chain-color: #f59e0b;
      --chain-bg: rgba(245, 158, 11, 0.06);
    }
  }

  .cgv2-chain-section__header {
    display: flex;
    align-items: center;
    padding: 12px 16px;
    background: var(--chain-bg);
    border-left: 3px solid var(--chain-color);
    cursor: pointer;
    user-select: none;
    transition: background 0.2s ease;

    &:hover {
      background: var(--chain-color);
      color: #fff;

      .cgv2-chain-section__count,
      .cgv2-chain-section__toggle {
        color: rgba(255, 255, 255, 0.95);
      }
    }

    &:focus-visible {
      outline: 2px solid var(--chain-color);
      outline-offset: -2px;
    }
  }

  .cgv2-chain-section__icon {
    font-size: 20px;
    margin-right: 8px;
    line-height: 1;
  }

  .cgv2-chain-section__title {
    font-size: 15px;
    font-weight: 600;
    flex: 1;
    color: var(--text-primary);
  }

  .cgv2-chain-section__count {
    color: var(--text-secondary);
    font-size: 12px;
    margin-right: 12px;
    padding: 2px 8px;
    background: rgba(0, 0, 0, 0.04);
    border-radius: 10px;
  }

  .cgv2-chain-section__toggle {
    font-size: 11px;
    color: var(--text-muted);
    min-width: 12px;
    text-align: center;
  }

  .cgv2-chain-section__body {
    padding: 16px;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(560px, 1fr));
    gap: 16px;
  }

  // 折叠过渡
  .cgv2-chain-fade-enter-active,
  .cgv2-chain-fade-leave-active {
    transition: opacity 0.2s ease, max-height 0.3s ease;
    overflow: hidden;
  }

  .cgv2-chain-fade-enter-from,
  .cgv2-chain-fade-leave-to {
    opacity: 0;
    max-height: 0;
  }

  .cgv2-chain-fade-enter-to,
  .cgv2-chain-fade-leave-from {
    opacity: 1;
    max-height: 5000px;
  }

  @media (max-width: 767.98px) {
    .cgv2-chain-section__body {
      grid-template-columns: 1fr;
    }
  }
</style>

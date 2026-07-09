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
      <span v-if="count != null" class="cgv2-chain-section__count">{{ count }} 张图</span>
      <span class="cgv2-chain-section__toggle" :aria-hidden="true">
        {{ open ? '▼' : '▶' }}
      </span>
    </header>

    <Transition name="cgv2-chain-fade">
      <!-- C2 (PR-2): v-show 折叠时保留子节点，仅切换显隐（避免 ECharts 实例销毁/重建） -->
      <div v-show="open" class="cgv2-chain-section__body">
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
    chain:
      | 'upstream'
      | 'midstream'
      | 'downstream'
      | 'enso'
      | 'amplifier'
      | 'regional'
      | 'background'
      | 'monitor'
    title: string
    /** 段内卡片数量（可选；不传则不显示"X 张图"徽标） */
    count?: number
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
    downstream: '⛓',
    enso: '🌊',
    amplifier: '🔁',
    regional: '🎯',
    background: '🌡',
    monitor: '⏱'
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
    &[data-chain='enso'] {
      --chain-color: #ef4444;
      --chain-bg: rgba(239, 68, 68, 0.06);
    }
    &[data-chain='amplifier'] {
      --chain-color: #8b5cf6;
      --chain-bg: rgba(139, 92, 246, 0.06);
    }
    &[data-chain='regional'] {
      --chain-color: #f97316;
      --chain-bg: rgba(249, 115, 22, 0.06);
    }
    &[data-chain='background'] {
      --chain-color: #0ea5e9;
      --chain-bg: rgba(14, 165, 233, 0.06);
    }
    &[data-chain='monitor'] {
      --chain-color: #6b7280;
      --chain-bg: rgba(107, 114, 128, 0.06);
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
    // 6 国 tab 段：多图段强制 2 列（每段都是 2 量一行）
    // 关键指标段（单图）由 :only-child 规则占满整行
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px;
  }

  // 单图段（如关键指标 Top 1）：强制占满整行
  .cgv2-chain-section__body > :only-child {
    grid-column: 1 / -1;
  }

  @media (max-width: 1023.98px) {
    .cgv2-chain-section__body {
      grid-template-columns: 1fr;
    }
  }

  // 折叠过渡（v-show 用 v-if 的 transition 会失效；改用 max-height 控制）
  .cgv2-chain-fade-enter-active,
  .cgv2-chain-fade-leave-active {
    transition:
      opacity 0.2s ease,
      max-height 0.3s ease;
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

  // 折叠状态：body 隐藏
  .cgv2-chain-section--collapsed .cgv2-chain-section__body {
    display: none;
  }

  @media (max-width: 767.98px) {
    .cgv2-chain-section__body {
      grid-template-columns: 1fr;
    }
  }
</style>

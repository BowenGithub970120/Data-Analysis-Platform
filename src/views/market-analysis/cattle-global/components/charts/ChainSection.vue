<template>
  <section
    :data-chain="chain"
    :class="['cgv2-chain-section', { 'cgv2-chain-section--collapsed': !open }]"
  >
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
      | 'trade'
      | 'enso'
      | 'amplifier'
      | 'regional'
      | 'background'
      | 'monitor'
      | 'balance'
      | 'balance-sheet'
      | 'china'
      | 'cftc'
      | 'nass'
      | 'climate-index'
      | 'overview'
      | 'iod'
      | 'analog'
      | 'boxed-beef'
      | 'feeder-cattle'
      | 'cold-storage'
      | 'market-depth'
      | 'trade-flow'
      | 'fao-supply'
      | 'drought'
      | 'tropical'
      | 'decadal'
      | 'teleconnection'
      // v3: 五段式产业链新 ChainType
      | 'feed'
      | 'live-cattle'
      | 'slaughter'
      | 'beef-price'
      | 'export'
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
    midstream: '🏭',
    downstream: '💰',
    enso: '🌊',
    amplifier: '🔁',
    regional: '🎯',
    background: '🌡',
    monitor: '⏱',
    cftc: '📊',
    nass: '🌾',
    'climate-index': '🌍',
    overview: '🔭',
    iod: '🌊',
    analog: '🔮',
    'boxed-beef': '🥩',
    'feeder-cattle': '🐂',
    'cold-storage': '🧊',
    'market-depth': '📈',
    'trade-flow': '🚢',
    'fao-supply': '📋',
    drought: '🏜️',
    tropical: '🌴',
    decadal: '🕰️',
    teleconnection: '🔗',
    // v3: 五段式产业链
    feed: '🌿',
    'live-cattle': '🐂',
    slaughter: '🏭',
    'beef-price': '💰',
    export: '🚢'
  }

  const icon = props.icon || iconMap[props.chain] || '⛓'

  function toggle() {
    emit('update:open', !props.open)
  }
</script>

<style lang="scss" scoped>
  .cgv2-chain-section {
    --chain-color: #3b82f6;
    --chain-bg: rgb(59 130 246 / 6%);

    margin-top: 16px;
    overflow: hidden;
    background: var(--default-box-color);
    border-radius: 8px;
    box-shadow: var(--shadow-xs);

    &[data-chain='upstream'] {
      --chain-color: #10b981;
      --chain-bg: rgb(16 185 129 / 6%);
    }

    &[data-chain='midstream'] {
      --chain-color: #3b82f6;
      --chain-bg: rgb(59 130 246 / 6%);
    }

    &[data-chain='downstream'] {
      --chain-color: #f59e0b;
      --chain-bg: rgb(245 158 11 / 6%);
    }

    &[data-chain='enso'] {
      --chain-color: #ef4444;
      --chain-bg: rgb(239 68 68 / 6%);
    }

    &[data-chain='amplifier'] {
      --chain-color: #8b5cf6;
      --chain-bg: rgb(139 92 246 / 6%);
    }

    &[data-chain='regional'] {
      --chain-color: #f97316;
      --chain-bg: rgb(249 115 22 / 6%);
    }

    &[data-chain='background'] {
      --chain-color: #0ea5e9;
      --chain-bg: rgb(14 165 233 / 6%);
    }

    &[data-chain='monitor'] {
      --chain-color: #6b7280;
      --chain-bg: rgb(107 114 128 / 6%);
    }

    &[data-chain='balance'] {
      --chain-color: #14b8a6;
      --chain-bg: rgb(20 184 166 / 6%);
    }

    &[data-chain='china'] {
      --chain-color: #dc2626;
      --chain-bg: rgb(220 38 38 / 6%);
    }

    &[data-chain='balance-sheet'] {
      --chain-color: #0ea5e9;
      --chain-bg: rgb(14 165 233 / 6%);
    }

    &[data-chain='cftc'] {
      --chain-color: #8b5cf6;
      --chain-bg: rgb(139 92 246 / 6%);
    }

    &[data-chain='nass'] {
      --chain-color: #10b981;
      --chain-bg: rgb(16 185 129 / 6%);
    }

    &[data-chain='climate-index'] {
      --chain-color: #f97316;
      --chain-bg: rgb(249 115 22 / 6%);
    }

    &[data-chain='overview'] {
      --chain-color: #06b6d4;
      --chain-bg: rgb(6 182 212 / 6%);
    }

    &[data-chain='iod'] {
      --chain-color: #f59e0b;
      --chain-bg: rgb(245 158 11 / 6%);
    }

    &[data-chain='analog'] {
      --chain-color: #a855f7;
      --chain-bg: rgb(168 85 247 / 6%);
    }

    &[data-chain='boxed-beef'] {
      --chain-color: #dc2626;
      --chain-bg: rgb(220 38 38 / 6%);
    }

    &[data-chain='feeder-cattle'] {
      --chain-color: #d97706;
      --chain-bg: rgb(217 119 6 / 6%);
    }

    &[data-chain='cold-storage'] {
      --chain-color: #06b6d4;
      --chain-bg: rgb(6 182 212 / 6%);
    }

    &[data-chain='market-depth'] {
      --chain-color: #6366f1;
      --chain-bg: rgb(99 102 241 / 6%);
    }

    &[data-chain='trade-flow'] {
      --chain-color: #0891b2;
      --chain-bg: rgb(8 145 178 / 6%);
    }

    &[data-chain='fao-supply'] {
      --chain-color: #059669;
      --chain-bg: rgb(5 150 105 / 6%);
    }

    &[data-chain='drought'] {
      --chain-color: #d97706;
      --chain-bg: rgb(217 119 6 / 6%);
    }

    &[data-chain='tropical'] {
      --chain-color: #ef4444;
      --chain-bg: rgb(239 68 68 / 6%);
    }

    &[data-chain='decadal'] {
      --chain-color: #8b5cf6;
      --chain-bg: rgb(139 92 246 / 6%);
    }

    &[data-chain='teleconnection'] {
      --chain-color: #3b82f6;
      --chain-bg: rgb(59 130 246 / 6%);
    }

    // v3: 五段式产业链
    &[data-chain='feed'] {
      --chain-color: #22c55e;
      --chain-bg: rgb(34 197 94 / 6%);
    }

    &[data-chain='live-cattle'] {
      --chain-color: #f97316;
      --chain-bg: rgb(249 115 22 / 6%);
    }

    &[data-chain='slaughter'] {
      --chain-color: #3b82f6;
      --chain-bg: rgb(59 130 246 / 6%);
    }

    &[data-chain='beef-price'] {
      --chain-color: #eab308;
      --chain-bg: rgb(234 179 8 / 6%);
    }

    &[data-chain='export'] {
      --chain-color: #ef4444;
      --chain-bg: rgb(239 68 68 / 6%);
    }
  }

  .cgv2-chain-section__header {
    display: flex;
    align-items: center;
    padding: 12px 16px;
    cursor: pointer;
    user-select: none;
    background: var(--chain-bg);
    border-left: 3px solid var(--chain-color);
    transition: background 0.2s ease;

    &:hover {
      color: #fff;
      background: var(--chain-color);

      .cgv2-chain-section__count,
      .cgv2-chain-section__toggle {
        color: rgb(255 255 255 / 95%);
      }
    }

    &:focus-visible {
      outline: 2px solid var(--chain-color);
      outline-offset: -2px;
    }
  }

  .cgv2-chain-section__icon {
    margin-right: 8px;
    font-size: 20px;
    line-height: 1;
  }

  .cgv2-chain-section__title {
    flex: 1;
    font-size: 15px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .cgv2-chain-section__count {
    padding: 2px 8px;
    margin-right: 12px;
    font-size: 12px;
    color: var(--text-secondary);
    background: rgb(0 0 0 / 4%);
    border-radius: 10px;
  }

  .cgv2-chain-section__toggle {
    min-width: 12px;
    font-size: 11px;
    color: var(--text-muted);
    text-align: center;
  }

  .cgv2-chain-section__body {
    display: grid;
    // 6 国 tab 段：多图段强制 2 列（每段都是 2 量一行）
    // 关键指标段（单图）由 :only-child 规则占满整行
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px;
    padding: 16px;
  }

  // 单图段（如关键指标 Top 1）：强制占满整行
  .cgv2-chain-section__body > :only-child {
    grid-column: 1 / -1;
  }

  // balance-sheet / china / cftc / nass / climate-index / boxed-beef / feeder-cattle / cold-storage / market-depth 链段使用单列布局
  [data-chain='balance-sheet'] .cgv2-chain-section__body,
  [data-chain='china'] .cgv2-chain-section__body,
  [data-chain='cftc'] .cgv2-chain-section__body,
  [data-chain='nass'] .cgv2-chain-section__body,
  [data-chain='climate-index'] .cgv2-chain-section__body,
  [data-chain='boxed-beef'] .cgv2-chain-section__body,
  [data-chain='feeder-cattle'] .cgv2-chain-section__body,
  [data-chain='cold-storage'] .cgv2-chain-section__body,
  [data-chain='market-depth'] .cgv2-chain-section__body,
  [data-chain='trade-flow'] .cgv2-chain-section__body,
  [data-chain='fao-supply'] .cgv2-chain-section__body,
  [data-chain='drought'] .cgv2-chain-section__body,
  [data-chain='feed'] .cgv2-chain-section__body,
  [data-chain='live-cattle'] .cgv2-chain-section__body,
  [data-chain='slaughter'] .cgv2-chain-section__body,
  [data-chain='beef-price'] .cgv2-chain-section__body,
  [data-chain='export'] .cgv2-chain-section__body {
    grid-template-columns: 1fr;
    overflow-x: auto;
  }

  @media (width <= 1023.98px) {
    .cgv2-chain-section__body {
      grid-template-columns: 1fr;
    }
  }

  // 折叠过渡（v-show 用 v-if 的 transition 会失效；改用 max-height 控制）
  .cgv2-chain-fade-enter-active,
  .cgv2-chain-fade-leave-active {
    overflow: hidden;
    transition:
      opacity 0.2s ease,
      max-height 0.3s ease;
  }

  .cgv2-chain-fade-enter-from,
  .cgv2-chain-fade-leave-to {
    max-height: 0;
    opacity: 0;
  }

  .cgv2-chain-fade-enter-to,
  .cgv2-chain-fade-leave-from {
    max-height: 5000px;
    opacity: 1;
  }

  // 折叠状态：body 隐藏
  .cgv2-chain-section--collapsed .cgv2-chain-section__body {
    display: none;
  }

  @media (width <= 767.98px) {
    .cgv2-chain-section__body {
      grid-template-columns: 1fr;
    }
  }
</style>

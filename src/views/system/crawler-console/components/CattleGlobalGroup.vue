<template>
  <div v-if="!isDddMode || dddCards.length > 0" class="cg-group" :data-console-group="groupKey">
    <button class="cg-group__header" @click="emit('toggle')">
      <svg
        class="cg-group__chevron"
        :class="{ 'is-open': expanded }"
        width="14"
        height="14"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2.5"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <polyline points="9 18 15 12 9 6" />
      </svg>
      <span class="cg-group__title">{{ isDddMode && dddTitle ? dddTitle : title }}</span>
      <span class="cg-group__meta">{{ visibleCards.length }} 源</span>
      <span class="cg-group__pills">
        <span v-if="runningCount > 0" class="cg-group__pill cg-group__pill--run">
          ● {{ runningCount }} 运行
        </span>
        <span v-if="errorCount > 0" class="cg-group__pill cg-group__pill--err">
          ● {{ errorCount }} 异常
        </span>
        <span class="cg-group__pill">{{ expanded ? '限高滚动' : '已折叠' }}</span>
      </span>
    </button>
    <div v-show="expanded" class="cg-group__body">
      <CattleGlobalCard
        v-for="card in visibleCards"
        :key="card.key"
        :config="card"
        :status="statusMap[card.key] ?? null"
        :ddd-status="dddStatusMap[card.key] ?? null"
        :is-ddd-mode="isDddMode"
        @start="emit('start', $event)"
        @stop="emit('stop', $event)"
        @clear-logs="emit('clear-logs', $event)"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type {
    CattleGlobalCardConfig,
    CattleGlobalStatus,
    CGDDDSourceStatus
  } from '@/api/system/crawler-manage'
  import CattleGlobalCard from './CattleGlobalCard.vue'

  defineOptions({ name: 'CattleGlobalGroup' })

  const props = withDefaults(
    defineProps<{
      /** 分组标识（供展开后滚动定位） */
      groupKey?: string
      /** 非 DDD 模式下的分组标题 */
      title: string
      /** DDD 模式下的分组标题（留空则沿用 title） */
      dddTitle?: string
      /** 非 DDD 模式卡片（来自 CATTLE_GLOBAL_CARDS） */
      cards: CattleGlobalCardConfig[]
      /** DDD 模式卡片（来自后端数据源列表） */
      dddCards: CattleGlobalCardConfig[]
      isDddMode: boolean
      expanded: boolean
      statusMap: Record<string, CattleGlobalStatus>
      dddStatusMap: Record<string, CGDDDSourceStatus>
    }>(),
    { dddTitle: '', groupKey: '' }
  )

  const emit = defineEmits<{
    (e: 'toggle'): void
    (e: 'start', key: string): void
    (e: 'stop', key: string): void
    (e: 'clear-logs', key: string): void
  }>()

  /** 当前模式下实际渲染的卡片列表 */
  const visibleCards = computed(() => (props.isDddMode ? props.dddCards : props.cards))

  /** 分组头部真实运行 / 异常计数（不伪造状态） */
  const runningCount = computed(
    () =>
      visibleCards.value.filter((card) =>
        props.isDddMode
          ? props.dddStatusMap[String(card.key)]?.status === 'running'
          : props.statusMap[String(card.key)]?.running === true
      ).length
  )

  const errorCount = computed(
    () =>
      visibleCards.value.filter((card) =>
        props.isDddMode
          ? props.dddStatusMap[String(card.key)]?.status === 'error'
          : Boolean(props.statusMap[String(card.key)]?.start_error)
      ).length
  )
</script>

<style scoped lang="scss">
  .cg-group {
    overflow: hidden;
    background: var(--cc-surface-2);
    border: 1px solid var(--cc-border-soft);
    border-radius: var(--radius-md);
  }

  .cg-group__header {
    display: flex;
    gap: 8px;
    align-items: center;
    width: 100%;
    padding: 8px 12px;
    color: var(--cc-ink-1);
    cursor: pointer;
    background: transparent;
    border: none;
    transition: background 0.15s;

    &:hover {
      background: var(--cc-surface-3);
    }
  }

  .cg-group__chevron {
    flex-shrink: 0;
    color: var(--cc-accent);
    transition: transform 0.2s ease;

    &.is-open {
      transform: rotate(90deg);
    }
  }

  .cg-group__title {
    flex: 1;
    font-size: 12px;
    font-weight: 700;
    text-align: left;
  }

  .cg-group__meta {
    font-family: var(--cc-font-mono);
    font-size: 10px;
    font-variant-numeric: tabular-nums;
    color: var(--cc-ink-3);
  }

  .cg-group__pills {
    display: flex;
    gap: 4px;
    align-items: center;
    margin-left: auto;
  }

  .cg-group__pill {
    padding: 0 8px;
    font-family: var(--cc-font-mono);
    font-size: 9px;
    font-variant-numeric: tabular-nums;
    line-height: 16px;
    color: var(--cc-ink-3);
    background: var(--cc-surface-4);
    border-radius: var(--radius-sm);

    &--run {
      color: var(--cc-success);
      background: var(--cc-success-soft);
    }

    &--err {
      color: var(--cc-danger);
      background: var(--cc-danger-soft);
    }
  }

  /* 自适应多列网格 + 分组限高内部滚动：数据源增多不再无限拉长页面 */
  .cg-group__body {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(212px, 1fr));
    gap: 8px;
    max-height: 336px;
    padding: 4px 8px 8px;
    overflow-y: auto;
    scrollbar-width: thin;
  }
</style>

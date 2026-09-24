<template>
  <div v-if="!isDddMode || dddCards.length > 0" class="cg-group">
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
      <span class="cg-group__count">{{ visibleCards.length }} 脚本</span>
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
    { dddTitle: '' }
  )

  const emit = defineEmits<{
    (e: 'toggle'): void
    (e: 'start', key: string): void
    (e: 'stop', key: string): void
    (e: 'clear-logs', key: string): void
  }>()

  /** 当前模式下实际渲染的卡片列表 */
  const visibleCards = computed(() => (props.isDddMode ? props.dddCards : props.cards))
</script>

<style scoped lang="scss">
  .cg-group {
    overflow: hidden;
    background: var(--art-bg-panel, rgb(255 255 255 / 2%));
    border: 1px solid var(--art-border, rgb(255 255 255 / 6%));
    border-radius: var(--radius-lg);
  }

  .cg-group__header {
    display: flex;
    gap: 8px;
    align-items: center;
    width: 100%;
    padding: 10px 14px;
    color: var(--text-primary);
    cursor: pointer;
    background: transparent;
    border: none;
    transition: background 0.15s;

    &:hover {
      background: var(--art-bg-elevated, rgb(255 255 255 / 3%));
    }
  }

  .cg-group__chevron {
    flex-shrink: 0;
    color: var(--text-muted);
    transition: transform 0.2s ease;

    &.is-open {
      transform: rotate(90deg);
    }
  }

  .cg-group__title {
    flex: 1;
    font-size: 13px;
    font-weight: 600;
    text-align: left;
  }

  .cg-group__count {
    padding: 2px 8px;
    font-size: 11px;
    color: var(--text-muted);
    background: var(--art-bg-elevated, rgb(255 255 255 / 5%));
    border-radius: 999px;
  }

  .cg-group__body {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 4px 10px 10px;
  }
</style>

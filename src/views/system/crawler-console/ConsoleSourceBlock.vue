<template>
  <div class="cc-source-block" :data-console-source-key="sourceKey">
    <div class="cc-source-block__head">
      <span class="cc-source-block__name">{{ name }}</span>
      <ConsoleStateMark :state="state" variant="block" />
    </div>

    <div class="cc-source-block__progress">
      <ConsoleLineProgress :percent="percent" tone="running" :label="`${name} 采集进度`" />
      <span v-if="summary" class="cc-source-block__summary">{{ summary }}</span>
    </div>

    <div v-if="spiders.length > 0" class="cc-source-block__details">
      <button
        type="button"
        class="cc-source-block__toggle"
        :aria-expanded="showDetails"
        @click="showDetails = !showDetails"
      >
        <span>逐 spider 明细（{{ spiders.length }}）</span>
        <span class="cc-source-block__toggle-action">
          {{ showDetails ? '收起明细' : '展开明细' }}
        </span>
      </button>
      <div v-show="showDetails" class="cc-source-block__list">
        <div v-for="item in spiders" :key="item.key" class="cc-source-block__item">
          <div class="cc-source-block__item-row">
            <span class="cc-source-block__item-label">{{ item.label }}</span>
            <span class="cc-source-block__item-meta"
              >{{ item.statusLabel }} · {{ item.counterText }}</span
            >
          </div>
          <ConsoleLineProgress :percent="item.progressWidth" tone="running" :label="item.label" />
          <div class="cc-source-block__item-row">
            <span class="cc-source-block__item-meta">{{ item.metaText }}</span>
            <span class="cc-source-block__item-meta">{{ item.durationText }}</span>
          </div>
          <div v-if="item.error" class="cc-source-block__item-error">{{ item.error }}</div>
        </div>
      </div>
    </div>
    <p v-else-if="emptyHint" class="cc-source-block__empty">{{ emptyHint }}</p>
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleSourceBlock — 工作区源块（SPEC §0.5.3 / UX-SPEC §1.8）
   * 源名 + ConsoleStateMark（block 形态，按裁定 C1 降级无细条）+ 6px 进度 + 逐 spider 平铺。
   */
  import { ref, withDefaults } from 'vue'
  import type { ConsoleSourceState } from './composables/console-source-registry'
  import ConsoleStateMark from './ConsoleStateMark.vue'
  import ConsoleLineProgress from './ConsoleLineProgress.vue'

  export interface SourceSpiderItem {
    key: string
    label: string
    statusLabel: string
    counterText: string
    progressWidth: number
    metaText: string
    durationText: string
    error?: string
  }

  withDefaults(
    defineProps<{
      name: string
      state: ConsoleSourceState
      percent: number
      summary?: string
      spiders?: SourceSpiderItem[]
      emptyHint?: string
      sourceKey?: string
      open?: boolean
    }>(),
    { summary: '', spiders: () => [], emptyHint: '', sourceKey: undefined, open: false }
  )

  const showDetails = ref(false)
</script>

<style scoped lang="scss">
  .cc-source-block {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 12px;
    background: var(--art-bg-panel, var(--default-box-color));
    border: 1px solid var(--default-border);
    border-radius: 0;
  }

  .cc-source-block__head {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
  }

  .cc-source-block__name {
    font-size: 13px;
    font-weight: 500;
    color: var(--art-gray-900);
  }

  .cc-source-block__summary {
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .cc-source-block__toggle {
    display: flex;
    align-items: center;
    justify-content: space-between;
    width: 100%;
    padding: 4px 0;
    font-size: 12px;
    color: var(--art-gray-600);
    cursor: pointer;
    background: transparent;
    border: none;
  }

  .cc-source-block__toggle-action {
    color: var(--el-color-primary);
  }

  .cc-source-block__toggle:focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  .cc-source-block__list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-height: 220px;
    padding-top: 8px;
    overflow-y: auto;
    border-top: 1px solid var(--default-border);
  }

  .cc-source-block__item {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 8px;
    background: var(--art-bg-elevated, var(--default-box-color));
    border: 1px solid var(--default-border);
    border-radius: 0;
  }

  .cc-source-block__item-row {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
  }

  .cc-source-block__item-label {
    overflow: hidden;
    font-size: 12px;
    color: var(--art-gray-700);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .cc-source-block__item-meta {
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .cc-source-block__item-error {
    font-size: 12px;
    color: var(--state-error);
  }

  .cc-source-block__empty {
    margin: 0;
    font-size: 12px;
    color: var(--art-gray-600);
  }

  @media (prefers-reduced-motion: reduce) {
    .cc-source-block * {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>

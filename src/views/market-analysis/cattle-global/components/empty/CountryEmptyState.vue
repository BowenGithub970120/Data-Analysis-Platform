<template>
  <div
    class="country-empty-state"
    :class="`country-empty-state--${variant}`"
    :data-variant="variant"
  >
    <EmptyState
      :title="EMPTY_STATE_VARIANTS[variant].title"
      :description="EMPTY_STATE_VARIANTS[variant].description"
    />
    <div v-if="isDev && meta" class="country-empty-state__meta">
      <code>{{ meta }}</code>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * CountryEmptyState — Cattle Global 6 国 Tab 重构统一空态封装
   *   - 不重复实现 EmptyState UI，直接复用 _shared/EmptyState.vue（架构 §8.3）
   *   - 文案来源于 empty-state-variants.ts 常量，禁止硬编码
   *   - meta 字段仅 dev 显示调试日志
   */
  defineOptions({ name: 'CountryEmptyState' })

  import EmptyState from '@views/market-analysis/_shared/EmptyState.vue'
  import { EMPTY_STATE_VARIANTS, type EmptyStateVariant } from './empty-state-variants'

  defineProps<{
    /** 4 类 variant 之一 */
    variant: EmptyStateVariant
    /** 调试用元信息（country / section / field） */
    meta?: { country?: string; section?: string; field?: string; updateFrequency?: string }
  }>()

  const isDev = import.meta.env?.DEV === true
</script>

<style scoped lang="scss">
  .country-empty-state {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    justify-content: center;
    width: 100%;
    min-height: 200px;
  }

  .country-empty-state--db-missing {
    --ces-accent: #f56c6c;
  }

  .country-empty-state--source-uncovered {
    --ces-accent: #e6a23c;
  }

  .country-empty-state--insufficient-data {
    --ces-accent: #909399;
  }

  .country-empty-state--cross-source {
    --ces-accent: #5b8def;
  }

  .country-empty-state--no-plan {
    --ces-accent: #c0c4cc;
  }

  .country-empty-state__meta {
    margin-top: 8px;
    font-size: 11px;
    color: var(--text-muted, #909399);
    text-align: center;

    code {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
  }
</style>

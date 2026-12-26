<template>
  <span
    class="cc-state"
    :class="[`cc-state--${tone}`, { 'cc-state--bar': showBar, 'cc-state--md': size === 'md' }]"
  >
    {{ text }}
  </span>
</template>

<script setup lang="ts">
  /**
   * ConsoleStateMark — 状态词单一真源（VISUAL-SPEC §5）
   *
   * 只吃 `state` 枚举，外部无法传色 / 传文案；状态表状态列与工作区源块状态标记
   * 共用本组件与同一份 STATE_LABEL（源块按裁定 C1 降级为无条形态）。
   *
   * - 文字色：idle/starting/stopping → --state-info；running → --state-success；
   *           error → --state-error；warn_auth → --state-warning；disabled → --art-gray-600
   * - 2px 左细条：仅 error / warn_auth；细条色 = currentColor（不另给令牌）
   * - 无固定宽度、无 min-width（避免表格列抖动）
   */
  import { computed } from 'vue'
  import type { ConsoleSourceState } from './composables/console-source-registry'
  import { STATE_LABEL, stateShowsBar, stateTone } from './console-state-map'

  const props = withDefaults(
    defineProps<{
      /** 数据源状态枚举 */
      state: ConsoleSourceState
      /** 覆盖文案；默认取全局唯一 STATE_LABEL */
      label?: string
      /** 强制左细条；不传时由 variant + 状态决定 */
      bar?: boolean
      /** table = 状态表形态（可带条）；block = 工作区源块形态（无条降级） */
      variant?: 'table' | 'block'
      size?: 'sm' | 'md'
    }>(),
    { label: undefined, bar: undefined, variant: 'table', size: 'sm' }
  )

  const text = computed(() => props.label ?? STATE_LABEL[props.state] ?? STATE_LABEL.idle)
  const tone = computed(() => stateTone(props.state))

  const showBar = computed(() => {
    if (props.bar !== undefined) return props.bar
    if (props.variant === 'block') return false
    return stateShowsBar(props.state)
  })
</script>

<style scoped lang="scss">
  .cc-state {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    font-size: 12px;
    font-weight: 500;
    line-height: 16px;
    color: var(--state-info);
    white-space: nowrap;
  }

  .cc-state--md {
    font-size: 14px;
    line-height: 20px;
  }

  /* 2px 左细条：色 = currentColor，状态改色细条自动跟随 */
  .cc-state--bar {
    padding-left: 8px;
    border-left: 2px solid currentcolor;
  }

  .cc-state--info {
    color: var(--state-info);
  }

  .cc-state--success {
    color: var(--state-success);
  }

  .cc-state--warning {
    color: var(--state-warning);
  }

  .cc-state--error {
    color: var(--state-error);
  }

  .cc-state--muted {
    color: var(--art-gray-600);
  }

  /* forced-colors：状态色全部退回 CanvasText，细条同理 */
  @media (forced-colors: active) {
    .cc-state {
      color: CanvasText;
    }

    .cc-state--bar {
      border-left-color: CanvasText;
    }
  }
</style>

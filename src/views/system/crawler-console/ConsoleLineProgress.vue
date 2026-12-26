<template>
  <div
    class="cc-progress"
    :class="[`cc-progress--${variant}`, { 'is-failed': tone === 'failed' }]"
    role="progressbar"
    :aria-label="label"
    :aria-valuenow="safePercent"
    aria-valuemin="0"
    aria-valuemax="100"
  >
    <div class="cc-progress__fill" :class="fillClass" :style="{ width: safePercent + '%' }" />
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleLineProgress — 三态进度条（VISUAL-SPEC §6）
   *
   * - single 6px（单源）/ batch 4px（Cattle Global 批次）
   * - 进行中 = 中性墨 --art-gray-700（不抢焦点）
   * - 完成 / 失败填充**逐皮肤取令牌**：亮色 --state-*、暗色 --art-*
   *   （细条是 4~6px 图形，要求对轨道 ≥3:1，与文字 AA 是两套标准）
   * - 失败态：轨道染 16% 语义淡底 + 左侧 2px 语义细条，**填充宽度保持真实进度，不谎报**
   * - `color-mix` 必须混 transparent：暗色 --art-gray-300 是蓝灰 ≈275°，
   *   与红 25.3° 在 oklch 空间插值会把色相推到 ≈297°（紫梅），失败信号被稀释
   */
  import { computed } from 'vue'

  const props = withDefaults(
    defineProps<{
      /** 真实进度百分比（0~100），失败态也保持真实值 */
      percent: number
      /** single = 单源 6px；batch = 批次 4px */
      variant?: 'single' | 'batch'
      /** running = 进行中 / done = 完成 / failed = 失败 */
      tone?: 'running' | 'done' | 'failed'
      label?: string
    }>(),
    { variant: 'single', tone: 'running', label: '采集进度' }
  )

  const safePercent = computed(() => {
    const value = Number(props.percent)
    if (!Number.isFinite(value)) return 0
    return Math.max(0, Math.min(100, value))
  })

  const fillClass = computed(() => {
    if (props.tone === 'done') return 'cc-progress__fill--done'
    if (props.tone === 'failed') return 'cc-progress__fill--failed'
    return ''
  })
</script>

<style scoped lang="scss">
  .cc-progress {
    --cc-progress-ink: var(--art-gray-700);
    --cc-fill-done: var(--state-success);
    --cc-fill-failed: var(--state-error);

    width: 100%;
    height: 6px;
    background: var(--art-gray-300);
    border-radius: 0;
  }

  .cc-progress--batch {
    height: 4px;
  }

  .cc-progress__fill {
    height: 100%;
    background: var(--cc-progress-ink);
    border-radius: 0;
    transition: width 160ms ease;
  }

  .cc-progress__fill--done {
    background: var(--cc-fill-done);
  }

  .cc-progress__fill--failed {
    background: var(--cc-fill-failed);
  }

  /* 失败态：16% 语义淡底 + 左侧 2px 语义细条；填充宽度仍为真实进度 */
  .cc-progress.is-failed {
    background: color-mix(in oklch, var(--state-error) 16%, transparent);
    box-shadow: inset 2px 0 0 var(--state-error);
  }

  /* 暗色：填充改用 --art-*（对暗轨道 ≥3:1），--state-* 在暗轨道上只有 2.9:1 */
  html.dark .cc-progress {
    --cc-fill-done: var(--art-success);
    --cc-fill-failed: var(--art-error);
  }
</style>

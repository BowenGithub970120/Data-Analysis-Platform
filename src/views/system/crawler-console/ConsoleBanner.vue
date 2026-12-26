<template>
  <ElAlert
    v-if="circuitBroken"
    type="error"
    show-icon
    :closable="false"
    class="crawler-console__alert"
    aria-live="assertive"
  >
    <template #title>
      <span>状态同步已暂停 · 立即重试：连续 3 次请求失败（{{ circuitReason }}）。</span>
      <ElButton link type="danger" size="small" @click="emit('retry')">立即重试</ElButton>
    </template>
  </ElAlert>
  <ElAlert
    v-if="ruleEffectActive"
    type="info"
    show-icon
    :closable="false"
    class="crawler-console__alert"
    role="status"
    aria-live="polite"
  >
    <template #title>
      <span>过滤规则将在 {{ ruleEffectRemaining }} 秒后生效，期间命中新文章仍按旧规则过滤。</span>
    </template>
  </ElAlert>
</template>

<script setup lang="ts">
  /**
   * ConsoleBanner — 条件 banner（熔断 / 60s 规则生效）
   * 逻辑沿用现网 index.vue：熔断「立即重试」/ 过滤规则保存后覆盖式 60s 生效提示。
   * 为满足 index.vue ≤250 行上限而抽出的纯展示编排件（props down / events up）。
   */
  withDefaults(
    defineProps<{
      /** 5s 调度器连续 3 次失败熔断中 */
      circuitBroken?: boolean
      /** 熔断原因（最近一次错误摘要） */
      circuitReason?: string
      /** 60s 过滤规则生效倒计时激活中 */
      ruleEffectActive?: boolean
      /** 60s 倒计时剩余秒数 */
      ruleEffectRemaining?: number
    }>(),
    { circuitBroken: false, circuitReason: '', ruleEffectActive: false, ruleEffectRemaining: 0 }
  )

  const emit = defineEmits<{ (e: 'retry'): void }>()
</script>

<template>
  <div class="console-echo" role="status" aria-live="polite" aria-atomic="true">
    {{ message || '就绪 · 等待操作' }}
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleEchoLine — 底部回显行（VISUAL-SPEC §11）
   *
   * - 只回显最近一次操作结果的一句话（如「「牧集」启动指令已下发」），纯文字
   * - 文档流内（非 fixed），单行截断；aria-live polite 播报但不打断
   * - 文案由 index.vue 编排层写入（props down），本组件零业务逻辑
   */
  withDefaults(
    defineProps<{
      /** 最近事件回显文案；空则显示就绪占位 */
      message?: string | null
    }>(),
    { message: null }
  )
</script>

<style scoped lang="scss" src="./styles/console-sheet.scss"></style>

<template>
  <div class="console-echo" role="status" aria-live="polite" aria-atomic="true">
    <span>视口锁定 <b class="console-echo__metric">100vh</b> · 内容区独立滚动</span>
    <span>分组限高 <b class="console-echo__metric">336px</b></span>
    <span>自适应网格 <b class="console-echo__metric">212px</b></span>
    <span class="console-echo__spacer" />
    <span class="console-echo__msg">{{ message || '就绪 · 等待操作' }}</span>
    <span>WS <b class="console-echo__live">CONNECTED</b></span>
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleEchoLine — 底部状态条（对齐 demo .statusbar，VISUAL-SPEC §11）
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

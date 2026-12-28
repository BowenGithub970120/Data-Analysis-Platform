<template>
  <header class="console-head">
    <div class="console-head__left">
      <span class="console-head__mark" aria-hidden="true">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="1.8"
          stroke-linecap="round"
          stroke-linejoin="round"
        >
          <rect x="3" y="4" width="18" height="6" rx="1.5" />
          <rect x="3" y="14" width="18" height="6" rx="1.5" />
          <circle cx="7" cy="7" r="1" fill="currentColor" />
          <circle cx="7" cy="17" r="1" fill="currentColor" />
          <path d="M11 7h7M11 17h7" />
        </svg>
      </span>
      <div>
        <h1 class="console-head__title">数据采集运维台 · CRAWLER CONSOLE</h1>
        <span class="console-head__meta">
          <span class="console-head__dot" :class="{ 'console-head__dot--paused': circuitBroken }" />
          {{ circuitBroken ? '状态同步已暂停' : '自动刷新中 · 5s' }}
          <span class="console-head__clock mono">{{ clock }}</span>
          <template v-if="lastUpdated"> · 更新于 {{ lastUpdated }}</template>
        </span>
      </div>
    </div>
    <div class="console-head__actions">
      <!-- 动作语义沿用现网 index.vue：刷新=刷新全部 / 一键采集=开采集对话框 / 设置=开设置中心 -->
      <button
        v-auth="'system:crawler-console:refresh'"
        type="button"
        class="console-head__btn console-head__btn--outline"
        :disabled="syncing"
        @click="emit('refresh')"
      >
        刷新
      </button>
      <button
        v-auth="'system:crawler-console:fetch-all'"
        type="button"
        class="console-head__btn console-head__btn--primary"
        @click="emit('fetch-all')"
      >
        一键采集
      </button>
      <button
        v-auth="'system:crawler-console:config'"
        type="button"
        class="console-head__btn console-head__btn--outline"
        @click="emit('settings')"
      >
        设置
      </button>
    </div>
  </header>
</template>

<script setup lang="ts">
  /**
   * ConsoleHead — 页头（Rule 1）：标题 + 最近更新时间 + 3 动作
   *
   * - props down / events up：本组件零业务逻辑，动作语义由父级（index.vue）编排
   * - 权限键沿用现网：refresh / fetch-all / config（SPEC §4）
   * - 样式在 styles/console-sheet.scss（本组件以 style src 引入）
   */
  import { onMounted, onUnmounted, ref } from 'vue'

  const clock = ref(new Date().toTimeString().slice(0, 8))
  let timer: ReturnType<typeof setInterval> | null = null
  onMounted(() => {
    timer = setInterval(() => {
      clock.value = new Date().toTimeString().slice(0, 8)
    }, 1000)
  })
  onUnmounted(() => {
    if (timer) clearInterval(timer)
  })

  withDefaults(
    defineProps<{
      /** 全页最近更新时间（HH:mm:ss 级），空则不显示「更新于」 */
      lastUpdated?: string | null
      /** 刷新请求进行中：刷新按钮禁用 */
      syncing?: boolean
      /** 5s 调度器熔断中：副信息切换为「状态同步已暂停」 */
      circuitBroken?: boolean
    }>(),
    { lastUpdated: null, syncing: false, circuitBroken: false }
  )

  const emit = defineEmits<{
    /** 刷新全部（useCrawlerConsoleController.refresh(true)） */
    (e: 'refresh'): void
    /** 打开一键采集对话框 */
    (e: 'fetch-all'): void
    /** 打开设置中心（默认 article-schedule 域） */
    (e: 'settings'): void
  }>()
</script>

<style scoped lang="scss" src="./styles/console-sheet.scss"></style>
<style scoped lang="scss" src="./styles/console-head-a11y.scss"></style>

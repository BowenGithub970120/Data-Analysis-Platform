<template>
  <div class="cc-mooket">
    <div class="cc-kit-actions">
      <!-- 单按钮全品类：一次启动，后端按 牛→猪→禽 顺序串行爬取 -->
      <button
        v-if="mooketRunning"
        v-auth="'system:crawler-console:stop'"
        type="button"
        class="cc-kit-btn cc-kit-btn--stop"
        :disabled="mooketStopping"
        :title="mooketStopping ? STOPPING_TIP : undefined"
        @click="onStop()"
      >
        {{ mooketStopping ? '停止中…' : '停止' }}
      </button>
      <button
        v-else
        v-auth="'system:crawler-console:start'"
        type="button"
        class="cc-kit-btn cc-kit-btn--primary"
        :disabled="startBlocked"
        :title="startReason"
        @click="onStart()"
      >
        爬取肉类（牛→猪→禽）
      </button>

      <!-- 宏观双态：同一按钮切停止（E5：不设第二个按钮）；牧集在跑时禁用（现网语义） -->
      <button
        v-auth="'system:crawler-console:sync'"
        type="button"
        class="cc-kit-btn"
        :disabled="mooketRunning"
        :title="mooketRunning ? MACRO_BLOCKED_TIP : undefined"
        @click="handleToggleMacroSync()"
      >
        {{ macroRunning ? '停止宏观' : '爬取宏观' }}
      </button>
      <button
        v-auth="'system:crawler-console:auth'"
        type="button"
        class="cc-kit-btn"
        @click="openMooketLoginDialog()"
      >
        授权
      </button>
      <button
        v-auth="'system:crawler-console:edit'"
        type="button"
        class="cc-kit-btn"
        @click="emit('open-settings', 'core-price')"
      >
        采集项配置
      </button>
    </div>

    <MooketAuthCard
      :auth-status="mooketAuthStatus"
      :clearing="clearingMooketAuth"
      @open-login="openMooketLoginDialog()"
      @clear-auth="handleClearMooketAuth()"
    />

    <MooketLoginDialog
      :visible="mooketLoginDialogVisible"
      :qr-status="mooketQrcodeStatus"
      :opening-browser="openingBrowser"
      :generate-qr-error="generateQrError"
      @close="closeMooketLoginDialog($event)"
      @manual-login="handleManualLogin()"
      @open-qrcode="handleOpenBrowserQrcode()"
      @confirm-login="submitMooketLogin()"
    />
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleMooketPanel — 采集任务（market-price）域面板（源 CrawlerManager.vue 777 行瘦身）
   *
   * 全品类单按钮：启动时不传 product_category，后端按 牛→猪→禽 顺序串行爬取；
   * 运行中切「停止」出口，停止中禁用并提示「正在停止中，请稍候」。
   * 逻辑层守卫在 useMooketAuth.ts（B14~B16），tooltip 与拦截共用同一文案来源。
   * 状态消费 bridge.viewModel（SPEC §3.5 冲突①：重复拉取/wsMap 已删）。
   */
  import { computed, onActivated, onDeactivated, onMounted, onUnmounted, watch } from 'vue'
  import { useConsoleBridge } from './composables/useConsoleBridge'
  import { useMooketAuth } from './useMooketAuth'
  import { useMooketAuthFlow } from './useMooketAuthFlow'
  import MooketAuthCard from './MooketAuthCard.vue'
  import MooketLoginDialog from './components/MooketLoginDialog.vue'

  const emit = defineEmits<{
    (e: 'open-settings', domainKey: string, sub?: string | null): void
    (e: 'echo', text: string): void
  }>()

  /** B13 逐字 tooltip 文案（与逻辑层守卫共用语义，E5 双层防线） */
  const STOPPING_TIP = '正在停止中，请稍候'
  const MACRO_BLOCKED_TIP = '已有任务运行中，请先停止'

  const flow = useMooketAuthFlow()
  const mooket = useMooketAuth({
    onReloginRequired: (m) => flow.maybeOpenMooketReloginDialog(m),
    onIdleEdge: () => void flow.refreshMooketAuthStatus()
  })
  const {
    mooketRunning,
    mooketStopping,
    macroRunning,
    guardMessage,
    handleMooketStart,
    handleMooketStop,
    handleToggleMacroSync,
    refreshRuntime,
    syncFromTick
  } = mooket
  const {
    mooketAuthStatus,
    clearingMooketAuth,
    mooketLoginDialogVisible,
    mooketQrcodeStatus,
    openingBrowser,
    generateQrError,
    refreshMooketAuthStatus,
    handleClearMooketAuth,
    openMooketLoginDialog,
    closeMooketLoginDialog,
    handleOpenBrowserQrcode,
    handleManualLogin,
    submitMooketLogin,
    release
  } = flow

  const startReason = computed(() => guardMessage() ?? undefined)
  const startBlocked = computed(() => guardMessage() !== null)

  const bridge = useConsoleBridge()

  // 唯一调度节拍：mooket 源运行态驱动互斥三态（原 WS/refreshAll 语义的合并替代）
  watch(
    () => bridge?.tickSeq.value ?? 0,
    () => {
      const source = bridge?.viewModel.value.sources.find((s) => s.nativeKey === 'mooket')
      syncFromTick(source?.state === 'running' || source?.state === 'starting')
    }
  )

  async function onStart(): Promise<void> {
    const ok = await handleMooketStart()
    if (ok) emit('echo', '牧集肉类顺序采集已启动（牛→猪→禽）')
  }

  async function onStop(): Promise<void> {
    await handleMooketStop()
    emit('echo', '已发送牧集停止信号')
  }

  function activate(): void {
    void refreshRuntime()
    void refreshMooketAuthStatus()
  }

  onMounted(activate)
  onActivated(activate)
  onDeactivated(releaseAll)
  onUnmounted(releaseAll)

  function releaseAll(): void {
    release()
  }
</script>

<style lang="scss" src="./styles/console-panel-kit.scss"></style>
<style scoped lang="scss" src="./console-mooket.scss"></style>

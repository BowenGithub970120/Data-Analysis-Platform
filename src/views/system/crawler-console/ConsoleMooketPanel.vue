<template>
  <div class="cc-mooket">
    <div class="cc-mooket__actions">
      <!-- 牛：双态（运行且本分类在跑 → 停止；否则 → 爬取牛肉，文案不变） -->
      <button
        v-if="cowStopVisible"
        v-auth="'system:crawler-console:stop'"
        type="button"
        class="cc-mooket__btn cc-mooket__btn--stop"
        :disabled="mooketStopping"
        :title="mooketStopping ? STOPPING_TIP : undefined"
        @click="handleMooketStop()"
      >
        {{ mooketStopping ? '停止中…' : '停止' }}
      </button>
      <button
        v-else
        v-auth="'system:crawler-console:start'"
        type="button"
        class="cc-mooket__btn cc-mooket__btn--start"
        :disabled="cowBlocked"
        :title="cowReason"
        @click="handleMooketStart('牛')"
      >
        爬取牛肉
      </button>

      <!-- 猪：与牛互斥（B13：另一分类在跑 → disabled + tooltip 逐字） -->
      <button
        v-if="pigStopVisible"
        v-auth="'system:crawler-console:stop'"
        type="button"
        class="cc-mooket__btn cc-mooket__btn--stop"
        :disabled="mooketStopping"
        :title="mooketStopping ? STOPPING_TIP : undefined"
        @click="handleMooketStop()"
      >
        {{ mooketStopping ? '停止中…' : '停止' }}
      </button>
      <button
        v-else
        v-auth="'system:crawler-console:start'"
        type="button"
        class="cc-mooket__btn cc-mooket__btn--start"
        :disabled="pigBlocked"
        :title="pigReason"
        @click="handleMooketStart('猪')"
      >
        爬取猪肉
      </button>

      <!-- 全品类（'all'）在跑时无牛/猪停止出口 → 兜底停止，杜绝「停不掉」 -->
      <button
        v-if="genericStopVisible"
        v-auth="'system:crawler-console:stop'"
        type="button"
        class="cc-mooket__btn cc-mooket__btn--stop"
        :disabled="mooketStopping"
        :title="mooketStopping ? STOPPING_TIP : undefined"
        @click="handleMooketStop()"
      >
        停止爬取
      </button>

      <!-- 宏观双态：同一按钮切停止（E5：不设第二个按钮）；牧集在跑时禁用（现网语义） -->
      <button
        v-auth="'system:crawler-console:sync'"
        type="button"
        class="cc-mooket__btn"
        :disabled="mooketRunning"
        :title="mooketRunning ? MACRO_BLOCKED_TIP : undefined"
        @click="handleToggleMacroSync()"
      >
        {{ macroRunning ? '停止宏观' : '爬取宏观' }}
      </button>
      <button
        v-auth="'system:crawler-console:auth'"
        type="button"
        class="cc-mooket__btn"
        @click="openMooketLoginDialog()"
      >
        授权
      </button>
      <button
        v-auth="'system:crawler-console:edit'"
        type="button"
        class="cc-mooket__btn"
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
   * 缺陷① UI 层（B13）：另一分类在跑 → 按钮 disabled + tooltip 逐字「已有{牛/猪}任务运行中，请先停止」；
   * 停止中 → 牛/猪均禁用 + tooltip「正在停止中，请稍候」；文案不变。
   * 逻辑层守卫在 useMooketAuth.ts（B14~B16），tooltip 与拦截共用同一文案来源。
   * 状态消费 bridge.viewModel（SPEC §3.5 冲突①：重复拉取/wsMap 已删）。
   */
  import { computed, onActivated, onDeactivated, onMounted, onUnmounted, watch } from 'vue'
  import { useConsoleBridge } from './composables/useConsoleBridge'
  import { useMooketAuth } from './useMooketAuth'
  import { useMooketAuthFlow } from './useMooketAuthFlow'
  import MooketAuthCard from './MooketAuthCard.vue'
  import MooketLoginDialog from './components/MooketLoginDialog.vue'

  const emit = defineEmits<{ (e: 'open-settings', domainKey: string, sub?: string | null): void }>()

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
    mooketRunningCategory,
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

  const cowMsg = computed(() => guardMessage('牛'))
  const pigMsg = computed(() => guardMessage('猪'))
  const cowBlocked = computed(() => cowMsg.value !== null)
  const pigBlocked = computed(() => pigMsg.value !== null)
  const cowReason = computed(() => cowMsg.value ?? undefined)
  const pigReason = computed(() => pigMsg.value ?? undefined)
  const cowStopVisible = computed(() => mooketRunning.value && mooketRunningCategory.value === '牛')
  const pigStopVisible = computed(() => mooketRunning.value && mooketRunningCategory.value === '猪')
  const genericStopVisible = computed(
    () => mooketRunning.value && !cowStopVisible.value && !pigStopVisible.value
  )

  const bridge = useConsoleBridge()

  // 唯一调度节拍：mooket 源运行态驱动互斥三态（原 WS/refreshAll 语义的合并替代）
  watch(
    () => bridge?.tickSeq.value ?? 0,
    () => {
      const source = bridge?.viewModel.value.sources.find((s) => s.nativeKey === 'mooket')
      syncFromTick(source?.state === 'running' || source?.state === 'starting')
    }
  )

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

<style scoped lang="scss" src="./console-mooket.scss"></style>

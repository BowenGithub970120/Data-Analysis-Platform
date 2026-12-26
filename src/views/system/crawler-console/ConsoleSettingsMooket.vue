<template>
  <div class="cc-settings-mooket">
    <div class="cc-settings__row">
      <ElTag
        size="small"
        :type="flow.mooketAuthStatus.value.has_auth ? 'success' : 'warning'"
        effect="light"
      >
        {{ flow.mooketAuthStatus.value.has_auth ? '已授权' : '待授权' }}
      </ElTag>
      <ElPopconfirm
        title="确认清除牧集授权数据？清除后需重新扫码或短信登录"
        confirm-button-text="确认清除"
        cancel-button-text="取消"
        @confirm="flow.handleClearMooketAuth()"
      >
        <template #reference>
          <ElButton size="small" type="danger" plain :loading="flow.clearingMooketAuth.value">
            清除授权
          </ElButton>
        </template>
      </ElPopconfirm>
    </div>

    <!-- 授权操作三块：短信验证码登录 / 扫码登录 / 确认登录（能力在 useMooketAuthFlow） -->
    <MooketLoginDialog
      embedded
      :visible="true"
      :qr-status="flow.mooketQrcodeStatus.value"
      :opening-browser="flow.openingBrowser.value"
      :generate-qr-error="flow.generateQrError.value"
      @manual-login="flow.handleManualLogin()"
      @open-qrcode="flow.handleOpenBrowserQrcode()"
      @confirm-login="flow.submitMooketLogin()"
    />
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleSettingsMooket — mooket-auth 域（牧集授权状态卡片）
   *
   * 能力全部在 useMooketAuthFlow.ts（批次 3）：状态 / 生成二维码 / 短信登录 /
   * 确认登录 / 清除授权（二次确认）。本组件只做表单呈现；授权即时生效，无草稿。
   */
  import { onUnmounted } from 'vue'
  import { useMooketAuthFlow } from './useMooketAuthFlow'
  import MooketLoginDialog from './components/MooketLoginDialog.vue'

  const flow = useMooketAuthFlow()

  async function loadDomain(): Promise<void> {
    await flow.refreshMooketAuthStatus()
  }

  /** 授权动作即时生效，无草稿可保存 */
  async function saveDomain(): Promise<void> {
    await Promise.resolve()
  }

  onUnmounted(() => flow.release())

  defineExpose({ loadDomain, saveDomain })
</script>

<style scoped lang="scss" src="./styles/console-settings.scss"></style>

<style scoped lang="scss">
  .cc-settings-mooket {
    display: flex;
    flex-direction: column;
    gap: 12px;
    min-width: 0;
  }

  :focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  @media (prefers-reduced-motion: reduce) {
    .cc-settings-mooket * {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>

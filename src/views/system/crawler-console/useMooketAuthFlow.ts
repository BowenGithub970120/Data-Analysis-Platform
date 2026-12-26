/**
 * useMooketAuthFlow — 牧集认证流（SPEC §3.5 能力保留清单 / UX-SPEC §3.4 落点）
 *
 * 从 CrawlerManager.vue 抽出的认证专属能力：扫码轮询、浏览器扫码登录、短信登录、
 * 确认登录、清除认证、免登录自动弹窗。互斥三态与启动守卫在 useMooketAuth.ts，
 * 两个 composable 由 ConsoleMooketPanel 组合使用。
 */
import { ref } from 'vue'
import { ElMessage } from '@/utils/element'
import {
  confirmMooketQrcodeLogin,
  deleteMooketAuth,
  getMooketAuthStatus,
  getMooketQrcodeStatus,
  startMooketManualLogin,
  startMooketQrcodeLogin,
  type MooketAuthStatus,
  type MooketQrcodeStatus
} from '@/api/system/crawler-manage'

function errMsg(e: unknown, fallback = '操作失败'): string {
  if (e instanceof Error) return e.message
  if (e && typeof e === 'object') {
    const detail = (e as { response?: { data?: { detail?: string } } }).response?.data?.detail
    if (typeof detail === 'string') return detail
    const message = (e as { message?: unknown }).message
    if (typeof message === 'string') return message
  }
  return fallback
}

export function useMooketAuthFlow() {
  const mooketAuthStatus = ref<MooketAuthStatus>({
    has_auth: false,
    captured_at: null,
    has_local_storage: false,
    has_cookies: false
  })
  const clearingMooketAuth = ref(false)
  const mooketLoginDialogVisible = ref(false)
  const mooketLoginDismissed = ref(false)
  const mooketQrcodeStatus = ref<MooketQrcodeStatus>({ running: false, status: null, message: '' })
  const openingBrowser = ref(false)
  const generateQrError = ref('')
  let qrcodePollTimer: ReturnType<typeof setInterval> | null = null

  function startMooketQrcodePoll(): void {
    stopMooketQrcodePoll()
    qrcodePollTimer = setInterval(async () => {
      try {
        const res = await getMooketQrcodeStatus()
        mooketQrcodeStatus.value = res
        if (res.status === 'completed' || res.status === 'timeout' || res.status === 'error') {
          stopMooketQrcodePoll()
        }
      } catch {
        // 静默失败
      }
    }, 2000)
  }

  function stopMooketQrcodePoll(): void {
    if (qrcodePollTimer) {
      clearInterval(qrcodePollTimer)
      qrcodePollTimer = null
    }
  }

  async function refreshMooketAuthStatus(): Promise<void> {
    try {
      mooketAuthStatus.value = await getMooketAuthStatus()
    } catch {
      // 静默失败，不影响主流程
    }
  }

  async function handleClearMooketAuth(): Promise<void> {
    clearingMooketAuth.value = true
    try {
      await deleteMooketAuth()
      mooketAuthStatus.value = {
        has_auth: false,
        captured_at: null,
        has_local_storage: false,
        has_cookies: false
      }
      ElMessage.success('牧集认证数据已清除，下次爬取需重新登录')
    } catch (e) {
      ElMessage.error(errMsg(e, '清除失败'))
    } finally {
      clearingMooketAuth.value = false
    }
  }

  function openMooketLoginDialog(): void {
    mooketLoginDismissed.value = false
    mooketQrcodeStatus.value = { running: false, status: null, message: '' }
    generateQrError.value = ''
    stopMooketQrcodePoll()
    mooketLoginDialogVisible.value = true
  }

  function closeMooketLoginDialog(dismissAutoPrompt = false): void {
    stopMooketQrcodePoll()
    mooketLoginDialogVisible.value = false
    if (dismissAutoPrompt) mooketLoginDismissed.value = true
  }

  async function handleOpenBrowserQrcode(): Promise<void> {
    openingBrowser.value = true
    mooketQrcodeStatus.value = { running: true, status: 'running', message: '正在启动浏览器...' }
    try {
      const res = await startMooketQrcodeLogin()
      mooketQrcodeStatus.value = { running: true, status: 'running', message: res.message }
      startMooketQrcodePoll()
      ElMessage.success('已在浏览器中打开牧集登录页面，请用牧集APP扫码，登录后会自动保存')
    } catch (e) {
      const msg = errMsg(e, '启动扫码登录失败')
      mooketQrcodeStatus.value = { running: false, status: 'error', message: msg }
      ElMessage.error(msg)
    } finally {
      openingBrowser.value = false
    }
  }

  async function handleManualLogin(): Promise<void> {
    openingBrowser.value = true
    mooketQrcodeStatus.value = { running: true, status: 'running', message: '正在启动浏览器...' }
    try {
      const res = await startMooketManualLogin()
      mooketQrcodeStatus.value = { running: true, status: 'running', message: res.message }
      startMooketQrcodePoll()
      ElMessage.success('已在浏览器中打开牧集登录页面，请在浏览器中输入手机号和验证码完成登录')
    } catch (e) {
      const msg = errMsg(e, '启动登录失败')
      mooketQrcodeStatus.value = { running: false, status: 'error', message: msg }
      ElMessage.error(msg)
    } finally {
      openingBrowser.value = false
    }
  }

  async function submitMooketLogin(): Promise<void> {
    try {
      await confirmMooketQrcodeLogin()
      closeMooketLoginDialog()
      ElMessage.success('牧集扫码登录成功')
      await refreshMooketAuthStatus()
    } catch (e) {
      ElMessage.error(errMsg(e, '确认失败，请重试'))
    }
  }

  /** 免登录自动弹窗：relogin_required 且未在跑且用户未手动关过 */
  function maybeOpenMooketReloginDialog(mooket?: {
    running?: boolean
    last_result?: { relogin_required?: boolean } | null
  }): void {
    if (mooketAuthStatus.value.has_auth) return
    const reloginRequired = Boolean(mooket?.last_result?.relogin_required)
    if (reloginRequired && !mooket?.running && !mooketLoginDismissed.value) {
      mooketLoginDialogVisible.value = true
    }
  }

  function release(): void {
    stopMooketQrcodePoll()
  }

  return {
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
    maybeOpenMooketReloginDialog,
    release
  }
}

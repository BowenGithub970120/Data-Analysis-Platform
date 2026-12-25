<template>
  <div class="crawler-manager h-full">
    <div class="flex items-center justify-between mb-5">
      <div>
        <h3 class="text-sm font-semibold text-text-primary">市场价格爬虫管理</h3>
        <p class="text-xs text-text-muted mt-0.5"
          >肉交所 · 必孚 · 牧集 · 公众号 · 牛小号 价格数据</p
        >
      </div>
      <button
        class="text-xs text-text-muted hover:text-primary transition-colors px-2 py-1 rounded"
        @click="refreshAll"
      >
        ↻ 刷新
      </button>
    </div>

    <div class="space-y-4">
      <CrawlerCard
        name="roujiaosuo"
        emoji="🥩"
        label="肉交所爬虫"
        subtitle="roujiaosuo.com/sell"
        :status="status.roujiaosuo"
        :stats="stats.roujiaosuo"
        :logs="logs.roujiaosuo"
        @start="() => handleStart('roujiaosuo')"
        @stop="() => handleStop('roujiaosuo')"
        @open-config="openConfig"
      />

      <CrawlerCard
        name="beeftochina"
        emoji="🐄"
        label="必孚爬虫"
        subtitle="beeftochina.com.cn"
        :status="status.beeftochina"
        :stats="stats.beeftochina"
        :logs="logs.beeftochina"
        @start="() => handleStart('beeftochina')"
        @stop="() => handleStop('beeftochina')"
        @open-config="openConfig"
      />

      <!-- 牧集 -->
      <MooketCrawlerCard
        :status="status"
        :stats="stats"
        :logs="logs"
        :mooket-running-category="mooketRunningCategory"
        :mooket-stopping="mooketStopping"
        :mooket-auth-status="mooketAuthStatus"
        :clearing-mooket-auth="clearingMooketAuth"
        @start="handleStart"
        @stop="handleStop"
        @toggle-macro="handleToggleMacroSync"
        @open-login-dialog="openMooketLoginDialog"
        @open-config="openConfig"
        @clear-auth="handleClearMooketAuth"
      />

      <CrawlerCard
        name="wechat_price"
        emoji="📱"
        label="公众号价格爬虫"
        subtitle="微信公众号报价文章收集"
        :status="status.wechat_price"
        :stats="stats.wechat_price"
        :logs="logs.wechat_price"
        @start="() => handleStart('wechat_price')"
        @stop="() => handleStop('wechat_price')"
        @open-config="openConfig"
      />

      <CrawlerCard
        name="niuxiaohao"
        emoji="🐂"
        label="牛小号爬虫"
        subtitle="mini.cokuai.com · 牛肉报盘"
        :status="status.niuxiaohao"
        :stats="stats.niuxiaohao"
        :logs="logs.niuxiaohao"
        @start="() => handleStart('niuxiaohao')"
        @stop="() => handleStop('niuxiaohao')"
        @open-config="openConfig"
      />

      <MooketLoginDialog
        :visible="mooketLoginDialogVisible"
        :qr-status="mooketQrcodeStatus"
        :opening-browser="openingBrowser"
        :generate-qr-error="generateQrError"
        @close="closeMooketLoginDialog"
        @manual-login="handleManualLogin"
        @open-qrcode="handleOpenBrowserQrcode"
        @confirm-login="submitMooketLogin"
      />

      <CrawlerConfigPanel
        v-if="configVisible && localConfig"
        :name="configTarget"
        :config="localConfig!"
        @close="configVisible = false"
        @saved="onConfigSaved"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  // 审计#9批次2: 类型错误已修复
  import {
    ref,
    reactive,
    onMounted,
    onUnmounted,
    onActivated,
    onDeactivated,
    computed,
    watch
  } from 'vue'
  import { useConsoleBridge } from './composables/useConsoleBridge'
  import { ElMessage } from '@/utils/element'
  import { getAccessToken } from '@/services/auth/auth-service'
  import CrawlerCard from './components/CrawlerCard.vue'
  import MooketCrawlerCard from './components/MooketCrawlerCard.vue'
  import MooketLoginDialog from './components/MooketLoginDialog.vue'
  import CrawlerConfigPanel from './CrawlerConfig.vue'

  /** 从 catch 块的 unknown 异常中提取错误信息 */
  function errMsg(e: unknown, fallback = '操作失败'): string {
    if (e instanceof Error) return e.message
    if (e && typeof e === 'object') {
      const obj = e as Record<string, unknown>
      if (obj.response && typeof obj.response === 'object') {
        const resp = obj.response as Record<string, unknown>
        if (resp.data && typeof resp.data === 'object') {
          const data = resp.data as Record<string, unknown>
          if (typeof data.detail === 'string') return data.detail
        }
      }
      if (typeof obj.message === 'string') return obj.message
    }
    return fallback
  }
  function errResponse(e: unknown): { status?: number; data?: { detail?: string } } | null {
    if (e && typeof e === 'object') {
      const obj = e as Record<string, unknown>
      if (obj.response && typeof obj.response === 'object') {
        return obj.response as { status?: number; data?: { detail?: string } }
      }
    }
    return null
  }
  import {
    getAllCrawlerStatus,
    getAllCrawlerStats,
    getCrawlerLogs,
    startCrawler,
    stopCrawler,
    getCrawlerConfig,
    getMooketAuthStatus,
    deleteMooketAuth,
    type CrawlerStatus,
    type CrawlerStats,
    type CrawlerConfig as CrawlerConfigType,
    type CrawlerName,
    type MooketAuthStatus,
    type MooketQrcodeStatus,
    createLogWebSocket,
    confirmMooketQrcodeLogin,
    getMooketQrcodeStatus,
    captureMooketAuthAfterScan,
    startMooketManualLogin,
    startMooketQrcodeLogin
  } from '@/api/system/crawler-manage'

  defineOptions({ name: 'CrawlerManager' })

  const crawlerNames = [
    'roujiaosuo',
    'beeftochina',
    'mooket',
    'mooket_macro',
    'wechat_price',
    'niuxiaohao'
  ] as const

  // 爬虫名称映射
  const nameMap: Record<string, string> = {
    roujiaosuo: '肉交所',
    beeftochina: '必孚',
    mooket: '牧集',
    wechat_price: '公众号价格',
    niuxiaohao: '牛小号'
  }

  const status = reactive<Record<string, CrawlerStatus>>({
    roujiaosuo: { running: false, last_run: null, last_result: null },
    beeftochina: { running: false, last_run: null, last_result: null },
    mooket: { running: false, last_run: null, last_result: null },
    mooket_macro: { running: false, last_run: null, last_result: null },
    wechat_price: { running: false, last_run: null, last_result: null },
    niuxiaohao: { running: false, last_run: null, last_result: null }
  })

  const stats = reactive<Record<string, CrawlerStats>>({
    roujiaosuo: { total: 0, today: 0, last_update: null },
    beeftochina: { total: 0, today: 0, last_update: null },
    mooket: { total: 0, today: 0, last_update: null },
    mooket_macro: { total: 0, today: 0, last_update: null },
    wechat_price: { total: 0, today: 0, last_update: null },
    niuxiaohao: { total: 0, today: 0, last_update: null }
  })

  const logs = reactive<Record<string, string[]>>({
    roujiaosuo: [],
    beeftochina: [],
    mooket: [],
    mooket_macro: [],
    wechat_price: [],
    niuxiaohao: []
  })

  const configVisible = ref(false)
  const configTarget = ref<CrawlerName>('roujiaosuo')
  const localConfig = ref<CrawlerConfigType | null>(null)

  const mooketLoginDialogVisible = ref(false)
  const mooketLoginDismissed = ref(false)
  // 二维码相关状态（DOM 监听版）
  const generatingQrcode = ref(false)
  const generateQrError = ref('')

  // 牧集认证状态
  const mooketAuthStatus = ref<MooketAuthStatus>({
    has_auth: false,
    captured_at: null,
    has_local_storage: false,
    has_cookies: false
  })
  const clearingMooketAuth = ref(false)
  // 防止刷新后丢失当前牧集分类，运行中时根据最近一次启动分类恢复按钮文案
  const mooketRunningCategory = ref<string>('')
  // 启动请求已发出但后端状态尚未同步时的临时分类
  const mooketPendingCategory = ref<string>('')
  // 追踪停止中状态，防止停止时两个按钮同时可点击
  const mooketStopping = ref(false)
  // 扫码登录状态轮询
  let mooketQrcodePollTimer: ReturnType<typeof setInterval> | null = null
  const mooketQrcodeStatus = ref<MooketQrcodeStatus>({
    running: false,
    status: null,
    message: ''
  })

  function startMooketQrcodePoll() {
    stopMooketQrcodePoll()
    mooketQrcodePollTimer = setInterval(async () => {
      try {
        const res = await getMooketQrcodeStatus()
        mooketQrcodeStatus.value = res
        // 扫码完成或过期时停止轮询
        if (res.status === 'completed' || res.status === 'timeout' || res.status === 'error') {
          stopMooketQrcodePoll()
        }
      } catch (error: unknown) {
        console.error('[CrawlerManager->res] error:', error)
        // 静默失败
      }
    }, 2000)
  }

  function stopMooketQrcodePoll() {
    if (mooketQrcodePollTimer) {
      clearInterval(mooketQrcodePollTimer)
      mooketQrcodePollTimer = null
    }
  }

  async function refreshMooketAuthStatus() {
    try {
      const res = await getMooketAuthStatus()
      mooketAuthStatus.value = res
    } catch (error: unknown) {
      console.error('[CrawlerManager->res] error:', error)
      // 静默失败，不影响主流程
    }
  }

  async function handleClearMooketAuth() {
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

  const wsMap: Record<CrawlerName, WebSocket | null> = {
    roujiaosuo: null,
    beeftochina: null,
    mooket: null,
    mooket_macro: null,
    wechat_price: null,
    wechat_miniapp: null,
    niuxiaohao: null
  }
  const wsClosingMap: Record<CrawlerName, boolean> = {
    roujiaosuo: false,
    beeftochina: false,
    mooket: false,
    mooket_macro: false,
    wechat_price: false,
    wechat_miniapp: false,
    niuxiaohao: false
  }

  const _mooketCurrentCategory = computed(() => {
    if (mooketPendingCategory.value) return mooketPendingCategory.value
    if (status.mooket?.running) return mooketRunningCategory.value
    return ''
  })

  const _macroScheduleSummary = computed(() => {
    const macro = localConfig.value?.mooket_macro
    if (!macro) return '读取配置中...'
    const scheduleText = macro.schedule?.length ? macro.schedule.join(' / ') : '未设置时间'
    return `每日 ${scheduleText} · 关键词:${macro.keyword || '全部'} · 指标:${macro.limit} · 记录:${macro.page_size}`
  })

  function maybeOpenMooketReloginDialog() {
    if (mooketAuthStatus.value.has_auth) return // 已登录，不弹窗
    const reloginRequired = Boolean(status.mooket?.last_result?.relogin_required)
    if (reloginRequired && !status.mooket?.running && !mooketLoginDismissed.value) {
      mooketLoginDialogVisible.value = true
    }
  }

  function closeMooketLoginDialog(dismissAutoPrompt = false) {
    stopMooketQrcodePoll()
    mooketLoginDialogVisible.value = false
    if (dismissAutoPrompt) {
      mooketLoginDismissed.value = true
    }
  }

  function openMooketLoginDialog() {
    mooketLoginDismissed.value = false
    // 重置二维码状态
    mooketQrcodeStatus.value = { running: false, status: null, message: '' }
    generatingQrcode.value = false
    generateQrError.value = ''
    stopMooketQrcodePoll()
    mooketLoginDialogVisible.value = true
  }

  const openingBrowser = ref(false)
  async function handleOpenBrowserQrcode() {
    openingBrowser.value = true
    mooketQrcodeStatus.value = { running: true, status: 'running', message: '正在启动浏览器...' }
    try {
      const res = await startMooketQrcodeLogin()
      mooketQrcodeStatus.value = {
        running: true,
        status: 'running',
        message: res.message
      }
      // 启动状态轮询，监控 DOM 监听结果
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

  // 短信登录：打开浏览器让用户在界面内完成登录
  const openingBrowser2 = ref(false)
  async function handleManualLogin() {
    openingBrowser2.value = true
    mooketQrcodeStatus.value = { running: true, status: 'running', message: '正在启动浏览器...' }
    try {
      const res = await startMooketManualLogin()
      mooketQrcodeStatus.value = {
        running: true,
        status: 'running',
        message: res.message
      }
      // 启动状态轮询，监控登录状态
      startMooketQrcodePoll()
      ElMessage.success('已在浏览器中打开牧集登录页面，请在浏览器中输入手机号和验证码完成登录')
    } catch (e) {
      const msg = errMsg(e, '启动登录失败')
      mooketQrcodeStatus.value = { running: false, status: 'error', message: msg }
      ElMessage.error(msg)
    } finally {
      openingBrowser2.value = false
    }
  }

  // 扫码确认后，触发后端捕获认证数据
  const capturingAfterScan = ref(false)
  async function _handleCaptureAfterScan() {
    capturingAfterScan.value = true
    try {
      await captureMooketAuthAfterScan()
      ElMessage.success('已开始捕获认证数据，请稍候...')
      // 启动状态轮询
      startMooketQrcodePoll()
      // 30秒内持续检查是否成功（扫码+确认通常需要较长时间）
      let attempts = 0
      const maxAttempts = 30
      const checkInterval = setInterval(async () => {
        attempts++
        try {
          await confirmMooketQrcodeLogin()
          clearInterval(checkInterval)
          mooketLoginDismissed.value = false
          mooketLoginDialogVisible.value = false
          stopMooketQrcodePoll()
          ElMessage.success('牧集扫码登录成功')
          await refreshMooketAuthStatus()
        } catch (e) {
          // 显示真实后端错误（而非硬编码"捕获认证数据失败"）
          const msg = errMsg(e, '操作失败')
          if (attempts >= maxAttempts) {
            clearInterval(checkInterval)
            ElMessage.error(msg + '，请重新扫码')
          }
          // 400 "二维码已过期" 时立即终止轮询，提示用户重新获取二维码
          if (errResponse(e)?.status === 400) {
            clearInterval(checkInterval)
            ElMessage.error(msg)
          }
          // 其他等待中状态（waiting/scanned）继续轮询，不弹错误
        }
      }, 1000)
    } catch (e) {
      const msg = errMsg(e, '启动捕获失败')
      ElMessage.error(msg)
    } finally {
      capturingAfterScan.value = false
    }
  }

  async function withRetry<T>(fn: () => Promise<T>, retries = 2, baseDelayMs = 300): Promise<T> {
    let lastError: unknown
    for (let attempt = 0; attempt <= retries; attempt++) {
      try {
        return await fn()
      } catch (error) {
        lastError = error
        if (attempt === retries) break
        await new Promise((resolve) => setTimeout(resolve, baseDelayMs * (attempt + 1)))
      }
    }
    throw lastError
  }

  async function refreshAll() {
    try {
      const [statusRes, statsRes] = await withRetry(
        () => Promise.all([getAllCrawlerStatus(), getAllCrawlerStats()]),
        2,
        400
      )
      if (statusRes) {
        Object.assign(status, statusRes)
        if (statusRes.mooket?.running) {
          // 优先使用后端返回的 current_category，其次使用前端待启动的分类
          mooketRunningCategory.value =
            statusRes.mooket?.current_category ||
            mooketPendingCategory.value ||
            mooketRunningCategory.value ||
            '牛'
        } else {
          mooketRunningCategory.value = ''
          mooketPendingCategory.value = ''
          mooketStopping.value = false
        }
        maybeOpenMooketReloginDialog()
      }
      if (statsRes) Object.assign(stats, statsRes)
      if (!localConfig.value) {
        try {
          localConfig.value = await getCrawlerConfig()
        } catch {}
      }
    } catch (e) {
      console.error('刷新爬虫状态失败', e)
    }

    for (const name of crawlerNames) {
      try {
        const logRes = await getCrawlerLogs(name, 100)
        if (logRes) {
          logs[name] = logRes
          if (name === 'mooket' && logRes.some((line) => line.includes('需要重新登录'))) {
            if (!mooketLoginDismissed.value && !mooketAuthStatus.value.has_auth) {
              mooketLoginDialogVisible.value = true
            }
          }
        }
      } catch {}
    }
  }

  async function connectWs(name: CrawlerName) {
    if (wsMap[name]) return
    const token = (await getAccessToken()) ?? ''
    if (!token) {
      ElMessage.warning('未登录或会话已失效，无法建立日志连接')
      return
    }

    wsClosingMap[name] = false
    wsMap[name] = createLogWebSocket(
      name,
      token,
      (data) => {
        if (data.log) {
          logs[name].push(data.log)
          if (logs[name].length > 300) logs[name].splice(0, logs[name].length - 300)
          if (name === 'mooket' && data.log.includes('需要重新登录')) {
            if (!mooketLoginDismissed.value && !mooketAuthStatus.value.has_auth) {
              mooketLoginDialogVisible.value = true
            }
          }
        }
        if (data.status) {
          Object.assign(status[name], data.status)
          if (name === 'mooket') {
            if (data.status.running) {
              // 优先使用后端返回的 current_category，其次使用前端待启动的分类
              mooketRunningCategory.value =
                data.status.current_category ||
                mooketPendingCategory.value ||
                mooketRunningCategory.value ||
                '牛'
            } else {
              mooketRunningCategory.value = ''
              mooketPendingCategory.value = ''
              mooketStopping.value = false
            }
            maybeOpenMooketReloginDialog()
          }
          if (!data.status.running) {
            refreshAll()
            disconnectWs(name)
          }
        }
      },
      () => {
        wsMap[name] = null
      },
      () => {
        if (!wsClosingMap[name]) {
          console.warn(`[CrawlerManager] ${name} 日志连接失败`)
        }
      }
    )
  }

  function disconnectWs(name: CrawlerName) {
    const ws = wsMap[name]
    if (!ws) return
    wsClosingMap[name] = true
    if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
      ws.close()
    }
    wsMap[name] = null
  }

  async function handleStart(name: CrawlerName, productCategory?: string) {
    try {
      const params: {
        catid?: number[]
        start_date?: string
        end_date?: string
        phone?: string
        sms_code?: string
        product_category?: string
        accounts?: string[]
        keywords?: string[]
        max_records?: number
      } = {}
      if (name === 'roujiaosuo' && localConfig.value?.roujiaosuo.catid?.length) {
        params.catid = localConfig.value.roujiaosuo.catid
      }
      if (name === 'beeftochina') {
        const startDate = localConfig.value?.beeftochina?.start_date?.trim()
        const endDate = localConfig.value?.beeftochina?.end_date?.trim()
        if (startDate) params.start_date = startDate
        if (endDate) params.end_date = endDate
      }
      if (name === 'mooket' && productCategory) {
        params.product_category = productCategory
      }
      if (name === 'wechat_price') {
        const wc = localConfig.value?.wechat_price
        if (wc?.accounts?.length) params.accounts = wc.accounts
        if (wc?.keywords?.length) params.keywords = wc.keywords
      }
      if (name === 'niuxiaohao') {
        const nxh = localConfig.value?.niuxiaohao
        if (nxh?.max_records) params.max_records = nxh.max_records
        if (nxh?.start_date) params.start_date = nxh.start_date
        if (nxh?.end_date) params.end_date = nxh.end_date
      }
      // 前端互斥锁：记录当前实际启动的牧集分类，保证牛肉/猪肉按钮状态彼此独立
      if (name === 'mooket') {
        mooketPendingCategory.value = productCategory || 'all'
        mooketRunningCategory.value = productCategory || 'all'
        mooketStopping.value = false
      }

      await startCrawler(name, params)
      if (name === 'mooket') {
        mooketLoginDismissed.value = false
      }
      ElMessage.success(`${nameMap[name]}爬虫已启动，等待状态确认…`)
      void connectWs(name)
      // 不乐观设置 running=true，等待 WebSocket/refreshAll 确认状态
      setTimeout(refreshAll, 1500)
    } catch (e) {
      if (name === 'mooket') {
        mooketPendingCategory.value = ''
        mooketRunningCategory.value = ''
      }
      const msg = errMsg(e, '启动失败')
      if (name === 'mooket' && msg.includes('MOOKET_RELOGIN_REQUIRED')) {
        if (!mooketAuthStatus.value.has_auth) {
          mooketLoginDismissed.value = false
          mooketLoginDialogVisible.value = true
        }
        return
      }
      ElMessage.error(msg)
    }
  }

  // 确认扫码登录
  async function submitMooketLogin() {
    try {
      await confirmMooketQrcodeLogin()
      mooketLoginDismissed.value = false
      mooketLoginDialogVisible.value = false
      stopMooketQrcodePoll()
      ElMessage.success('牧集扫码登录成功')
      await refreshMooketAuthStatus()
    } catch (e) {
      let msg = errMsg(e, '确认失败，请重试')
      ElMessage.error(msg)
    }
  }

  async function handleToggleMacroSync() {
    try {
      if (status.mooket_macro?.running) {
        await handleStop('mooket_macro')
        return
      }
      const macroConfig = localConfig.value?.mooket_macro
      await startCrawler('mooket_macro', {
        keyword: macroConfig?.keyword || '',
        limit: macroConfig?.limit ?? 0,
        page_size: macroConfig?.page_size ?? 20,
        category: [1, 2, 3, 4, 5, 6, 7, 8]
      })
      ElMessage.success('牧集宏观数据同步任务已启动')
      status.mooket_macro.running = true
      // 与 handleStart 一致：建立 WebSocket 实时日志推送
      void connectWs('mooket_macro')
      setTimeout(refreshAll, 1500)
    } catch (e) {
      // 401 表示牧集未登录，弹出登录对话框
      if (errResponse(e)?.status === 401) {
        if (!mooketAuthStatus.value.has_auth) {
          mooketLoginDismissed.value = false
          mooketLoginDialogVisible.value = true
        }
        return
      }
      ElMessage.error(errMsg(e, '启动宏观同步失败'))
    }
  }

  async function handleStop(name: CrawlerName) {
    if (name === 'mooket') {
      mooketStopping.value = true
    }
    try {
      await stopCrawler(name)
      ElMessage.success('停止信号已发送')
    } catch (e) {
      if (name === 'mooket') {
        mooketStopping.value = false
      }
      ElMessage.error(errResponse(e)?.data?.detail || '停止失败')
    }
  }

  async function openConfig(name: string) {
    try {
      const res = await getCrawlerConfig()
      localConfig.value = res
      configTarget.value = name as CrawlerName
      configVisible.value = true
    } catch (error: unknown) {
      console.error('[CrawlerManager->res] error:', error)
      ElMessage.error('加载配置失败')
    }
  }

  function onConfigSaved(config: CrawlerConfigType) {
    localConfig.value = config
    configVisible.value = false
    ElMessage.success('配置已保存')
    refreshAll()
    // 公众号价格爬虫：保存后自动触发爬取
    if (configTarget.value === 'wechat_price' && config.wechat_price?.enabled) {
      setTimeout(() => handleStart('wechat_price'), 500)
    }
  }

  // B4：移除 5s 业务轮询，消费页面唯一调度器的 tickSeq / viewModel
  const bridge = useConsoleBridge()
  watch(
    () => bridge?.tickSeq.value ?? 0,
    () => {
      if (!bridge) return
      for (const source of bridge.viewModel.value.sources) {
        const name = source.nativeKey
        if (!status[name]) continue
        status[name].running = source.state === 'running' || source.state === 'starting'
        status[name].state = source.state
        status[name].start_error = source.errorReason ?? undefined
        status[name].message = source.errorReason ?? undefined
      }
      maybeOpenMooketReloginDialog()
      for (const name of crawlerNames) {
        if (status[name]?.running && !wsMap[name]) void connectWs(name)
      }
    }
  )

  function release(): void {
    stopMooketQrcodePoll()
    for (const name of crawlerNames) disconnectWs(name)
  }

  onMounted(() => {
    refreshAll()
    refreshMooketAuthStatus()
  })

  onActivated(() => {
    refreshAll()
    refreshMooketAuthStatus()
  })

  onDeactivated(() => release())
  onUnmounted(() => release())
</script>

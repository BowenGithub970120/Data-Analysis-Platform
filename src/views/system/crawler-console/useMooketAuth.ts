/**
 * useMooketAuth — 牧集互斥三态 + 启动守卫 + 宏观双态（SPEC §3.8 缺陷① / UX-SPEC B14~B16 / E5）
 *
 * 从 CrawlerManager.vue 抽出的牧集独有能力；认证/扫码/登录弹窗在 useMooketAuthFlow.ts。
 * - 互斥三态 mooketPendingCategory / mooketRunningCategory / mooketStopping（三态一起迁，语义不改）
 * - handleStart 入口守卫（缺陷①逻辑层）：拦截即 return，**不发出 startCrawler**
 *   · B14 另一分类（含全品类 'all'）在跑 → 「已有{牛肉/猪肉/禽肉}任务运行中，请先停止」
 *   · B15 停止中 → 「正在停止中，请稍候」（牛/猪/禽均拦）
 *   · B16 cat 缺省按 'all' 处理，与牛/猪/禽互斥（'all' 同样覆盖 mooketRunningCategory）
 *   · 同分类重复启动同样拦（双态 UI 已切「停止」，此处兜底防双发）
 * - product_category 注入语义保留（CrawlerManager.vue:609-611）：仅显式传 牛/猪/禽 时注入
 * - 宏观：同一入口双态（运行时同按钮切停止），不设第二个按钮
 *
 * 原 CrawlerManager 的重复拉取（refreshAll 全量 status/stats/logs）与自建 wsMap/connectWs
 * 按 SPEC §3.5 冲突① 删除：状态消费 bridge.viewModel（组件层），日志走 useConsoleLogStream；
 * 仅保留一次 mooket 运行态同步（getAllCrawlerStatus），用于 current_category 恢复与
 * relogin_required 弹窗（聚合视图模型不含该字段，为行为保留所需的最小拉取）。
 */
import { ref } from 'vue'
import { ElMessage } from '@/utils/element'
import {
  getAllCrawlerStatus,
  getCrawlerConfig,
  startCrawler,
  stopCrawler
} from '@/api/system/crawler-manage'

export type MooketCategory = '牛' | '猪' | '禽'

/** 拦截提示里的分类可读名：'all' 不会出现在按钮上，读作「全品类」 */
export const MOOKET_CATEGORY_LABEL: Record<string, string> = {
  牛: '牛肉',
  猪: '猪肉',
  禽: '禽肉',
  all: '全品类'
}

/**
 * 启动守卫（纯函数，B14~B16 单测直接断言）：返回拦截提示文案；null = 允许启动。
 * UI 层（ConsoleMooketPanel tooltip）与逻辑层（handleMooketStart）共用本函数，
 * 保证「按钮上写的」与「拦截时说的」逐字一致。
 */
export function mooketStartGuard(
  runningCategory: string,
  stopping: boolean,
  _cat?: MooketCategory
): string | null {
  if (stopping) return '正在停止中，请稍候'
  if (runningCategory) {
    const label = MOOKET_CATEGORY_LABEL[runningCategory] ?? runningCategory
    return `已有${label}任务运行中，请先停止`
  }
  return null
}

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

function errStatus(e: unknown): number | undefined {
  const status = (e as { response?: { status?: number } }).response?.status
  return typeof status === 'number' ? status : undefined
}

export function useMooketAuth(
  options: {
    onReloginRequired?: (
      mooket: { running?: boolean; last_result?: { relogin_required?: boolean } | null } | undefined
    ) => void
    onIdleEdge?: () => void
  } = {}
) {
  // ── 互斥三态（E5：必须一起迁） ──
  const mooketPendingCategory = ref('')
  const mooketRunningCategory = ref('')
  const mooketStopping = ref(false)
  const mooketRunning = ref(false)
  const macroRunning = ref(false)
  let macroConfig: Awaited<ReturnType<typeof getCrawlerConfig>> | null = null

  /** UI 层 tooltip 与逻辑层共用的守卫文案（B13/B14 同源） */
  function guardMessage(cat?: MooketCategory): string | null {
    return mooketStartGuard(mooketRunningCategory.value, mooketStopping.value, cat)
  }

  async function handleMooketStart(cat?: MooketCategory): Promise<boolean> {
    // ── 缺陷① 逻辑层守卫（B14~B16）：拦截即 return，不发出 startCrawler ──
    const blocked = guardMessage(cat)
    if (blocked) {
      ElMessage.warning(blocked)
      return false
    }
    try {
      const params: { product_category?: string } = {}
      if (cat) params.product_category = cat
      mooketPendingCategory.value = cat || 'all'
      mooketRunningCategory.value = cat || 'all'
      mooketStopping.value = false
      await startCrawler('mooket', params)
      ElMessage.success('牧集爬虫已启动，等待状态确认…')
      setTimeout(() => void refreshRuntime(), 1500)
      return true
    } catch (e) {
      mooketPendingCategory.value = ''
      mooketRunningCategory.value = ''
      if (errMsg(e).includes('MOOKET_RELOGIN_REQUIRED') || errStatus(e) === 401) {
        options.onReloginRequired?.(undefined)
        return false
      }
      ElMessage.error(errMsg(e, '启动失败'))
      return false
    }
  }

  async function handleMooketStop(): Promise<void> {
    mooketStopping.value = true
    try {
      await stopCrawler('mooket')
      ElMessage.success('停止信号已发送')
    } catch (e) {
      mooketStopping.value = false
      ElMessage.error(errMsg(e, '停止失败'))
    }
  }

  /** 宏观双态：运行时同一按钮切停止；牧集在跑时禁用（现网语义，文案不变） */
  async function handleToggleMacroSync(): Promise<void> {
    try {
      if (macroRunning.value) {
        await stopCrawler('mooket_macro')
        ElMessage.success('停止信号已发送')
        macroRunning.value = false
        return
      }
      if (!macroConfig) {
        try {
          macroConfig = await getCrawlerConfig()
        } catch {
          macroConfig = null
        }
      }
      const macro = macroConfig?.mooket_macro
      await startCrawler('mooket_macro', {
        keyword: macro?.keyword || '',
        limit: macro?.limit ?? 0,
        page_size: macro?.page_size ?? 20,
        category: [1, 2, 3, 4, 5, 6, 7, 8]
      })
      ElMessage.success('牧集宏观数据同步任务已启动')
      macroRunning.value = true
      setTimeout(() => void refreshRuntime(), 1500)
    } catch (e) {
      if (errStatus(e) === 401) {
        options.onReloginRequired?.(undefined)
        return
      }
      ElMessage.error(errMsg(e, '启动宏观同步失败'))
    }
  }

  /** 运行态同步：恢复 current_category、清三态、免登录弹窗（原 refreshAll/WS 回调语义的合并） */
  async function refreshRuntime(): Promise<void> {
    try {
      const res = await getAllCrawlerStatus()
      if (!res) return
      const mooket = res.mooket
      macroRunning.value = Boolean(res.mooket_macro?.running)
      if (mooket?.running) {
        mooketRunning.value = true
        mooketRunningCategory.value =
          mooket.current_category ||
          mooketPendingCategory.value ||
          mooketRunningCategory.value ||
          '牛'
      } else {
        mooketRunning.value = false
        mooketPendingCategory.value = ''
        mooketRunningCategory.value = ''
        mooketStopping.value = false
      }
      options.onReloginRequired?.(mooket)
    } catch (e) {
      console.error('[useMooketAuth] runtime sync failed:', e)
    }
  }

  /** bridge tick 联动：运行→空闲沿清三态；运行中丢分类时恢复 */
  function syncFromTick(sourceRunning: boolean): void {
    if (!sourceRunning) {
      if (mooketRunning.value) {
        mooketRunning.value = false
        mooketPendingCategory.value = ''
        mooketRunningCategory.value = ''
        mooketStopping.value = false
        options.onIdleEdge?.()
      }
      return
    }
    mooketRunning.value = true
    if (!mooketRunningCategory.value) void refreshRuntime()
  }

  return {
    mooketPendingCategory,
    mooketRunningCategory,
    mooketStopping,
    mooketRunning,
    macroRunning,
    guardMessage,
    handleMooketStart,
    handleMooketStop,
    handleToggleMacroSync,
    refreshRuntime,
    syncFromTick
  }
}

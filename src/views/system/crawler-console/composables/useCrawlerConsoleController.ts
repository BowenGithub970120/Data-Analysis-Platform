/**
 * useCrawlerConsoleController — 爬虫控制台全页唯一调度器
 *
 * 职责：
 * - 5s 单次 tick：Promise.allSettled 扇出复用 getAggregateCrawlerStats()（内部已 Promise.all 3 请求，
 *   禁止二次调 /status、/stats）+ CG / 小程序 / 健康接口 + CONSOLE_DOMAINS[i].discover()
 * - visibilitychange 门控、in-flight 锁、AbortController、连续 3 次失败熔断
 * - 手动刷新节流 ≥3s；keepAlive 下 onDeactivated -> dispose()，onActivated -> refresh()
 * - diff 24h「新增 N」徽标（首次发现不弹 Toast）并产出 ConsoleRegistryViewModel
 */

import { onActivated, onDeactivated, onMounted, onUnmounted, ref, shallowRef } from 'vue'
import {
  getAggregateCrawlerStats,
  getCrawlerStatus,
  getMooketAuthStatus,
  type AggregateCrawlerStats,
  type CrawlerStatus,
  type MooketAuthStatus
} from '@/api/system/crawler-manage'
import { useCrawlerStore } from '@/store/modules/industry-news'
import {
  fetchCGDDDSources,
  fetchShippingSources,
  fetchSourcesHealth,
  type CGDDDAllStatus,
  type SourcesHealthData
} from '@/api/system/cattle-global-ddd'
import {
  getAllMiniProgramStatus,
  getRegisteredMiniPrograms,
  type MiniProgramCrawlerStatus,
  type MiniProgramInfo
} from '@/api/system/crawler-miniapp'
import { CONSOLE_DOMAINS, buildRegistryViewModel } from './console-domain-catalog'
import type {
  ConsoleDiscoveryContext,
  ConsoleRawSource,
  ConsoleRegistryViewModel,
  ConsoleSourceRow
} from './console-source-registry'

/** 全页唯一 5s 调度间隔 */
export const CRAWLER_POLL_INTERVAL_MS = 5000
const MANUAL_REFRESH_THROTTLE_MS = 3000
const CIRCUIT_BREAKER_THRESHOLD = 3
const NEW_BADGE_TTL_MS = 24 * 60 * 60 * 1000
const SEEN_STORAGE_KEY = 'crawler-console:seen-sources'

type Settled<T> = PromiseSettledResult<T>

interface SeenRecord {
  [nativeKey: string]: number
}

function errMsg(error: unknown): string {
  if (error instanceof Error) return error.message || '请求失败'
  if (typeof error === 'string') return error
  if (error && typeof error === 'object') {
    const record = error as Record<string, unknown>
    const msg = record.msg ?? record.message ?? record.detail
    if (typeof msg === 'string') return msg
  }
  return '请求失败，请稍后重试'
}

function valueOf<T>(result: Settled<T> | undefined): T | null {
  return result?.status === 'fulfilled' ? result.value : null
}

function reasonOf(result: Settled<unknown> | undefined): unknown {
  return result?.status === 'rejected' ? result.reason : undefined
}

function loadSeen(): SeenRecord {
  try {
    const raw = sessionStorage.getItem(SEEN_STORAGE_KEY)
    if (!raw) return {}
    const parsed: unknown = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return {}
    return parsed as SeenRecord
  } catch {
    return {}
  }
}

function saveSeen(record: SeenRecord): void {
  try {
    sessionStorage.setItem(SEEN_STORAGE_KEY, JSON.stringify(record))
  } catch {
    // 隐私模式下 sessionStorage 不可用，仅内存保留
  }
}

/** 将后端不统一响应归一化为端点错误文案 */
function endpointError(error: unknown, fallback: string): string {
  const msg = errMsg(error)
  return msg === '请求失败，请稍后重试' ? fallback : msg
}

export function useCrawlerConsoleController() {
  const viewModel = shallowRef<ConsoleRegistryViewModel>(
    buildRegistryViewModel([], { previousKeys: new Set<string>() })
  )
  const loading = ref(true)
  /** 首次成功响应前为 false，驱动「—」+「连接中…」而非填 0 */
  const connected = ref(false)
  const syncing = ref(false)
  const circuitBroken = ref(false)
  const circuitReason = ref('')
  const lastUpdated = ref<string | null>(null)
  const activeTab = ref('market-price')
  const categoryFilter = ref<string | null>(null)
  const newSourceKeys = ref<string[]>([])
  const acknowledgedKeys = ref<Set<string>>(new Set())
  /** 每次成功刷新递增，供各面板复用唯一调度节拍（禁止自启业务轮询） */
  const tickSeq = ref(0)

  let timer: ReturnType<typeof setInterval> | null = null
  let abortController: AbortController | null = null
  let consecutiveFailures = 0
  let lastManualRefreshAt = 0
  let suspended = false
  let disposed = false
  let previousKeys = new Set<string>()
  const seen: SeenRecord = loadSeen()

  function stopTimer(): void {
    if (timer !== null) {
      clearInterval(timer)
      timer = null
    }
  }

  function abortInFlight(): void {
    if (abortController) {
      abortController.abort()
      abortController = null
    }
  }

  function dispose(): void {
    disposed = true
    stopTimer()
    abortInFlight()
    syncing.value = false
  }

  function startTimer(): void {
    if (disposed || suspended || circuitBroken.value) return
    if (typeof document !== 'undefined' && document.visibilityState !== 'visible') return
    stopTimer()
    timer = setInterval(() => {
      void refresh(false)
    }, CRAWLER_POLL_INTERVAL_MS)
  }

  function tripCircuit(reason: string): void {
    consecutiveFailures += 1
    if (consecutiveFailures >= CIRCUIT_BREAKER_THRESHOLD) {
      circuitBroken.value = true
      circuitReason.value = reason
      stopTimer()
      abortInFlight()
      syncing.value = false
    }
  }

  /** 在现有 API 不支持 signal 入参时，于调度边界兑现 AbortController 取消语义 */
  async function awaitWithAbort<T>(promise: Promise<T>, signal: AbortSignal): Promise<T> {
    if (signal.aborted) throw new DOMException('Aborted', 'AbortError')
    return new Promise<T>((resolve, reject) => {
      const onAbort = () => reject(new DOMException('Aborted', 'AbortError'))
      signal.addEventListener('abort', onAbort, { once: true })
      promise.then(
        (value) => {
          signal.removeEventListener('abort', onAbort)
          resolve(value)
        },
        (error: unknown) => {
          signal.removeEventListener('abort', onAbort)
          reject(error)
        }
      )
    })
  }

  function isAbort(error: unknown): boolean {
    return error instanceof DOMException && error.name === 'AbortError'
  }

  async function refresh(manual = false): Promise<void> {
    if (disposed || suspended) return
    if (syncing.value) return
    if (manual) {
      const now = Date.now()
      if (now - lastManualRefreshAt < MANUAL_REFRESH_THROTTLE_MS) return
      lastManualRefreshAt = now
    }
    if (typeof document !== 'undefined' && document.visibilityState !== 'visible') return

    syncing.value = true
    abortController = new AbortController()
    const signal = abortController.signal

    try {
      // 单次扇出：复用 getAggregateCrawlerStats()，禁止二次调 /status、/stats
      // mooket 状态与授权仅取单源端点（D6 WARN_AUTH 判定），不重复聚合接口
      const [
        aggregateResult,
        cgResult,
        shippingResult,
        healthResult,
        mpListResult,
        mpStatusResult,
        mooketAuthResult,
        mooketStatusResult
      ] = await Promise.allSettled([
        awaitWithAbort(getAggregateCrawlerStats(), signal),
        awaitWithAbort(fetchCGDDDSources(), signal),
        awaitWithAbort(fetchShippingSources(), signal),
        awaitWithAbort(fetchSourcesHealth(), signal),
        awaitWithAbort(getRegisteredMiniPrograms(), signal),
        awaitWithAbort(getAllMiniProgramStatus(), signal),
        awaitWithAbort(getMooketAuthStatus(), signal),
        awaitWithAbort(getCrawlerStatus('mooket'), signal)
      ])

      if (signal.aborted) return

      const aggregate = valueOf<AggregateCrawlerStats>(aggregateResult)
      const criticalError = reasonOf(aggregateResult)
      if (!aggregate || criticalError !== undefined) {
        const reason = endpointError(criticalError, '聚合统计获取失败')
        tripCircuit(reason)
        return
      }

      const ctx: ConsoleDiscoveryContext = {
        aggregate,
        cgSources: valueOf<CGDDDAllStatus>(cgResult),
        shippingSources: valueOf<CGDDDAllStatus>(shippingResult),
        health: valueOf<SourcesHealthData | null>(healthResult),
        miniPrograms: valueOf<MiniProgramInfo[]>(mpListResult) ?? [],
        miniProgramStatus: valueOf<Record<string, MiniProgramCrawlerStatus>>(mpStatusResult) ?? {}
      }

      // 新域唯一接入点：所有 descriptor 共享同一 tick 上下文，失败降级为空数组
      const domainResults = await Promise.allSettled(
        CONSOLE_DOMAINS.map((domain) => awaitWithAbort(domain.discover(ctx), signal))
      )
      if (signal.aborted) return

      const rawSources: ConsoleRawSource[] = []
      CONSOLE_DOMAINS.forEach((domain, index) => {
        const result = domainResults[index]
        if (result?.status !== 'fulfilled' || !Array.isArray(result.value)) return
        for (const raw of result.value) {
          rawSources.push({
            ...raw,
            domainKey: raw.domainKey ?? domain.domainKey,
            stats: raw.stats ?? domain.statsAdapter(raw)
          })
        }
      })

      const now = Date.now()
      const discoveredKeys = new Set(rawSources.map((s) => s.nativeKey))

      // D6 WARN_AUTH 三者 OR：授权缺失 / relogin_required / 日志文本提示
      // 仅作用于牧集行且非运行态；失败降级不阻断主链路
      const mooketAuth = valueOf<MooketAuthStatus>(mooketAuthResult)
      const mooketStatus = valueOf<CrawlerStatus>(mooketStatusResult)
      const logHint = useCrawlerStore().logs.some(
        (line) => line.includes('MOOKET_RELOGIN_REQUIRED') || line.includes('牧集登录')
      )
      const warnAuth =
        (mooketAuth ? !mooketAuth.has_auth : false) ||
        Boolean(mooketStatus?.last_result?.relogin_required) ||
        logHint
      if (warnAuth) {
        const mooketRaw = rawSources.find((s) => s.nativeKey === 'mooket')
        if (mooketRaw && mooketRaw.state === 'idle') mooketRaw.state = 'warn_auth'
      }

      const rows: ConsoleSourceRow[] = rawSources.map((raw) => {
        const domain =
          CONSOLE_DOMAINS.find((d) => d.domainKey === raw.domainKey) ?? CONSOLE_DOMAINS[0]
        const descriptor = domain.normalize(raw, domain)
        const seenAt = seen[raw.nativeKey]
        const isNew =
          seenAt === undefined &&
          !previousKeys.has(raw.nativeKey) &&
          !acknowledgedKeys.value.has(raw.nativeKey)
        if (isNew) {
          seen[raw.nativeKey] = now
        }
        const progress =
          domain.progressMode === 'status-only'
            ? null
            : (domain.progressOf(raw) ?? raw.progress ?? null)
        const stats = descriptor.statsAdapter(raw)
        return {
          ...descriptor,
          stats,
          progress: descriptor.progressMode === 'status-only' ? null : progress,
          health: ctx.health?.sources.find((h) => h.name === raw.name) ?? raw.health ?? null,
          isNew,
          firstSeenAt: seenAt ?? now
        }
      })

      // 24h 徽标：查看过或超过 24h 自动消失；首次发现不弹 Toast
      for (const key of Object.keys(seen)) {
        if (now - seen[key] > NEW_BADGE_TTL_MS) delete seen[key]
      }
      saveSeen(seen)

      const activeNewKeys = Object.keys(seen).filter(
        (key) =>
          discoveredKeys.has(key) &&
          now - seen[key] <= NEW_BADGE_TTL_MS &&
          !acknowledgedKeys.value.has(key)
      )
      newSourceKeys.value = activeNewKeys

      viewModel.value = buildRegistryViewModel(rows, {
        previousKeys,
        seenKeys: new Set(Object.keys(seen)),
        health: ctx.health
      })
      previousKeys = discoveredKeys
      consecutiveFailures = 0
      circuitBroken.value = false
      circuitReason.value = ''
      connected.value = true
      loading.value = false
      tickSeq.value += 1
      lastUpdated.value = new Date().toLocaleTimeString('zh-CN', {
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        hour12: false
      })
      startTimer()
    } catch (error: unknown) {
      if (isAbort(error)) return
      tripCircuit(errMsg(error))
    } finally {
      if (abortController?.signal === signal) abortController = null
      syncing.value = false
    }
  }

  function retry(): void {
    circuitBroken.value = false
    circuitReason.value = ''
    consecutiveFailures = 0
    lastManualRefreshAt = 0
    startTimer()
    void refresh(true)
  }

  function acknowledgeNewSources(): void {
    for (const key of newSourceKeys.value) acknowledgedKeys.value.add(key)
    newSourceKeys.value = []
    saveSeen(seen)
  }

  function setSuspended(value: boolean): void {
    suspended = value
    if (value) {
      stopTimer()
      abortInFlight()
    } else {
      startTimer()
    }
  }

  function handleVisibilityChange(): void {
    if (document.visibilityState === 'visible') {
      startTimer()
      void refresh(false)
    } else {
      stopTimer()
      abortInFlight()
      syncing.value = false
    }
  }

  onMounted(() => {
    disposed = false
    document.addEventListener('visibilitychange', handleVisibilityChange)
    startTimer()
    void refresh(false)
  })

  onActivated(() => {
    disposed = false
    document.addEventListener('visibilitychange', handleVisibilityChange)
    startTimer()
    void refresh(false)
  })

  onDeactivated(() => {
    document.removeEventListener('visibilitychange', handleVisibilityChange)
    dispose()
  })

  onUnmounted(() => {
    document.removeEventListener('visibilitychange', handleVisibilityChange)
    dispose()
  })

  return {
    viewModel,
    loading,
    connected,
    syncing,
    circuitBroken,
    circuitReason,
    lastUpdated,
    activeTab,
    categoryFilter,
    newSourceKeys,
    tickSeq,
    refresh,
    retry,
    acknowledgeNewSources,
    setSuspended,
    dispose
  }
}

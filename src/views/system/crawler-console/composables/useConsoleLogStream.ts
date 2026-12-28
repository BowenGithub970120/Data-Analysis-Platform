/**
 * useConsoleLogStream — 爬虫控制台统一日志流
 *
 * 来源适配：
 * - 核心源（roujiaosuo/beeftochina/mooket/wechat_price/niuxiaohao 等）：
 *   getCrawlerLogs / createLogWebSocket / clearCrawlerLogs
 * - 小程序（miniapp_aggregate / wechat_miniapp / miniapp:*）：
 *   getMiniProgramLogs / createMiniProgramLogWs
 * - Cattle Global（cg_aggregate / cg:*）：
 *   fetchCGDDDSourceStatus + formatCrawlLogLine，3s HTTP 轮询降级
 * - 资讯（article）：useCrawlerStore().logs + fetchLogs / clearLogs
 * - 海关 cifer / meat 与无接口源：supported = false
 *
 * WS 退避重连 1s→2s→4s→8s（上限 15s），超限降级 3s HTTP 轮询；
 * 环形缓冲 ≤500 行；keepAlive 下 onDeactivated -> dispose() 释放连接与定时器。
 */

import { computed, ref, shallowRef, toValue, watch, type MaybeRefOrGetter } from 'vue'
import { ElMessage } from '@/utils/element'
import {
  clearCrawlerLogs,
  createLogWebSocket,
  getCrawlerLogs,
  type CrawlerName
} from '@/api/system/crawler-core'
import { createMiniProgramLogWs, getMiniProgramLogs } from '@/api/system/crawler-miniapp'
import {
  fetchCGDDDSourceStatus,
  formatCrawlLogLine,
  type CGDDDCrawlLogItem,
  type CGDDDSourceStatus
} from '@/api/system/cattle-global-ddd'
import { useCrawlerStore } from '@/store/modules/industry-news'
import { getAccessToken } from '@/services/auth/auth-service'
import type { ConsoleRegistryViewModel } from './console-source-registry'
import { displayConsoleSourceLabel } from '../console-source-labels'

export const CONSOLE_LOG_MAX_LINES = 500
export const CONSOLE_LOG_POLL_INTERVAL_MS = 3000
const WS_BASE_DELAY_MS = 1000
const WS_MAX_DELAY_MS = 15000
const WS_MAX_RETRIES = 4

export type ConsoleLogLevel = 'INFO' | 'WARN' | 'ERROR'
export type ConsoleLogLevelFilter = 'ALL' | ConsoleLogLevel
export type ConsoleLogState = 'idle' | 'connecting' | 'live' | 'polling' | 'unsupported'

export interface ConsoleLogEntry {
  id: number
  level: ConsoleLogLevel
  text: string
}

export interface ConsoleLogSourceOption {
  key: string
  label: string
  kind: 'core' | 'miniapp' | 'cg' | 'article' | 'customs' | 'unknown'
  supported: boolean
  hasWs: boolean
  apiName?: CrawlerName
  cgSourceName?: string
}

const CORE_CRAWLER_NAMES = new Set<string>([
  'roujiaosuo',
  'beeftochina',
  'mooket',
  'mooket_macro',
  'wechat_price',
  'wechat_miniapp',
  'niuxiaohao'
])

const UNSUPPORTED_MESSAGE = '该数据源暂无日志接口'

function inferLevel(text: string): ConsoleLogLevel {
  if (/\b(ERROR|ERR|FATAL|FAILED|EXCEPTION)\b/i.test(text)) return 'ERROR'
  if (/\b(WARN|WARNING|SKIPPED|TIMEOUT)\b/i.test(text)) return 'WARN'
  return 'INFO'
}

function toEntry(text: string, id: number): ConsoleLogEntry {
  return { id, level: inferLevel(text), text }
}

function normalizeText(value: unknown): string {
  if (typeof value === 'string') return value.trim()
  if (value && typeof value === 'object') {
    const record = value as Record<string, unknown>
    const msg = record.message ?? record.msg ?? record.log ?? record.error
    if (typeof msg === 'string') return msg.trim()
  }
  return ''
}

function cgStatusToLines(status: CGDDDSourceStatus): string[] {
  const lines: string[] = []
  for (const table of status.tables ?? []) {
    const item: CGDDDCrawlLogItem = {
      id: 0,
      sourceName: status.source,
      tableName: table.table,
      status: status.status === 'error' ? 'failed' : 'success',
      rowsInserted: table.rows,
      startedAt: null,
      completedAt: table.lastFetched,
      errorMessage: status.error ?? null
    }
    lines.push(formatCrawlLogLine(item))
  }
  if (status.error) lines.push(`[ERROR] ${status.source} — ${status.error}`)
  return lines
}

function resolveOption(key: string, rawLabel: string): ConsoleLogSourceOption {
  const label = displayConsoleSourceLabel(rawLabel)
  if (key === 'article') {
    return { key, label, kind: 'article', supported: true, hasWs: false }
  }
  if (key === 'customs_cifer' || key === 'customs_meat') {
    return { key, label, kind: 'customs', supported: false, hasWs: false }
  }
  if (key === 'miniapp_aggregate' || key === 'wechat_miniapp' || key.startsWith('miniapp:')) {
    return { key, label, kind: 'miniapp', supported: true, hasWs: true }
  }
  if (key === 'cg_aggregate' || key.startsWith('cg:')) {
    return {
      key,
      label,
      kind: 'cg',
      supported: true,
      hasWs: false,
      cgSourceName: key.startsWith('cg:') ? key.slice(3) : undefined
    }
  }
  if (CORE_CRAWLER_NAMES.has(key)) {
    return {
      key,
      label,
      kind: 'core',
      supported: true,
      hasWs: true,
      apiName: key as CrawlerName
    }
  }
  return { key, label, kind: 'unknown', supported: false, hasWs: false }
}

/** 从 viewModel / 注册表派生日志源下拉，保证与状态表口径一致 */
export function buildConsoleLogSources(
  viewModel: ConsoleRegistryViewModel
): ConsoleLogSourceOption[] {
  const seen = new Set<string>()
  const options: ConsoleLogSourceOption[] = []
  for (const row of viewModel.rows) {
    const key = row.nativeKey ?? row.key
    if (seen.has(key)) continue
    seen.add(key)
    options.push(resolveOption(key, row.name))
  }
  for (const source of viewModel.sources) {
    if (source.domainKey !== 'cg-global') continue
    const key = source.nativeKey
    if (seen.has(key)) continue
    seen.add(key)
    options.push(resolveOption(key, source.name))
  }
  return options
}

export function useConsoleLogStream(viewModel: MaybeRefOrGetter<ConsoleRegistryViewModel>) {
  const crawlerStore = useCrawlerStore()
  const sources = computed(() => buildConsoleLogSources(toValue(viewModel)))
  const selectedKey = ref<string>('article')
  const levelFilter = ref<ConsoleLogLevelFilter>('ALL')
  const keyword = ref('')
  const autoScroll = ref(true)
  const loading = ref(false)
  const connectionState = shallowRef<ConsoleLogState>('idle')
  const errorMessage = ref('')
  const buffer = shallowRef<ConsoleLogEntry[]>([])

  const activeSource = computed<ConsoleLogSourceOption>(
    () =>
      sources.value.find((item) => item.key === selectedKey.value) ??
      sources.value.find((item) => item.supported) ?? {
        key: selectedKey.value,
        label: displayConsoleSourceLabel(selectedKey.value),
        kind: 'unknown',
        supported: false,
        hasWs: false
      }
  )
  const supported = computed(() => activeSource.value.supported)
  const hasWs = computed(() => activeSource.value.hasWs)
  const isActive = computed(() => connectionState.value !== 'idle')

  const filteredLines = computed(() => {
    const needle = keyword.value.trim().toLowerCase()
    return buffer.value.filter((entry) => {
      if (levelFilter.value !== 'ALL' && entry.level !== levelFilter.value) return false
      if (needle && !entry.text.toLowerCase().includes(needle)) return false
      return true
    })
  })

  let nextId = 1
  let active = false
  let generation = 0
  let ws: WebSocket | null = null
  let wsAttempts = 0
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null
  let pollTimer: ReturnType<typeof setInterval> | null = null

  function clearTimers(): void {
    if (reconnectTimer !== null) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
    if (pollTimer !== null) {
      clearInterval(pollTimer)
      pollTimer = null
    }
  }

  function closeWs(): void {
    if (!ws) return
    const current = ws
    ws = null
    current.onopen = null
    current.onmessage = null
    current.onerror = null
    current.onclose = null
    try {
      current.close()
    } catch {
      // 连接已关闭时忽略
    }
  }

  function replaceLines(texts: string[]): void {
    const trimmed = texts.map(normalizeText).filter(Boolean).slice(-CONSOLE_LOG_MAX_LINES)
    buffer.value = trimmed.map((line) => toEntry(line, nextId++))
  }

  function appendLine(text: string): void {
    const line = normalizeText(text)
    if (!line) return
    const list = buffer.value
    if (list.length > 0 && list[list.length - 1].text === line) return
    const next = [...list, toEntry(line, nextId++)]
    if (next.length > CONSOLE_LOG_MAX_LINES) next.splice(0, next.length - CONSOLE_LOG_MAX_LINES)
    buffer.value = next
  }

  function startPolling(): void {
    if (!active || !supported.value || pollTimer !== null) return
    connectionState.value = 'polling'
    pollTimer = setInterval(() => {
      void fetchHttp()
    }, CONSOLE_LOG_POLL_INTERVAL_MS)
  }

  async function fetchHttp(): Promise<void> {
    if (!active || !supported.value) return
    const source = activeSource.value
    try {
      if (source.kind === 'article') {
        // 资讯日志由 store 维护，watch 同步；仅触发拉取
        await crawlerStore.fetchLogs(CONSOLE_LOG_MAX_LINES)
        return
      }
      if (source.kind === 'core' && source.apiName) {
        replaceLines(await getCrawlerLogs(source.apiName, CONSOLE_LOG_MAX_LINES))
        return
      }
      if (source.kind === 'miniapp') {
        replaceLines(await getMiniProgramLogs(CONSOLE_LOG_MAX_LINES))
        return
      }
      if (source.kind === 'cg') {
        const target = source.cgSourceName ?? 'core'
        replaceLines(cgStatusToLines(await fetchCGDDDSourceStatus(target)))
        return
      }
    } catch (error: unknown) {
      errorMessage.value = error instanceof Error ? error.message : '日志获取失败'
      if (connectionState.value === 'connecting') startPolling()
    } finally {
      loading.value = false
    }
  }

  function scheduleReconnect(): void {
    if (!active || !supported.value || !hasWs.value) return
    if (wsAttempts >= WS_MAX_RETRIES) {
      startPolling()
      return
    }
    const delay = Math.min(WS_MAX_DELAY_MS, WS_BASE_DELAY_MS * 2 ** wsAttempts)
    wsAttempts += 1
    connectionState.value = 'connecting'
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null
      void connectWs()
    }, delay)
  }

  async function connectWs(): Promise<void> {
    if (!active || !supported.value || !hasWs.value) return
    const currentGeneration = generation
    let token = ''
    try {
      token = (await getAccessToken()) ?? ''
    } catch {
      startPolling()
      return
    }
    if (!token) {
      startPolling()
      return
    }
    if (!active || currentGeneration !== generation) return

    const source = activeSource.value
    const onMessage = (data: { log?: string }) => {
      if (data.log) appendLine(data.log)
    }
    const onClose = () => {
      if (currentGeneration !== generation || !active) return
      ws = null
      scheduleReconnect()
    }
    const onError = () => {
      // 由 onClose 统一触发退避重连
    }

    try {
      connectionState.value = 'connecting'
      if (source.kind === 'core' && source.apiName) {
        ws = createLogWebSocket(source.apiName, token, onMessage, onClose, onError)
      } else if (source.kind === 'miniapp') {
        ws = createMiniProgramLogWs(token, onMessage, onClose, onError)
      } else {
        startPolling()
        return
      }
      ws.onopen = () => {
        if (currentGeneration === generation) {
          wsAttempts = 0
          connectionState.value = 'live'
          errorMessage.value = ''
        }
      }
    } catch {
      startPolling()
    }
  }

  function start(): void {
    if (!supported.value) {
      connectionState.value = 'unsupported'
      buffer.value = []
      loading.value = false
      return
    }
    closeWs()
    clearTimers()
    wsAttempts = 0
    errorMessage.value = ''
    loading.value = true
    buffer.value = []
    connectionState.value = hasWs.value ? 'connecting' : 'polling'
    void fetchHttp()
    if (hasWs.value) {
      void connectWs()
    } else {
      startPolling()
    }
  }

  function stop(): void {
    generation += 1
    active = false
    closeWs()
    clearTimers()
    loading.value = false
    connectionState.value = 'idle'
  }

  function open(sourceKey?: string): void {
    if (sourceKey && sourceKey !== selectedKey.value) selectedKey.value = sourceKey
    if (!supported.value) {
      connectionState.value = 'unsupported'
      buffer.value = []
      return
    }
    if (active) return
    active = true
    generation += 1
    start()
  }

  function dispose(): void {
    stop()
  }

  function refresh(): void {
    if (!active) return
    void fetchHttp()
  }

  async function clearLogs(): Promise<void> {
    if (!supported.value) return
    const source = activeSource.value
    try {
      if (source.kind === 'core' && source.apiName) {
        await clearCrawlerLogs(source.apiName)
      } else if (source.kind === 'miniapp') {
        await clearCrawlerLogs('wechat_miniapp')
      } else if (source.kind === 'article') {
        crawlerStore.clearLogs()
      }
      buffer.value = []
      ElMessage.success('已清空日志')
    } catch (error: unknown) {
      errorMessage.value = error instanceof Error ? error.message : '清空日志失败'
      ElMessage.error(errorMessage.value)
    }
  }

  function exportLogs(): void {
    if (!supported.value || filteredLines.value.length === 0) return
    const text = filteredLines.value.map((item) => item.text).join('\n')
    const url = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `crawler-${selectedKey.value}-${new Date().toISOString().slice(0, 19)}.log`
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  }

  watch(
    sources,
    (list) => {
      if (list.length === 0) return
      if (!list.some((item) => item.key === selectedKey.value)) {
        selectedKey.value = (list.find((item) => item.supported) ?? list[0]).key
      }
    },
    { immediate: true }
  )

  watch(selectedKey, () => {
    if (active) start()
  })

  watch(
    () => crawlerStore.logs,
    (logs) => {
      if (!active || activeSource.value.kind !== 'article') return
      replaceLines(logs.map((line) => normalizeText(line)))
      loading.value = false
    }
  )

  return {
    sources,
    selectedKey,
    activeSource,
    supported,
    hasWs,
    isActive,
    loading,
    connectionState,
    errorMessage,
    buffer,
    filteredLines,
    levelFilter,
    keyword,
    autoScroll,
    unsupportedMessage: UNSUPPORTED_MESSAGE,
    open,
    close: stop,
    dispose,
    refresh,
    clearLogs,
    exportLogs
  }
}

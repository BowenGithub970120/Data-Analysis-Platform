/**
 * 通用 SSE 流处理工具（生产级）
 * ================================
 *
 * 封装 fetch + ReadableStream 的 SSE 解析逻辑，
 * 提供统一的 buffer 管理、event/data 行解析、abort/cancel 支持。
 *
 * 生产级特性（P2-4）：
 * - 超时控制（connectTimeout / idleTimeout）
 * - 进度回调（onProgress）
 * - 断点续传（Last-Event-ID）
 *
 * 用法：
 * ```ts
 * const controller = await createSSEStream<MyEvent>(url, body, {
 *   onMessage: (e) => console.log(e),
 *   onResult: (r) => console.log('result', r),
 *   onProgress: (p) => console.log(`${p}%`),
 *   onError: (err) => console.error(err),
 *   onDone: () => console.log('done'),
 * }, {
 *   connectTimeout: 15000,
 *   idleTimeout: 120000
 * })
 * // 取消
 * await controller.cancel()
 * ```
 */

import { authFetch } from '@/utils/http/auth-fetch'

export interface SSEStreamHandlers<TEvent, TResult = unknown> {
  onMessage?: (event: TEvent) => void
  onResult?: (result: TResult) => void
  /** 进度回调 (0-100)，由 SSE 事件中的 progress 字段驱动 */
  onProgress?: (progress: number) => void
  onError?: (error: Error) => void
  onDone?: () => void
}

export interface SSEStreamController {
  cancel: () => Promise<void>
  /** 获取当前进度 0-100，未开始时返回 -1 */
  getProgress: () => number
  /** 获取最后一次接收到的 Last-Event-ID，用于断点续传 */
  getLastEventId: () => string | null
}

export interface SSEStreamOptions {
  /** 自定义错误消息前缀（用于 onMessage 中的错误提示） */
  errorMessagePrefix?: string
  /** 对 body 中的 data_source 做归一化（默认 false） */
  normalizeDataSource?: boolean
  /** 连接超时（毫秒），默认 30000。超过此时间未建立连接则终止 */
  connectTimeout?: number
  /** 空闲超时（毫秒），默认 300000（5分钟）。超过此时间未收到任何数据则终止 */
  idleTimeout?: number
  /** 断点续传：上次接收到的 Last-Event-ID */
  lastEventId?: string | null
  /** 最大重试次数（网络错误时），默认 0 不重试 */
  maxRetries?: number
  /** 重试间隔基数（毫秒），默认 2000，实际延迟为 base * (attempt + 1) */
  retryDelay?: number
}

/**
 * 解析 SSE 原始块，提取 event 类型和 data 行。
 */
function parseSSERawChunk(raw: string) {
  const lines = raw.split(/\r?\n/)
  let eventType = 'message'
  const dataLines: string[] = []

  for (const line of lines) {
    if (line.startsWith('event:')) {
      eventType = line.slice(6).trim() || 'message'
    } else if (line.startsWith('data:')) {
      dataLines.push(line.slice(5).trim())
    }
  }

  return { eventType, dataLines }
}

/**
 * 安全提取 JSON 对象字段，避免 Array/null 误判。
 */
function extractObjectField<T>(json: Record<string, unknown>, key: string): T | undefined {
  const val = json[key]
  return typeof val === 'object' && val !== null && !Array.isArray(val) ? (val as T) : undefined
}

/**
 * 提取字符串字段。
 */
function extractStringField(json: Record<string, unknown>, key: string): string | undefined {
  const val = json[key]
  return typeof val === 'string' ? val : undefined
}

/**
 * 提取数字字段。
 */
function extractNumberField(json: Record<string, unknown>, key: string): number | undefined {
  const val = json[key]
  return typeof val === 'number' ? val : undefined
}

/**
 * 创建 SSE 流连接并返回取消控制器。
 *
 * @typeParam TEvent - SSE 事件结构类型
 * @typeParam TResult - result 字段的类型
 */
export async function createSSEStream<TEvent extends Record<string, unknown>, TResult = unknown>(
  url: string,
  body: unknown,
  handlers: SSEStreamHandlers<TEvent, TResult> = {},
  options: SSEStreamOptions = {}
): Promise<SSEStreamController> {
  const abortController = new AbortController()
  let activeTaskId: string | null = null
  let doneNotified = false
  let cancellationRequested = false
  let currentProgress = -1
  let lastEventId: string | null = options.lastEventId || null
  const connectTimeout = options.connectTimeout ?? 30000
  const idleTimeout = options.idleTimeout ?? 300000
  const maxRetries = options.maxRetries ?? 0
  const retryDelay = options.retryDelay ?? 2000
  let retryCount = 0

  // ── 超时定时器 ──
  let connectTimer: ReturnType<typeof setTimeout> | null = null
  let idleTimer: ReturnType<typeof setTimeout> | null = null

  const clearTimers = () => {
    if (connectTimer) {
      clearTimeout(connectTimer)
      connectTimer = null
    }
    if (idleTimer) {
      clearTimeout(idleTimer)
      idleTimer = null
    }
  }

  const resetIdleTimer = () => {
    if (idleTimer) clearTimeout(idleTimer)
    if (idleTimeout > 0) {
      idleTimer = setTimeout(() => {
        const err = new Error(`SSE 流空闲超时（${idleTimeout / 1000}秒无数据）`)
        handlers.onError?.(err)
        abortController.abort()
      }, idleTimeout)
    }
  }

  const notifyDoneOnce = () => {
    if (doneNotified) return
    doneNotified = true
    clearTimers()
    handlers.onDone?.()
  }

  const cancel = async () => {
    cancellationRequested = true
    clearTimers()

    if (activeTaskId) {
      try {
        const cancelUrl = url.replace(/\/[^/]+$/, `/cancel/${encodeURIComponent(activeTaskId)}`)
        await authFetch(cancelUrl, {
          method: 'POST',
          headers: { Accept: 'application/json' }
        })
      } finally {
        abortController.abort()
        notifyDoneOnce()
      }
      return
    }

    abortController.abort()
    notifyDoneOnce()
  }

  const errorMessagePrefix = options.errorMessagePrefix || 'SSE 流式请求失败'

  /** 执行单次流连接（含重试逻辑） */
  const runStream = async (): Promise<void> => {
    // 连接超时
    if (connectTimeout > 0) {
      connectTimer = setTimeout(() => {
        const err = new Error(`SSE 连接超时（${connectTimeout / 1000}秒）`)
        handlers.onError?.(err)
        abortController.abort()
      }, connectTimeout)
    }

    try {
      // 构建请求头（含 Last-Event-ID 断点续传）
      const headers: Record<string, string> = {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream'
      }
      if (lastEventId) {
        headers['Last-Event-ID'] = lastEventId
      }

      const res = await authFetch(url, {
        method: 'POST',
        headers,
        body: JSON.stringify(body),
        signal: abortController.signal
      })

      // 连接建立，清除连接超时
      if (connectTimer) {
        clearTimeout(connectTimer)
        connectTimer = null
      }

      if (!res.ok || !res.body) {
        let errorDetail = ''
        try {
          errorDetail = await res.text()
        } catch (error: unknown) {
          console.error('[sse-stream->errorDetail] error:', error)
          /* ignore */
        }
        console.error('[SSE] 连接失败:', res.status, errorDetail.slice(0, 300))
        throw new Error(`HTTP ${res.status}${errorDetail ? ': ' + errorDetail.slice(0, 100) : ''}`)
      }

      const reader = res.body.getReader()
      const decoder = new TextDecoder('utf-8')
      let buffer = ''

      // 启动空闲超时
      resetIdleTimer()

      const emitParsedEvent = (chunk: string) => {
        const { eventType, dataLines } = parseSSERawChunk(chunk)
        if (!dataLines.length) return

        const raw = dataLines.join('\n')
        let parsed: TEvent
        try {
          const json = JSON.parse(raw) as Record<string, unknown>

          parsed = {
            type: extractStringField(json, 'type') || eventType,
            step: extractStringField(json, 'step'),
            message: extractStringField(json, 'message'),
            progress: extractNumberField(json, 'progress'),
            done: json.done === true,
            payload: extractObjectField<Record<string, unknown>>(json, 'payload'),
            result: extractObjectField<TResult>(json, 'result'),
            error: extractStringField(json, 'error'),
            task_id: extractStringField(json, 'task_id'),
            index: extractNumberField(json, 'index'),
            total: extractNumberField(json, 'total')
          } as unknown as TEvent
        } catch (error: unknown) {
          console.error('[sse-stream->json] error:', error)
          parsed = { type: eventType, message: raw } as unknown as TEvent
        }

        // 记录 task_id 用于取消
        if ('task_id' in parsed && typeof parsed.task_id === 'string') {
          activeTaskId = parsed.task_id
        }

        // 进度回调
        const eventAny = parsed as Record<string, unknown>
        if (typeof eventAny.progress === 'number') {
          currentProgress = Math.max(0, Math.min(100, eventAny.progress))
          handlers.onProgress?.(currentProgress)
        }

        handlers.onMessage?.(parsed)

        // 错误处理
        if (eventAny.type === 'error' || eventAny.error) {
          const errorMessage =
            extractStringField(eventAny, 'error') ||
            extractStringField(eventAny, 'message') ||
            errorMessagePrefix
          const streamError = new Error(errorMessage)
          handlers.onError?.(streamError)
          throw streamError
        }

        // 结果回调
        if ('result' in parsed && parsed.result && typeof parsed.result === 'object') {
          handlers.onResult?.(parsed.result as TResult)
        }

        // 完成检测
        if (eventAny.done || eventAny.type === 'done' || eventAny.type === 'cancelled') {
          notifyDoneOnce()
        }
      }

      while (true) {
        const { done, value } = await reader.read()
        buffer += decoder.decode(value || new Uint8Array(), { stream: !done })

        const segments = buffer.split(/\r?\n\r?\n/)
        buffer = segments.pop() || ''
        segments.forEach((seg) => {
          // 提取 id: 行作为 Last-Event-ID
          const idMatch = seg.match(/^id:\s*(.+)$/m)
          if (idMatch) {
            lastEventId = idMatch[1].trim()
          }
          emitParsedEvent(seg)
          // 每次收到有效数据后重置空闲超时
          resetIdleTimer()
        })

        if (done) break
      }

      if (buffer.trim()) {
        emitParsedEvent(buffer)
      }

      notifyDoneOnce()
    } catch (error) {
      clearTimers()

      if (cancellationRequested || (error instanceof DOMException && error.name === 'AbortError')) {
        notifyDoneOnce()
        return
      }

      // 网络错误自动重试
      const isNetErr =
        error instanceof TypeError ||
        (error instanceof Error &&
          (error.message.includes('fetch') || error.message.includes('network')))
      if (isNetErr && retryCount < maxRetries) {
        retryCount++
        console.warn(`[SSE] 网络错误，第 ${retryCount}/${maxRetries} 次重试...`)
        await new Promise((r) => setTimeout(r, retryDelay * retryCount))
        return runStream()
      }

      const streamError = error instanceof Error ? error : new Error(String(error))
      console.error('[SSE] 流异常:', streamError.message)
      handlers.onError?.(streamError)
    }
  }

  const streamPromise = runStream()

  // 捕获未处理的 rejection
  streamPromise.catch((err) => {
    if (!cancellationRequested) {
      console.error('[SSE] 未捕获的流错误:', err)
    }
  })

  return {
    cancel,
    getProgress: () => currentProgress,
    getLastEventId: () => lastEventId
  }
}

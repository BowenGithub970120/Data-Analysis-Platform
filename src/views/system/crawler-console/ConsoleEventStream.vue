<template>
  <section class="cc-stream" aria-label="实时事件流">
    <header class="cc-stream__head">
      <span class="cc-stream__title">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="1.8"
          aria-hidden="true"
        >
          <polyline points="4 17 10 11 4 5" />
          <line x1="12" y1="19" x2="20" y2="19" />
        </svg>
        实时事件流
      </span>
      <span class="cc-stream__badge" :class="`is-${connectionState}`">
        {{ stateLabel }}
      </span>
    </header>
    <div class="cc-stream__source">
      <label for="cc-stream-source-select">数据源</label>
      <select
        id="cc-stream-source-select"
        v-model="sourceKey"
        class="cc-stream__select"
        aria-label="选择实时日志数据源"
      >
        <option v-for="opt in SOURCE_OPTIONS" :key="opt.key" :value="opt.key">
          {{ opt.label }}
        </option>
      </select>
    </div>
    <div class="cc-stream__body">
      <div v-if="events.length === 0" class="cc-stream__empty">
        <span class="cc-stream__dot" />
        {{ waitingText }}
      </div>
      <div v-for="event in events" :key="event.id" class="cc-stream__item">
        <span class="cc-stream__time mono">{{ event.time }}</span>
        <span class="cc-stream__msg">{{ event.text }}</span>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
  /**
   * ConsoleEventStream — 左栏底部实时事件流（重设计新增）
   *
   * 真实数据来源（不伪造）：
   * 1. 爬虫日志 WebSocket `/api/crawler/process/ws/logs/{name}`（实时日志 + 状态）；
   * 2. WS 不可用时降级 `getCrawlerLogs` 3s HTTP 轮询；
   * 3. 页面操作回显 echoMessage 与数据源运行状态变化。
   * keepAlive 下 onDeactivated/onUnmounted 释放连接与定时器。
   */
  import { computed, onActivated, onDeactivated, onMounted, onUnmounted, ref, watch } from 'vue'
  import { createLogWebSocket, getCrawlerLogs, type CrawlerName } from '@/api/system/crawler-core'
  import { getAccessToken } from '@/services/auth/auth-service'

  interface StreamEvent {
    id: number
    time: string
    text: string
  }

  type ConnectionState = 'connecting' | 'live' | 'polling' | 'idle'

  const SOURCE_OPTIONS: Array<{ key: CrawlerName; label: string }> = [
    { key: 'mooket', label: '牧集行情' },
    { key: 'mooket_macro', label: '牧集宏观' },
    { key: 'beeftochina', label: '必孚牛肉' },
    { key: 'roujiaosuo', label: '肉交所' },
    { key: 'wechat_price', label: '公众号价格' }
  ]

  const props = withDefaults(
    defineProps<{
      message?: string | null
      sourceState?: string
    }>(),
    { message: null, sourceState: '' }
  )

  const events = ref<StreamEvent[]>([])
  const sourceKey = ref<CrawlerName>('mooket')
  const connectionState = ref<ConnectionState>('idle')
  const stateLabel = computed(() => {
    const map: Record<ConnectionState, string> = {
      connecting: 'LINKING',
      live: 'LIVE',
      polling: 'POLL',
      idle: 'READY'
    }
    return map[connectionState.value]
  })
  const waitingText = computed(() =>
    connectionState.value === 'idle'
      ? '就绪 · 等待操作'
      : `连接 ${SOURCE_OPTIONS.find((o) => o.key === sourceKey.value)?.label ?? sourceKey.value} 日志…`
  )

  let seq = 0
  let ws: WebSocket | null = null
  let pollTimer: ReturnType<typeof setInterval> | null = null
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null
  let generation = 0

  function push(text: string): void {
    const line = typeof text === 'string' ? text.trim() : ''
    if (!line || events.value[0]?.text === line) return
    events.value.unshift({
      id: ++seq,
      time: new Date().toTimeString().slice(0, 8),
      text: line
    })
    if (events.value.length > 30) events.value.length = 30
  }

  function clearTimers(): void {
    if (pollTimer !== null) {
      clearInterval(pollTimer)
      pollTimer = null
    }
    if (reconnectTimer !== null) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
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
    if (current.readyState === WebSocket.OPEN || current.readyState === WebSocket.CONNECTING) {
      current.close()
    }
  }

  async function pollLogs(): Promise<void> {
    try {
      const lines = await getCrawlerLogs(sourceKey.value, 30)
      for (const line of lines.slice(-10)) push(line)
    } catch {
      // 轮询失败不打断流，等待下一轮
    }
  }

  function startPolling(): void {
    connectionState.value = 'polling'
    clearTimers()
    void pollLogs()
    pollTimer = setInterval(() => void pollLogs(), 3000)
  }

  function scheduleReconnect(myGen: number): void {
    if (myGen !== generation) return
    if (reconnectTimer !== null) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
    reconnectTimer = setTimeout(() => {
      if (myGen === generation) void connect()
    }, 15000)
  }

  async function connect(): Promise<void> {
    const myGen = ++generation
    clearTimers()
    closeWs()
    connectionState.value = 'connecting'

    if (typeof WebSocket === 'undefined') {
      startPolling()
      return
    }

    try {
      const token = await getAccessToken()
      if (myGen !== generation) return
      const current = createLogWebSocket(
        sourceKey.value,
        token ?? '',
        (data) => {
          if (myGen !== generation) return
          if (typeof data.log === 'string' && data.log.trim()) {
            connectionState.value = 'live'
            push(data.log)
          }
        },
        () => {
          if (myGen !== generation) return
          ws = null
          startPolling()
          scheduleReconnect(myGen)
        },
        () => {
          if (myGen !== generation) return
          ws = null
          startPolling()
        }
      )
      ws = current
      current.onopen = () => {
        if (myGen === generation) connectionState.value = 'live'
      }
    } catch {
      if (myGen === generation) startPolling()
    }
  }

  function dispose(): void {
    generation += 1
    clearTimers()
    closeWs()
    connectionState.value = 'idle'
  }

  watch(
    () => props.message,
    (text) => {
      if (text) push(`[操作] ${text}`)
    },
    { immediate: true }
  )

  watch(
    () => props.sourceState,
    (state, prev) => {
      if (state && state !== prev)
        push(
          `[状态] ${SOURCE_OPTIONS.find((o) => o.key === sourceKey.value)?.label ?? sourceKey.value}: ${state}`
        )
    },
    { immediate: true }
  )

  watch(sourceKey, () => void connect())

  onMounted(() => void connect())
  onActivated(() => void connect())
  onDeactivated(dispose)
  onUnmounted(dispose)
</script>

<style scoped lang="scss">
  /* 吃满左栏剩余高度，日志增多只在 .cc-stream__body 内滚动 */
  .cc-stream {
    display: flex;
    flex: 1 1 0;
    flex-direction: column;
    min-height: 0;
    overflow: hidden;
    background: linear-gradient(180deg, var(--cc-surface-1), var(--cc-surface-2));
    border: 1px solid var(--cc-border);
    border-radius: var(--radius-lg);
    box-shadow: var(--cc-shadow);
  }

  .cc-stream__head {
    display: flex;
    flex-shrink: 0;
    align-items: center;
    justify-content: space-between;
    padding: 12px 12px 8px;
    border-bottom: 1px solid var(--cc-border-soft);
  }

  .cc-stream__title {
    display: flex;
    gap: 8px;
    align-items: center;
    font-size: 12px;
    font-weight: 700;
    color: var(--cc-ink-1);

    svg {
      width: 14px;
      height: 14px;
      color: var(--cc-accent);
    }
  }

  .cc-stream__badge {
    font-family: var(--cc-font-mono);
    font-size: 10px;
    font-weight: 700;
    color: var(--cc-ink-3);
    letter-spacing: 0.12em;

    &.is-live {
      color: var(--cc-success);
    }

    &.is-polling {
      color: var(--cc-warn);
    }
  }

  .cc-stream__source {
    display: flex;
    flex-shrink: 0;
    gap: 8px;
    align-items: center;
    padding: 8px 12px;
    border-bottom: 1px solid var(--cc-border-soft);

    label {
      font-size: 11px;
      color: var(--cc-ink-3);
    }
  }

  .cc-stream__select {
    flex: 1;
    min-width: 0;
    height: 24px;
    padding: 0 8px;
    font-size: 11px;
    color: var(--cc-ink-1);
    background: var(--cc-surface-3);
    border: 1px solid var(--cc-border);
    border-radius: var(--radius-sm);

    &:focus {
      border-color: var(--cc-accent-line);
      outline: none;
    }
  }

  .cc-stream__body {
    flex: 1;
    min-height: 0;
    padding: 8px 12px 12px;
    overflow-y: auto;
  }

  .cc-stream__empty {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 20px 0;
    font-size: 12px;
    color: var(--cc-ink-3);
  }

  .cc-stream__dot {
    width: 6px;
    height: 6px;
    background: var(--cc-success);
    border-radius: 50%;
    box-shadow: 0 0 8px var(--cc-success);
  }

  .cc-stream__item {
    display: grid;
    grid-template-columns: 54px minmax(0, 1fr);
    gap: 8px;
    padding: 8px 0;
    font-size: 11px;
    line-height: 1.45;
    border-bottom: 1px dashed var(--cc-border-soft);
  }

  .cc-stream__time {
    font-size: 10px;
    font-variant-numeric: tabular-nums;
    color: var(--cc-ink-3);
  }

  .cc-stream__msg {
    color: var(--cc-ink-2);
    word-break: break-word;
  }
</style>

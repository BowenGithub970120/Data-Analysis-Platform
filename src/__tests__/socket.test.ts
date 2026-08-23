/**
 * utils/socket/index.ts 测试
 * mock WebSocket 和 @/utils/logger
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// ── mock logger ──
vi.mock('@/utils/logger', () => ({
  logger: {
    log: vi.fn(),
    warn: vi.fn(),
    error: vi.fn(),
    info: vi.fn(),
    debug: vi.fn()
  }
}))

// ── mock WebSocket ──
interface MockWSInstance {
  url: string
  readyState: number
  onopen: ((ev: Event) => void) | null
  onmessage: ((ev: MessageEvent) => void) | null
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  onclose: ((ev: any) => void) | null
  onerror: ((ev: Event) => void) | null
  send: ReturnType<typeof vi.fn>
  close: ReturnType<typeof vi.fn>
}

const CONNECTING = 0
const OPEN = 1
const CLOSING = 2
const CLOSED = 3

let mockInstances: MockWSInstance[] = []

function createMockWS(url: string): MockWSInstance {
  const inst: MockWSInstance = {
    url,
    readyState: CONNECTING,
    onopen: null,
    onmessage: null,
    onclose: null,
    onerror: null,
    send: vi.fn(),
    close: vi.fn(function (this: MockWSInstance) {
      this.readyState = CLOSED
    })
  }
  mockInstances.push(inst)
  return inst
}

const MockWebSocket = vi.fn((url: string) => createMockWS(url))
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
;(MockWebSocket as any).CONNECTING = CONNECTING
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
;(MockWebSocket as any).OPEN = OPEN
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
;(MockWebSocket as any).CLOSING = CLOSING
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
;(MockWebSocket as any).CLOSED = CLOSED

vi.stubGlobal('WebSocket', MockWebSocket)

// mock import.meta.env
vi.stubGlobal('import', {
  meta: { env: { VITE_LOGIN_WEBSOCKET: 'ws://test.local/ws', DEV: false } }
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
} as any)

// ── 动态导入 ──
const WebSocketClientModule = await import('@/utils/socket/index')
const WebSocketClient = WebSocketClientModule.default

// ── helpers ──
function getLastMockWS(): MockWSInstance | undefined {
  return mockInstances[mockInstances.length - 1]
}

describe('utils/socket/index.ts - WebSocketClient', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    mockInstances = []
    MockWebSocket.mockClear()
    // 销毁可能残留的单例
    WebSocketClient.destroyInstance()
    // 清除可能残留的定时器
    vi.clearAllTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
    WebSocketClient.destroyInstance()
  })

  // ═══════════════════════════════════════
  // getInstance - 单例模式
  // ═══════════════════════════════════════
  describe('getInstance', () => {
    it('返回单例实例（多次调用返回同一实例）', () => {
      const opts = { messageHandler: vi.fn() }
      const a = WebSocketClient.getInstance(opts)
      const b = WebSocketClient.getInstance(opts)
      expect(a).toBe(b)
    })

    it('第二次调用更新 messageHandler', () => {
      const handler1 = vi.fn()
      const handler2 = vi.fn()
      const a = WebSocketClient.getInstance({ messageHandler: handler1 })
      const b = WebSocketClient.getInstance({ messageHandler: handler2 })
      expect(a).toBe(b)
      // messageHandler 被更新
      const ws = getLastMockWS()
      if (ws?.onmessage) {
        ws.onmessage(new MessageEvent('message', { data: 'test' }))
        expect(handler2).toHaveBeenCalled()
        expect(handler1).not.toHaveBeenCalled()
      }
    })
  })

  // ═══════════════════════════════════════
  // init - 初始化连接
  // ═══════════════════════════════════════
  describe('init', () => {
    it('创建 WebSocket 实例并设置回调', () => {
      const client = WebSocketClient.getInstance({
        url: 'ws://test.local/ws',
        messageHandler: vi.fn()
      })
      client.init()
      const ws = getLastMockWS()
      expect(ws).toBeDefined()
      expect(ws!.url).toBe('ws://test.local/ws')
      expect(ws!.onopen).toBeTypeOf('function')
      expect(ws!.onmessage).toBeTypeOf('function')
      expect(ws!.onclose).toBeTypeOf('function')
      expect(ws!.onerror).toBeTypeOf('function')
    })

    it('正在连接时不重复连接', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      expect(MockWebSocket).toHaveBeenCalledTimes(1)
      client.init() // 正在连接中
      expect(MockWebSocket).toHaveBeenCalledTimes(1)
    })

    it('已连接时不重复连接', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      // 模拟连接成功
      const ws = getLastMockWS()!
      ws.readyState = OPEN
      ws.onopen!(new Event('open'))
      client.init()
      expect(MockWebSocket).toHaveBeenCalledTimes(1)
    })
  })

  // ═══════════════════════════════════════
  // send - 发送消息
  // ═══════════════════════════════════════
  describe('send', () => {
    it('未连接时将消息加入队列', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      // 还在 CONNECTING 状态，未连接
      client.send('hello')
      // 消息没有直接发送
      const ws = getLastMockWS()!
      expect(ws.send).not.toHaveBeenCalled()
    })

    it('immediate=true 且未连接时不发送', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      client.send('urgent', true)
      const ws = getLastMockWS()!
      expect(ws.send).not.toHaveBeenCalled()
    })

    it('已连接时直接发送', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      const ws = getLastMockWS()!
      ws.readyState = OPEN
      ws.onopen!(new Event('open'))
      client.send('hello')
      expect(ws.send).toHaveBeenCalledWith('hello')
    })

    it('连接建立后自动发送队列消息', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      // 发送消息进入队列
      client.send('queued1')
      client.send('queued2')
      const ws = getLastMockWS()!
      // 模拟连接成功
      ws.readyState = OPEN
      ws.onopen!(new Event('open'))
      // 队列消息被发送
      expect(ws.send).toHaveBeenCalledWith('queued1')
      expect(ws.send).toHaveBeenCalledWith('queued2')
    })
  })

  // ═══════════════════════════════════════
  // close - 关闭连接
  // ═══════════════════════════════════════
  describe('close', () => {
    it('关闭后 stopReconnect 为 true（通过 connectionStatusText 间接验证）', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      const ws = getLastMockWS()!
      ws.readyState = OPEN
      ws.onopen!(new Event('open'))

      client.close()
      // close 后 isWebSocketConnected = false, stopReconnect = true
      expect(client.isWebSocketConnected).toBe(false)
      // stopReconnect=true 且 reconnectAttempts=0 → 状态为 "已断开"
      expect(client.connectionStatusText).toBe('已断开')
    })

    it('force=true 使用 1001 关闭码', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      const ws = getLastMockWS()!
      ws.readyState = OPEN
      ws.onopen!(new Event('open'))

      client.close(true)
      expect(ws.close).toHaveBeenCalledWith(1001, 'Force closed')
    })

    it('force=false 使用 1000 关闭码', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      const ws = getLastMockWS()!
      ws.readyState = OPEN
      ws.onopen!(new Event('open'))

      client.close(false)
      expect(ws.close).toHaveBeenCalledWith(1000, 'Normal close')
    })

    it('close 后不重连（onclose 事件不触发重连）', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      const ws = getLastMockWS()!
      ws.readyState = OPEN
      ws.onopen!(new Event('open'))

      client.close()
      const wsCountBefore = mockInstances.length
      // 模拟 onclose 事件
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ws.onclose!({ code: 1001, reason: 'Force closed', wasClean: true } as any)
      vi.advanceTimersByTime(60000)
      // 没有创建新的 WebSocket
      expect(mockInstances.length).toBe(wsCountBefore)
    })
  })

  // ═══════════════════════════════════════
  // connectionStatusText - 状态文本
  // ═══════════════════════════════════════
  describe('connectionStatusText', () => {
    it('初始状态为 "已断开"', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      expect(client.connectionStatusText).toBe('已断开')
    })

    it('连接中显示 "正在连接"', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      expect(client.connectionStatusText).toBe('正在连接')
    })

    it('已连接显示 "已连接"', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      const ws = getLastMockWS()!
      ws.readyState = OPEN
      ws.onopen!(new Event('open'))
      expect(client.connectionStatusText).toBe('已连接')
    })
  })

  // ═══════════════════════════════════════
  // isWebSocketConnected
  // ═══════════════════════════════════════
  describe('isWebSocketConnected', () => {
    it('初始为 false', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      expect(client.isWebSocketConnected).toBe(false)
    })

    it('连接成功后为 true', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      const ws = getLastMockWS()!
      ws.readyState = OPEN
      ws.onopen!(new Event('open'))
      expect(client.isWebSocketConnected).toBe(true)
    })

    it('断开后为 false', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      const ws = getLastMockWS()!
      ws.readyState = OPEN
      ws.onopen!(new Event('open'))
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ws.onclose!({ code: 1001, reason: '', wasClean: false } as any)
      expect(client.isWebSocketConnected).toBe(false)
    })
  })

  // ═══════════════════════════════════════
  // messageHandler
  // ═══════════════════════════════════════
  describe('messageHandler', () => {
    it('收到消息时调用 messageHandler', () => {
      const handler = vi.fn()
      const client = WebSocketClient.getInstance({ messageHandler: handler })
      client.init()
      const ws = getLastMockWS()!
      ws.readyState = OPEN
      ws.onopen!(new Event('open'))

      const msgEvent = new MessageEvent('message', { data: 'test data' })
      ws.onmessage!(msgEvent)
      expect(handler).toHaveBeenCalledWith(msgEvent)
    })
  })

  // ═══════════════════════════════════════
  // destroyInstance
  // ═══════════════════════════════════════
  describe('destroyInstance', () => {
    it('销毁后 getInstance 返回新实例', () => {
      const opts = { messageHandler: vi.fn() }
      const a = WebSocketClient.getInstance(opts)
      WebSocketClient.destroyInstance()
      const b = WebSocketClient.getInstance(opts)
      expect(a).not.toBe(b)
    })

    it('销毁时调用 close', () => {
      const client = WebSocketClient.getInstance({ messageHandler: vi.fn() })
      client.init()
      const ws = getLastMockWS()!
      ws.readyState = OPEN
      ws.onopen!(new Event('open'))

      WebSocketClient.destroyInstance()
      expect(client.isWebSocketConnected).toBe(false)
    })
  })

  // ═══════════════════════════════════════
  // 连接超时
  // ═══════════════════════════════════════
  describe('connectionTimeout', () => {
    it('连接超时后触发重连', () => {
      const client = WebSocketClient.getInstance({
        messageHandler: vi.fn(),
        connectionTimeout: 5000
      })
      client.init()
      const initialCount = mockInstances.length
      // 推进时间超过 connectionTimeout
      vi.advanceTimersByTime(6000)
      // 触发了超时处理，会调用 ws.close 和 reconnect
      // reconnect 内部会 close(true) 然后 setTimeout 重连
      // 推进重连定时器
      vi.advanceTimersByTime(60000)
      // 创建了新的 WebSocket（重连）
      expect(mockInstances.length).toBeGreaterThan(initialCount)
    })
  })

  // ═══════════════════════════════════════
  // 重连逻辑
  // ═══════════════════════════════════════
  describe('reconnect', () => {
    it('非正常关闭后自动重连', () => {
      const client = WebSocketClient.getInstance({
        messageHandler: vi.fn(),
        reconnectInterval: 1000,
        maxReconnectAttempts: 5
      })
      client.init()
      const initialCount = mockInstances.length
      const ws = getLastMockWS()!
      // 模拟异常关闭（非 1000）
      ws.readyState = CLOSED
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ws.onclose!({ code: 1006, reason: 'abnormal', wasClean: false } as any)
      // 推进重连定时器
      vi.advanceTimersByTime(60000)
      // 创建了新的 WebSocket
      expect(mockInstances.length).toBeGreaterThan(initialCount)
    })

    it('正常关闭（code=1000）不重连', () => {
      const client = WebSocketClient.getInstance({
        url: 'ws://test.local/ws',
        messageHandler: vi.fn(),
        maxReconnectAttempts: 5,
        connectionTimeout: 10000
      })
      client.init()
      const ws = getLastMockWS()!
      ws.readyState = CLOSED
      // 使用普通对象代替 CloseEvent（happy-dom 没有 CloseEvent 构造函数）
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ws.onclose!({ code: 1000, reason: 'normal', wasClean: true } as any)
      vi.advanceTimersByTime(60000)
      // 正常关闭不应创建新的 WebSocket 连接
      expect(mockInstances.length).toBe(1)
    })
  })
})

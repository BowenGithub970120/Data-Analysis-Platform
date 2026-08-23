/**
 * utils/sse-stream.ts 测试
 * mock @/utils/http/auth-fetch
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// ── mock authFetch ──
const mockAuthFetch = vi.fn()

vi.mock('@/utils/http/auth-fetch', () => ({
  authFetch: mockAuthFetch
}))

// ── 动态导入 ──
const { createSSEStream } = await import('@/utils/sse-stream')

// ── helpers ──
/** 创建 mock reader，按顺序返回 chunks，最后 done=true */
function createMockReader(chunks: string[]) {
  let index = 0
  return {
    read: async () => {
      if (index < chunks.length) {
        const chunk = chunks[index++]
        return {
          done: false,
          value: new TextEncoder().encode(chunk)
        }
      }
      return { done: true, value: undefined }
    }
  }
}

/** 创建 mock Response */
function createMockResponse(
  reader: ReturnType<typeof createMockReader>,
  opts?: { ok?: boolean; status?: number }
) {
  return {
    ok: opts?.ok ?? true,
    status: opts?.status ?? 200,
    body: {
      getReader: () => reader
    },
    text: async () => ''
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  } as any
}

describe('utils/sse-stream.ts - createSSEStream', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    mockAuthFetch.mockReset()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  // ═══════════════════════════════════════
  // onMessage
  // ═══════════════════════════════════════
  it('onMessage 回调被调用', async () => {
    const chunks = ['data: {"type":"progress","progress":50}\n\n']
    const reader = createMockReader(chunks)
    mockAuthFetch.mockResolvedValue(createMockResponse(reader))

    const onMessage = vi.fn()
    const onDone = vi.fn()

    // createSSEStream 是 async，先 await 它返回 controller
    const _controller = await createSSEStream('http://test/sse', {}, { onMessage, onDone })

    // 等待所有微任务完成
    await vi.runAllTimersAsync()

    expect(onMessage).toHaveBeenCalled()
    const arg = onMessage.mock.calls[0][0]
    expect(arg.type).toBe('progress')
    expect(arg.progress).toBe(50)
  })

  // ═══════════════════════════════════════
  // onProgress
  // ═══════════════════════════════════════
  it('onProgress 回调收到进度值', async () => {
    const chunks = [
      'data: {"type":"progress","progress":30}\n\n',
      'data: {"type":"progress","progress":70}\n\n'
    ]
    const reader = createMockReader(chunks)
    mockAuthFetch.mockResolvedValue(createMockResponse(reader))

    const onProgress = vi.fn()
    const _controller = await createSSEStream('http://test/sse', {}, { onProgress })

    await vi.runAllTimersAsync()

    expect(onProgress).toHaveBeenCalledTimes(2)
    expect(onProgress.mock.calls[0][0]).toBe(30)
    expect(onProgress.mock.calls[1][0]).toBe(70)
  })

  // ═══════════════════════════════════════
  // onDone
  // ═══════════════════════════════════════
  it('onDone 在收到 done=true 时被调用', async () => {
    const chunks = [
      'data: {"type":"progress","progress":100}\n\n',
      'data: {"type":"done","done":true}\n\n'
    ]
    const reader = createMockReader(chunks)
    mockAuthFetch.mockResolvedValue(createMockResponse(reader))

    const onDone = vi.fn()
    const _controller = await createSSEStream('http://test/sse', {}, { onDone })

    await vi.runAllTimersAsync()

    expect(onDone).toHaveBeenCalledTimes(1)
  })

  // ═══════════════════════════════════════
  // getProgress
  // ═══════════════════════════════════════
  it('getProgress 返回最新进度', async () => {
    const chunks = [
      'data: {"type":"progress","progress":40}\n\n',
      'data: {"type":"progress","progress":80}\n\n',
      'data: {"type":"done","done":true}\n\n'
    ]
    const reader = createMockReader(chunks)
    mockAuthFetch.mockResolvedValue(createMockResponse(reader))

    const controller = await createSSEStream('http://test/sse', {}, {})

    await vi.runAllTimersAsync()

    expect(controller.getProgress()).toBe(80)
  })

  it('getProgress 初始值为 -1', async () => {
    const chunks = ['data: {"type":"done","done":true}\n\n']
    const reader = createMockReader(chunks)
    mockAuthFetch.mockResolvedValue(createMockResponse(reader))

    const controller = await createSSEStream('http://test/sse', {}, {})

    // 在流处理完成前，进度应该是 -1（没有 progress 事件）
    await vi.runAllTimersAsync()

    expect(controller.getProgress()).toBe(-1)
  })

  // ═══════════════════════════════════════
  // getLastEventId
  // ═══════════════════════════════════════
  it('getLastEventId 返回 id 行的值', async () => {
    const chunks = [
      'id: event-001\ndata: {"type":"progress","progress":50}\n\n',
      'id: event-002\ndata: {"type":"done","done":true}\n\n'
    ]
    const reader = createMockReader(chunks)
    mockAuthFetch.mockResolvedValue(createMockResponse(reader))

    const controller = await createSSEStream('http://test/sse', {}, {})

    await vi.runAllTimersAsync()

    expect(controller.getLastEventId()).toBe('event-002')
  })

  it('getLastEventId 无 id 行时返回 null', async () => {
    const chunks = ['data: {"type":"done","done":true}\n\n']
    const reader = createMockReader(chunks)
    mockAuthFetch.mockResolvedValue(createMockResponse(reader))

    const controller = await createSSEStream('http://test/sse', {}, {})

    await vi.runAllTimersAsync()

    expect(controller.getLastEventId()).toBeNull()
  })

  // ═══════════════════════════════════════
  // cancel
  // ═══════════════════════════════════════
  it('cancel 调用 abortController.abort()', async () => {
    // 创建一个永远不会自行完成的 reader
    const reader = {
      read: async () => {
        // 等待一个很长的延迟，让 cancel 有机会先执行
        return new Promise<{ done: boolean; value: undefined }>((resolve) => {
          setTimeout(() => resolve({ done: true, value: undefined }), 600000)
        })
      }
    }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    mockAuthFetch.mockResolvedValue(createMockResponse(reader as any))

    const onDone = vi.fn()
    const controller = await createSSEStream('http://test/sse', {}, { onDone })

    // 执行 cancel
    await controller.cancel()

    // onDone 应该被调用（cancel 内部会 notifyDoneOnce）
    expect(onDone).toHaveBeenCalled()
  })

  // ═══════════════════════════════════════
  // 多条消息在单个 chunk 中
  // ═══════════════════════════════════════
  it('单个 chunk 包含多条消息时全部解析', async () => {
    const chunk =
      'data: {"type":"progress","progress":10}\n\ndata: {"type":"progress","progress":20}\n\n'
    const reader = createMockReader([chunk])
    mockAuthFetch.mockResolvedValue(createMockResponse(reader))

    const onMessage = vi.fn()
    const _controller = await createSSEStream('http://test/sse', {}, { onMessage })

    await vi.runAllTimersAsync()

    expect(onMessage).toHaveBeenCalledTimes(2)
  })

  // ═══════════════════════════════════════
  // onError
  // ═══════════════════════════════════════
  it('HTTP 非 200 时调用 onError', async () => {
    const reader = createMockReader([])
    mockAuthFetch.mockResolvedValue(createMockResponse(reader, { ok: false, status: 500 }))

    const onError = vi.fn()
    const _controller = await createSSEStream('http://test/sse', {}, { onError })

    await vi.runAllTimersAsync()

    expect(onError).toHaveBeenCalled()
  })

  // ═══════════════════════════════════════
  // onResult
  // ═══════════════════════════════════════
  it('onResult 在收到 result 字段时被调用', async () => {
    const chunks = [
      'data: {"type":"progress","progress":100}\n\n',
      'data: {"type":"done","done":true,"result":{"answer":42}}\n\n'
    ]
    const reader = createMockReader(chunks)
    mockAuthFetch.mockResolvedValue(createMockResponse(reader))

    const onResult = vi.fn()
    const _controller = await createSSEStream('http://test/sse', {}, { onResult })

    await vi.runAllTimersAsync()

    expect(onResult).toHaveBeenCalledWith({ answer: 42 })
  })

  // ═══════════════════════════════════════
  // lastEventId 传入选项
  // ═══════════════════════════════════════
  it('传入 lastEventId 选项作为初始值', async () => {
    const chunks = ['data: {"type":"done","done":true}\n\n']
    const reader = createMockReader(chunks)
    mockAuthFetch.mockResolvedValue(createMockResponse(reader))

    const controller = await createSSEStream(
      'http://test/sse',
      {},
      {},
      { lastEventId: 'initial-id' }
    )

    // 还没收到新 id 之前，getLastEventId 返回初始值
    expect(controller.getLastEventId()).toBe('initial-id')
  })
})

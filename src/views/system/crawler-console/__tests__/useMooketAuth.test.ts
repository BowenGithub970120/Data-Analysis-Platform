/**
 * useMooketAuth — 缺陷① 逻辑层守卫（B14~B16，SPEC §3.14 第 5 条①）
 *
 * 断言核心：拦截分支下 `startCrawler` **不发出**（不发出请求即守卫生效）。
 * 覆盖：
 * - B14 牛肉运行中 handleMooketStart('猪') → 不发出 + 「已有牛肉任务运行中，请先停止」
 * - B15 mooketStopping === true → 牛/猪/禽均被拦 + 「正在停止中，请稍候」
 * - B16 cat 缺省（'all'）与牛/猪/禽互斥 → 不发出；无互斥时 '牛'/'猪'/'禽' 注入 product_category
 * - 守卫纯函数允许分支返回 null
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'

vi.mock('@/utils/element', () => ({
  ElMessage: { success: vi.fn(), warning: vi.fn(), error: vi.fn(), info: vi.fn() }
}))

const startCrawlerMock = vi.fn(async () => ({ success: true }))
const stopCrawlerMock = vi.fn(async () => ({ success: true }))
const getAllCrawlerStatusMock = vi.fn(async () => ({}))
const getCrawlerConfigMock = vi.fn(async () => ({}))

vi.mock('@/api/system/crawler-manage', () => ({
  startCrawler: (...args: unknown[]) => startCrawlerMock(...(args as [])),
  stopCrawler: (...args: unknown[]) => stopCrawlerMock(...(args as [])),
  getAllCrawlerStatus: () => getAllCrawlerStatusMock(),
  getCrawlerConfig: () => getCrawlerConfigMock(),
  getMooketAuthStatus: vi.fn(async () => ({
    has_auth: false,
    captured_at: null,
    has_local_storage: false,
    has_cookies: false
  })),
  deleteMooketAuth: vi.fn(),
  getMooketQrcodeStatus: vi.fn(),
  startMooketQrcodeLogin: vi.fn(),
  startMooketManualLogin: vi.fn(),
  confirmMooketQrcodeLogin: vi.fn()
}))

import { ElMessage } from '@/utils/element'
import { mooketStartGuard, useMooketAuth } from '../useMooketAuth'

describe('mooketStartGuard · 纯函数', () => {
  it('B14 另一分类在跑 → 「已有{牛}任务运行中，请先停止」（逐字）', () => {
    expect(mooketStartGuard('牛', false, '猪')).toBe('已有牛肉任务运行中，请先停止')
    expect(mooketStartGuard('猪', false, '牛')).toBe('已有猪肉任务运行中，请先停止')
    expect(mooketStartGuard('禽', false, '牛')).toBe('已有禽肉任务运行中，请先停止')
    expect(mooketStartGuard('牛', false, '禽')).toBe('已有牛肉任务运行中，请先停止')
  })

  it('B15 停止中 → 「正在停止中，请稍候」（牛/猪/禽均拦，优先于分类判断）', () => {
    expect(mooketStartGuard('', true, '牛')).toBe('正在停止中，请稍候')
    expect(mooketStartGuard('牛', true, '猪')).toBe('正在停止中，请稍候')
    expect(mooketStartGuard('禽', true, '禽')).toBe('正在停止中，请稍候')
  })

  it("B16 'all' 分类读作「全品类」，与牛/猪/禽互斥", () => {
    expect(mooketStartGuard('all', false, '牛')).toBe('已有全品类任务运行中，请先停止')
    expect(mooketStartGuard('all', false, '禽')).toBe('已有全品类任务运行中，请先停止')
  })

  it('无互斥时允许启动（返回 null）', () => {
    expect(mooketStartGuard('', false, '牛')).toBeNull()
    expect(mooketStartGuard('', false)).toBeNull()
  })
})

describe('useMooketAuth · handleMooketStart 入口守卫（不发出请求断言）', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.useFakeTimers()
  })

  function setup(runningCategory: string, stopping: boolean) {
    const auth = useMooketAuth()
    // 直接注入互斥三态（模拟运行中 / 停止中）
    ;(auth as unknown as { mooketRunningCategory: { value: string } }).mooketRunningCategory.value =
      runningCategory
    ;(auth as unknown as { mooketStopping: { value: boolean } }).mooketStopping.value = stopping
    return auth
  }

  it('B14 牛肉运行中调用 handleMooketStart("猪") → 不发出 startCrawler', async () => {
    const auth = setup('牛', false)
    const allowed = await auth.handleMooketStart('猪')
    expect(allowed).toBe(false)
    expect(startCrawlerMock).not.toHaveBeenCalled()
    expect(ElMessage.warning).toHaveBeenCalledWith('已有牛肉任务运行中，请先停止')
  })

  it('B14 禽肉运行中调用 handleMooketStart("牛") → 不发出 startCrawler', async () => {
    const auth = setup('禽', false)
    expect(await auth.handleMooketStart('牛')).toBe(false)
    expect(startCrawlerMock).not.toHaveBeenCalled()
    expect(ElMessage.warning).toHaveBeenCalledWith('已有禽肉任务运行中，请先停止')
  })

  it('B15 停止中 → 牛/猪/禽均被拦，不发出 startCrawler', async () => {
    const auth = setup('', true)
    expect(await auth.handleMooketStart('牛')).toBe(false)
    expect(await auth.handleMooketStart('猪')).toBe(false)
    expect(await auth.handleMooketStart('禽')).toBe(false)
    expect(startCrawlerMock).not.toHaveBeenCalled()
    expect(ElMessage.warning).toHaveBeenCalledWith('正在停止中，请稍候')
  })

  it("B16 cat 缺省（'all'）与牛/猪互斥 → 不发出 startCrawler", async () => {
    const auth = setup('猪', false)
    expect(await auth.handleMooketStart()).toBe(false)
    expect(startCrawlerMock).not.toHaveBeenCalled()
    expect(ElMessage.warning).toHaveBeenCalledWith('已有猪肉任务运行中，请先停止')
  })

  it('无互斥时正常启动：牛/猪/禽注入 product_category，缺省不注入（609-611 语义保留）', async () => {
    const auth = setup('', false)
    const clear = () => {
      auth.mooketPendingCategory.value = ''
      auth.mooketRunningCategory.value = ''
    }
    expect(await auth.handleMooketStart('牛')).toBe(true)
    expect(startCrawlerMock).toHaveBeenLastCalledWith('mooket', { product_category: '牛' })
    clear()
    expect(await auth.handleMooketStart('猪')).toBe(true)
    expect(startCrawlerMock).toHaveBeenLastCalledWith('mooket', { product_category: '猪' })
    clear()
    expect(await auth.handleMooketStart('禽')).toBe(true)
    expect(startCrawlerMock).toHaveBeenLastCalledWith('mooket', { product_category: '禽' })
    clear()
    expect(await auth.handleMooketStart()).toBe(true)
    expect(startCrawlerMock).toHaveBeenLastCalledWith('mooket', {})
    // 三态记录：'all' 同样覆盖（现网 625-626 语义）
    expect(auth.mooketRunningCategory.value).toBe('all')
    expect(auth.mooketPendingCategory.value).toBe('all')
  })

  it('handleMooketStop 置 mooketStopping，失败时回滚', async () => {
    const auth = setup('', false)
    await auth.handleMooketStop()
    expect(stopCrawlerMock).toHaveBeenCalledWith('mooket')
    expect(auth.mooketStopping.value).toBe(true)

    stopCrawlerMock.mockRejectedValueOnce(new Error('fail'))
    await auth.handleMooketStop()
    expect(auth.mooketStopping.value).toBe(false)
  })

  it('syncFromTick：运行→空闲沿清三态并触发 onIdleEdge', async () => {
    const idleEdge = vi.fn()
    const auth = useMooketAuth({ onIdleEdge: idleEdge })
    ;(auth as unknown as { mooketRunning: { value: boolean } }).mooketRunning.value = true
    auth.mooketRunningCategory.value = '牛'
    auth.syncFromTick(false)
    expect(auth.mooketRunning.value).toBe(false)
    expect(auth.mooketRunningCategory.value).toBe('')
    expect(auth.mooketStopping.value).toBe(false)
    expect(idleEdge).toHaveBeenCalled()
  })
})

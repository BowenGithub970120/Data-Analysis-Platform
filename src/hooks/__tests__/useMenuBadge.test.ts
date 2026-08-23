import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { createApp, defineComponent, h, nextTick } from 'vue'
import { createPinia, setActivePinia } from 'pinia'

// Mock logger
vi.mock('@/utils/logger', () => ({
  logger: {
    info: vi.fn(),
    error: vi.fn(),
    warn: vi.fn(),
    debug: vi.fn(),
    log: vi.fn()
  }
}))

// Mock quant-monitor API
const { summaryMock } = vi.hoisted(() => ({
  summaryMock: vi.fn()
}))
vi.mock('@/api/quant/quant-monitor', () => ({
  quantMonitorApi: {
    summary: summaryMock
  }
}))

// Mock auth service to prevent useSupabase import chain
vi.mock('@/services/auth/authService', () => ({
  useSupabase: () => ({ supabase: {} }),
  supabase: {}
}))

// Mock router to avoid heavy import chain
vi.mock('@/router', () => ({
  default: { push: vi.fn(), replace: vi.fn() },
  HOME_PAGE_PATH: '/home',
  router: { push: vi.fn(), replace: vi.fn() }
}))

// Mock utils to prevent i18n/auth import chain
vi.mock('@/utils', () => ({
  getFirstMenuPath: () => '/home'
}))

import { useMenuBadge } from '@/composables/useMenuBadge'
import { useMenuStore } from '@/store/modules/menu'
import { logger } from '@/utils/logger'

describe('composables/useMenuBadge', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.useFakeTimers()
    vi.clearAllMocks()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  function mountComposable() {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const result: any = {}
    const TestComponent = defineComponent({
      setup() {
        Object.assign(result, useMenuBadge())
        return () => h('div')
      }
    })
    const app = createApp(TestComponent)
    app.use(createPinia())
    const host = document.createElement('div')
    app.mount(host)
    return { result: result as ReturnType<typeof useMenuBadge>, app }
  }

  it('refreshAlertBadge: sets text badge when today_alerts > 0', async () => {
    summaryMock.mockResolvedValue({
      alerts: { today_alert_total: 5 }
    })
    const { result, app } = mountComposable()
    const menuStore = useMenuStore()

    await result.refreshAlertBadge()
    await nextTick()

    expect(menuStore.getMenuBadge('/quant-analysis/monitor')?.showTextBadge).toBe('5')
    app.unmount()
  })

  it('refreshAlertBadge: shows 99+ when alerts exceed 99', async () => {
    summaryMock.mockResolvedValue({
      alerts: { today_alert_total: 150 }
    })
    const { result, app } = mountComposable()
    const menuStore = useMenuStore()

    await result.refreshAlertBadge()
    await nextTick()

    expect(menuStore.getMenuBadge('/quant-analysis/monitor')?.showTextBadge).toBe('99+')
    app.unmount()
  })

  it('refreshAlertBadge: clears badge when today_alerts is 0', async () => {
    summaryMock.mockResolvedValue({
      alerts: { today_alert_total: 0 }
    })
    const { result, app } = mountComposable()
    const menuStore = useMenuStore()

    // First set a badge, then clear it
    menuStore.setMenuBadge('/quant-analysis/monitor', { showTextBadge: '3' })
    await result.refreshAlertBadge()
    await nextTick()

    expect(menuStore.getMenuBadge('/quant-analysis/monitor')).toBeUndefined()
    app.unmount()
  })

  it('refreshAlertBadge: handles API error gracefully', async () => {
    summaryMock.mockRejectedValue(new Error('Network error'))
    const { result, app } = mountComposable()

    await expect(result.refreshAlertBadge()).resolves.toBeUndefined()
    app.unmount()
  })

  it('refreshAlertBadge: handles missing alerts field', async () => {
    summaryMock.mockResolvedValue({})
    const { result, app } = mountComposable()
    const menuStore = useMenuStore()

    await result.refreshAlertBadge()
    await nextTick()

    expect(menuStore.getMenuBadge('/quant-analysis/monitor')).toBeUndefined()
    app.unmount()
  })

  it('startBadgeRefresh: starts interval and calls refresh immediately', async () => {
    summaryMock.mockResolvedValue({
      alerts: { today_alert_total: 2 }
    })
    const { result, app } = mountComposable()

    result.startBadgeRefresh(1000)

    // Immediate call happens
    await vi.advanceTimersByTimeAsync(0)
    expect(summaryMock).toHaveBeenCalledTimes(1)

    // After interval, should be called again
    await vi.advanceTimersByTimeAsync(1000)
    expect(summaryMock).toHaveBeenCalledTimes(2)

    result.stopBadgeRefresh()
    app.unmount()
  })

  it('startBadgeRefresh: uses default interval of 60000ms', async () => {
    summaryMock.mockResolvedValue({
      alerts: { today_alert_total: 1 }
    })
    const { result, app } = mountComposable()

    result.startBadgeRefresh()

    await vi.advanceTimersByTimeAsync(0)
    expect(summaryMock).toHaveBeenCalledTimes(1)

    // 30s → no extra call
    await vi.advanceTimersByTimeAsync(30000)
    expect(summaryMock).toHaveBeenCalledTimes(1)

    // 60s → second call
    await vi.advanceTimersByTimeAsync(30000)
    expect(summaryMock).toHaveBeenCalledTimes(2)

    result.stopBadgeRefresh()
    app.unmount()
  })

  it('stopBadgeRefresh: stops the interval', async () => {
    summaryMock.mockResolvedValue({
      alerts: { today_alert_total: 1 }
    })
    const { result, app } = mountComposable()

    result.startBadgeRefresh(1000)
    await vi.advanceTimersByTimeAsync(0)
    expect(summaryMock).toHaveBeenCalledTimes(1)

    result.stopBadgeRefresh()

    await vi.advanceTimersByTimeAsync(5000)
    expect(summaryMock).toHaveBeenCalledTimes(1)

    app.unmount()
  })

  it('stopBadgeRefresh: logs info when stopping', async () => {
    summaryMock.mockResolvedValue({
      alerts: { today_alert_total: 1 }
    })
    const { result, app } = mountComposable()

    result.startBadgeRefresh(1000)
    await vi.advanceTimersByTimeAsync(0)

    result.stopBadgeRefresh()
    expect(logger.info).toHaveBeenCalledWith(expect.stringContaining('角标自动刷新已停止'))

    app.unmount()
  })

  it('stopBadgeRefresh: no-op when timer was not started', () => {
    const { result, app } = mountComposable()

    result.stopBadgeRefresh()
    // Should not throw, should not log
    expect(logger.info).not.toHaveBeenCalledWith(expect.stringContaining('角标自动刷新已停止'))

    app.unmount()
  })

  it('refreshAllBadges: calls refreshAlertBadge', async () => {
    summaryMock.mockResolvedValue({
      alerts: { today_alert_total: 7 }
    })
    const { result, app } = mountComposable()

    await result.refreshAllBadges()
    expect(summaryMock).toHaveBeenCalledTimes(1)

    app.unmount()
  })

  it('auto-cleanup on unmount: stops refresh timer', async () => {
    summaryMock.mockResolvedValue({
      alerts: { today_alert_total: 1 }
    })
    const { result, app } = mountComposable()

    result.startBadgeRefresh(1000)
    await vi.advanceTimersByTimeAsync(0)
    expect(summaryMock).toHaveBeenCalledTimes(1)

    // Unmount should trigger onUnmounted → stopBadgeRefresh
    app.unmount()

    await vi.advanceTimersByTimeAsync(5000)
    expect(summaryMock).toHaveBeenCalledTimes(1)
  })

  it('startBadgeRefresh: logs info on start', async () => {
    summaryMock.mockResolvedValue({
      alerts: { today_alert_total: 1 }
    })
    const { result, app } = mountComposable()

    result.startBadgeRefresh(5000)
    expect(logger.info).toHaveBeenCalledWith(expect.stringContaining('角标自动刷新已启动'))
    expect(logger.info).toHaveBeenCalledWith(expect.stringContaining('5000ms'))

    result.stopBadgeRefresh()
    app.unmount()
  })

  it('startBadgeRefresh: handles initial refresh error without crashing', async () => {
    // refreshAlertBadge has internal try/catch, so errors are swallowed via console.error
    // The .catch() in startBadgeRefresh only fires if refreshAlertBadge itself rejects
    // Since it never rejects, we just verify no crash and summary is called
    summaryMock.mockRejectedValue(new Error('Initial fail'))
    const { result, app } = mountComposable()

    result.startBadgeRefresh(1000)

    // Advance past the immediate call
    await vi.advanceTimersByTimeAsync(0)
    expect(summaryMock).toHaveBeenCalledTimes(1)

    result.stopBadgeRefresh()
    app.unmount()
  })

  it('startBadgeRefresh: handles periodic refresh error gracefully', async () => {
    // refreshAlertBadge has internal try/catch, errors are swallowed
    // So the periodic timer keeps running even if API fails
    summaryMock.mockRejectedValue(new Error('Periodic fail'))

    const { result, app } = mountComposable()

    result.startBadgeRefresh(1000)

    // First (immediate) call
    await vi.advanceTimersByTimeAsync(0)
    expect(summaryMock).toHaveBeenCalledTimes(1)

    // Second (timer) call - should still work (not crash)
    await vi.advanceTimersByTimeAsync(1000)
    expect(summaryMock).toHaveBeenCalledTimes(2)

    result.stopBadgeRefresh()
    app.unmount()
  })
})

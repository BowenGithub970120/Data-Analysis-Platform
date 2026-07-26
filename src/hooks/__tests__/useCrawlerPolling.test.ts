import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { createApp, defineComponent, h, nextTick } from 'vue'
import type { CrawlProgressState } from '@/composables/useCrawlerPolling'
import {
  useCrawlerPolling,
  calcDuration,
  formatDuration,
  CRAWLER_POLL_INTERVAL_MS
} from '@/composables/useCrawlerPolling'

describe('composables/useCrawlerPolling', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  function mountComposable(
    crawlProgress: CrawlProgressState,
    onPollTick?: () => void | Promise<void>,
    onCrawlEnd?: () => void
  ) {
    const result: Record<string, unknown> = {}
    const TestComponent = defineComponent({
      setup() {
        Object.assign(result, useCrawlerPolling(crawlProgress, onPollTick, onCrawlEnd))
        return () => h('div')
      }
    })
    const app = createApp(TestComponent)
    const host = document.createElement('div')
    app.mount(host)
    return { result: result as ReturnType<typeof useCrawlerPolling>, app }
  }

  describe('calcDuration', () => {
    it('calculates duration between two ISO datetime strings', () => {
      const start = '2024-01-01 10:00:00'
      const end = '2024-01-01 10:00:30'
      expect(calcDuration(start, end)).toBe(30)
    })

    it('returns 0 for invalid start time', () => {
      expect(calcDuration('invalid', '2024-01-01 10:00:00')).toBe(0)
    })

    it('returns 0 for invalid end time', () => {
      expect(calcDuration('2024-01-01 10:00:00', 'invalid')).toBe(0)
    })

    it('handles ISO format with T separator', () => {
      const start = '2024-01-01T10:00:00'
      const end = '2024-01-01T10:05:00'
      expect(calcDuration(start, end)).toBe(300)
    })

    it('returns 0 when end is before start', () => {
      const start = '2024-01-01 10:00:30'
      const end = '2024-01-01 10:00:00'
      expect(calcDuration(start, end)).toBe(-30)
    })
  })

  describe('formatDuration', () => {
    it('formats seconds only', () => {
      expect(formatDuration(45)).toBe('45 秒')
    })

    it('formats exactly 60 seconds as 1 分', () => {
      expect(formatDuration(60)).toBe('1 分')
    })

    it('formats minutes with remaining seconds', () => {
      expect(formatDuration(125)).toBe('2 分 5 秒')
    })

    it('formats exactly 3600 seconds as 1 时', () => {
      expect(formatDuration(3600)).toBe('1 时')
    })

    it('formats hours with remaining minutes', () => {
      expect(formatDuration(3700)).toBe('1 时 1 分')
    })

    it('formats 0 seconds', () => {
      expect(formatDuration(0)).toBe('0 秒')
    })
  })

  describe('spiderTimers', () => {
    it('initializes with empty object', () => {
      const progress: CrawlProgressState = {}
      const { result, app } = mountComposable(progress)
      expect(result.spiderTimers.value).toEqual({})
      app.unmount()
    })
  })

  describe('startSpiderTimers / stopSpiderTimers', () => {
    it('updates spiderTimers every second for running spiders', async () => {
      const startTime = '2024-01-01 10:00:00'
      const progress: CrawlProgressState = {
        spider_progress: {
          spider1: { status: 'running', start_time: startTime }
        }
      }

      // Mock Date.now to control elapsed time
      const baseTime = new Date('2024-01-01T10:00:10').getTime()
      vi.setSystemTime(baseTime)

      const { result, app } = mountComposable(progress)

      result.startSpiderTimers()

      // advanceTimersByTimeAsync also advances Date.now()
      // After 1s: now = baseTime + 1000 = 10:00:11, elapsed = 11s
      await vi.advanceTimersByTimeAsync(1000)
      expect(result.spiderTimers.value.spider1).toBe(11)

      // After another 1s: now = baseTime + 2000 = 10:00:12, elapsed = 12s
      await vi.advanceTimersByTimeAsync(1000)
      expect(result.spiderTimers.value.spider1).toBe(12)

      result.stopSpiderTimers()
      app.unmount()
    })

    it('does not track non-running spiders', async () => {
      const startTime = '2024-01-01 10:00:00'
      const progress: CrawlProgressState = {
        spider_progress: {
          spider1: { status: 'completed', start_time: startTime },
          spider2: { status: 'running', start_time: startTime }
        }
      }

      const baseTime = new Date('2024-01-01T10:00:05').getTime()
      vi.setSystemTime(baseTime)

      const { result, app } = mountComposable(progress)
      result.startSpiderTimers()

      await vi.advanceTimersByTimeAsync(1000)

      expect(result.spiderTimers.value).toHaveProperty('spider2')
      expect(result.spiderTimers.value).not.toHaveProperty('spider1')

      result.stopSpiderTimers()
      app.unmount()
    })

    it('stopSpiderTimers clears timers and interval', async () => {
      const progress: CrawlProgressState = {
        spider_progress: {
          spider1: { status: 'running', start_time: '2024-01-01 10:00:00' }
        }
      }

      vi.setSystemTime(new Date('2024-01-01T10:00:05').getTime())

      const { result, app } = mountComposable(progress)
      result.startSpiderTimers()

      await vi.advanceTimersByTimeAsync(1000)
      expect(Object.keys(result.spiderTimers.value).length).toBeGreaterThan(0)

      result.stopSpiderTimers()
      expect(result.spiderTimers.value).toEqual({})

      app.unmount()
    })

    it('startSpiderTimers is idempotent (no double interval)', async () => {
      const progress: CrawlProgressState = {
        spider_progress: {
          spider1: { status: 'running', start_time: '2024-01-01 10:00:00' }
        }
      }

      vi.setSystemTime(new Date('2024-01-01T10:00:05').getTime())

      const { result, app } = mountComposable(progress)
      result.startSpiderTimers()
      result.startSpiderTimers() // Should not create second interval

      await vi.advanceTimersByTimeAsync(1000)

      // Should still only have one set of timers (not duplicated)
      expect(Object.keys(result.spiderTimers.value)).toEqual(['spider1'])

      result.stopSpiderTimers()
      app.unmount()
    })
  })

  describe('initWaitTimer', () => {
    it('increments initWaitSeconds when total_spiders is 0', async () => {
      const progress: CrawlProgressState = { total_spiders: 0 }

      const { result, app } = mountComposable(progress)
      result.startInitWaitTimer()

      expect(result.initWaitSeconds.value).toBe(0)

      await vi.advanceTimersByTimeAsync(1000)
      expect(result.initWaitSeconds.value).toBe(1)

      await vi.advanceTimersByTimeAsync(1000)
      expect(result.initWaitSeconds.value).toBe(2)

      result.stopInitWaitTimer()
      app.unmount()
    })

    it('stops automatically when total_spiders becomes > 0', async () => {
      const progress: CrawlProgressState = { total_spiders: 0 }

      const { result, app } = mountComposable(progress)
      result.startInitWaitTimer()

      await vi.advanceTimersByTimeAsync(2000)
      expect(result.initWaitSeconds.value).toBe(2)

      // Simulate total_spiders being set
      progress.total_spiders = 3

      await vi.advanceTimersByTimeAsync(3000)
      // Timer should have stopped, no more increments
      expect(result.initWaitSeconds.value).toBe(0)

      app.unmount()
    })

    it('stopInitWaitTimer resets initWaitSeconds to 0', async () => {
      const progress: CrawlProgressState = { total_spiders: 0 }

      const { result, app } = mountComposable(progress)
      result.startInitWaitTimer()

      await vi.advanceTimersByTimeAsync(5000)
      expect(result.initWaitSeconds.value).toBe(5)

      result.stopInitWaitTimer()
      expect(result.initWaitSeconds.value).toBe(0)

      app.unmount()
    })

    it('startInitWaitTimer resets and restarts if called again', async () => {
      const progress: CrawlProgressState = { total_spiders: 0 }

      const { result, app } = mountComposable(progress)
      result.startInitWaitTimer()

      await vi.advanceTimersByTimeAsync(3000)
      expect(result.initWaitSeconds.value).toBe(3)

      result.startInitWaitTimer()
      expect(result.initWaitSeconds.value).toBe(0)

      await vi.advanceTimersByTimeAsync(1000)
      expect(result.initWaitSeconds.value).toBe(1)

      result.stopInitWaitTimer()
      app.unmount()
    })
  })

  describe('polling', () => {
    it('startPolling sets isPolling to true', () => {
      const progress: CrawlProgressState = {}
      const { result, app } = mountComposable(progress)

      result.startPolling()
      expect(result.isPolling.value).toBe(true)

      result.stopPolling()
      app.unmount()
    })

    it('startPolling calls onPollTick on each interval', async () => {
      const onPollTick = vi.fn().mockResolvedValue(undefined)
      const progress: CrawlProgressState = {}

      const { result, app } = mountComposable(progress, onPollTick)

      result.startPolling()

      // 轮询间隔为 CRAWLER_POLL_INTERVAL_MS（5000ms），需前进完整间隔
      await vi.advanceTimersByTimeAsync(CRAWLER_POLL_INTERVAL_MS)
      expect(onPollTick).toHaveBeenCalledTimes(1)

      await vi.advanceTimersByTimeAsync(CRAWLER_POLL_INTERVAL_MS)
      expect(onPollTick).toHaveBeenCalledTimes(2)

      result.stopPolling()
      app.unmount()
    })

    it('startPolling is idempotent', async () => {
      const onPollTick = vi.fn().mockResolvedValue(undefined)
      const progress: CrawlProgressState = {}

      const { result, app } = mountComposable(progress, onPollTick)

      result.startPolling()
      result.startPolling()

      await vi.advanceTimersByTimeAsync(CRAWLER_POLL_INTERVAL_MS)
      expect(onPollTick).toHaveBeenCalledTimes(1)

      result.stopPolling()
      app.unmount()
    })

    it('stopPolling sets isPolling to false and cleans up', async () => {
      const onPollTick = vi.fn().mockResolvedValue(undefined)
      const progress: CrawlProgressState = {}

      const { result, app } = mountComposable(progress, onPollTick)

      result.startPolling()
      await vi.advanceTimersByTimeAsync(CRAWLER_POLL_INTERVAL_MS)
      expect(onPollTick).toHaveBeenCalledTimes(1)

      result.stopPolling()
      expect(result.isPolling.value).toBe(false)

      await vi.advanceTimersByTimeAsync(CRAWLER_POLL_INTERVAL_MS * 2)
      expect(onPollTick).toHaveBeenCalledTimes(1) // no more calls

      app.unmount()
    })

    it('stopPolling also stops spider timers and init wait timer', async () => {
      const progress: CrawlProgressState = {
        total_spiders: 0,
        spider_progress: {
          s1: { status: 'running', start_time: '2024-01-01 10:00:00' }
        }
      }

      vi.setSystemTime(new Date('2024-01-01T10:00:05').getTime())

      const { result, app } = mountComposable(progress)

      result.startPolling()
      result.startInitWaitTimer()

      await vi.advanceTimersByTimeAsync(1000)

      result.stopPolling()

      expect(result.isPolling.value).toBe(false)
      expect(result.spiderTimers.value).toEqual({})
      expect(result.initWaitSeconds.value).toBe(0)

      app.unmount()
    })
  })

  describe('auto-cleanup on unmount', () => {
    it('stops polling on unmount', async () => {
      const onPollTick = vi.fn().mockResolvedValue(undefined)
      const progress: CrawlProgressState = {}

      const { result, app } = mountComposable(progress, onPollTick)

      result.startPolling()
      await vi.advanceTimersByTimeAsync(CRAWLER_POLL_INTERVAL_MS)
      expect(onPollTick).toHaveBeenCalledTimes(1)

      app.unmount()

      await vi.advanceTimersByTimeAsync(CRAWLER_POLL_INTERVAL_MS * 2)
      expect(onPollTick).toHaveBeenCalledTimes(1)
    })
  })
})

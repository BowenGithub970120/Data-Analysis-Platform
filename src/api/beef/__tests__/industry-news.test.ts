/**
 * src/api/beef 模块 API 测试
 *
 * 覆盖：beef-cattle, industry-news, beefo-data, article-sqlite
 *
 * 策略：
 *  - mock @/utils/http/api-base 的 createApi / createRawApi，返回同一个 mock 客户端
 *  - mock @/utils/http/auth-fetch 的 authFetch，返回 mock Response
 *  - mock 辅助工具（logger / getErrorMessage）
 *  - 验证请求构造（method + path + params + body）和响应处理
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// ── 共享 mock 客户端（必须用 vi.hoisted 提升，避免 vi.mock 工厂引用未初始化变量）──
const { mockClient, mockAuthFetch } = vi.hoisted(() => {
  const mockClient = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    del: vi.fn(),
    req: vi.fn()
  }
  const mockAuthFetch = vi.fn()
  return { mockClient, mockAuthFetch }
})

vi.mock('@/utils/http/api-base', () => ({
  createApi: vi.fn(() => mockClient),
  createRawApi: vi.fn(() => mockClient)
}))

vi.mock('@/utils/http/auth-fetch', () => ({
  authFetch: mockAuthFetch
}))

// ── mock 辅助工具 ─────────────────────────────────────────────────────────────
vi.mock('@/utils/logger', () => ({
  logger: { error: vi.fn(), warn: vi.fn(), info: vi.fn(), debug: vi.fn() }
}))

vi.mock('@/utils/error', () => ({
  getErrorMessage: vi.fn((e: unknown) => (e instanceof Error ? e.message : String(e)))
}))

// ── 导入被测模块 ──────────────────────────────────────────────────────────────
import * as industryNews from '../industry-news'

// ═══════════════════════════════════════════════════════════════════════════════
// beef-crawler.ts
// ═══════════════════════════════════════════════════════════════════════════════

describe('beef-crawler.ts', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('fetchArticleStats', () => {
    it('调用 GET /stats', async () => {
      const stats = { total: 100, today_new: 5, source_count: 3 }
      mockClient.get.mockResolvedValueOnce(stats)
      const result = await industryNews.fetchArticleStats()
      expect(mockClient.get).toHaveBeenCalledWith('/stats')
      expect(result).toEqual(stats)
    })
  })

  describe('fetchCrawlerStatus', () => {
    it('调用 GET /status', async () => {
      const status = { running: true, state: 'crawling' }
      mockClient.get.mockResolvedValueOnce(status)
      const result = await industryNews.fetchCrawlerStatus()
      expect(mockClient.get).toHaveBeenCalledWith('/status')
      expect(result).toEqual(status)
    })
  })

  describe('fetchCrawlerProgress', () => {
    it('调用 GET /progress', async () => {
      const progress = { percent: 50 }
      mockClient.get.mockResolvedValueOnce(progress)
      await industryNews.fetchCrawlerProgress()
      expect(mockClient.get).toHaveBeenCalledWith('/progress')
    })
  })

  describe('fetchCrawlerLogs', () => {
    it('默认 limit=50 调用 GET /logs', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await industryNews.fetchCrawlerLogs()
      expect(mockClient.get).toHaveBeenCalledWith('/logs', { limit: '50' })
    })

    it('自定义 limit 传入 query', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await industryNews.fetchCrawlerLogs(100)
      expect(mockClient.get).toHaveBeenCalledWith('/logs', { limit: '100' })
    })
  })

  describe('fetchSchedulerConfig', () => {
    it('调用 GET /schedule/config', async () => {
      mockClient.get.mockResolvedValueOnce({ enabled: true })
      await industryNews.fetchSchedulerConfig()
      expect(mockClient.get).toHaveBeenCalledWith('/schedule/config')
    })
  })

  describe('saveSchedulerConfig', () => {
    it('调用 POST /schedule/config', async () => {
      const config = { enabled: true, cron: '0 * * * *' }
      mockClient.post.mockResolvedValueOnce({ ok: true })
      await industryNews.saveSchedulerConfig(config)
      expect(mockClient.post).toHaveBeenCalledWith('/schedule/config', config)
    })
  })

  describe('triggerCrawl', () => {
    it('无参数时 POST 空 body', async () => {
      mockClient.post.mockResolvedValueOnce({ triggered: true })
      await industryNews.triggerCrawl()
      expect(mockClient.post).toHaveBeenCalledWith('/crawl', {})
    })

    it('有参数时 POST 参数 body', async () => {
      mockClient.post.mockResolvedValueOnce({ triggered: true })
      await industryNews.triggerCrawl({ source: 'wechat' })
      expect(mockClient.post).toHaveBeenCalledWith('/crawl', { source: 'wechat' })
    })
  })

  describe('stopCrawl', () => {
    it('调用 POST /stop', async () => {
      mockClient.post.mockResolvedValueOnce({ stopped: true })
      await industryNews.stopCrawl()
      expect(mockClient.post).toHaveBeenCalledWith('/stop')
    })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// beefo-data.ts（createRawApi）
// ═══════════════════════════════════════════════════════════════════════════════

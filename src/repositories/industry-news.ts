/**
 * Beef Crawler Repository — 资讯爬虫领域数据访问层
 * 封装 @/api/beef/industry-news 调用，解耦 Store 与 API 直连
 */
import {
  fetchArticleStats,
  fetchCrawlerStatus,
  fetchCrawlerProgress,
  fetchCrawlerLogs,
  fetchSchedulerConfig,
  saveSchedulerConfig,
  triggerCrawl,
  stopCrawl
} from '@/api/beef/industry-news'

export class IndustryNewsRepository {
  // ─── 统计 ─────────────────────────────────────────────────────────────────
  async getStats() {
    return await fetchArticleStats()
  }

  // ─── 状态 ─────────────────────────────────────────────────────────────────
  async getStatus() {
    return await fetchCrawlerStatus()
  }

  async getProgress() {
    return await fetchCrawlerProgress()
  }

  async getLogs(limit = 50) {
    return await fetchCrawlerLogs(limit)
  }

  // ─── 调度 ─────────────────────────────────────────────────────────────────
  async getScheduleConfig() {
    return await fetchSchedulerConfig()
  }

  async updateScheduleConfig(config: Record<string, unknown>) {
    return await saveSchedulerConfig(config)
  }

  // ─── 控制 ─────────────────────────────────────────────────────────────────
  async startCrawl(params?: Record<string, unknown>) {
    return await triggerCrawl(params)
  }

  async abortCrawl() {
    return await stopCrawl()
  }
}

let _instance: IndustryNewsRepository | null = null
export const useIndustryNewsRepository = () => {
  if (!_instance) _instance = new IndustryNewsRepository()
  return _instance
}

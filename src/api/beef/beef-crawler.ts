/**
 * Beef Crawler API — 资讯爬虫数据访问层
 *
 * 路由前缀：
 *   /api/v1/beef/articles/*     → BEEF_ARTICLES（统计类）
 *   /api/v1/article-crawler/*   → ARTICLE_CRAWLER（控制类）
 */
import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

// ─── 统计 API（beef articles 域）────────────────────────────────────────────
const _stats = createApi(API_PREFIX.BEEF_ARTICLES)

/** 资讯爬虫统计数据结构 */
export interface ArticleStats {
  total?: number
  today_new?: number
  source_count?: number
  last_crawl_time?: string
  categories?: Array<{ name: string; count: number }>
  sources?: Array<{ name: string; count: number }>
}

/** 获取资讯爬虫统计数据 */
export function fetchArticleStats(): Promise<ArticleStats> {
  return _stats.get<ArticleStats>('/stats')
}

// ─── 爬虫控制 API（article-crawler 域）─────────────────────────────────────
const _crawler = createApi(API_PREFIX.ARTICLE_CRAWLER)

/** 获取爬虫运行状态 */
export function fetchCrawlerStatus() {
  return _crawler.get('/status')
}

/** 获取爬取进度详情 */
export function fetchCrawlerProgress() {
  return _crawler.get('/progress')
}

/** 获取爬取日志 */
export function fetchCrawlerLogs(limit = 50) {
  return _crawler.get('/logs', { limit: String(limit) })
}

/** 获取调度配置 */
export function fetchSchedulerConfig() {
  return _crawler.get('/schedule/config')
}

/** 保存调度配置 */
export function saveSchedulerConfig(config: Record<string, unknown>) {
  return _crawler.post('/schedule/config', config)
}

/** 触发资讯爬虫 */
export function triggerCrawl(params?: Record<string, unknown>) {
  return _crawler.post('/crawl', params ?? {})
}

/** 停止资讯爬虫 */
export function stopCrawl() {
  return _crawler.post('/stop')
}

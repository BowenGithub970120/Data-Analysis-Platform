/**
 * 牛肉行情爬虫控制 API
 * 封装对 beef-cattle 后端服务（本地 Flask，端口 5000）的调用
 *
 * 后端路由前缀统一为 /api，本文件所有路径均含 /api 前缀。
 * 使用 createApi 统一 HTTP 封装，自定义 extractError 适配 Flask { code, msg } 返回格式。
 */
import { authFetch } from '@/utils/http/auth-fetch'

/**
 * 从环境变量或默认值获取后端地址。
 * 开发环境：留空则走 Vite 代理 /api-beef → http://127.0.0.1:5000，避免跨域。
 * 生产环境：通过 VITE_BEEF_API_URL 指定完整地址。
 */
/** beef-cattle 后端统一响应格式 */
interface BeefResponse<T = unknown> {
  code: number
  data?: T
  msg?: string
}

const BASE_URL: string =
  (import.meta as unknown as { env?: Record<string, string> }).env?.VITE_BEEF_API_URL ?? '/api/v1'

/** beef-cattle 后端返回格式为 { code, data?, msg? }，自定义错误提取 */
function extractBeefError(result: BeefResponse, _status: number): string {
  return result?.msg || result?.msg || ''
}

async function post<T = unknown>(path: string, body?: unknown): Promise<T> {
  const res = await authFetch(`${BASE_URL}${path}`, {
    method: 'POST',
    withAuth: false,
    headers: { 'Content-Type': 'application/json' },
    body: body !== undefined ? JSON.stringify(body) : undefined
  })
  if (!res.ok) {
    let detail = ''
    try {
      const errBody = await res.json()
      detail = errBody?.msg ? `: ${errBody.msg}` : ''
    } catch (error) {
      console.error('[beef-cattle->errBody] request failed:', error)
      /* ignore parse error */
    }
    throw new Error(`HTTP ${res.status}${detail}`)
  }
  // Flask 后端直接返回 { code, data } 不包裹 data 字段
  return res.json() as Promise<T>
}

async function get<T = unknown>(path: string): Promise<T> {
  const res = await authFetch(`${BASE_URL}${path}`, { withAuth: false, retries: 2 })
  if (!res.ok) {
    let detail = ''
    try {
      const errBody = await res.json()
      detail = errBody?.msg ? `: ${errBody.msg}` : ''
    } catch (error) {
      console.error('[beef-cattle->errBody] request failed:', error)
      /* ignore parse error */
    }
    throw new Error(`HTTP ${res.status}${detail}`)
  }
  return res.json() as Promise<T>
}

// ─── 爬虫控制 ────────────────────────────────────────────────────────────────

export interface CrawlerStatus {
  running: boolean
  state?: string
  current_spider?: string
  total_spiders?: number
  completed_spiders?: number
  progress_percent?: number
  last_run?: string
  last_result?: unknown
  message?: string
}

/** 获取爬虫运行状态 → GET /api/v1/article-crawler/status */
export async function fetchCrawlerStatus(): Promise<CrawlerStatus> {
  return get<CrawlerStatus>('/v1/article-crawler/status')
}

/** 手动触发爬取 → POST /api/v1/article-crawler/crawl */
export async function startCrawler(
  _params?: Record<string, unknown>
): Promise<{ message: string }> {
  const res = await post<{ code: number; data?: { triggered: boolean; msg: string } }>(
    '/v1/article-crawler/crawl'
  )
  return { message: res.data?.msg ?? '已触发' }
}

/** 停止爬取 → POST /api/v1/article-crawler/stop */
export async function stopCrawler(): Promise<{ message: string }> {
  const res = await post<{ code: number; data?: { stopped: boolean; msg: string } }>(
    '/v1/article-crawler/stop'
  )
  return { message: res.data?.msg ?? '已请求停止' }
}

/** 获取爬取进度详情 → GET /api/v1/article-crawler/progress */
export async function getCrawlProgress(): Promise<unknown> {
  return get('/v1/article-crawler/progress')
}

/** 获取爬取日志 → GET /api/v1/article-crawler/logs */
export async function getCrawlLogs(limit = 10): Promise<unknown> {
  return get(`/v1/article-crawler/logs?limit=${limit}`)
}

// 调度计划（调度器配置存在 SQLite，通过 system 路由读取）

export async function setCrawlerSchedule(_cron: string): Promise<{ message: string }> {
  // 后端通过 /api/scheduler/config 管理，此处保留签名兼容旧调用
  return { message: '请通过系统设置页面配置调度计划' }
}

export async function getCrawlerSchedule(): Promise<{ cron: string; enabled: boolean }> {
  return { cron: '', enabled: false }
}

/** 爬虫定时配置 */
export interface SpiderConfig {
  name: string
  display_name?: string
  enabled: boolean
  interval_hours: number
  last_run?: string
  next_run?: string
  spider_name?: string
  [key: string]: unknown
}

// ─── 微信相关 ────────────────────────────────────────────────────────────────

export interface WechatAccount {
  id?: number
  name: string
  gh_id?: string
  enabled?: boolean | number
  created_at?: string
}

/** 获取微信账号列表 → GET /api/wechat/accounts */
export async function fetchWechatAccounts(): Promise<WechatAccount[]> {
  const res = await get<BeefResponse<WechatAccount[]>>('/v1/wechat/accounts')
  return res.data ?? (res as unknown as WechatAccount[])
}

/** 获取微信凭据配置 → GET /api/wechat/config */
export async function getWechatConfig(): Promise<BeefResponse<Record<string, unknown>>> {
  try {
    return await get<BeefResponse<Record<string, unknown>>>('/v1/wechat/config')
  } catch (error) {
    console.error('[beef-cattle->getWechatConfig] request failed:', error)
    return { code: -1, data: undefined }
  }
}

/** 保存微信凭据配置 → POST /api/wechat/config */
export async function saveWechatConfig(cookie: string, token: string): Promise<BeefResponse> {
  try {
    return await post<BeefResponse>('/v1/wechat/config', { cookie, token })
  } catch (error) {
    console.error('[beef-cattle->saveWechatConfig] request failed:', error)
    return { code: -1 }
  }
}

/** 测试微信凭据 → POST /api/wechat/test */
export async function testWechatConfig(): Promise<BeefResponse> {
  try {
    return await post<BeefResponse>('/v1/wechat/test')
  } catch (error) {
    console.error('[beef-cattle->testWechatConfig] request failed:', error)
    return { code: -1 }
  }
}

/** 新增微信账号 → POST /api/wechat/accounts */
export async function addWechatAccount(
  name: string,
  gh_id: string
): Promise<{ code: number; data?: WechatAccount; msg?: string }> {
  try {
    return await post<BeefResponse<WechatAccount>>('/v1/wechat/accounts', { name, gh_id })
  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : '添加失败'
    return { code: -1, msg }
  }
}

/** 删除微信账号 → DELETE /api/wechat/accounts/:id */
export async function deleteWechatAccount(id: string | number): Promise<{ code: number }> {
  try {
    const res = await authFetch(`${BASE_URL}/v1/wechat/accounts/${id}`, {
      method: 'DELETE',
      withAuth: false
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    return res.json()
  } catch (error) {
    console.error('[beef-cattle->res] request failed:', error)
    return { code: -1 }
  }
}

/** 切换微信账号启用状态 → POST /api/v1/wechat/accounts/:id/toggle */
export async function toggleWechatAccount(id: number, enabled: boolean): Promise<{ code: number }> {
  try {
    return await post<BeefResponse>(`/v1/wechat/accounts/${id}/toggle`, { enabled })
  } catch (error) {
    console.error('[beef-cattle->toggleWechatAccount] request failed:', error)
    return { code: -1 }
  }
}

// ─── 过滤配置（关键词组）────────────────────────────────────────────────────

export interface FilterConfig {
  id?: number
  name: string
  rules: Record<string, unknown>[]
  enabled?: boolean
}

/** 获取关键词组列表 → GET /api/filter/groups */
export async function fetchFilterConfigs(): Promise<FilterConfig[]> {
  const res = await get<{ code: number; data: FilterConfig[] }>('/v1/filter/groups')
  return (res as any).data ?? res
}

/** 获取关键词组列表（别名，兼容 api.getFilterGroups 调用）*/
export async function getFilterGroups(): Promise<{ code: number; data: FilterConfig[] }> {
  try {
    const res = await get<BeefResponse<FilterConfig[]>>('/v1/filter/groups')
    return { code: res.code, data: res.data ?? [] }
  } catch (error) {
    console.error('[beef-cattle->res] request failed:', error)
    return { code: -1, data: [] }
  }
}

/** 获取爬虫过滤配置（含规则详情）→ GET /api/filter/spiders */
export async function getFilterRules(): Promise<BeefResponse<Record<string, unknown>>> {
  try {
    return await get<BeefResponse<Record<string, unknown>>>('/v1/filter/spiders')
  } catch (error) {
    console.error('[beef-cattle->getFilterRules] request failed:', error)
    return { code: -1, data: { configs: [], all_groups: [] } as unknown as Record<string, unknown> }
  }
}

/** 新建关键词组 → POST /api/filter/groups */
export async function createFilterGroup(data: Record<string, unknown>): Promise<BeefResponse> {
  try {
    return await post<BeefResponse>('/v1/filter/groups', data)
  } catch (error) {
    console.error('[beef-cattle->createFilterGroup] request failed:', error)
    return { code: -1 }
  }
}

/** 更新关键词组 → PUT /api/filter/groups/:id */
export async function updateFilterGroup(
  id: number,
  data: Record<string, unknown>
): Promise<{ code: number; data?: unknown }> {
  try {
    const res = await authFetch(`${BASE_URL}/v1/filter/groups/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    return res.json()
  } catch (error) {
    console.error('[beef-cattle->res] request failed:', error)
    return { code: -1 }
  }
}

/** 删除关键词组 → DELETE /api/filter/groups/:id */
export async function deleteFilterGroup(id: number): Promise<{ code: number }> {
  try {
    const res = await authFetch(`${BASE_URL}/v1/filter/groups/${id}`, { method: 'DELETE' })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    return res.json()
  } catch (error) {
    console.error('[beef-cattle->res] request failed:', error)
    return { code: -1 }
  }
}

/** 更新爬虫过滤配置 → PUT /api/filter/spiders/:spider_name */
export async function updateSpiderFilterConfig(
  spiderName: string,
  data: Record<string, unknown>
): Promise<BeefResponse> {
  try {
    const res = await authFetch(`${BASE_URL}/v1/filter/spiders/${encodeURIComponent(spiderName)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    return res.json()
  } catch (error) {
    console.error('[beef-cattle->res] request failed:', error)
    return { code: -1 }
  }
}

/** 预览过滤结果 → POST /api/filter/preview */
export async function previewFilter(title: string, spiderName?: string): Promise<BeefResponse> {
  try {
    return await post<BeefResponse>('/v1/filter/preview', { title, spider_name: spiderName ?? '' })
  } catch (error) {
    console.error('[beef-cattle->previewFilter] request failed:', error)
    return { code: -1 }
  }
}

/** 获取 AI 分类器状态 → GET /api/filter/ai/status */
export async function getAiClassifierStatus(): Promise<BeefResponse> {
  try {
    return await get<BeefResponse>('/v1/filter/ai/status')
  } catch (error) {
    console.error('[beef-cattle->getAiClassifierStatus] request failed:', error)
    return { code: -1, data: undefined }
  }
}

/** 保存 AI 分类配置 → POST /api/filter/ai/config */
export async function saveAiConfig(config: Record<string, unknown>): Promise<BeefResponse> {
  try {
    return await post<BeefResponse>('/v1/filter/ai/config', config)
  } catch (error) {
    console.error('[beef-cattle->saveAiConfig] request failed:', error)
    return { code: -1 }
  }
}

/** 测试 AI 分类器 → POST /api/filter/ai/test */
export async function testAiClassifier(title: string): Promise<BeefResponse> {
  try {
    return await post<BeefResponse>('/v1/filter/ai/test', { title })
  } catch (error) {
    console.error('[beef-cattle->testAiClassifier] request failed:', error)
    return { code: -1 }
  }
}

/** 保存关键词组 → POST /api/filter/groups */
export async function saveFilterConfig(config: FilterConfig): Promise<FilterConfig> {
  const res = await post<BeefResponse<FilterConfig>>('/v1/filter/groups', config)
  return res.data ?? (res as unknown as FilterConfig)
}

/** 删除关键词组 → DELETE /api/filter/groups/:id */
export async function deleteFilterConfig(id: string | number): Promise<{ message: string }> {
  const res = await authFetch(`${BASE_URL}/v1/filter/groups/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`HTTP ${res.status}: ${res.statusText}`)
  return res.json()
}

// ─── 文章抓取 ────────────────────────────────────────────────────────────────

export interface BeefArticle {
  id?: number
  title: string
  content?: string
  source?: string
  url?: string
  publish_time?: string
  fetch_time?: string
  tags?: string[]
  category?: string
  product_type?: string
}

/**
 * 获取文章列表 → GET /api/articles
 * 后端使用 GET + query 参数，非 POST body
 */
export async function fetchBeefArticles(params?: {
  page?: number
  pageSize?: number
  keyword?: string
  source?: string
  category?: string
  date_from?: string
  date_to?: string
}): Promise<{ list: BeefArticle[]; total: number }> {
  const p = params ?? {}
  const qs = new URLSearchParams()
  if (p.page) qs.set('page', String(p.page))
  if (p.pageSize) qs.set('page_size', String(p.pageSize))
  if (p.keyword) qs.set('keyword', p.keyword)
  if (p.source) qs.set('source', p.source)
  if (p.category) qs.set('category', p.category)
  if (p.date_from) qs.set('date_from', p.date_from)
  if (p.date_to) qs.set('date_to', p.date_to)
  const query = qs.toString() ? `?${qs.toString()}` : ''
  const res = await get<BeefResponse<{ items: BeefArticle[]; total: number }>>(
    `/v1/beef/articles${query}`
  )
  const d = res.data
  return { list: d?.items ?? [], total: d?.total ?? 0 }
}

/** 删除单篇文章 → DELETE /api/v1/beef/articles/:id */
export async function deleteBeefArticle(id: string | number): Promise<{ message: string }> {
  const res = await authFetch(`${BASE_URL}/v1/beef/articles/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`HTTP ${res.status}: ${res.statusText}`)
  return res.json()
}

/** 批量删除文章 → POST /api/v1/beef/articles/batch-delete */
export async function batchDeleteArticles(
  ids: (string | number)[]
): Promise<{ code: number; data?: { deleted: number } }> {
  try {
    return await post('/v1/beef/articles/batch-delete', { ids })
  } catch (error) {
    console.error('[beef-cattle->batchDeleteArticles] request failed:', error)
    return { code: -1 }
  }
}

/** 获取筛选选项 → GET /api/v1/beef/articles/filter-options */
export async function getFilterOptions(): Promise<{
  code: number
  data: { source: string[]; category: string[]; product_type: string[] }
}> {
  try {
    return await get('/v1/beef/articles/filter-options')
  } catch (error) {
    console.error('[beef-cattle->getFilterOptions] request failed:', error)
    return { code: -1, data: { source: [], category: [], product_type: [] } }
  }
}

// ─── 海关监听（customs-database）────────────────────────────────────────────

export interface MonitorSpiderStatus {
  name?: string
  running?: boolean
  last_run?: string
  next_run?: string
  articles_count?: number
  [key: string]: unknown
}

export interface MonitorScheduleConfig {
  enabled?: boolean
  interval_hours?: number
  intervalHours?: number
  cron_expression?: string
  [key: string]: unknown
}

export interface MonitorChangeRecord {
  id?: number
  enterprise_id?: number
  enterprise_name?: string
  change_type?: string
  change_content?: string
  detected_at?: string
  [key: string]: unknown
}

/** 获取所有监听企业数据及统计 → GET /api/v1/cifer-monitor/enterprises */
export async function getMonitorEnterprises(): Promise<BeefResponse<MonitorSpiderStatus[]>> {
  return get<BeefResponse<MonitorSpiderStatus[]>>('/v1/cifer-monitor/enterprises')
}

/** 获取各爬虫运行状态 → GET /api/v1/cifer-monitor/status */
export async function getMonitorStatus(): Promise<
  BeefResponse<Record<string, MonitorSpiderStatus>>
> {
  return get<BeefResponse<Record<string, MonitorSpiderStatus>>>('/v1/cifer-monitor/status')
}

/** 获取定时配置 → GET /api/v1/cifer-monitor/schedule/config */
export async function getMonitorScheduleConfig(): Promise<BeefResponse<MonitorScheduleConfig>> {
  return get<BeefResponse<MonitorScheduleConfig>>('/v1/cifer-monitor/schedule/config')
}

/** 保存定时配置 → POST /api/v1/cifer-monitor/schedule/config */
export async function saveMonitorScheduleConfig(
  config: Record<string, unknown>
): Promise<BeefResponse> {
  return post<BeefResponse>('/v1/cifer-monitor/schedule/config', config)
}

/** 手动触发指定爬虫 → POST /api/v1/cifer-monitor/crawl */
export async function triggerMonitor(spiderName?: string): Promise<BeefResponse> {
  return post<BeefResponse>('/v1/cifer-monitor/crawl', spiderName ? { spider: spiderName } : {})
}

/** 取消正在运行的爬虫 → POST /api/v1/cifer-monitor/cancel */
export async function cancelMonitor(spiderName?: string): Promise<BeefResponse> {
  return post<BeefResponse>('/v1/cifer-monitor/cancel', spiderName ? { spider: spiderName } : {})
}

/** 获取全库筛选选项 → GET /api/v1/cifer-monitor/filter-options */
export async function getMonitorFilterOptions(): Promise<BeefResponse<Record<string, string[]>>> {
  return get<BeefResponse<Record<string, string[]>>>('/v1/cifer-monitor/filter-options')
}

/** 批量删除监听企业记录 → POST /api/v1/cifer-monitor/enterprises/batch-delete */
export async function deleteMonitorEnterprises(ids: (string | number)[]): Promise<BeefResponse> {
  return post<BeefResponse>('/v1/cifer-monitor/enterprises/batch-delete', { ids })
}

/** 清空变化记录 tab 数据 → POST /api/v1/cifer-monitor/change-records/clear */
export async function clearMonitorChangeRecords(source?: string): Promise<BeefResponse> {
  return post<BeefResponse>('/v1/cifer-monitor/change-records/clear', source ? { source } : {})
}

// ─── 输华肉类（meat-import）─────────────────────────────────────────────

/** 获取输华肉类企业数据及统计 → GET /api/v1/meat-import/enterprises */
export async function getMeatMonitorEnterprises(): Promise<BeefResponse> {
  return get<BeefResponse>('/v1/meat-import/enterprises')
}

/** 获取输华肉类爬虫运行状态 → GET /api/v1/meat-import/status */
export async function getMeatMonitorStatus(): Promise<BeefResponse> {
  return get<BeefResponse>('/v1/meat-import/status')
}

/** 手动触发输华肉类爬取 → POST /api/v1/meat-import/crawl */
export async function triggerMeatMonitor(): Promise<BeefResponse> {
  return post<BeefResponse>('/v1/meat-import/crawl')
}

/** 取消输华肉类爬取 → POST /api/v1/meat-import/cancel */
export async function cancelMeatMonitor(): Promise<BeefResponse> {
  return post<BeefResponse>('/v1/meat-import/cancel')
}

/** 获取输华肉类筛选选项 → GET /api/v1/meat-import/filter-options */
export async function getMeatMonitorFilterOptions(): Promise<
  BeefResponse<Record<string, string[]>>
> {
  return get<BeefResponse<Record<string, string[]>>>('/v1/meat-import/filter-options')
}

/** 获取输华肉类定时配置 → GET /api/v1/meat-import/schedule/config */
export async function getMeatScheduleConfig(): Promise<BeefResponse> {
  return get<BeefResponse>('/v1/meat-import/schedule/config')
}

/** 保存输华肉类定时配置 → POST /api/v1/meat-import/schedule/config */
export async function saveMeatScheduleConfig(
  config: Record<string, unknown>
): Promise<BeefResponse> {
  return post<BeefResponse>('/v1/meat-import/schedule/config', config)
}

/** 批量删除输华肉类记录 → POST /api/v1/meat-import/enterprises/batch-delete */
export async function deleteMeatMonitorEnterprises(
  ids: (string | number)[]
): Promise<BeefResponse> {
  return post<BeefResponse>('/v1/meat-import/enterprises/batch-delete', { ids })
}

/** 清空输华肉类变化记录 → POST /api/v1/meat-import/change-records/clear */
export async function clearMeatMonitorChangeRecords(): Promise<BeefResponse> {
  return post<BeefResponse>('/v1/meat-import/change-records/clear')
}

/** 获取爬虫定时配置列表 → GET /api/v1/article-crawler/schedule/spiders */
export async function getSpiderSchedules(): Promise<{ code: number; data: SpiderConfig[] }> {
  try {
    const res = await get<BeefResponse<SpiderConfig[]>>('/v1/article-crawler/schedule/spiders')
    return { code: res.code, data: res.data ?? [] }
  } catch (error) {
    console.error('[beef-cattle->res] request failed:', error)
    return { code: -1, data: [] }
  }
}

/** 更新单个爬虫定时配置 → POST /api/v1/article-crawler/schedule/spiders/:name */
export async function updateSpiderSchedule(
  spiderName: string,
  enabled: boolean,
  intervalHours: number
): Promise<{ code: number }> {
  try {
    return await post<BeefResponse>(`/v1/article-crawler/schedule/spiders/${spiderName}`, {
      enabled,
      interval_hours: intervalHours
    })
  } catch (error) {
    console.error('[beef-cattle->updateSpiderSchedule] request failed:', error)
    return { code: -1 }
  }
}

/** 初始化所有爬虫定时配置 → POST /api/v1/article-crawler/schedule/spiders/init */
export async function initSpiderSchedules(defaultHours = 6): Promise<{ code: number }> {
  try {
    return await post<BeefResponse>('/v1/article-crawler/schedule/spiders/init', {
      default_interval_hours: defaultHours
    })
  } catch (error) {
    console.error('[beef-cattle->initSpiderSchedules] request failed:', error)
    return { code: -1 }
  }
}

/** 获取翻译引擎配置状态 → GET /api/translate/status */
export async function getTranslateStatus(): Promise<{
  code: number
  data?: { configured: boolean; baidu: boolean; tencent: boolean }
}> {
  try {
    return await get<BeefResponse<{ configured: boolean; baidu: boolean; tencent: boolean }>>(
      '/v1/translate/status'
    )
  } catch (error) {
    console.error('[beef-cattle->getTranslateStatus] request failed:', error)
    return { code: -1, data: { configured: false, baidu: false, tencent: false } }
  }
}

/** 获取翻译密钥配置 → GET /api/v1/translate/config */
export async function getTranslateConfig(): Promise<{
  code: number
  data?: {
    engine: string
    baidu_app_id: string
    baidu_secret: string
    tencent_secret_id: string
    tencent_secret_key: string
  }
}> {
  try {
    return await get<
      BeefResponse<{
        engine: string
        baidu_app_id: string
        baidu_secret: string
        tencent_secret_id: string
        tencent_secret_key: string
      }>
    >('/v1/translate/config')
  } catch (error) {
    console.error('[beef-cattle->getTranslateConfig] request failed:', error)
    return { code: -1 }
  }
}

/** 保存翻译密钥配置 → POST /api/v1/translate/config */
export async function saveTranslateConfig(
  data: Record<string, unknown>
): Promise<BeefResponse & { msg?: string }> {
  try {
    return await post<BeefResponse>('/v1/translate/config', data)
  } catch (error) {
    console.error('[beef-cattle->saveTranslateConfig] request failed:', error)
    return { code: -1, msg: '保存失败' }
  }
}

const api = {
  fetchCrawlerStatus,
  startCrawler,
  stopCrawler,
  getCrawlProgress,
  getCrawlLogs,
  setCrawlerSchedule,
  getCrawlerSchedule,
  // 微信相关
  fetchWechatAccounts,
  getWechatConfig,
  saveWechatConfig,
  testWechatConfig,
  addWechatAccount,
  deleteWechatAccount,
  toggleWechatAccount,
  // 过滤配置（getFilterGroups/deleteFilterGroup 为主，fetchFilterConfigs/deleteFilterConfig 已废弃）
  getFilterGroups,
  getFilterRules,
  createFilterGroup,
  updateFilterGroup,
  deleteFilterGroup,
  updateSpiderFilterConfig,
  previewFilter,
  getAiClassifierStatus,
  saveAiConfig,
  testAiClassifier,
  saveFilterConfig,
  // 文章抓取
  fetchBeefArticles,
  deleteBeefArticle,
  batchDeleteArticles,
  getFilterOptions,
  // 爬虫定时配置
  getSpiderSchedules,
  updateSpiderSchedule,
  initSpiderSchedules,
  // 翻译状态 / 配置
  getTranslateStatus,
  getTranslateConfig,
  saveTranslateConfig,
  // 海关监听
  getMonitorEnterprises,
  getMonitorStatus,
  getMonitorScheduleConfig,
  saveMonitorScheduleConfig,
  triggerMonitor,
  cancelMonitor,
  getMonitorFilterOptions,
  deleteMonitorEnterprises,
  clearMonitorChangeRecords,
  // 输华肉类
  getMeatMonitorEnterprises,
  getMeatMonitorStatus,
  triggerMeatMonitor,
  cancelMeatMonitor,
  getMeatMonitorFilterOptions,
  getMeatScheduleConfig,
  saveMeatScheduleConfig,
  deleteMeatMonitorEnterprises,
  clearMeatMonitorChangeRecords
}

export default api

// 审计#9批次8: 类型错误已修复
/**
 * 大模型 API 设置 — Provider CRUD
 */
import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const api = createApi(API_PREFIX.LLM)

export interface ProviderTypeInfo {
  type: string
  label: string
  description: string
  defaultBaseUrl: string
  headersHint: string
}

export interface ProviderConfig {
  id: string
  name: string
  slug: string
  providerType: string
  baseUrl: string
  apiKeyMasked: string
  apiKeyNeedsReset?: boolean
  defaultModel: string
  extraHeaders: string
  isEnabled: boolean
  sortOrder: number
  createdAt: string
  updatedAt: string
}

export interface ProviderCreatePayload {
  name: string
  slug: string
  provider_type: string
  base_url: string
  api_key: string
  default_model: string
  extra_headers: string
  is_enabled: boolean
  sort_order: number
}

export interface ProviderUpdatePayload extends ProviderCreatePayload {
  // api_key: '' = 清空, '__KEEP__' = 保持原值
}

export interface TestConnectionPayload {
  providerType: string
  baseUrl: string
  apiKey: string
  /** Provider ID，apiKey 为空时后端从 DB 解密获取 Key 作为 fallback */
  providerId?: string
}

export interface TestConnectionResult {
  success: boolean
  message: string
  models: string[]
}

// ─── API ────────────────────────────────────────────────

/** 获取可用的 Provider 协议类型定义 */
export async function fetchProviderTypes(): Promise<ProviderTypeInfo[]> {
  const res = await api.get<{ types: ProviderTypeInfo[] }>('/provider-types')
  return res.types || []
}

/** 获取所有已配置的 Provider */
export async function fetchProviders(): Promise<ProviderConfig[]> {
  const res = await api.get<{ providers: ProviderConfig[] }>('/providers')
  return res.providers || []
}

/** 创建 Provider */
export async function createProvider(payload: ProviderCreatePayload): Promise<ProviderConfig> {
  return api.post<ProviderConfig>('/providers', payload)
}

/** 更新 Provider */
export async function updateProvider(
  id: string,
  payload: ProviderUpdatePayload
): Promise<ProviderConfig> {
  return api.put<ProviderConfig>(`/providers/${id}`, payload)
}

/** 删除 Provider */
export async function deleteProvider(id: string): Promise<void> {
  return api.del(`/providers/${id}`)
}

/** 测试 Provider 连接 */
export async function testProviderConnection(
  payload: TestConnectionPayload
): Promise<TestConnectionResult> {
  return api.post<TestConnectionResult>('/providers/test', payload)
}

/** 获取 Provider 真实 API Key（需 confirm=true） */
export async function fetchProviderKey(id: string): Promise<{ plain_key: string }> {
  return api.get<{ plain_key: string }>(`/providers/${id}/key`, { confirm: true })
}

// ─── 消耗统计 API ──────────────────────────────────────────

export interface UsageSummary {
  requests: number
  promptTokens: number
  completionTokens: number
  avgLatency: number
  estimatedCost: number
}

export interface ProviderUsageItem {
  name: string
  slug: string
  requests: number
  promptTokens: number
  completionTokens: number
  avgLatency: number
  errors: number
  estimatedCost: number
}

export interface ModelUsageItem {
  providerName: string
  providerSlug: string
  model: string
  requests: number
  promptTokens: number
  completionTokens: number
  avgLatency: number
  errors: number
  estimatedCost: number
}

export interface UsageLogItem {
  id: number
  providerName: string
  providerSlug: string
  model: string
  requestType: string
  promptTokens: number
  completionTokens: number
  latencyMs: number
  status: string
  errorMsg: string | null
  estimatedCost: number
  createdAt: string
}

export interface UsageLogResponse {
  total: number
  page: number
  pageSize: number
  logs: UsageLogItem[]
}

export interface PromptTemplateItem {
  id: number
  name: string
  category: string
  content: string
  isBuiltin: boolean
  sortOrder: number
  createdAt: string
  updatedAt: string
}

/** 获取整体使用概览 */
export async function fetchUsageSummary(): Promise<UsageSummary> {
  return api.get<UsageSummary>('/usage/summary')
}

/** 获取按 Provider 分组的统计（近 7 天） */
export async function fetchProviderUsage(): Promise<ProviderUsageItem[]> {
  const res = await api.get<{ providers: ProviderUsageItem[] }>('/usage/by-provider')
  return res.providers || []
}

/** 获取按模型分组的统计（近 7 天） */
export async function fetchModelUsage(): Promise<ModelUsageItem[]> {
  const res = await api.get<{ models: ModelUsageItem[] }>('/usage/by-model')
  return res.models || []
}

/** 获取请求日志明细 */
export async function fetchUsageLogs(
  page = 1,
  pageSize = 20,
  provider = '',
  model = ''
): Promise<UsageLogResponse> {
  return api.get<UsageLogResponse>('/usage/logs', { page, pageSize, provider, model })
}

/** 获取 Prompt 模板列表 */
export async function fetchPromptTemplates(): Promise<PromptTemplateItem[]> {
  const res = await api.get<{ templates: PromptTemplateItem[] }>('/prompts')
  return res.templates || []
}

/** 创建 Prompt 模板 */
export async function createPromptTemplate(payload: {
  name: string
  category: string
  content: string
}): Promise<PromptTemplateItem> {
  return api.post<PromptTemplateItem>('/prompts', payload)
}

/** 更新 Prompt 模板 */
export async function updatePromptTemplate(
  id: number,
  payload: { name?: string; category?: string; content?: string }
): Promise<PromptTemplateItem> {
  return api.put<PromptTemplateItem>(`/prompts/${id}`, payload)
}

/** 删除 Prompt 模板 */
export async function deletePromptTemplate(id: number): Promise<void> {
  return api.del(`/prompts/${id}`)
}

/** 获取模型价格配置 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export async function fetchModelPrices(): Promise<Record<string, any>> {
  return api.get('/model-prices')
}

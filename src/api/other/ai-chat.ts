/**
 * AI 聊天 API（多 Provider 统一）
 * 对接后端 /api/v1/ollama 和 /api/v1/llm 端点
 */
import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type { ApiResponse } from '@/types/api'

const api = createApi(API_PREFIX.OLLAMA)
const llmApi = createApi(API_PREFIX.LLM)

export interface ChatMessage {
  role: 'user' | 'assistant' | 'system'
  content: string
}

export interface ChatRequest {
  messages: ChatMessage[]
  model?: string
  temperature?: number
  maxTokens?: number
  stream?: boolean
  enableSearch?: boolean
  think?: boolean | null
  enableRag?: boolean
  provider?: 'ollama' | 'openai'
  providerSlug?: string
}

export interface ChatResponse {
  content: string
  model?: string
}

export interface OllamaModel {
  name: string
  size: number
  modifiedAt: string
}

export interface OpenAIModel {
  name: string
  owned_by: string
  max_tokens: number
}

// ─── 统一模型列表 ──────────────────────────────────────

export interface UnifiedModel {
  name: string
  providerSlug: string
  providerName: string
  providerType: string
  label: string
}

export interface UnifiedProviderModels {
  providerName: string
  providerSlug: string
  providerType: string
  models: string[]
  defaultModel: string
}

/** 获取所有启用的 Provider 的模型列表 */
export async function fetchAllUnifiedModels(): Promise<{
  providers: UnifiedProviderModels[]
  models: UnifiedModel[]
}> {
  return llmApi.get('/all-models')
}

// ─── 统一聊天（新） ──────────────────────────────────

export async function sendUnifiedChatStream(
  req: ChatRequest,
  signal?: AbortSignal
): Promise<ReadableStream> {
  const baseUrl = import.meta.env.VITE_PYTHON_API_URL || 'http://127.0.0.1:8002'
  const url = `${baseUrl}/api/v1/llm/chat/stream`

  const resp = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      messages: req.messages,
      model: req.model,
      stream: true,
      temperature: req.temperature,
      max_tokens: req.maxTokens,
      think: req.think,
      provider_slug: req.providerSlug
    }),
    signal
  })

  if (!resp.ok) throw new Error(`AI Chat error: ${resp.status}`)
  return resp.body as ReadableStream
}

export async function sendUnifiedChat(req: ChatRequest): Promise<ChatResponse> {
  return llmApi.post<ChatResponse>('/chat', {
    messages: req.messages,
    model: req.model,
    stream: false,
    temperature: req.temperature,
    max_tokens: req.maxTokens,
    think: req.think,
    provider_slug: req.providerSlug
  })
}

// ─── 旧 API（向后兼容） ──────────────────────────────────

/** 获取 Ollama 本地模型列表 */
export async function fetchOllamaModels(): Promise<OllamaModel[]> {
  const res = await api.get<{ models: OllamaModel[] }>('/models')
  return res.models || []
}

/** 获取 OpenAI 兼容 API 模型列表 */
export async function fetchOpenAIModels(): Promise<OpenAIModel[]> {
  const res = await api.get<{ models: OpenAIModel[] }>('/openai/models')
  return res.models || []
}

/** 获取所有模型（Ollama + OpenAI 合并） */
export async function fetchAllModels(): Promise<{ ollama: OllamaModel[]; openai: OpenAIModel[] }> {
  return api.get('/models/all')
}

/** 发送聊天消息（非流式） */
export async function sendChatMessage(req: ChatRequest): Promise<ChatResponse> {
  // 如果有 providerSlug，走统一路由
  if (req.providerSlug) return sendUnifiedChat(req)

  let prefix = '/chat'
  if (req.provider === 'openai') prefix = '/openai/chat'
  let endpoint = prefix
  if (req.enableRag && req.provider !== 'openai') endpoint = '/chat/rag'
  else if (req.enableSearch) endpoint = req.provider === 'openai' ? '/openai/chat' : '/chat/search'
  return api.post<ChatResponse>(endpoint, req)
}

/**
 * 流式聊天（SSE）
 */
export async function sendChatMessageStream(
  req: ChatRequest,
  signal?: AbortSignal
): Promise<ReadableStream> {
  // 如果有 providerSlug，走统一路由
  if (req.providerSlug) return sendUnifiedChatStream(req, signal)

  const baseUrl = import.meta.env.VITE_PYTHON_API_URL || 'http://127.0.0.1:8002'
  const prefix = req.provider === 'openai' ? '/openai/chat/stream' : '/chat/stream'
  const path =
    req.enableRag && req.provider !== 'openai'
      ? '/api/v1/ollama/chat/rag/stream'
      : `/api/v1/ollama${prefix}`
  const url = `${baseUrl}${path}`

  const resp = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...req, stream: true }),
    signal
  })

  if (!resp.ok) throw new Error(`AI Chat error: ${resp.status}`)
  return resp.body as ReadableStream
}

// ─── 兼容别名 ───────────────────────────────────────────────────
export type AIChatMessage = ChatMessage
export const sendAIMessage = sendChatMessage

// ─── 模型内存管理 ───────────────────────────────────────────────────

/** 预加载本地模型到内存（keep_alive=3m），减少首条消息等待 */
export async function preloadModel(model: string): Promise<{ status: string; model: string }> {
  return api.post('/model/preload', { model })
}

/** 立即卸载本地模型释放内存（keep_alive=0） */
export async function unloadModel(model: string): Promise<{ status: string; model: string }> {
  return api.post('/model/unload', { model })
}

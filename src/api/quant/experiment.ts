/**
 * 实验管道 API（前端客户端）
 * 对接后端 /api/v1/experiment/* 路由
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type { ApiResponse } from '@/types/api'

const { post, get, req } = createApi(API_PREFIX.EXPERIMENT)

// ── 类型定义 ──

export interface ExperimentRunPayload {
  strategy_id?: string
  workflow_id?: string
  param_space?: Record<string, unknown>
  start_date?: string
  end_date?: string
  benchmark_symbol?: string
  initial_capital?: number
  [key: string]: unknown
}

export interface AiPipelinePayload {
  mode: 'ai_pipeline' | 'strategy_evolution'
  strategy_id?: string
  target_metric?: string
  max_iterations?: number
  [key: string]: unknown
}

export interface ExperimentItem {
  id: string
  name: string
  strategy_name?: string
  status: 'pending' | 'running' | 'completed' | 'failed'
  progress?: number
  duration_sec?: number
  created_at: string
  updated_at?: string
  result_summary?: Record<string, unknown>
  [key: string]: unknown
}

export interface ExperimentListResponse {
  data: ExperimentItem[]
  total: number
}

// ── API 端点 ──

export const runExperiment = (data: ExperimentRunPayload) => post<ExperimentItem>('/run', data)
export const runAiPipeline = (data: AiPipelinePayload) => post<ExperimentItem>('/ai-pipeline', data)
export const runRegimeExperiment = (data: ExperimentRunPayload) =>
  post<ExperimentItem>('/regime', data)
export const runScoreExperiment = (data: ExperimentRunPayload) =>
  post<ExperimentItem>('/score', data)
export const listExperiments = (params?: Record<string, unknown>) =>
  get<ExperimentListResponse>('/list', params)
export const getExperiment = (id: string) => get<ExperimentItem>(`/${id}`)
export const getExperimentDetail = (id: string) => get<ExperimentItem>(`/${id}`)
export const deleteExperiment = (id: string) =>
  req<{ deleted: boolean; id: string }>(`/${id}`, { method: 'DELETE' })

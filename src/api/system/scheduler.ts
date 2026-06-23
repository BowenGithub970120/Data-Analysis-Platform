/**
 * 定时任务调度器 API
 * 对接后端 /api/v1/scheduler/* 路由
 */
import { createApi } from '@/utils/http/api-base'

const { req, get, post } = createApi('/api/v1/scheduler')

// ─── 类型定义 ───────────────────────────────────────────────────────────────

export interface ScheduledTask {
  id: string
  name: string
  func_name: string
  cron_expression: string
  args?: string
  kwargs?: Record<string, unknown>
  enabled: boolean
  max_instances: number
  misfire_grace_time?: number
  next_run_time?: string
  last_run_time?: string
  status: 'pending' | 'running' | 'paused' | 'error'
  description?: string
  created_at: string
  updated_at: string
}

export interface TaskLog {
  id: string
  task_id: string
  task_name: string
  status: 'success' | 'failed' | 'running'
  started_at: string
  finished_at?: string
  duration_ms?: number
  error_message?: string
  result?: string
}

export interface TaskCreatePayload {
  name: string
  func_name: string
  cron_expression: string
  args?: string
  kwargs?: Record<string, unknown>
  enabled?: boolean
  max_instances?: number
  misfire_grace_time?: number
  description?: string
}

export interface TaskUpdatePayload {
  name?: string
  cron_expression?: string
  args?: string
  kwargs?: Record<string, unknown>
  enabled?: boolean
  max_instances?: number
  misfire_grace_time?: number
  description?: string
}

// ─── API 客户端 ─────────────────────────────────────────────────────────────

export const schedulerApi = {
  // ── 任务管理 ─────────────────────────────────────────────────────────────

  /** 获取任务列表 */
  fetchTasks() {
    return req<{ data: ScheduledTask[]; total: number }>('/tasks')
  },

  /** 获取单个任务 */
  fetchTaskById(id: string) {
    return req<ScheduledTask>(`/tasks/${id}`)
  },

  /** 创建任务 */
  createTask(payload: TaskCreatePayload) {
    return post<ScheduledTask>('/tasks', payload)
  },

  /** 更新任务 */
  updateTask(id: string, payload: TaskUpdatePayload) {
    return post<ScheduledTask>(`/tasks/${id}`, payload)
  },

  /** 删除任务 */
  deleteTask(id: string) {
    return req<{ deleted: boolean; id: string }>(`/tasks/${id}`, { method: 'DELETE' })
  },

  // ── 任务控制 ─────────────────────────────────────────────────────────────

  /** 启动任务 */
  startTask(id: string) {
    return post<{ success: boolean; message: string }>(`/tasks/${id}/start`)
  },

  /** 停止任务 */
  stopTask(id: string) {
    return post<{ success: boolean; message: string }>(`/tasks/${id}/stop`)
  },

  /** 立即执行任务 */
  runTaskNow(id: string) {
    return post<{ success: boolean; message: string }>(`/tasks/${id}/run`)
  },

  // ── 任务日志 ─────────────────────────────────────────────────────────────

  /** 获取任务日志 */
  fetchTaskLogs(id: string, params?: { limit?: number; offset?: number }) {
    const qs = params
      ? new URLSearchParams(
          Object.entries(params)
            .filter(([, v]) => v !== undefined && v !== null)
            .map(([k, v]) => [k, String(v)])
        ).toString()
      : ''
    return get<TaskLog[]>(`/tasks/${id}/logs${qs ? `?${qs}` : ''}`)
  },

  /** 获取最近日志 */
  fetchRecentLogs(params?: { limit?: number }) {
    const qs = params
      ? new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)])).toString()
      : ''
    return get<TaskLog[]>(`/logs${qs ? `?${qs}` : ''}`)
  },

  // ── 调度器状态 ─────────────────────────────────────────────────────────────

  /** 获取调度器状态 */
  fetchSchedulerStatus() {
    return get<{
      status: 'running' | 'stopped' | 'paused'
      task_count: number
      running_tasks: number
      pending_tasks: number
    }>('/status')
  },

  /** 启动调度器 */
  startScheduler() {
    return post<{ success: boolean; message: string }>('/start')
  },

  /** 停止调度器 */
  stopScheduler() {
    return post<{ success: boolean; message: string }>('/stop')
  },

  /** 获取可用的任务函数列表 */
  fetchAvailableFunctions() {
    return get<{ functions: Array<{ name: string; module: string; description?: string }> }>(
      '/functions'
    )
  }
}

// Named exports
export const {
  fetchTasks,
  fetchTaskById,
  createTask,
  updateTask,
  deleteTask,
  startTask,
  stopTask,
  runTaskNow,
  fetchTaskLogs,
  fetchRecentLogs,
  fetchSchedulerStatus,
  startScheduler,
  stopScheduler,
  fetchAvailableFunctions
} = schedulerApi

export default schedulerApi

/**
 * Web Worker 管理器
 * 用于管理和调度 Web Worker
 */
import { logger } from '@/utils/logger'

type WorkerRecord = Record<string, unknown>
type WorkerParams = Record<string, unknown>

type WorkerTask = {
  id: string
  operation: string
  data: WorkerRecord[]
  params: WorkerParams
  resolve: (value: unknown) => void
  reject: (reason: unknown) => void
}

/** 挂起队列中的任务描述（尚未分配 id） */
type PendingTask = {
  operation: string
  data: WorkerRecord[]
  params: WorkerParams
  resolve: (value: unknown) => void
  reject: (reason: unknown) => void
}

type WorkerResultMessage = {
  id: string
  success: boolean
  result: unknown
  error?: string
  duration: number
}

class WorkerManager {
  private worker: Worker | null = null
  private taskQueue: Map<string, WorkerTask> = new Map()
  /** 挂起队列：Worker 繁忙时排队等待的任务 */
  private pendingQueue: PendingTask[] = []
  private isProcessing = false

  /**
   * 初始化 Worker
   */
  private initWorker() {
    if (this.worker) return

    try {
      // 动态导入 Worker
      this.worker = new Worker(new URL('./data-processor.worker.ts', import.meta.url), {
        type: 'module'
      })

      this.worker.onmessage = (e: MessageEvent<WorkerResultMessage>) => {
        const { id, success, result, error } = e.data

        const task = this.taskQueue.get(id)
        if (!task) return

        if (success) {
          task.resolve(result)
        } else {
          logger.error(`Worker 处理失败: ${task.operation}, 错误: ${error ?? '未知错误'}`)
          task.reject(new Error(error ?? 'Worker 执行失败'))
        }

        this.taskQueue.delete(id)
        this.isProcessing = false

        // 自动取出挂起队列中的下一个任务
        this._drainPendingQueue()
      }

      this.worker.onerror = (error) => {
        logger.error('Worker 错误:', error)
        this.taskQueue.forEach((task) => {
          task.reject(new Error('Worker 执行错误'))
        })
        this.taskQueue.clear()
        this.isProcessing = false
      }
    } catch (error) {
      logger.error('Web Worker 初始化失败:', error)
    }
  }

  /**
   * 执行任务
   * 若 Worker 正在处理任务，新任务将进入挂起队列，前一任务完成后自动执行。
   */
  async execute<T = WorkerRecord[]>(
    operation: string,
    data: WorkerRecord[],
    params: WorkerParams = {}
  ): Promise<T> {
    // 如果数据量小，直接在主线程处理
    if (data.length < 100) {
      return this.processInMainThread(operation, data, params) as T
    }

    // 并发控制：若 Worker 正在处理，将任务加入挂起队列等待
    if (this.isProcessing) {
      return new Promise<T>((resolve, reject) => {
        this.pendingQueue.push({
          operation,
          data,
          params,
          resolve: resolve as (value: unknown) => void,
          reject
        })
      })
    }
    // 初始化 Worker
    if (!this.worker) {
      this.initWorker()
    }

    if (!this.worker) {
      // Worker 不可用，降级到主线程
      logger.warn('Worker 不可用，降级到主线程处理')
      return this.processInMainThread(operation, data, params) as T
    }

    return new Promise<T>((resolve, reject) => {
      const id = `task_${Date.now()}_${Math.random().toString(36).slice(2, 11)}`

      const task: WorkerTask = {
        id,
        operation,
        data,
        params,
        resolve: resolve as (value: unknown) => void,
        reject: reject as (reason: unknown) => void
      }

      this.taskQueue.set(id, task)

      // 发送任务到 Worker
      this.worker!.postMessage({
        id,
        operation,
        data,
        params
      })

      this.isProcessing = true

      // 设置超时
      setTimeout(() => {
        if (this.taskQueue.has(id)) {
          this.taskQueue.delete(id)
          reject(new Error('Worker 任务超时'))
        }
      }, 30000) // 30秒超时
    })
  }

  /**
   * 主线程处理（降级方案）
   * 与 data-processor.worker.ts 中的实现保持逻辑一致。
   */
  private processInMainThread(
    operation: string,
    data: WorkerRecord[],
    params: WorkerParams
  ): WorkerRecord[] {
    // 简单实现，实际应该复用 Worker 中的逻辑
    switch (operation) {
      case 'filter':
        return this.filterData(data, params)
      case 'sort':
        return this.sortData(data, {
          field: String(params.field ?? ''),
          order: params.order === 'asc' ? 'asc' : 'desc'
        })
      case 'aggregate':
        return this.aggregateData(data, params)
      case 'transform':
        return this.transformData(data, params)
      default:
        return data
    }
  }

  private filterData(data: WorkerRecord[], filters: WorkerParams): WorkerRecord[] {
    return data.filter((item) => {
      return Object.entries(filters).every(([key, value]) => {
        if (value === null || value === undefined || value === '') return true
        const itemValue = item[key]
        if (Array.isArray(value)) return value.includes(itemValue)
        if (typeof value === 'string' && typeof itemValue === 'string') {
          return itemValue.toLowerCase().includes(value.toLowerCase())
        }
        return itemValue === value
      })
    })
  }

  private sortData(
    data: WorkerRecord[],
    { field, order }: { field: string; order: 'asc' | 'desc' }
  ): WorkerRecord[] {
    return [...data].sort((a, b) => {
      const aVal = a[field] as string | number | boolean | null | undefined
      const bVal = b[field] as string | number | boolean | null | undefined

      if (aVal === bVal) return 0
      const comparison = aVal! > bVal! ? 1 : -1
      return order === 'asc' ? comparison : -comparison
    })
  }

  /** 聚合（降级主线程实现，与 data-processor.worker.ts 保持一致） */
  private aggregateData(data: WorkerRecord[], params: WorkerParams): WorkerRecord[] {
    const { groupBy, aggregations } = params as {
      groupBy?: string[]
      aggregations?: Array<{ field: string; type: string; alias: string }>
    }
    if (!groupBy || !aggregations) return data

    // TypeScript 窄化后 aggregations 仍可能被推断为 undefined，显式断言
    const aggList = aggregations

    const groups = new Map<string, Record<string, unknown>>()
    data.forEach((item) => {
      const key = groupBy.map((f: string) => item[f]).join('|')
      if (!groups.has(key)) {
        const groupItem: Record<string, unknown> = {}
        groupBy.forEach((f: string) => {
          groupItem[f] = item[f]
        })
        groups.set(key, groupItem)
      }
      const group = groups.get(key)!
      aggList.forEach((agg) => {
        const { field: f, type, alias } = agg
        const value = item[f]
        switch (type) {
          case 'sum':
            group[alias] = ((group[alias] as number) || 0) + (Number(value) || 0)
            break
          case 'count':
            group[alias] = ((group[alias] as number) || 0) + 1
            break
          case 'avg':
            if (!Array.isArray(group[alias])) group[alias] = []
            ;(group[alias] as number[]).push(Number(value) || 0)
            break
          case 'min':
            group[alias] = Math.min((group[alias] as number) ?? Infinity, Number(value) || 0)
            break
          case 'max':
            group[alias] = Math.max((group[alias] as number) ?? -Infinity, Number(value) || 0)
            break
        }
      })
    })
    const result = Array.from(groups.values())
    result.forEach((group) => {
      aggregations.forEach((agg) => {
        if (agg.type === 'avg' && Array.isArray(group[agg.alias])) {
          const vals = group[agg.alias] as number[]
          group[agg.alias] = vals.length > 0 ? vals.reduce((a, b) => a + b, 0) / vals.length : 0
        }
      })
    })
    return result
  }

  /** 数据转换（降级主线程实现，与 data-processor.worker.ts 保持一致） */
  private transformData(data: WorkerRecord[], params: WorkerParams): WorkerRecord[] {
    const { transforms } = params as {
      transforms?: Array<{ field: string; type: string; params?: Record<string, unknown> }>
    }
    if (!transforms) return data
    return data.map((item) => {
      const newItem = { ...item }
      transforms.forEach((transform) => {
        const { field, type, params: tp } = transform
        switch (type) {
          case 'round':
            newItem[field] =
              Math.round(Number(newItem[field]) * ((tp?.precision as number) || 1)) /
              ((tp?.precision as number) || 1)
            break
          case 'format':
            if (tp?.type === 'number') newItem[field] = Number(newItem[field])
            else if (tp?.type === 'string') newItem[field] = String(newItem[field] ?? '')
            break
          case 'calc':
            // 动态表达式降级已禁用，calc 操作保持原值（no-op）
            break
        }
      })
      return newItem
    })
  }

  /**
   * 终止 Worker
   */
  terminate() {
    if (this.worker) {
      this.worker.terminate()
      this.worker = null
      this.taskQueue.clear()
      // 拒绝所有挂起任务
      while (this.pendingQueue.length > 0) {
        const pending = this.pendingQueue.shift()!
        pending.reject(new Error('Worker 已终止'))
      }
    }
  }

  /**
   * 自动处理挂起队列：当 Worker 空闲时取出下一个任务执行
   */
  private _drainPendingQueue() {
    if (this.isProcessing || this.pendingQueue.length === 0) return
    const next = this.pendingQueue.shift()!
    this.execute(next.operation, next.data, next.params).then(next.resolve).catch(next.reject)
  }
}

// 导出单例
export const workerManager = new WorkerManager()

// 页面卸载时终止 Worker
if (typeof window !== 'undefined') {
  window.addEventListener('beforeunload', () => {
    workerManager.terminate()
  })
}

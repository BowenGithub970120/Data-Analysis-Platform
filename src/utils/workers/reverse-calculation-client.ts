import type { ProfitFormData } from '../../views/business-analysis/profit-analysis/utils/types'
import type {
  ReverseCalculationConfig,
  ReverseCalculationResult
} from '../../views/business-analysis/profit-analysis/utils/types/reverseTypes'
import { reverseCalculate } from '../../views/business-analysis/profit-analysis/utils/solver/reverseSolver'
import { installBrowserCalcDataPort } from '../../views/business-analysis/profit-analysis/utils/calculations/calc-data-port.browser'
import { collectReverseCalcBaseData } from './reverse-calc-data.browser'

type ReverseWorkerResponse = {
  id: string
  success: boolean
  result?: ReverseCalculationResult
  error?: string
}

class ReverseCalculationWorkerClient {
  private worker: Worker | null = null
  private activeTasks = new Map<
    string,
    {
      resolve: (result: ReverseCalculationResult) => void
      reject: (reason?: unknown) => void
    }
  >()

  private ensureWorker() {
    if (this.worker) return this.worker

    this.worker = new Worker(new URL('./reverse-calculation.worker.ts', import.meta.url), {
      type: 'module'
    })

    this.worker.onmessage = (event: MessageEvent<ReverseWorkerResponse>) => {
      const { id, success, result, error } = event.data
      const task = this.activeTasks.get(id)
      if (!task) return

      this.activeTasks.delete(id)

      if (success && result) {
        task.resolve(result)
      } else {
        task.reject(new Error(error ?? '反算失败'))
      }
    }

    this.worker.onerror = (error) => {
      const failure = error instanceof Error ? error : new Error('反算 Worker 发生错误')
      this.activeTasks.forEach((task) => task.reject(failure))
      this.activeTasks.clear()
      this.worker?.terminate()
      this.worker = null
    }

    return this.worker
  }

  async execute(
    formData: Partial<ProfitFormData>,
    config: ReverseCalculationConfig
  ): Promise<ReverseCalculationResult> {
    if (typeof Worker === 'undefined') {
      installBrowserCalcDataPort()
      return reverseCalculate(formData, config)
    }

    // 基础数据在主线程预取后随消息序列化传入：
    // Worker 依赖图不得包含 @/api / @/router，否则其 Rollup 子构建会解析全站 .vue。
    const baseData = await collectReverseCalcBaseData(formData)
    const worker = this.ensureWorker()
    const id = `reverse_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`

    return await new Promise<ReverseCalculationResult>((resolve, reject) => {
      this.activeTasks.set(id, { resolve, reject })
      worker.postMessage({ id, formData, config, baseData })
    })
  }

  terminate() {
    this.worker?.terminate()
    this.worker = null
    this.activeTasks.clear()
  }
}

export const reverseCalculationWorkerClient = new ReverseCalculationWorkerClient()

import type { ProfitFormData } from '../../views/business-analysis/profit-analysis/utils/types'
import type {
  ReverseCalculationConfig,
  ReverseCalculationResult
} from '../../views/business-analysis/profit-analysis/utils/types/reverseTypes'
import { reverseCalculate } from '../../views/business-analysis/profit-analysis/utils/solver/reverseSolver'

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
      return reverseCalculate(formData, config)
    }

    const worker = this.ensureWorker()
    const id = `reverse_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`

    return await new Promise<ReverseCalculationResult>((resolve, reject) => {
      this.activeTasks.set(id, { resolve, reject })
      worker.postMessage({ id, formData, config })
    })
  }

  terminate() {
    this.worker?.terminate()
    this.worker = null
    this.activeTasks.clear()
  }
}

export const reverseCalculationWorkerClient = new ReverseCalculationWorkerClient()

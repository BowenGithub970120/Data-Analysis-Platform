import { reverseCalculate } from '../../views/business-analysis/profit-analysis/utils/solver/reverseSolver'
import type { ProfitFormData } from '../../views/business-analysis/profit-analysis/utils/types'
import type {
  ReverseCalculationConfig,
  ReverseCalculationResult
} from '../../views/business-analysis/profit-analysis/utils/types/reverseTypes'

type ReverseWorkerRequest = {
  id: string
  formData: Partial<ProfitFormData>
  config: ReverseCalculationConfig
}

type ReverseWorkerResponse = {
  id: string
  success: boolean
  result?: ReverseCalculationResult
  error?: string
}

self.onmessage = async (event: MessageEvent<ReverseWorkerRequest>) => {
  const { id, formData, config } = event.data

  try {
    const result = await reverseCalculate(formData, config)
    const payload: ReverseWorkerResponse = {
      id,
      success: true,
      result
    }
    self.postMessage(payload)
  } catch (error) {
    const payload: ReverseWorkerResponse = {
      id,
      success: false,
      error: error instanceof Error ? error.message : '反算执行失败'
    }
    self.postMessage(payload)
  }
}

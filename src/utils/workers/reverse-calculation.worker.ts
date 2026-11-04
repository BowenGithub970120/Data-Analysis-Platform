import { reverseCalculate } from '../../views/business-analysis/profit-analysis/utils/solver/reverseSolver'
import type { ProfitFormData } from '../../views/business-analysis/profit-analysis/utils/types'
import type {
  ReverseCalculationConfig,
  ReverseCalculationResult
} from '../../views/business-analysis/profit-analysis/utils/types/reverseTypes'
import { installSnapshotCalcDataPort } from './reverse-calc-data'
import type { ReverseCalcBaseData } from './reverse-calc-data'

type ReverseWorkerRequest = {
  id: string
  formData: Partial<ProfitFormData>
  config: ReverseCalculationConfig
  baseData: ReverseCalcBaseData
}

type ReverseWorkerResponse = {
  id: string
  success: boolean
  result?: ReverseCalculationResult
  error?: string
}

// 端口是模块级单例，因此任务必须串行：否则并发消息会互相覆盖基础数据快照。
// Worker 本身单线程，串行化不损失吞吐，且保证每个任务全程使用自己的数据。
let queue: Promise<void> = Promise.resolve()

async function run(request: ReverseWorkerRequest): Promise<void> {
  const { id, formData, config, baseData } = request
  let payload: ReverseWorkerResponse
  try {
    if (!baseData) {
      throw new Error('反算基础数据快照缺失：主线程需先预取税率与银行费率')
    }
    installSnapshotCalcDataPort(baseData)
    const result = await reverseCalculate(formData, config)
    payload = { id, success: true, result }
  } catch (error) {
    payload = {
      id,
      success: false,
      error: error instanceof Error ? error.message : '反算执行失败'
    }
  }
  self.postMessage(payload)
}

self.onmessage = (event: MessageEvent<ReverseWorkerRequest>) => {
  const request = event.data
  queue = queue.then(() => run(request))
}

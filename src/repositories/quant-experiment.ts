// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
/**
 * Quant Experiment Repository — 实验管道领域数据访问层
 * 封装 @/api/quant/experiment 调用，解耦 Store 与 API 直连
 */
import * as experimentApi from '@/api/quant/experiment'
import type { Experiment } from '@/views/quant-analysis/experiment/types'

export class QuantExperimentRepository {
  async listExperiments(params?: Record<string, unknown>): Promise<Experiment[]> {
    const result = await experimentApi.listExperiments(params)
    return Array.isArray(result) ? (result as Experiment[]) : []
  }

  async getExperiment(id: string): Promise<Experiment | null> {
    return (await experimentApi.getExperimentDetail(id)) as Experiment | null
  }

  async runExperiment(data: Record<string, unknown>) {
    return await experimentApi.runExperiment(data)
  }

  async runAiPipeline(data: Record<string, unknown>) {
    return await experimentApi.runAiPipeline(data)
  }

  async deleteExperiment(id: string) {
    await experimentApi.deleteExperiment(id)
  }
}

let _instance: QuantExperimentRepository | null = null
export const useQuantExperimentRepository = () => {
  if (!_instance) _instance = new QuantExperimentRepository()
  return _instance
}

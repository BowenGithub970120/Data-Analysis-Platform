/**
 * Quant Workflow Repository — 工作流领域数据访问层
 * 封装 @/api/quant/workflow 调用，解耦 Store 与 API 直连
 */
import * as workflowApi from '@/api/quant/workflow'
import type {
  Workflow,
  WorkflowRun,
  NodeTypeDefinition
} from '@/views/quant-analysis/workflow/types'

export class QuantWorkflowRepository {
  async listWorkflows(params?: Record<string, unknown>): Promise<Workflow[]> {
    const result = await workflowApi.listWorkflows(params)
    return Array.isArray(result) ? (result as Workflow[]) : []
  }

  async createWorkflow(data: Record<string, unknown>): Promise<Workflow | null> {
    return (await workflowApi.createWorkflow(data)) as Workflow | null
  }

  async updateWorkflow(id: string, data: Record<string, unknown>): Promise<Workflow | null> {
    return (await workflowApi.updateWorkflow(id, data)) as Workflow | null
  }

  async runWorkflow(id: string): Promise<WorkflowRun | null> {
    return (await workflowApi.runWorkflow(id)) as WorkflowRun | null
  }

  async getWorkflowRun(runId: string): Promise<WorkflowRun | null> {
    return (await workflowApi.getWorkflowRun(runId)) as WorkflowRun | null
  }

  async listNodeTypes(): Promise<NodeTypeDefinition[]> {
    const result = await workflowApi.listNodeTypes()
    return Array.isArray(result) ? (result as NodeTypeDefinition[]) : []
  }
}

let _instance: QuantWorkflowRepository | null = null
export const useQuantWorkflowRepository = () => {
  if (!_instance) _instance = new QuantWorkflowRepository()
  return _instance
}

/**
 * 工作流 Store — 管理流列表、当前工作流、工作流运行
 * Phase 3：集成 @vue-flow/core 的节点/边状态
 * Phase 5：画布自动保存 + dirty 标记
 * Tech-debt fix: 用类型化接口替代 Record<string, unknown>
 */

import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { Node as VueFlowNode, Edge as VueFlowEdge } from '@vue-flow/core'
import { useQuantWorkflowRepository } from '@/repositories/quant-workflow'
import type {
  Workflow,
  WorkflowNode,
  WorkflowEdge,
  WorkflowRun,
  NodeTypeDefinition,
  QueueStatus,
  WorkflowTemplate
} from '@/views/quant-analysis/workflow/types'

export const useQuantWorkflowStore = defineStore(
  'quantWorkflow',
  () => {
    const repo = useQuantWorkflowRepository()
    const workflowList = ref<Workflow[]>([])
    const currentWorkflow = ref<Workflow | null>(null)
    const runStatus = ref<WorkflowRun | null>(null)
    const loading = ref(false)

    /** VueFlow 画布节点 */
    const flowNodes = ref<VueFlowNode[]>([])
    /** VueFlow 画布连线 */
    const flowEdges = ref<VueFlowEdge[]>([])
    /** 可用节点类型列表（从后端加载，失败时为空数组） */
    const nodeTypes = ref<NodeTypeDefinition[]>([])

    /** 画布是否有未保存的改动 */
    const isDirty = ref(false)

    /** 标记画布有未保存的改动 */
    function markDirty() {
      isDirty.value = true
    }

    /** 标记画布已保存（clean） */
    function markClean() {
      isDirty.value = false
    }

    async function fetchWorkflows() {
      loading.value = true
      try {
        workflowList.value = await repo.listWorkflows()
      } catch (error: unknown) {
        console.error('[quant-workflow->fetchWorkflows] error:', error)
        workflowList.value = []
      } finally {
        loading.value = false
      }
    }

    async function saveWorkflow(data: Record<string, unknown>) {
      loading.value = true
      try {
        // 序列化时包含 flowNodes + flowEdges
        const payload: Record<string, unknown> = {
          ...data,
          nodes: flowNodes.value,
          edges: flowEdges.value
        }
        if (payload.id) {
          currentWorkflow.value = await repo.updateWorkflow(payload.id as string, payload)
        } else {
          currentWorkflow.value = await repo.createWorkflow(payload)
        }
        await fetchWorkflows()
        markClean()
      } finally {
        loading.value = false
      }
    }

    async function runWorkflow() {
      if (!currentWorkflow.value?.id) return
      loading.value = true
      try {
        runStatus.value = await repo.runWorkflow(currentWorkflow.value.id)
      } finally {
        loading.value = false
      }
    }

    async function fetchWorkflowRun(runId: string) {
      try {
        runStatus.value = await repo.getWorkflowRun(runId)
      } catch (error: unknown) {
        console.error('[quant-workflow->fetchWorkflowRun] error:', error)
        runStatus.value = null
      }
    }

    /**
     * 从后端加载可用节点类型列表。
     * 接口不存在时静默忽略（使用前端内置静态列表）。
     */
    async function loadNodeTypes() {
      try {
        nodeTypes.value = await repo.listNodeTypes()
      } catch (error: unknown) {
        console.error('[quant-workflow->loadNodeTypes] error:', error)
        // 后端可能尚未实现此接口，静默忽略
        nodeTypes.value = []
      }
    }

    /**
     * 将 currentWorkflow 中保存的 nodes/edges JSON 还原到 flowNodes/flowEdges。
     * 若字段缺失则清空画布。
     */
    function loadFromWorkflow() {
      if (!currentWorkflow.value) {
        flowNodes.value = []
        flowEdges.value = []
        return
      }
      const rawNodes = currentWorkflow.value.nodes
      const rawEdges = currentWorkflow.value.edges
      flowNodes.value = Array.isArray(rawNodes) ? (rawNodes as VueFlowNode[]) : []
      flowEdges.value = Array.isArray(rawEdges) ? (rawEdges as VueFlowEdge[]) : []
    }

    return {
      workflowList,
      currentWorkflow,
      runStatus,
      loading,
      flowNodes,
      flowEdges,
      nodeTypes,
      isDirty,
      markDirty,
      markClean,
      fetchWorkflows,
      saveWorkflow,
      runWorkflow,
      fetchWorkflowRun,
      loadNodeTypes,
      loadFromWorkflow
    }
  },
  {
    persist: {
      pick: ['workflowList', 'flowNodes', 'flowEdges', 'currentWorkflow']
    }
  }
)

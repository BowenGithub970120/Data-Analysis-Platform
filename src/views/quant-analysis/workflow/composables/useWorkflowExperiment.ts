/**
 * useWorkflowExperiment — 发送工作流到实验管道
 * 从 workflow/index.vue 拆分
 */
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from '@/utils/element'
import { useQuantWorkflowStore } from '@/store/modules/quant-workflow'
import { quantEventBus } from '@/store/modules/quant-event-bus'

export function useWorkflowExperiment() {
  const router = useRouter()
  const store = useQuantWorkflowStore()

  const canSendToExperiment = computed(() => {
    return !!(store.currentWorkflow?.id && store.flowNodes.length > 0)
  })

  function sendToExperiment() {
    if (!store.currentWorkflow?.id) {
      ElMessage.warning('请先保存工作流')
      return
    }

    // 从工作流节点中提取策略 ID 和参数空间
    const allNodes = store.flowNodes as unknown as Array<{ data: Record<string, unknown> }>
    const strategyNodes = allNodes.filter(
      (n) => n.data?.nodeType === 'strategy_node'
    )
    const strategyId =
      strategyNodes.length > 0
        ? String(
            strategyNodes[0].data?.strategy_id ||
              strategyNodes[0].data?.id ||
              ''
          )
        : ''

    // 收集所有可调参数
    const params: Record<string, unknown> = {}
    for (const node of allNodes) {
      const data = (node.data || {}) as Record<string, unknown>
      for (const key of Object.keys(data)) {
        if (!['id', 'label', 'nodeType', 'type', 'node_type', 'name'].includes(key)) {
          const val = data[key]
          if (val !== undefined && val !== null && val !== '') {
            params[key] = val
          }
        }
      }
    }

    const workflowName = (store.currentWorkflow.name as string) || '未命名工作流'
    const strategyName =
      strategyNodes.length > 0
        ? String((strategyNodes[0].data as Record<string, unknown>)?.label || strategyId)
        : strategyId

    quantEventBus.emit('workflowToExperiment', {
      workflowId: store.currentWorkflow.id as string,
      workflowName,
      strategyId,
      strategyName,
      parameterSpace: params,
      nodes: store.flowNodes as unknown[],
      edges: store.flowEdges as unknown[]
    })

    ElMessage.success(`已发送"${workflowName}"到实验管道，即将跳转...`)

    setTimeout(() => {
      router.push('/quant-analysis/experiment')
    }, 800)
  }

  return { canSendToExperiment, sendToExperiment }
}

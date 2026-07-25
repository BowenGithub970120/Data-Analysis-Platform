// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
/**
 * useExperimentList — 实验列表 CRUD + 分页 + 搜索 + 从策略/工作流导入
 * P1-3: 明确定位为多策略批量对比平台，只支持从策略库或工作流导入
 */

import { ref, computed, watch } from 'vue'
import { useQuantExperimentStore } from '@/store/modules/quant-experiment'
import { listWorkflows } from '@/api/quant/workflow'
import { strategyApi } from '@/api/quant/strategy'
import type { Experiment, CreateExperimentPayload, ExperimentResult } from '../types'
import type { Workflow } from '@/views/quant-analysis/workflow/types'

export function useExperimentList() {
  const store = useQuantExperimentStore()

  /** 结果面板可见性 */
  const resultVisible = ref(false)
  const resultData = ref<ExperimentResult[]>([])

  /** 创建对话框 */
  const createDialogVisible = ref(false)
  const submitting = ref(false)

  const createForm = ref<CreateExperimentPayload>({
    name: '',
    strategy_id: '',
    start_date: '',
    end_date: ''
  })
  /** param_space 临时编辑字段（JSON 文本） — 自动填充，不可手动编辑 */
  const paramSpaceText = ref('')

  // ── 导入来源：策略 / 工作流 ──────────────────────────────
  const sourceMode = ref<'strategy' | 'workflow'>('strategy')

  // 从策略导入
  const strategyList = ref<{ id: string; name: string }[]>([])
  const selectedStrategyId = ref('')
  const strategyLoading = ref(false)

  // 从工作流导入
  const workflowList = ref<Workflow[]>([])
  const selectedWorkflowId = ref('')
  const workflowLoading = ref(false)

  /** 从工作流节点中提取策略 ID 和参数空间 */
  function extractFromWorkflow(wf: Workflow): {
    strategyId: string
    parameterSpace: Record<string, unknown>
  } {
    const strategyNodes = wf.nodes.filter(
      (n) => n.data?.nodeType === 'strategy' || n.data?.nodeType === 'strategy_node'
    )
    const strategyId =
      strategyNodes.length > 0
        ? (strategyNodes[0].data?.strategy_id as string) ||
          (strategyNodes[0].data?.id as string) ||
          ''
        : ''
    // 收集所有可调参数
    const params: Record<string, unknown> = {}
    for (const node of wf.nodes) {
      const data = node.data || {}
      if (data.parameters && typeof data.parameters === 'object') {
        Object.assign(params, data.parameters as Record<string, unknown>)
      }
    }
    return { strategyId, parameterSpace: Object.keys(params).length > 0 ? params : {} }
  }

  /** 选中策略后自动填充 */
  function onStrategySelected(strategyId: string) {
    if (!strategyId) {
      createForm.value.strategy_id = ''
      paramSpaceText.value = ''
      return
    }
    createForm.value.strategy_id = strategyId
    paramSpaceText.value = '' // 策略模式下参数空间为空（使用策略默认参数）
  }

  /** 选中工作流后自动填充表单 */
  watch(selectedWorkflowId, async (id) => {
    if (!id) return
    const wf = workflowList.value.find((w) => w.id === id)
    if (!wf) return
    const { strategyId, parameterSpace } = extractFromWorkflow(wf)
    if (strategyId) createForm.value.strategy_id = strategyId
    if (Object.keys(parameterSpace).length > 0) {
      paramSpaceText.value = JSON.stringify(parameterSpace, null, 2)
    }
  })

  /** 按需加载数据源 */
  watch(sourceMode, async (mode) => {
    if (mode === 'strategy' && strategyList.value.length === 0) {
      strategyLoading.value = true
      try {
        const res = await strategyApi.list({ limit: 200 })
        const items = res?.data || []
        strategyList.value = Array.isArray(items)
          ? items.map((s: Record<string, unknown>) => ({
              id: String(s.id || ''),
              name: String(s.name || s.id || '')
            }))
          : []
      } catch (error: unknown) {
        console.error('[useExperimentList->items] error:', error)
        strategyList.value = []
      } finally {
        strategyLoading.value = false
      }
    }
    if (mode === 'workflow' && workflowList.value.length === 0) {
      workflowLoading.value = true
      try {
        const list = await listWorkflows({ limit: 100 })
        workflowList.value = Array.isArray(list) ? list : []
      } catch (error: unknown) {
        console.error('[useExperimentList->list] error:', error)
        workflowList.value = []
      } finally {
        workflowLoading.value = false
      }
    }
  })

  function openCreateDialog() {
    createForm.value = { name: '', strategy_id: '', start_date: '', end_date: '' }
    paramSpaceText.value = ''
    sourceMode.value = 'strategy'
    selectedStrategyId.value = ''
    selectedWorkflowId.value = ''
    createDialogVisible.value = true
  }

  /** 从 Workflow 页面通过 event bus 发起的创建（P1-3） */
  function openCreateFromWorkflow(payload: {
    workflowId: string
    workflowName: string
    strategyId: string
    strategyName?: string
    parameterSpace: Record<string, unknown>
  }) {
    createForm.value = {
      name: `批量对比: ${payload.workflowName}`,
      strategy_id: payload.strategyId,
      start_date: '',
      end_date: ''
    }
    paramSpaceText.value =
      Object.keys(payload.parameterSpace).length > 0
        ? JSON.stringify(payload.parameterSpace, null, 2)
        : ''
    sourceMode.value = 'workflow'
    selectedWorkflowId.value = payload.workflowId
    createDialogVisible.value = true
  }

  async function submitCreate() {
    submitting.value = true
    try {
      const payload: Record<string, unknown> = {
        ...createForm.value
      }
      if (paramSpaceText.value) {
        try {
          payload.parameterSpace = JSON.parse(paramSpaceText.value)
        } catch (error: unknown) {
          console.error('[useExperimentList->submitCreate] error:', error)
          /* ignore */
        }
      }
      await store.runExperiment(payload)
      createDialogVisible.value = false
    } finally {
      submitting.value = false
    }
  }

  async function viewResult(row: Experiment) {
    if (row.results && Array.isArray(row.results)) {
      resultData.value = row.results
    } else {
      try {
        const detail = (await store.fetchExperiment(row.id)) as Experiment | null
        const results = detail?.results
        resultData.value = Array.isArray(results) ? results : []
      } catch (error: unknown) {
        console.error('[useExperimentList->results] error:', error)
        resultData.value = []
      }
    }
    resultVisible.value = true
  }

  async function deleteExperiment(id: string) {
    await store.deleteExperiment(id)
  }

  /** 格式化工具 */
  function statusTagType(status: string): 'info' | 'success' | 'warning' | 'danger' {
    const map: Record<string, 'info' | 'success' | 'warning' | 'danger'> = {
      running: 'warning',
      queued: 'warning',
      analyzing: 'warning',
      completed: 'success',
      failed: 'danger',
      pending: 'info'
    }
    return map[status] || 'info'
  }

  function statusLabel(status: string): string {
    const map: Record<string, string> = {
      running: '运行中',
      queued: '排队中',
      analyzing: '分析中',
      completed: '已完成',
      failed: '失败',
      pending: '待运行'
    }
    return map[status] || status || '未知'
  }

  function scoreTagType(score: number): 'success' | 'warning' | 'danger' {
    if (score >= 80) return 'success'
    if (score >= 50) return 'warning'
    return 'danger'
  }

  function formatPercent(v: number): string {
    if (v == null) return '-'
    return `${(v * 100).toFixed(2)}%`
  }

  function formatMetric(v: number): string {
    if (v == null) return '-'
    return v.toFixed(2)
  }

  function formatDuration(startedAt?: string, completedAt?: string): string {
    if (!startedAt) return '-'
    const start = new Date(startedAt).getTime()
    if (isNaN(start)) return '-'
    const end = completedAt ? new Date(completedAt).getTime() : Date.now()
    if (isNaN(end)) return '-'
    const diffSec = Math.round((end - start) / 1000)
    if (diffSec < 60) return `${diffSec}s`
    if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ${diffSec % 60}s`
    const h = Math.floor(diffSec / 3600)
    const m = Math.floor((diffSec % 3600) / 60)
    return `${h}h ${m}m`
  }

  return {
    store,
    resultVisible,
    resultData,
    createDialogVisible,
    submitting,
    createForm,
    paramSpaceText,
    sourceMode,
    strategyList,
    selectedStrategyId,
    strategyLoading,
    workflowList,
    selectedWorkflowId,
    workflowLoading,
    openCreateDialog,
    submitCreate,
    viewResult,
    deleteExperiment,
    statusTagType,
    statusLabel,
    scoreTagType,
    formatPercent,
    formatMetric,
    formatDuration,
    onStrategySelected,
    openCreateFromWorkflow
  }
}

/**
 * useWorkflowHistory — 工作流历史/运行记录/日志
 * 从 workflow/index.vue 抽取，负责历史抽屉中所有 Tab 数据逻辑
 */

import { ref, watch, nextTick } from 'vue'
import { useQuantWorkflowStore } from '@/store/modules/quant-workflow'
import { formatQuantTime } from '../../quant-common'
import * as workflowApi from '@/api/quant/workflow'
import type { Ref } from 'vue'
import type { ElTagType, WorkflowRun, WorkflowLog, WorkflowRunStatus } from '../types'

/** useWorkflowHistory 需要从 canvas/runner 接收的依赖 */
export interface HistoryDependencies {
  currentRunId: Ref<string | null>
  nodeOutputData: Ref<Record<string, unknown> | null>
  nodeOutputDrawerVisible: Ref<boolean>
  renderNodeOutputCharts: () => void
}

export function useWorkflowHistory(deps: HistoryDependencies) {
  const store = useQuantWorkflowStore()

  // ── 运行历史抽屉 Tab ──
  const showRunHistory = ref(false)
  const historyTab = ref<'workflows' | 'runs' | 'logs'>('workflows')

  // ── 运行历史列表 ──
  const workflowRuns = ref<WorkflowRun[]>([])

  // ── N1: 用户日志 ──
  const workflowLogs = ref<WorkflowLog[]>([])
  const logLevelFilter = ref<string>('')

  // ── 运行记录 Tab ──
  async function loadWorkflowRuns() {
    if (!store.currentWorkflow?.id) return
    try {
      const result = await workflowApi.getWorkflowRuns(store.currentWorkflow.id)
      workflowRuns.value = Array.isArray(result) ? (result as WorkflowRun[]) : []
    } catch (error: unknown) {
      console.error('[useWorkflowHistory->result] error:', error)
      workflowRuns.value = []
    }
  }

  function runStatusType(status: WorkflowRunStatus): ElTagType {
    switch (status) {
      case 'completed':
        return 'success'
      case 'failed':
        return 'danger'
      case 'running':
        return 'warning'
      case 'cancelled':
        return 'info'
      default:
        return 'warning'
    }
  }

  function runStatusDisplayLabel(status: WorkflowRunStatus): string {
    switch (status) {
      case 'completed':
        return '完成'
      case 'failed':
        return '失败'
      case 'running':
        return '运行中'
      case 'cancelled':
        return '已取消'
      case 'queued':
        return '排队中'
      default:
        return status
    }
  }

  function runStatusTagType(status: WorkflowRunStatus): ElTagType {
    const map: Record<WorkflowRunStatus, ElTagType> = {
      running: 'warning',
      completed: 'success',
      failed: 'danger',
      pending: 'info',
      cancelled: 'info',
      queued: 'info'
    }
    return map[status] || 'info'
  }

  function runStatusLabel(status: WorkflowRunStatus): string {
    const map: Record<WorkflowRunStatus, string> = {
      running: '运行中',
      completed: '已完成',
      failed: '失败',
      pending: '待运行',
      cancelled: '已取消',
      queued: '排队中'
    }
    return map[status] || status || '未知'
  }

  async function viewRunResult(run: WorkflowRun) {
    deps.currentRunId.value = run.id
    historyTab.value = 'logs'
    await loadWorkflowLogs(run.id)
    await store.fetchWorkflowRun(run.id)
    deps.nodeOutputData.value = store.runStatus as unknown as Record<string, unknown> | null
    deps.nodeOutputDrawerVisible.value = true
    await nextTick()
    deps.renderNodeOutputCharts()
  }

  // ── N1: 用户日志 ──
  async function loadWorkflowLogs(runId: string) {
    try {
      const result = await workflowApi.getWorkflowLogs(runId, {
        level: logLevelFilter.value || undefined
      })
      const data = result as unknown as { data?: { items?: WorkflowLog[] } }
      workflowLogs.value = data?.data?.items || []
    } catch (error: unknown) {
      console.error('[useWorkflowHistory->data] error:', error)
      workflowLogs.value = []
    }
  }

  function logLevelTagType(level: string): ElTagType {
    switch ((level || '').toUpperCase()) {
      case 'DEBUG':
        return 'info'
      case 'INFO':
        return 'success'
      case 'WARNING':
        return 'warning'
      case 'ERROR':
        return 'danger'
      default:
        return 'info'
    }
  }

  function loadWorkflow(wf: Record<string, unknown>) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    store.currentWorkflow = wf as any
    store.loadFromWorkflow()
    showRunHistory.value = false
  }

  // 监听运行记录 Tab 切换 → 加载数据
  watch(historyTab, (tab) => {
    if (tab === 'runs') loadWorkflowRuns()
    if (tab === 'logs' && deps.currentRunId.value) loadWorkflowLogs(deps.currentRunId.value)
  })

  // 监听日志级别筛选变更 → 重新加载
  watch(logLevelFilter, () => {
    if (deps.currentRunId.value && historyTab.value === 'logs') {
      loadWorkflowLogs(deps.currentRunId.value)
    }
  })

  return {
    // 状态
    showRunHistory,
    historyTab,
    workflowRuns,
    workflowLogs,
    logLevelFilter,

    // 方法
    loadWorkflowRuns,
    runStatusType,
    runStatusDisplayLabel,
    runStatusTagType,
    runStatusLabel,
    viewRunResult,
    loadWorkflowLogs,
    logLevelTagType,
    loadWorkflow,

    // 工具函数（模板中使用）
    formatQuantTime
  }
}

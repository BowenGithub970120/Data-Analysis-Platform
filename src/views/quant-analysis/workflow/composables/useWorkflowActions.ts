/**
 * useWorkflowActions — 工作流保存/校验/复制/模板操作
 * 从 workflow/index.vue 巨石组件拆分
 */

import { ref } from 'vue'
import { ElMessage } from '@/utils/element'
import { useQuantWorkflowStore } from '@/store/modules/quant-workflow'
import * as workflowApi from '@/api/quant/workflow'
import type { ValidateResult, WorkflowTemplate, WorkflowRun } from '../types'

export function useWorkflowActions() {
  const store = useQuantWorkflowStore()

  // ── N2: 运行前校验 ──
  const validateResult = ref<ValidateResult | null>(null)
  const showValidateDialog = ref(false)
  const isValidating = ref(false)

  // ── N5: 工作流复制/模板 ──
  const showTemplateDialog = ref(false)
  const templateName = ref('')
  const templateDesc = ref('')
  const templateList = ref<WorkflowTemplate[]>([])
  const showTemplateList = ref(false)

  // ── 运行历史 ──
  const workflowRuns = ref<WorkflowRun[]>([])
  const showRunHistory = ref(false)

  /** 保存当前工作流 */
  async function saveCurrentWorkflow() {
    await store.saveWorkflow({
      ...(store.currentWorkflow || {}),
      nodes: store.flowNodes,
      edges: store.flowEdges
    })
  }

  /** 校验当前工作流 */
  async function validateCurrentWorkflow() {
    if (!store.currentWorkflow?.id) {
      ElMessage.warning('请先保存工作流')
      return
    }
    isValidating.value = true
    try {
      await saveCurrentWorkflow()
      const result = await workflowApi.validateWorkflow(store.currentWorkflow.id)
      validateResult.value = result.data || null
      showValidateDialog.value = true
    } catch (error: unknown) {
      console.error('[useWorkflowActions->result] error:', error)
      ElMessage.error('校验请求失败')
    } finally {
      isValidating.value = false
    }
  }

  /** 复制当前工作流 */
  async function copyCurrentWorkflow() {
    if (!store.currentWorkflow?.id) return
    try {
      await workflowApi.copyWorkflow(store.currentWorkflow.id)
      ElMessage.success('工作流已复制')
      await store.fetchWorkflows()
    } catch (error: unknown) {
      console.error('[useWorkflowActions->copyCurrentWorkflow] error:', error)
      ElMessage.error('复制失败')
    }
  }

  /** 按 ID 复制工作流 */
  async function copyWorkflowById(wfId: string) {
    try {
      await workflowApi.copyWorkflow(wfId)
      ElMessage.success('工作流已复制')
      await store.fetchWorkflows()
    } catch (error: unknown) {
      console.error('[useWorkflowActions->copyWorkflowById] error:', error)
      ElMessage.error('复制失败')
    }
  }

  /** 保存当前工作流为模板 */
  async function saveCurrentAsTemplate() {
    if (!store.currentWorkflow?.id) return
    await saveCurrentWorkflow()
    templateName.value = (store.currentWorkflow?.name || '') + ' (模板)'
    templateDesc.value = ''
    showTemplateDialog.value = true
  }

  /** 执行保存模板 */
  async function doSaveTemplate() {
    if (!templateName.value) {
      ElMessage.warning('请输入模板名称')
      return
    }
    try {
      await workflowApi.saveAsTemplate(store.currentWorkflow!.id, {
        name: templateName.value,
        description: templateDesc.value || undefined
      })
      ElMessage.success('已保存为模板')
      showTemplateDialog.value = false
    } catch (error: unknown) {
      console.error('[useWorkflowActions->doSaveTemplate] error:', error)
      ElMessage.error('保存模板失败')
    }
  }

  /** 加载模板列表 */
  async function loadTemplates() {
    try {
      const result = await workflowApi.listTemplates()
      templateList.value = result.items || []
    } catch (error: unknown) {
      console.error('[useWorkflowActions->result] error:', error)
      templateList.value = []
    }
    showTemplateList.value = true
  }

  /** 从模板创建工作流 */
  async function createFromTemplate(tpl: WorkflowTemplate) {
    try {
      await workflowApi.copyWorkflow(tpl.id)
      ElMessage.success('已从模板创建工作流')
      await store.fetchWorkflows()
      showTemplateList.value = false
    } catch (error: unknown) {
      console.error('[useWorkflowActions->createFromTemplate] error:', error)
      ElMessage.error('创建失败')
    }
  }

  /** 加载工作流运行记录 */
  async function loadWorkflowRuns() {
    if (!store.currentWorkflow?.id) return
    try {
      const result = await workflowApi.getWorkflowRuns(store.currentWorkflow.id)
      workflowRuns.value = Array.isArray(result) ? result : []
    } catch (error: unknown) {
      console.error('[useWorkflowActions->result] error:', error)
      workflowRuns.value = []
    }
  }

  return {
    // 校验
    validateResult,
    showValidateDialog,
    isValidating,
    validateCurrentWorkflow,

    // 模板
    showTemplateDialog,
    templateName,
    templateDesc,
    templateList,
    showTemplateList,
    saveCurrentAsTemplate,
    doSaveTemplate,
    loadTemplates,
    createFromTemplate,

    // 复制
    copyCurrentWorkflow,
    copyWorkflowById,

    // 保存
    saveCurrentWorkflow,

    // 运行历史
    workflowRuns,
    showRunHistory,
    loadWorkflowRuns
  }
}

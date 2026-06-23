/**
 * useBacktestTemplates — 回测参数模板管理
 *
 * 基于 localStorage 存储，支持保存/加载/删除/列出模板。
 * P2-3 新增
 */
import { ref } from 'vue'
import { ElMessage } from '@/utils/element'

export interface BacktestTemplate {
  id: string
  name: string
  params: Record<string, unknown>
  createdAt: number
}

const TEMPLATE_KEY = 'quant-backtest-templates'
const MAX_TEMPLATES = 20

function generateId(): string {
  return `btpl_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`
}

export function useBacktestTemplates() {
  const templates = ref<BacktestTemplate[]>([])
  const showSaveDialog = ref(false)
  const saveName = ref('')

  function loadAll(): BacktestTemplate[] {
    try {
      const raw = localStorage.getItem(TEMPLATE_KEY)
      const list: BacktestTemplate[] = raw ? JSON.parse(raw) : []
      templates.value = list
      return list
    } catch (error: unknown) {
      console.error('[useBacktestTemplates->raw] error:', error)
      templates.value = []
      return []
    }
  }

  function saveTemplate(name: string, params: Record<string, unknown>): boolean {
    const list = loadAll()
    if (list.length >= MAX_TEMPLATES) {
      ElMessage.warning(`模板数量已达上限 (${MAX_TEMPLATES})，请先删除旧模板`)
      return false
    }
    list.push({ id: generateId(), name, params: { ...params }, createdAt: Date.now() })
    localStorage.setItem(TEMPLATE_KEY, JSON.stringify(list))
    templates.value = list
    return true
  }

  function loadTemplate(id: string): Record<string, unknown> | null {
    const list = loadAll()
    return list.find((t) => t.id === id)?.params ?? null
  }

  function deleteTemplate(id: string) {
    const list = loadAll().filter((t) => t.id !== id)
    localStorage.setItem(TEMPLATE_KEY, JSON.stringify(list))
    templates.value = list
  }

  function applyTemplate(id: string): Record<string, unknown> | null {
    const params = loadTemplate(id)
    if (params) {
      ElMessage.success('参数模板已加载')
    }
    return params
  }

  function openSaveDialog() {
    saveName.value = ''
    showSaveDialog.value = true
  }

  function confirmSave(currentParams: Record<string, unknown>, name?: string) {
    const finalName = name?.trim() || saveName.value.trim()
    if (!finalName) {
      ElMessage.warning('请输入模板名称')
      return
    }
    const ok = saveTemplate(finalName, currentParams)
    if (ok) {
      showSaveDialog.value = false
      ElMessage.success('参数模板已保存')
    }
  }

  // 初始化加载
  loadAll()

  return {
    templates,
    showSaveDialog,
    saveName,
    loadAll,
    saveTemplate,
    loadTemplate,
    deleteTemplate,
    applyTemplate,
    openSaveDialog,
    confirmSave
  }
}

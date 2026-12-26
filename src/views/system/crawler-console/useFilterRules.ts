/**
 * useFilterRules — filter-rules 域数据逻辑（语义自 FilterConfig.vue 迁移）
 *
 * 关键词组 CRUD / 爬虫过滤配置 / 标题预览。API 契约一字不改；
 * 保存成功由组件 emit('saved') → 60s 生效 banner。
 */
import { ref } from 'vue'
import { ElMessage, ElMessageBox } from '@/utils/element'
import api from '@/api/beef/beef-cattle'

export interface FilterKeywordGroup {
  id: number
  name: string
  description?: string
  weight?: number
  is_exclude?: boolean
  keywords: string[]
}

export interface FilterSpiderConfig {
  spider_name: string
  spider_title: string
  enabled: boolean
  min_score: number
  group_ids: number[]
}

export function useFilterRules() {
  const groups = ref<FilterKeywordGroup[]>([])
  const configs = ref<FilterSpiderConfig[]>([])
  const allGroups = ref<FilterKeywordGroup[]>([])
  const expandedGroupId = ref<number | null>(null)
  const saving = ref(false)
  const showGroupModal = ref(false)
  const groupModalInitialData = ref({
    id: null as number | null,
    name: '',
    description: '',
    weight: 3,
    is_exclude: false,
    keywordsText: ''
  })

  const showPreview = ref(false)
  const previewing = ref(false)
  const preview = ref({
    title: '',
    spiderName: '',
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    result: null as any
  })

  async function loadData(): Promise<void> {
    const [gr, sr] = await Promise.all([api.getFilterGroups(), api.getFilterRules()])
    if (gr.code === 200) {
      const data = (gr.data || []) as unknown as FilterKeywordGroup[]
      groups.value = data
      allGroups.value = data
    }
    if (sr.code === 200 && sr.data) {
      configs.value = (sr.data.configs || []) as unknown as FilterSpiderConfig[]
    }
  }

  function openGroupModal(g?: FilterKeywordGroup): void {
    groupModalInitialData.value = g
      ? {
          id: g.id,
          name: g.name,
          description: g.description ?? '',
          weight: g.weight ?? 3,
          is_exclude: g.is_exclude ?? false,
          keywordsText: (g.keywords ?? []).join('\n')
        }
      : { id: null, name: '', description: '', weight: 3, is_exclude: false, keywordsText: '' }
    showGroupModal.value = true
  }

  async function handleSaveGroup(payload: {
    id: number | null
    name: string
    description: string
    keywords: string[]
    weight: number
    is_exclude: boolean
  }): Promise<void> {
    saving.value = true
    try {
      const body = {
        name: payload.name,
        description: payload.description,
        keywords: payload.keywords,
        weight: payload.weight,
        is_exclude: payload.is_exclude
      }
      if (payload.id) await api.updateFilterGroup(payload.id, body)
      else await api.createFilterGroup(body)
      showGroupModal.value = false
      await loadData()
    } catch (e: unknown) {
      ElMessage.error(e instanceof Error ? e.message : '保存失败')
    } finally {
      saving.value = false
    }
  }

  async function confirmDeleteGroup(g: FilterKeywordGroup): Promise<void> {
    try {
      await ElMessageBox.confirm(
        `确定删除关键词组「${g.name}」？\n该组将同时从所有数据源配置中移除。`,
        '删除确认',
        { confirmButtonText: '确认删除', cancelButtonText: '取消', type: 'warning' }
      )
    } catch {
      return
    }
    await api.deleteFilterGroup(g.id)
    if (expandedGroupId.value === g.id) expandedGroupId.value = null
    await loadData()
  }

  async function saveSpiderConfig(cfg: FilterSpiderConfig): Promise<void> {
    await api.updateSpiderFilterConfig(cfg.spider_name, {
      enabled: cfg.enabled,
      min_score: cfg.min_score,
      group_ids: cfg.group_ids
    })
  }

  async function toggleSpiderEnabled(cfg: FilterSpiderConfig): Promise<void> {
    cfg.enabled = !cfg.enabled
    await saveSpiderConfig(cfg)
  }

  async function updateMinScore(cfg: FilterSpiderConfig, val: number): Promise<void> {
    cfg.min_score = val
    await saveSpiderConfig(cfg)
  }

  async function toggleGroupForSpider(cfg: FilterSpiderConfig, groupId: number): Promise<void> {
    const ids = [...cfg.group_ids]
    const idx = ids.indexOf(groupId)
    if (idx >= 0) ids.splice(idx, 1)
    else ids.push(groupId)
    cfg.group_ids = ids
    await saveSpiderConfig(cfg)
  }

  async function handleRunPreview(payload: { title: string; spiderName: string }): Promise<void> {
    if (!payload.title) return
    previewing.value = true
    try {
      const res = await api.previewFilter(payload.title, payload.spiderName)
      if (res.code === 200) preview.value.result = res.data
    } finally {
      previewing.value = false
    }
  }

  return {
    groups,
    configs,
    allGroups,
    expandedGroupId,
    saving,
    showGroupModal,
    groupModalInitialData,
    showPreview,
    previewing,
    preview,
    loadData,
    openGroupModal,
    handleSaveGroup,
    confirmDeleteGroup,
    toggleSpiderEnabled,
    updateMinScore,
    toggleGroupForSpider,
    handleRunPreview
  }
}

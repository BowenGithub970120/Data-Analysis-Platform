<template>
  <div class="filter-config" :class="props.embedded ? 'embedded-view' : 'animate-slide-up'">
    <div v-if="!props.embedded" class="mb-6">
      <h1 class="text-2xl font-semibold text-text-primary">过滤规则配置</h1>
      <p class="text-sm text-text-muted mt-1">
        管理关键词组，为每个数据源配置不同的过滤策略。规则修改后60秒内自动生效，无需重启。
      </p>
    </div>

    <div class="filter-layout" :class="{ 'filter-layout--embedded': props.embedded }">
      <!-- ═══ 左栏 ═══ -->
      <div class="filter-left-column">
        <KeywordGroupList
          :groups="groups"
          :expanded-group-id="expandedGroupId"
          @create-group="openGroupModal()"
          @edit-group="openGroupModal"
          @delete-group="confirmDeleteGroup"
          @toggle-expand="(id: number) => (expandedGroupId = expandedGroupId === id ? null : id)"
        />
        <AIFilterSettings />
      </div>

      <!-- ═══ 右栏 ═══ -->
      <SourceFilterConfig
        :configs="configs"
        :all-groups="allGroups"
        @toggle-enabled="toggleSpiderEnabled"
        @update-min-score="updateMinScore"
        @toggle-group="toggleGroupForSpider"
        @open-test="showPreview = true"
      />
    </div>

    <KeywordGroupModal
      v-model="showGroupModal"
      :initial-data="groupModalInitialData"
      :saving="saving"
      @save="handleSaveGroup"
    />

    <TitleTestModal
      v-model="showPreview"
      :spider-configs="configs"
      :testing="previewing"
      :result="preview.result"
      @test="handleRunPreview"
    />
  </div>
</template>

<script setup lang="ts">
  import { ref, onMounted, onActivated, type PropType } from 'vue'
  import { ElMessage, ElMessageBox } from '@/utils/element'
  import KeywordGroupList from './components/KeywordGroupList.vue'
  import AIFilterSettings from './components/AIFilterSettings.vue'
  import SourceFilterConfig from './components/SourceFilterConfig.vue'
  import KeywordGroupModal from './components/KeywordGroupModal.vue'
  import TitleTestModal from './components/TitleTestModal.vue'
  import api from '@/api/beef/beef-cattle'

  const props = defineProps({
    embedded: {
      type: Boolean as PropType<boolean>,
      default: false
    }
  })

  const emit = defineEmits<{
    (e: 'saved'): void
  }>()

  interface FilterKeywordGroup {
    id: number
    name: string
    description?: string
    weight?: number
    is_exclude?: boolean
    keywords: string[]
  }

  interface FilterSpiderConfig {
    spider_name: string
    spider_title: string
    enabled: boolean
    min_score: number
    group_ids: number[]
  }

  // ── 数据 ───────────────────────────────────────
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

  // ── 加载 ────────────────────────────────────────
  async function loadData() {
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

  // ── 关键词组操作 ──────────────────────────────────
  function openGroupModal(g?: FilterKeywordGroup) {
    if (g) {
      groupModalInitialData.value = {
        id: g.id,
        name: g.name,
        description: g.description ?? '',
        weight: g.weight ?? 3,
        is_exclude: g.is_exclude ?? false,
        keywordsText: (g.keywords ?? []).join('\n')
      }
    } else {
      groupModalInitialData.value = {
        id: null,
        name: '',
        description: '',
        weight: 3,
        is_exclude: false,
        keywordsText: ''
      }
    }
    showGroupModal.value = true
  }

  async function handleSaveGroup(payload: {
    id: number | null
    name: string
    description: string
    keywords: string[]
    weight: number
    is_exclude: boolean
  }) {
    saving.value = true
    try {
      if (payload.id) {
        await api.updateFilterGroup(payload.id, {
          name: payload.name,
          description: payload.description,
          keywords: payload.keywords,
          weight: payload.weight,
          is_exclude: payload.is_exclude
        })
      } else {
        await api.createFilterGroup({
          name: payload.name,
          description: payload.description,
          keywords: payload.keywords,
          weight: payload.weight,
          is_exclude: payload.is_exclude
        })
      }
      showGroupModal.value = false
      await loadData()
      emit('saved')
    } catch (e: unknown) {
      ElMessage.error(e instanceof Error ? e.message : '保存失败')
    } finally {
      saving.value = false
    }
  }

  async function confirmDeleteGroup(g: FilterKeywordGroup) {
    try {
      await ElMessageBox.confirm(
        `确定删除关键词组「${g.name}」？\n该组将同时从所有数据源配置中移除。`,
        '删除确认',
        {
          confirmButtonText: '确认删除',
          cancelButtonText: '取消',
          type: 'warning'
        }
      )
    } catch {
      return
    }
    await api.deleteFilterGroup(g.id)
    if (expandedGroupId.value === g.id) expandedGroupId.value = null
    await loadData()
    emit('saved')
  }

  // ── 爬虫配置操作 ──────────────────────────────────
  async function toggleSpiderEnabled(cfg: FilterSpiderConfig) {
    cfg.enabled = !cfg.enabled
    await api.updateSpiderFilterConfig(cfg.spider_name, {
      enabled: cfg.enabled,
      min_score: cfg.min_score,
      group_ids: cfg.group_ids
    })
    emit('saved')
  }

  async function updateMinScore(cfg: FilterSpiderConfig, val: number) {
    cfg.min_score = val
    await api.updateSpiderFilterConfig(cfg.spider_name, {
      enabled: cfg.enabled,
      min_score: val,
      group_ids: cfg.group_ids
    })
    emit('saved')
  }

  async function toggleGroupForSpider(cfg: FilterSpiderConfig, groupId: number) {
    const ids = [...cfg.group_ids]
    const idx = ids.indexOf(groupId)
    if (idx >= 0) ids.splice(idx, 1)
    else ids.push(groupId)
    cfg.group_ids = ids
    await api.updateSpiderFilterConfig(cfg.spider_name, {
      enabled: cfg.enabled,
      min_score: cfg.min_score,
      group_ids: ids
    })
    emit('saved')
  }

  // ── 标题预览 ──────────────────────────────────────
  async function handleRunPreview(payload: { title: string; spiderName: string }) {
    if (!payload.title) return
    previewing.value = true
    try {
      const res = await api.previewFilter(payload.title, payload.spiderName)
      if (res.code === 200) preview.value.result = res.data
    } finally {
      previewing.value = false
    }
  }

  onMounted(async () => {
    await loadData()
  })

  onActivated(async () => {
    await loadData()
  })
</script>

<style scoped>
  /* ═══════════════════════════════════════════════
   Layout
   ═══════════════════════════════════════════════ */
  .filter-layout {
    display: grid;
    grid-template-columns: minmax(380px, 0.9fr) minmax(0, 1.6fr);
    gap: 16px;
    align-items: start;
  }

  .filter-left-column {
    display: flex;
    flex-direction: column;
    gap: 14px;
    min-width: 0;
  }

  /* 嵌入模式适配 */
  .filter-layout--embedded {
    grid-template-columns: 1fr;
  }

  @media (width <= 1024px) {
    .filter-layout {
      grid-template-columns: 1fr;
    }
  }
</style>

<template>
  <div class="llm-settings-page">
    <!-- 页面头部 -->
    <div class="page-header">
      <div class="header-left">
        <div class="header-icon"><i class="ri-robot-2-line" /></div>
        <div>
          <h1 class="header-title">大模型 API 设置</h1>
          <p class="header-desc">管理 AI 模型接口配置，查看消耗统计与请求日志</p>
        </div>
      </div>
      <div class="header-actions">
        <ElButton
          v-if="hasUnsavedChanges"
          v-auth="'llm:settings:discard'"
          size="default"
          @click="discardAll"
          ><i class="ri-restart-line mr-1" />放弃更改</ElButton
        >
        <ElButton
          v-if="hasUnsavedChanges"
          v-auth="'llm:settings:save'"
          type="primary"
          size="default"
          :loading="saving"
          @click="saveAll"
          ><i class="ri-save-line mr-1" />保存所有更改</ElButton
        >
      </div>
    </div>

    <!-- ==================== Section 1: Provider 配置 ==================== -->
    <div class="page-section">
      <div class="section-head">
        <div class="section-head-left">
          <h2 class="section-title">Provider 配置</h2>
          <span class="section-subtitle">管理大模型接口凭证</span>
        </div>
        <AuthButton type="primary" size="default" action="add" @click="addProvider"
          ><i class="ri-add-line mr-1" />添加 Provider</AuthButton
        >
      </div>

      <div v-if="providers.length === 0 && !loading" class="empty-state">
        <div class="empty-illustration"><i class="ri-robot-2-line" /></div>
        <h3 class="empty-title">尚未配置大模型接口</h3>
        <p class="empty-desc">添加 Provider 后，即可在元澈中使用 AI 能力</p>
        <ElButton type="primary" size="large" @click="addProvider"
          ><i class="ri-add-line mr-1" />添加第一个 Provider</ElButton
        >
      </div>

      <TransitionGroup v-else name="card-list" tag="div" class="provider-list">
        <ProviderCard
          v-for="p in sortedProviders"
          :key="p.id"
          v-model:api-key-inputs="apiKeyInputs"
          :p="p"
          :provider-types="providerTypes"
          :editing-id="editingId"
          :testing-id="testingId"
          :show-key-id="showKeyId"
          :test-results="testResults"
          @toggle="toggleEdit"
          @type-change="onTypeChange"
          @key-changed="onKeyChanged"
          @show-key-toggle="showKeyId = showKeyId === $event ? null : $event"
          @test="testConnection"
          @copy-key="copyKey"
          @save="saveProvider"
          @cancel="cancelEdit"
          @delete="handleDelete"
        />
      </TransitionGroup>
    </div>

    <!-- ==================== Section 2: 使用统计 ==================== -->
    <div class="page-section">
      <div class="section-head">
        <div class="section-head-left">
          <h2 class="section-title">使用统计</h2>
          <span class="section-subtitle">今日消耗概览与请求记录</span>
        </div>
        <ElButton size="small" @click="loadUsage">刷新数据</ElButton>
      </div>
      <UsageStats
        :today-usage="todayUsage"
        :provider-usage="providerUsage"
        :model-usage="modelUsage"
        :logs="logs"
        :log-total="logTotal"
        @load-logs="loadLogs"
      />
    </div>

    <!-- ==================== Section 3: Prompt 模板 ==================== -->
    <div class="page-section">
      <div class="section-head">
        <div class="section-head-left">
          <h2 class="section-title">Prompt 模板</h2>
          <span class="section-subtitle">预置 / 自定义 System Prompt，元澈对话时快速切换角色</span>
        </div>
        <AuthButton size="default" type="primary" perm="llm:prompt:add" @click="addPrompt"
          ><i class="ri-add-line mr-1" />新增模板</AuthButton
        >
      </div>
      <PromptManager
        :prompts="prompts"
        :dialog-visible="promptDialogVisible"
        :preview-visible="previewDialogVisible"
        :editing-prompt-id="editingPromptId"
        :previewing-prompt="previewingPrompt"
        :saving="saving"
        @edit="editPrompt"
        @delete="handleDeletePrompt"
        @preview="previewPrompt"
        @save-prompt="savePrompt"
        @update:dialog-visible="promptDialogVisible = $event"
        @update:preview-visible="previewDialogVisible = $event"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ElMessage, ElMessageBox } from '@/utils/element'
  import { ref, reactive, computed, onMounted } from 'vue'
  import {
    fetchProviderTypes,
    fetchProviders,
    createProvider as apiCreateProvider,
    updateProvider as apiUpdateProvider,
    deleteProvider as apiDeleteProvider,
    testProviderConnection,
    fetchProviderKey,
    fetchUsageSummary,
    fetchProviderUsage,
    fetchUsageLogs,
    fetchPromptTemplates,
    createPromptTemplate,
    updatePromptTemplate,
    deletePromptTemplate,
    type ProviderConfig,
    type ProviderTypeInfo,
    type UsageSummary,
    type ProviderUsageItem,
    type ModelUsageItem,
    type UsageLogItem,
    type PromptTemplateItem
  } from '@/api/system/llm-settings'
  import ProviderCard from './ProviderCard.vue'
  import UsageStats from './UsageStats.vue'
  import PromptManager from './PromptManager.vue'
  import AuthButton from '@/components/AuthButton.vue'

  // ─── Provider 状态 ────────────────
  const loading = ref(false),
    saving = ref(false)
  const providerTypes = ref<ProviderTypeInfo[]>([])
  const providers = ref<ProviderConfig[]>([])
  const editingId = ref<string | null>(null),
    testingId = ref<string | null>(null),
    showKeyId = ref<string | null>(null)
  const apiKeyInputs = reactive<Record<string, string>>({})
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const testResults = reactive<Record<string, any>>({})
  const deletedIds = ref<Set<string>>(new Set()),
    isNewProvider = ref<Set<string>>(new Set())
  const hasUnsavedChanges = ref(false)

  // ─── 统计状态 ────────────────
  const todayUsage = ref<UsageSummary>({
    requests: 0,
    promptTokens: 0,
    completionTokens: 0,
    avgLatency: 0,
    estimatedCost: 0
  })
  const providerUsage = ref<ProviderUsageItem[]>([]),
    modelUsage = ref<ModelUsageItem[]>([])

  // ─── 日志状态 ────────────────
  const logs = ref<UsageLogItem[]>([]),
    logTotal = ref(0)

  // ─── Prompt 状态 ────────────────
  const prompts = ref<PromptTemplateItem[]>([])
  const promptDialogVisible = ref(false),
    previewDialogVisible = ref(false)
  const editingPromptId = ref<number | null>(null),
    previewingPrompt = ref<PromptTemplateItem | null>(null)
  const promptForm = reactive({ name: '', category: '通用', content: '' })

  const sortedProviders = computed(() =>
    [...providers.value].sort((a, b) => (a.sortOrder ?? 0) - (b.sortOrder ?? 0))
  )

  // ─── 数据加载 ────────────────
  const loadUsage = async () => {
    try {
      const [s, p] = await Promise.all([fetchUsageSummary(), fetchProviderUsage()])
      todayUsage.value = s
      providerUsage.value = p
    } catch {}
  }
  const loadLogs = async () => {
    try {
      const r = await fetchUsageLogs(1, 20, '', '')
      logs.value = r.logs
      logTotal.value = r.total
    } catch {}
  }
  const loadPrompts = async () => {
    try {
      prompts.value = await fetchPromptTemplates()
    } catch {}
  }

  onMounted(async () => {
    loading.value = true
    try {
      const [types, list] = await Promise.all([fetchProviderTypes(), fetchProviders()])
      providerTypes.value = types
      providers.value = list.map((p) => ({ ...p }))
      providers.value.forEach((p) => {
        if (p.apiKeyMasked && !p.apiKeyNeedsReset) apiKeyInputs[p.id] = '__FROM_DB__'
      })
    } catch {
      ElMessage.error('加载失败')
    } finally {
      loading.value = false
    }
    loadUsage()
    loadPrompts()
  })

  // ─── Provider CRUD ────────────────
  const toggleEdit = (p: ProviderConfig) => {
    editingId.value = editingId.value === p.id ? null : p.id
    if (!(p.id in apiKeyInputs))
      apiKeyInputs[p.id] = p.apiKeyMasked && !p.apiKeyNeedsReset ? '__FROM_DB__' : ''
  }
  const addProvider = () => {
    const ft = providerTypes.value[0]
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const np: any = {
      id: `__new_${Date.now()}`,
      name: '',
      slug: '',
      providerType: ft?.type || 'openai_compat',
      baseUrl: ft?.defaultBaseUrl || '',
      apiKeyMasked: '',
      defaultModel: '',
      extraHeaders: '{}',
      isEnabled: true,
      sortOrder: providers.value.length,
      createdAt: '',
      updatedAt: ''
    }
    providers.value.push(np)
    isNewProvider.value.add(np.id)
    editingId.value = np.id
    apiKeyInputs[np.id] = ''
    hasUnsavedChanges.value = true
  }
  const cancelEdit = (p: ProviderConfig) => {
    if (isNewProvider.value.has(p.id)) {
      providers.value = providers.value.filter((x) => x.id !== p.id)
      isNewProvider.value.delete(p.id)
      delete apiKeyInputs[p.id]
    }
    editingId.value = null
    hasUnsavedChanges.value = isNewProvider.value.size > 0 || deletedIds.value.size > 0
  }
  const onTypeChange = (p: ProviderConfig) => {
    const i = providerTypes.value.find((t) => t.type === p.providerType)
    if (i && !p.baseUrl) p.baseUrl = i.defaultBaseUrl
    hasUnsavedChanges.value = true
  }
  const onKeyChanged = () => {
    hasUnsavedChanges.value = true
  }
  const saveProvider = async (p: ProviderConfig) => {
    if (!p.name || !p.slug || !p.baseUrl) {
      ElMessage.warning('名称、标识、API Base URL 为必填项')
      return
    }
    saving.value = true
    try {
      const inputKey = apiKeyInputs[p.id]
      const apiKeyForSave =
        inputKey === '__FROM_DB__' ? '__KEEP__' : inputKey || (p.apiKeyMasked ? '__KEEP__' : '')
      const pl = {
        name: p.name,
        slug: p.slug,
        provider_type: p.providerType,
        base_url: p.baseUrl,
        api_key: apiKeyForSave,
        default_model: p.defaultModel,
        extra_headers: p.extraHeaders,
        is_enabled: p.isEnabled,
        sort_order: p.sortOrder
      }
      if (isNewProvider.value.has(p.id)) {
        const c = await apiCreateProvider(pl)
        Object.assign(p, { ...c, id: c.id })
        isNewProvider.value.delete(p.id)
        ElMessage.success('创建成功')
      } else {
        const u = await apiUpdateProvider(p.id, pl)
        Object.assign(p, { ...u, id: u.id })
        ElMessage.success(pl.api_key === '__KEEP__' ? '已更新（API Key 保持原值）' : '已更新')
      }
      editingId.value = null
      hasUnsavedChanges.value = deletedIds.value.size > 0
    } catch (e: unknown) {
      ElMessage.error((e as Error)?.message || '保存失败')
    } finally {
      saving.value = false
    }
  }
  const handleDelete = (p: ProviderConfig) => {
    ElMessageBox.confirm(`确定删除 "${p.name}"？`, '删除 Provider', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
      .then(() => {
        if (!isNewProvider.value.has(p.id)) deletedIds.value.add(p.id)
        providers.value = providers.value.filter((x) => x.id !== p.id)
        delete apiKeyInputs[p.id]
        delete testResults[p.id]
        hasUnsavedChanges.value = true
      })
      .catch(() => {})
  }
  const saveAll = async () => {
    saving.value = true
    try {
      for (const id of deletedIds.value) await apiDeleteProvider(id).catch(() => {})
      deletedIds.value.clear()
      for (const p of providers.value) {
        if (isNewProvider.value.has(p.id) && p.name && p.slug) await saveProvider(p)
      }
      hasUnsavedChanges.value = false
      ElMessage.success('所有更改已保存')
    } catch (e: unknown) {
      ElMessage.error((e as Error)?.message || '保存失败')
    } finally {
      saving.value = false
    }
  }
  const discardAll = () => {
    ElMessageBox.confirm('放弃所有未保存的更改？', '确认', {
      confirmButtonText: '放弃',
      cancelButtonText: '取消',
      type: 'warning'
    })
      .then(async () => {
        const list = await fetchProviders()
        providers.value = list.map((p) => ({ ...p }))
        deletedIds.value.clear()
        isNewProvider.value.clear()
        editingId.value = null
        hasUnsavedChanges.value = false
        for (const k of Object.keys(apiKeyInputs)) delete apiKeyInputs[k]
        for (const k of Object.keys(testResults)) delete testResults[k]
        providers.value.forEach((p) => {
          if (p.apiKeyMasked && !p.apiKeyNeedsReset) apiKeyInputs[p.id] = '__FROM_DB__'
        })
      })
      .catch(() => {})
  }
  const testConnection = async (p: ProviderConfig) => {
    testingId.value = p.id
    try {
      const key = apiKeyInputs[p.id]
      testResults[p.id] = await testProviderConnection({
        providerType: p.providerType,
        baseUrl: p.baseUrl,
        apiKey: key === '__FROM_DB__' ? '' : key || '',
        providerId: p.id
      })
    } catch (e: unknown) {
      testResults[p.id] = {
        success: false,
        message: (e as Error)?.message || '测试失败',
        models: []
      }
    } finally {
      testingId.value = null
    }
  }
  const copyKey = async (p: ProviderConfig) => {
    try {
      const { plain_key } = await fetchProviderKey(p.id)
      await navigator.clipboard.writeText(plain_key)
      ElMessage.success('已复制')
    } catch {
      ElMessage.error('复制失败')
    }
  }

  // ─── Prompt CRUD ────────────────
  const addPrompt = () => {
    editingPromptId.value = null
    promptForm.name = ''
    promptForm.category = '通用'
    promptForm.content = ''
    promptDialogVisible.value = true
  }
  const editPrompt = (p: PromptTemplateItem) => {
    editingPromptId.value = p.id
    promptForm.name = p.name
    promptForm.category = p.category
    promptForm.content = p.content
    promptDialogVisible.value = true
  }
  const previewPrompt = (p: PromptTemplateItem) => {
    previewingPrompt.value = p
    previewDialogVisible.value = true
  }
  const savePrompt = async () => {
    saving.value = true
    try {
      if (editingPromptId.value) await updatePromptTemplate(editingPromptId.value, promptForm)
      else await createPromptTemplate(promptForm)
      promptDialogVisible.value = false
      await loadPrompts()
      ElMessage.success('保存成功')
    } catch (e: unknown) {
      ElMessage.error((e as Error)?.message || '保存失败')
    } finally {
      saving.value = false
    }
  }
  const handleDeletePrompt = (p: PromptTemplateItem) => {
    ElMessageBox.confirm(`删除 "${p.name}"？`, '确认', { type: 'warning' })
      .then(async () => {
        await deletePromptTemplate(p.id)
        loadPrompts()
        ElMessage.success('已删除')
      })
      .catch(() => {})
  }
</script>

<style lang="scss" scoped>
  .llm-settings-page {
    max-width: 100%;
    padding: 24px 32px 60px;
  }
  .page-header {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 24px;
  }
  .header-left {
    display: flex;
    gap: 14px;
    align-items: center;
  }
  .header-icon {
    display: flex;
    flex-shrink: 0;
    align-items: center;
    justify-content: center;
    width: 44px;
    height: 44px;
    font-size: 22px;
    color: var(--text-inverse);
    background: linear-gradient(135deg, var(--art-primary-color, #409eff), #60a5fa);
    border-radius: var(--radius-md, 8px);
  }
  .header-title {
    margin: 0 0 2px;
    font-size: 20px;
    font-weight: 700;
    line-height: 1.4;
    color: var(--text-primary, #1d2129);
  }
  .header-desc {
    margin: 0;
    font-size: 13px;
    color: var(--text-muted, #86909c);
  }
  .header-actions {
    display: flex;
    flex-shrink: 0;
    gap: 8px;
  }
  .page-section {
    margin-bottom: 32px;
    & + .page-section {
      padding-top: 28px;
      border-top: 1px solid var(--art-border-light, #ebeef5);
    }
  }
  .section-head {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: flex-start;
    justify-content: space-between;
    margin-bottom: 20px;
  }
  .section-head-left {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .section-title {
    margin: 0;
    font-size: 16px;
    font-weight: 700;
    line-height: 1.5;
    color: var(--text-primary, #1d2129);
  }
  .section-subtitle {
    font-size: 12px;
    color: var(--text-muted, #86909c);
  }
  .empty-state {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 64px 24px;
    text-align: center;
  }
  .empty-illustration {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 80px;
    height: 80px;
    margin-bottom: 20px;
    background: var(--art-bg-light, #f5f7fa);
    border-radius: 50%;
    i {
      font-size: 36px;
      color: var(--text-muted, #c0c4cc);
    }
  }
  .empty-title {
    margin: 0 0 8px;
    font-size: 16px;
    font-weight: 600;
    color: var(--text-primary, #1d2129);
  }
  .empty-desc {
    margin: 0 0 24px;
    font-size: 13px;
    color: var(--text-muted, #86909c);
  }
  .provider-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .card-list-enter-active,
  .card-list-leave-active {
    transition: all 0.25s ease;
  }
  .card-list-enter-from,
  .card-list-leave-to {
    opacity: 0;
    transform: translateY(-8px);
  }
</style>

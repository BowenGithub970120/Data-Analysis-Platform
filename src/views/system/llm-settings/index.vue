<template>
  <div class="llm-settings-page">
    <!-- 页面头部 -->
    <div class="page-header">
      <div class="header-left">
        <div class="header-icon">
          <i class="ri-robot-2-line" />
        </div>
        <div>
          <h1 class="header-title">大模型 API 设置</h1>
          <p class="header-desc">管理 AI 模型接口配置，查看消耗统计与请求日志</p>
        </div>
      </div>
      <div class="header-actions">
        <ElButton v-if="hasUnsavedChanges" size="default" @click="discardAll">
          <i class="ri-restart-line mr-1" />放弃更改
        </ElButton>
        <ElButton
          v-if="hasUnsavedChanges"
          type="primary"
          size="default"
          :loading="saving"
          @click="saveAll"
        >
          <i class="ri-save-line mr-1" />保存所有更改
        </ElButton>
      </div>
    </div>

    <!-- ==================== Section 1: Provider 配置 ==================== -->
    <div class="page-section">
      <div class="section-head">
        <div class="section-head-left">
          <h2 class="section-title">Provider 配置</h2>
          <span class="section-subtitle">管理大模型接口凭证</span>
        </div>
        <ElButton type="primary" size="default" @click="addProvider">
          <i class="ri-add-line mr-1" />添加 Provider
        </ElButton>
      </div>

      <!-- 空状态 -->
      <div v-if="providers.length === 0 && !loading" class="empty-state">
        <div class="empty-illustration">
          <i class="ri-robot-2-line" />
        </div>
        <h3 class="empty-title">尚未配置大模型接口</h3>
        <p class="empty-desc">添加 Provider 后，即可在元澈中使用 AI 能力</p>
        <ElButton type="primary" size="large" @click="addProvider">
          <i class="ri-add-line mr-1" />添加第一个 Provider
        </ElButton>
      </div>

      <!-- Provider 卡片列表 -->
      <TransitionGroup v-else name="card-list" tag="div" class="provider-list">
        <div
          v-for="p in sortedProviders"
          :key="p.id"
          class="provider-card"
          :class="{ expanded: editingId === p.id }"
        >
          <div class="card-head" @click="toggleEdit(p)">
            <div class="card-head-left">
              <div class="provider-avatar" :class="p.providerType">
                <i :class="getProviderIcon(p.providerType)" />
              </div>
              <div class="provider-meta">
                <div class="provider-name">
                  {{ p.name || '未命名 Provider' }}
                </div>
                <div class="provider-slug">{{ p.slug }}</div>
              </div>
            </div>
            <div class="card-head-right">
              <ElTag
                size="small"
                :type="p.providerType === 'ollama' ? 'info' : p.isEnabled ? 'success' : 'info'"
                effect="light"
              >
                {{ p.providerType === 'ollama' ? '本地' : p.isEnabled ? '已启用' : '已禁用' }}
              </ElTag>
              <ElTag v-if="p.apiKeyNeedsReset" size="small" type="warning" effect="light">
                需重新配置Key
              </ElTag>
              <ElButton
                type="danger"
                text
                size="small"
                class="delete-btn"
                @click.stop="handleDelete(p)"
              >
                <i class="ri-delete-bin-line" />
              </ElButton>
              <div class="expand-icon" :class="{ rotated: editingId === p.id }">
                <i class="ri-arrow-down-s-line" />
              </div>
            </div>
          </div>

          <!-- 展开表单 -->
          <Transition name="slide-fade">
            <div v-if="editingId === p.id" class="card-body">
              <div class="form-divider" />
              <ElForm
                label-width="110px"
                label-position="left"
                size="default"
                class="provider-form"
              >
                <div class="form-row">
                  <ElFormItem label="Provider 类型" class="form-item-half">
                    <ElSelect
                      v-model="p.providerType"
                      style="width: 100%"
                      @change="onTypeChange(p)"
                    >
                      <ElOption
                        v-for="t in providerTypes"
                        :key="t.type"
                        :label="t.label"
                        :value="t.type"
                      />
                    </ElSelect>
                  </ElFormItem>
                  <ElFormItem label="启用状态" class="form-item-half form-item-switch">
                    <ElSwitch v-model="p.isEnabled" />
                    <span class="switch-label">{{ p.isEnabled ? '启用' : '禁用' }}</span>
                  </ElFormItem>
                </div>
                <div class="form-row">
                  <ElFormItem label="名称" class="form-item-half">
                    <ElInput v-model="p.name" placeholder="如：火山引擎" maxlength="100" />
                  </ElFormItem>
                  <ElFormItem label="标识" class="form-item-half">
                    <ElInput
                      v-model="p.slug"
                      placeholder="unique-id（字母/数字/下划线/连字符）"
                      maxlength="50"
                    />
                  </ElFormItem>
                </div>
                <ElFormItem label="API Base URL">
                  <ElInput v-model="p.baseUrl" placeholder="https://api.example.com/v1" />
                </ElFormItem>
                <ElFormItem label="API Key">
                  <div class="api-key-field">
                    <ElInput
                      v-model="apiKeyInputs[p.id]"
                      :type="showKeyId === p.id ? 'text' : 'password'"
                      :placeholder="
                        p.apiKeyNeedsReset
                          ? '加密密钥已更换，请重新输入'
                          : p.apiKeyMasked
                            ? '已保存（加密存储），留空不修改'
                            : 'sk-...'
                      "
                      @change="onKeyChanged"
                    >
                      <template #suffix>
                        <ElButton
                          text
                          size="small"
                          tabindex="-1"
                          @click="showKeyId = showKeyId === p.id ? null : p.id"
                        >
                          {{ showKeyId === p.id ? '隐藏' : '显示' }}
                        </ElButton>
                      </template>
                    </ElInput>
                    <ElButton
                      v-if="
                        p.apiKeyMasked &&
                        (!apiKeyInputs[p.id] || apiKeyInputs[p.id] === '__FROM_DB__') &&
                        !p.apiKeyNeedsReset
                      "
                      size="small"
                      text
                      @click.stop="copyKey(p)"
                      >复制</ElButton
                    >
                  </div>
                </ElFormItem>
                <ElFormItem label="默认模型">
                  <ElInput v-model="p.defaultModel" placeholder="如：gpt-4o / doubao-pro-32k" />
                </ElFormItem>
                <ElFormItem label="额外 Headers">
                  <ElInput
                    v-model="p.extraHeaders"
                    type="textarea"
                    :rows="2"
                    placeholder='{"X-Custom": "value"}'
                  />
                </ElFormItem>
              </ElForm>

              <div class="card-actions">
                <div class="actions-left">
                  <ElButton
                    size="small"
                    :loading="testingId === p.id"
                    @click.stop="testConnection(p)"
                  >
                    <i class="ri-plug-line mr-1" />测试连接
                  </ElButton>
                  <Transition name="fade">
                    <span
                      v-if="testResults[p.id]"
                      class="test-result"
                      :class="testResults[p.id]?.success ? 'success' : 'fail'"
                    >
                      <i :class="testResults[p.id]?.success ? 'ri-check-line' : 'ri-close-line'" />
                      {{ testResults[p.id]?.message }}
                    </span>
                  </Transition>
                </div>
                <div class="actions-right">
                  <ElButton size="small" @click.stop="cancelEdit(p)">取消</ElButton>
                  <ElButton size="small" type="primary" @click.stop="saveProvider(p)">
                    <i class="ri-save-line mr-1" />保存
                  </ElButton>
                </div>
              </div>
            </div>
          </Transition>
        </div>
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

      <!-- 统计卡片 -->
      <div class="stats-grid">
        <div class="stat-card glass-card">
          <div class="stat-icon blue"><i class="ri-send-plane-line" /></div>
          <div class="stat-info">
            <div class="stat-label">今日请求</div>
            <div class="stat-value">{{ todayUsage.requests }}</div>
          </div>
        </div>
        <div class="stat-card glass-card">
          <div class="stat-icon green"><i class="ri-arrow-up-line" /></div>
          <div class="stat-info">
            <div class="stat-label">输入 Token</div>
            <div class="stat-value">{{ formatNumber(todayUsage.promptTokens) }}</div>
          </div>
        </div>
        <div class="stat-card glass-card">
          <div class="stat-icon purple"><i class="ri-arrow-down-line" /></div>
          <div class="stat-info">
            <div class="stat-label">输出 Token</div>
            <div class="stat-value">{{ formatNumber(todayUsage.completionTokens) }}</div>
          </div>
        </div>
        <div class="stat-card glass-card">
          <div class="stat-icon orange"><i class="ri-time-line" /></div>
          <div class="stat-info">
            <div class="stat-label">平均耗时</div>
            <div class="stat-value"
              >{{ todayUsage.avgLatency }}<span class="stat-unit">ms</span></div
            >
          </div>
        </div>
        <div class="stat-card glass-card accent">
          <div class="stat-icon gold"><i class="ri-money-cny-circle-line" /></div>
          <div class="stat-info">
            <div class="stat-label">预估费用</div>
            <div class="stat-value">¥{{ todayUsage.estimatedCost?.toFixed(4) || '0.0000' }}</div>
          </div>
        </div>
      </div>

      <!-- 表格区域：两列并排 -->
      <div class="tables-grid">
        <!-- Provider 统计表格 -->
        <div class="table-panel">
          <div class="subsection-title">按 Provider 统计（近 7 天）</div>
          <ElTable
            v-if="providerUsage.length"
            :data="providerUsage"
            class="usage-table"
            stripe
            size="small"
          >
            <ElTableColumn prop="name" label="Provider" min-width="100" />
            <ElTableColumn prop="requests" label="请求" width="70" align="center" />
            <ElTableColumn label="输入" width="90" align="right">
              <template #default="{ row }">{{ formatNumber(row.promptTokens) }}</template>
            </ElTableColumn>
            <ElTableColumn label="输出" width="90" align="right">
              <template #default="{ row }">{{ formatNumber(row.completionTokens) }}</template>
            </ElTableColumn>
            <ElTableColumn label="费用" width="90" align="right">
              <template #default="{ row }">¥{{ row.estimatedCost?.toFixed(4) || '0' }}</template>
            </ElTableColumn>
          </ElTable>
          <div v-else class="empty-table-state">
            <i class="ri-inbox-line" /><p>暂无使用记录</p>
          </div>
        </div>

        <!-- 模型统计表格 -->
        <div class="table-panel">
          <div class="subsection-title">按模型统计（近 7 天）</div>
          <ElTable
            v-if="modelUsage.length"
            :data="modelUsage"
            class="usage-table"
            stripe
            size="small"
          >
            <ElTableColumn prop="model" label="模型" min-width="120" />
            <ElTableColumn prop="requests" label="请求" width="60" align="center" />
            <ElTableColumn label="输入" width="80" align="right">
              <template #default="{ row }">{{ formatNumber(row.promptTokens) }}</template>
            </ElTableColumn>
            <ElTableColumn label="输出" width="80" align="right">
              <template #default="{ row }">{{ formatNumber(row.completionTokens) }}</template>
            </ElTableColumn>
            <ElTableColumn label="费用" width="80" align="right">
              <template #default="{ row }">¥{{ row.estimatedCost?.toFixed(4) || '0' }}</template>
            </ElTableColumn>
          </ElTable>
          <div v-else class="empty-table-state">
            <i class="ri-inbox-line" /><p>暂无使用记录</p>
          </div>
        </div>
      </div>

      <!-- 请求日志 -->
      <div class="table-section">
        <div class="subsection-title">请求日志</div>
        <div class="log-filters">
          <ElInput
            v-model="logFilter.provider"
            placeholder="筛选 Provider"
            clearable
            size="default"
            style="width: 180px"
            @change="loadLogs"
          >
            <template #prefix><i class="ri-filter-line" /></template>
          </ElInput>
          <ElInput
            v-model="logFilter.model"
            placeholder="筛选模型"
            clearable
            size="default"
            style="width: 180px"
            @change="loadLogs"
          >
            <template #prefix><i class="ri-filter-line" /></template>
          </ElInput>
          <ElButton size="default" @click="loadLogs">
            <i class="ri-refresh-line mr-1" />刷新
          </ElButton>
        </div>

        <ElTable v-if="logs.length" :data="logs" class="usage-table" stripe>
          <ElTableColumn label="时间" width="170">
            <template #default="{ row }">{{
              row.createdAt?.slice(0, 19)?.replace('T', ' ')
            }}</template>
          </ElTableColumn>
          <ElTableColumn prop="providerName" label="Provider" width="120" />
          <ElTableColumn prop="model" label="模型" min-width="140" />
          <ElTableColumn prop="requestType" label="类型" width="90" />
          <ElTableColumn label="输入" width="90" align="right">
            <template #default="{ row }">{{ formatNumber(row.promptTokens) }}</template>
          </ElTableColumn>
          <ElTableColumn label="输出" width="90" align="right">
            <template #default="{ row }">{{ formatNumber(row.completionTokens) }}</template>
          </ElTableColumn>
          <ElTableColumn label="延迟" width="90" align="right">
            <template #default="{ row }">{{ row.latencyMs }}ms</template>
          </ElTableColumn>
          <ElTableColumn label="费用" width="100" align="right">
            <template #default="{ row }">¥{{ row.estimatedCost?.toFixed(6) || '0' }}</template>
          </ElTableColumn>
          <ElTableColumn label="状态" width="90">
            <template #default="{ row }">
              <ElTag
                size="small"
                :type="row.status === 'success' ? 'success' : 'danger'"
                effect="light"
              >
                {{ row.status === 'success' ? '成功' : '失败' }}
              </ElTag>
            </template>
          </ElTableColumn>
        </ElTable>
        <div v-else class="empty-table-state">
          <i class="ri-file-list-line" /><p>暂无请求日志，使用元澈后自动生成</p>
        </div>

        <div v-if="logs.length" class="log-pagination">
          <span class="pagination-info">共 {{ logTotal }} 条</span>
          <ElPagination
            v-model:current-page="logPage"
            :page-size="20"
            :total="logTotal"
            layout="prev, pager, next"
            @change="loadLogs"
          />
        </div>
      </div>
    </div>

    <!-- ==================== Section 3: Prompt 模板 ==================== -->
    <div class="page-section">
      <div class="section-head">
        <div class="section-head-left">
          <h2 class="section-title">Prompt 模板</h2>
          <span class="section-subtitle">预置 / 自定义 System Prompt，元澈对话时快速切换角色</span>
        </div>
        <ElButton size="default" type="primary" @click="addPrompt">
          <i class="ri-add-line mr-1" />新增模板
        </ElButton>
      </div>

      <div class="prompt-grid">
        <div v-for="pt in prompts" :key="pt.id" class="prompt-card glass-card">
          <div class="prompt-card-head">
            <div class="prompt-card-title">{{ pt.name }}</div>
            <ElTag size="small" effect="light">{{ pt.category }}</ElTag>
          </div>
          <div class="prompt-card-body"
            >{{ pt.content?.slice(0, 120) }}{{ pt.content?.length > 120 ? '...' : '' }}</div
          >
          <div class="prompt-card-actions">
            <ElButton v-if="!pt.isBuiltin" size="small" text type="primary" @click="editPrompt(pt)"
              >编辑</ElButton
            >
            <ElButton
              v-if="!pt.isBuiltin"
              size="small"
              text
              type="danger"
              @click="handleDeletePrompt(pt)"
              >删除</ElButton
            >
            <ElButton size="small" text @click="previewPrompt(pt)">预览</ElButton>
          </div>
        </div>
      </div>
      <div v-if="!prompts.length" class="empty-table-state">
        <i class="ri-markdown-line" /><p>暂无模板</p>
      </div>
    </div>

    <!-- Prompt 编辑弹窗 -->
    <ElDialog
      v-model="promptDialogVisible"
      :title="editingPromptId ? '编辑模板' : '新增模板'"
      width="560px"
      destroy-on-close
    >
      <ElForm label-width="80px" style="padding: 8px 0">
        <ElFormItem label="名称"
          ><ElInput v-model="promptForm.name" placeholder="如：量化回测分析"
        /></ElFormItem>
        <ElFormItem label="分类"
          ><ElInput v-model="promptForm.category" placeholder="如：量化"
        /></ElFormItem>
        <ElFormItem label="内容"
          ><ElInput
            v-model="promptForm.content"
            type="textarea"
            :rows="8"
            placeholder="System Prompt 内容..."
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="promptDialogVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="savePrompt">保存</ElButton>
      </template>
    </ElDialog>

    <!-- Prompt 预览弹窗 -->
    <ElDialog v-model="previewDialogVisible" title="模板预览" width="600px">
      <div class="prompt-preview-content">
        <div class="preview-name">{{ previewingPrompt?.name }}</div>
        <ElTag size="small" effect="light">{{ previewingPrompt?.category }}</ElTag>
        <div class="preview-body">{{ previewingPrompt?.content }}</div>
      </div>
    </ElDialog>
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
    fetchModelUsage,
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

  // ─── Provider 状态 ────────────────
  const loading = ref(false),
    saving = ref(false)
  const providerTypes = ref<ProviderTypeInfo[]>([])
  const providers = ref<ProviderConfig[]>([])
  const editingId = ref<string | null>(null),
    testingId = ref<string | null>(null),
    showKeyId = ref<string | null>(null)
  const apiKeyInputs = reactive<Record<string, string>>({})
  const testResults = reactive<Record<string, any>>({})
  const deletedIds = ref<Set<string>>(new Set())
  const isNewProvider = ref<Set<string>>(new Set())
  const hasUnsavedChanges = ref(false)

  // ─── 统计状态 ────────────────
  const todayUsage = ref<UsageSummary>({
    requests: 0,
    promptTokens: 0,
    completionTokens: 0,
    avgLatency: 0,
    estimatedCost: 0
  })
  const providerUsage = ref<ProviderUsageItem[]>([])
  const modelUsage = ref<ModelUsageItem[]>([])

  // ─── 日志状态 ────────────────
  const logs = ref<UsageLogItem[]>([]),
    logTotal = ref(0),
    logPage = ref(1)
  const logFilter = reactive({ provider: '', model: '' })

  // ─── Prompt 状态 ────────────────
  const prompts = ref<PromptTemplateItem[]>([])
  const promptDialogVisible = ref(false),
    previewDialogVisible = ref(false)
  const editingPromptId = ref<number | null>(null)
  const previewingPrompt = ref<PromptTemplateItem | null>(null)
  const promptForm = reactive({ name: '', category: '通用', content: '' })

  // ─── 计算属性 ────────────────
  const sortedProviders = computed(() =>
    [...providers.value].sort((a, b) => (a.sortOrder ?? 0) - (b.sortOrder ?? 0))
  )

  const formatNumber = (n: number) =>
    n >= 1000000
      ? (n / 1000000).toFixed(1) + 'M'
      : n >= 1000
        ? (n / 1000).toFixed(1) + 'K'
        : String(n)

  const getProviderIcon = (type: string) => {
    const iconMap: Record<string, string> = {
      openai: 'ri-openai-fill',
      openai_compat: 'ri-cloud-line',
      ollama: 'ri-computer-line',
      anthropic: 'ri-user-star-line',
      google: 'ri-google-fill',
      azure: 'ri-microsoft-fill'
    }
    return iconMap[type] || 'ri-robot-line'
  }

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
      const r = await fetchUsageLogs(logPage.value, 20, logFilter.provider, logFilter.model)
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
      // Bug Fix #1: 刷新后设置哨兵值，标记 Key 存储在 DB 中
      providers.value.forEach((p) => {
        if (p.apiKeyMasked && !p.apiKeyNeedsReset) {
          apiKeyInputs[p.id] = '__FROM_DB__'
        }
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
    if (!(p.id in apiKeyInputs)) {
      apiKeyInputs[p.id] = p.apiKeyMasked && !p.apiKeyNeedsReset ? '__FROM_DB__' : ''
    }
  }
  const addProvider = () => {
    const ft = providerTypes.value[0]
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
        const keyUnchanged = pl.api_key === '__KEEP__'
        ElMessage.success(keyUnchanged ? '已更新（API Key 保持原值）' : '已更新')
      }
      editingId.value = null
      hasUnsavedChanges.value = deletedIds.value.size > 0
    } catch (e: any) {
      ElMessage.error(e?.message || '保存失败')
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
    } catch (e: any) {
      ElMessage.error(e?.message || '保存失败')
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
        // Bug Fix #1: 放弃更改后重新设置哨兵值
        providers.value.forEach((p) => {
          if (p.apiKeyMasked && !p.apiKeyNeedsReset) {
            apiKeyInputs[p.id] = '__FROM_DB__'
          }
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
        // Bug Fix #2: 哨兵值 → 空字符串，后端从 DB fallback
        apiKey: key === '__FROM_DB__' ? '' : key || '',
        providerId: p.id
      })
    } catch (e: any) {
      testResults[p.id] = { success: false, message: e?.message || '测试失败', models: [] }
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
      if (editingPromptId.value) {
        await updatePromptTemplate(editingPromptId.value, promptForm)
      } else {
        await createPromptTemplate(promptForm)
      }
      promptDialogVisible.value = false
      await loadPrompts()
      ElMessage.success('保存成功')
    } catch (e: any) {
      ElMessage.error(e?.message || '保存失败')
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
  /* ============================================
   LLM Settings — 单页布局重设计
   遵循 DESIGN.md 设计令牌规范
   ============================================ */

  // ─── 页面容器 ────────────────────────────
  .llm-settings-page {
    max-width: 100%;
    padding: 24px 32px 60px;
  }

  // ─── 页面头部 ────────────────────────────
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
    color: #fff;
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

  // ─── 页面区块 ────────────────────────────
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

  // ─── 空状态 ────────────────────────────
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

  .empty-table-state {
    display: flex;
    flex-direction: column;
    gap: 8px;
    align-items: center;
    padding: 48px 24px;
    font-size: 13px;
    color: var(--text-muted, #86909c);

    i {
      font-size: 32px;
      opacity: 0.4;
    }
  }

  // ─── Provider 卡片 ──────────────────────
  .provider-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .provider-card {
    overflow: hidden;
    background: var(--default-box-color, #fff);
    border: 1px solid var(--art-card-border, #ebeef5);
    border-radius: var(--radius-lg, 12px);
    transition: all 0.2s ease;

    &:hover {
      border-color: var(--art-primary-color, #409eff);
      box-shadow: var(--shadow-sm, 0 1px 2px rgb(0 0 0 / 6%));
    }

    &.expanded {
      border-color: var(--art-primary-color, #409eff);
    }
  }

  .card-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 16px 20px;
    cursor: pointer;
    user-select: none;
  }

  .card-head-left {
    display: flex;
    gap: 12px;
    align-items: center;
  }

  .provider-avatar {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 36px;
    height: 36px;
    font-size: 18px;
    color: var(--text-secondary, #606266);
    background: var(--art-bg-light, #f5f7fa);
    border-radius: var(--radius-sm, 6px);

    &.openai,
    &.openai_compat {
      color: #10a37f;
      background: #f0f7ff;
    }

    &.ollama {
      color: #0055d4;
      background: #f0f7ff;
    }

    &.anthropic {
      color: #d97757;
      background: #fdf0f0;
    }

    &.google {
      color: #4285f4;
      background: #f0f7f0;
    }

    &.azure {
      color: #0078d4;
      background: #f0f0f7;
    }
  }

  .provider-meta {
    display: flex;
    flex-direction: column;
    gap: 1px;
  }

  .provider-name {
    font-size: 14px;
    font-weight: 600;
    line-height: 1.4;
    color: var(--text-primary, #1d2129);
  }

  .provider-slug {
    font-family: 'SF Mono', 'Fira Code', monospace;
    font-size: 11px;
    color: var(--text-muted, #86909c);
  }

  .card-head-right {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .delete-btn {
    opacity: 0;
    transition: opacity 0.15s ease;
  }

  .provider-card:hover .delete-btn {
    opacity: 1;
  }

  .expand-icon {
    font-size: 18px;
    color: var(--text-muted, #86909c);
    transition: transform 0.2s ease;

    &.rotated {
      transform: rotate(180deg);
    }
  }

  .card-body {
    padding: 0 20px 20px;
  }

  .form-divider {
    height: 1px;
    margin-bottom: 20px;
    background: var(--art-border-light, #ebeef5);
  }

  .provider-form {
    :deep(.el-form-item) {
      margin-bottom: 18px;
    }
  }

  .form-row {
    display: flex;
    gap: 24px;

    .form-item-half {
      flex: 1;
      min-width: 0;
    }
  }

  .form-item-switch {
    :deep(.el-form-item__content) {
      display: flex;
      gap: 8px;
      align-items: center;
    }
  }

  .switch-label {
    font-size: 12px;
    color: var(--text-muted, #86909c);
  }

  .api-key-field {
    display: flex;
    gap: 8px;
    align-items: center;
    width: 100%;
  }

  // ─── 卡片操作区 ─────────────────────────
  .card-actions {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    padding-top: 4px;
  }

  .actions-left {
    display: flex;
    gap: 12px;
    align-items: center;
  }

  .test-result {
    padding: 3px 10px;
    font-size: 12px;
    border-radius: var(--radius-xs, 4px);

    &.success {
      color: var(--art-success, #67c23a);
      background: rgb(103 194 58 / 8%);
    }

    &.fail {
      color: var(--art-error, #f56c6c);
      background: rgb(245 108 108 / 8%);
    }
  }

  // ─── 统计卡片网格 ──────────────────────
  .stats-grid {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 14px;
    margin-bottom: 20px;
  }

  @media (width <= 1200px) {
    .stats-grid {
      grid-template-columns: repeat(3, 1fr);
    }

    .tables-grid {
      grid-template-columns: 1fr;
    }
  }

  // ─── 表格两列网格 ──────────────────────
  .tables-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
    margin-bottom: 24px;
  }

  .table-panel {
    min-width: 0;
  }

  .subsection-title {
    margin: 0 0 10px;
    font-size: 13px;
    font-weight: 600;
    color: var(--text-primary, #1d2129);
  }

  .stat-card {
    display: flex;
    gap: 14px;
    align-items: center;
    padding: 18px 16px;
    background: var(--default-box-color, #fff);
    border: 1px solid var(--art-card-border, #ebeef5);
    border-radius: var(--radius-md, 8px);
    transition: all 0.2s ease;

    &:hover {
      box-shadow: var(--shadow-sm, 0 1px 2px rgb(0 0 0 / 6%));
    }

    &.accent {
      background: linear-gradient(135deg, rgb(64 158 255 / 4%), rgb(64 158 255 / 1%));
      border-color: rgb(64 158 255 / 20%);
    }
  }

  .stat-icon {
    display: flex;
    flex-shrink: 0;
    align-items: center;
    justify-content: center;
    width: 40px;
    height: 40px;
    font-size: 20px;
    border-radius: var(--radius-sm, 6px);

    &.blue {
      color: #409eff;
      background: rgb(64 158 255 / 10%);
    }

    &.green {
      color: #67c23a;
      background: rgb(103 194 58 / 10%);
    }

    &.purple {
      color: #8063fb;
      background: rgb(128 99 251 / 10%);
    }

    &.orange {
      color: #faad14;
      background: rgb(250 173 20 / 10%);
    }

    &.gold {
      color: #f56c6c;
      background: rgb(245 108 108 / 10%);
    }
  }

  .stat-info {
    min-width: 0;
  }

  .stat-label {
    margin-bottom: 4px;
    font-size: 11px;
    color: var(--text-muted, #86909c);
    white-space: nowrap;
  }

  .stat-value {
    overflow: hidden;
    font-size: 20px;
    font-weight: 700;
    line-height: 1.2;
    color: var(--text-primary, #1d2129);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .stat-unit {
    margin-left: 2px;
    font-size: 12px;
    font-weight: 400;
    color: var(--text-muted, #86909c);
  }

  // ─── 表格区域 ──────────────────────────
  .table-section {
    margin-top: 24px;
  }

  .usage-table {
    font-size: 13px;
    border-radius: var(--radius-md, 8px);
  }

  // ─── 日志筛选栏 ────────────────────────
  .log-filters {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    margin-bottom: 16px;
  }

  .log-pagination {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-top: 12px;
    margin-top: 16px;
  }

  .pagination-info {
    font-size: 12px;
    color: var(--text-muted, #86909c);
  }

  // ─── Prompt 卡片网格 ───────────────────
  .prompt-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 16px;
  }

  .prompt-card {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 18px;
    background: var(--default-box-color, #fff);
    border: 1px solid var(--art-card-border, #ebeef5);
    border-radius: var(--radius-md, 8px);
    transition: all 0.2s ease;

    &:hover {
      border-color: var(--art-primary-color, #409eff);
      box-shadow: var(--shadow-sm, 0 1px 2px rgb(0 0 0 / 6%));
    }
  }

  .prompt-card-head {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
  }

  .prompt-card-title {
    overflow: hidden;
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary, #1d2129);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .prompt-card-body {
    flex: 1;
    min-height: 36px;
    font-size: 12px;
    line-height: 1.6;
    color: var(--text-muted, #86909c);
  }

  .prompt-card-actions {
    display: flex;
    gap: 4px;
    padding-top: 4px;
    border-top: 1px solid var(--art-border-light, #ebeef5);
  }

  // ─── Prompt 预览弹窗 ───────────────────
  .prompt-preview-content {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 4px 0;
  }

  .preview-name {
    font-size: 16px;
    font-weight: 600;
    color: var(--text-primary, #1d2129);
  }

  .preview-body {
    max-height: 400px;
    padding: 16px;
    overflow-y: auto;
    font-size: 13px;
    line-height: 1.7;
    color: var(--text-secondary, #606266);
    white-space: pre-wrap;
    background: var(--art-bg-light, #f5f7fa);
    border-radius: var(--radius-sm, 6px);
  }

  // ─── 动画 ─────────────────────────────
  .card-list-enter-active,
  .card-list-leave-active {
    transition: all 0.25s ease;
  }

  .card-list-enter-from,
  .card-list-leave-to {
    opacity: 0;
    transform: translateY(-8px);
  }

  .slide-fade-enter-active,
  .slide-fade-leave-active {
    transition: all 0.2s ease;
  }

  .slide-fade-enter-from,
  .slide-fade-leave-to {
    max-height: 0;
    padding-top: 0;
    padding-bottom: 0;
    opacity: 0;
  }

  .fade-enter-active,
  .fade-leave-active {
    transition: opacity 0.15s ease;
  }

  .fade-enter-from,
  .fade-leave-to {
    opacity: 0;
  }
</style>

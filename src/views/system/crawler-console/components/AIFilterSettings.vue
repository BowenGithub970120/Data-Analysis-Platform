<template>
  <div class="filter-card">
    <div class="filter-card__header">
      <div>
        <h2 class="filter-card__title">AI 精准过滤</h2>
        <p class="filter-card__desc">关键词评分不足时调用云端 AI 二次判断</p>
      </div>
      <span
        class="ai-status-pill"
        :class="aiStatus.enabled ? 'ai-status-pill--on' : 'ai-status-pill--off'"
      >
        {{ aiStatus.enabled ? '已启用' : '未启用' }}
      </span>
    </div>

    <!-- 基础设置 -->
    <div class="ai-row">
      <div class="ai-row__left">
        <span class="ai-row__label">启用 AI 过滤</span>
        <span class="ai-row__hint">在关键词评分不足时自动调用</span>
      </div>
      <ElSwitch v-model="aiForm.enabled" size="small" />
    </div>

    <div class="ai-row">
      <div class="ai-row__left">
        <span class="ai-row__label">首选引擎</span>
        <a
          v-if="aiForm.engine === 'gemini'"
          href="https://aistudio.google.com/"
          target="_blank"
          class="ai-row__link"
          >申请 Gemini Key →</a
        >
        <a
          v-else-if="aiForm.engine === 'groq'"
          href="https://console.groq.com/"
          target="_blank"
          class="ai-row__link"
          >申请 Groq Key →</a
        >
        <a v-else href="https://cloud.siliconflow.cn/" target="_blank" class="ai-row__link"
          >申请 SiliconFlow Key →</a
        >
      </div>
      <select v-model="aiForm.engine" class="select-sm">
        <option value="gemini">Gemini Flash</option>
        <option value="groq">Groq Llama</option>
        <option value="siliconflow">SiliconFlow Qwen</option>
      </select>
    </div>

    <!-- API Keys -->
    <div class="ai-keys-grid">
      <div class="ai-key-field">
        <label class="ai-key-field__label">
          Gemini Key
          <span v-if="aiStatus.gemini" class="text-primary-green">✓</span>
        </label>
        <input
          v-model="aiForm.GEMINI_API_KEY"
          type="password"
          class="input-field input-sm font-mono"
          placeholder="AIza..."
        />
      </div>
      <div class="ai-key-field">
        <label class="ai-key-field__label">
          Groq Key
          <span v-if="aiStatus.groq" class="text-primary-green">✓</span>
        </label>
        <input
          v-model="aiForm.GROQ_API_KEY"
          type="password"
          class="input-field input-sm font-mono"
          placeholder="gsk_..."
        />
      </div>
      <div class="ai-key-field">
        <label class="ai-key-field__label">
          SiliconFlow Key
          <span v-if="aiStatus.siliconflow" class="text-primary-green">✓</span>
        </label>
        <input
          v-model="aiForm.SILICONFLOW_API_KEY"
          type="password"
          class="input-field input-sm font-mono"
          placeholder="sk-..."
        />
      </div>
    </div>

    <!-- 测试 AI -->
    <div class="ai-test-bar">
      <input
        v-model="aiTest.title"
        class="input-field input-sm flex-1"
        placeholder="输入标题测试 AI 判断效果"
        @keyup.enter="runAiTest"
      />
      <button :disabled="!aiTest.title || aiTesting" class="btn-primary btn-xs" @click="runAiTest">
        {{ aiTesting ? '调用中...' : '测试' }}
      </button>
    </div>

    <div
      v-if="aiTest.result"
      class="ai-test-result"
      :class="aiTest.result.relevant ? 'ai-test-result--pass' : 'ai-test-result--reject'"
    >
      <span class="ai-test-result__verdict">
        {{ aiTest.result.relevant ? '✓ 相关' : '✗ 不相关' }}
      </span>
      <span class="ai-test-result__meta">
        {{ aiTest.result.category }} · {{ aiTest.result.engine }} ·
        {{ (aiTest.result.confidence * 100).toFixed(0) }}%
      </span>
    </div>
    <div v-if="aiTest.error" class="text-xs text-danger mt-2">{{ aiTest.error }}</div>

    <div class="filter-card__footer">
      <button :disabled="aiSaving" class="btn-primary btn-sm" @click="saveAiConfig">
        {{ aiSaving ? '保存中...' : '保存 AI 配置' }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, onMounted } from 'vue'
  import { ElMessage } from '@/utils/element'
  import api from '@/api/beef/beef-cattle'

  interface AiStatusType {
    enabled: boolean
    engine: string
    gemini: boolean
    groq: boolean
    siliconflow: boolean
    any_configured: boolean
  }

  const aiStatus = ref<AiStatusType>({
    enabled: false,
    engine: 'gemini',
    gemini: false,
    groq: false,
    siliconflow: false,
    any_configured: false
  })

  const aiForm = ref({
    enabled: false,
    engine: 'gemini',
    GEMINI_API_KEY: '',
    GROQ_API_KEY: '',
    SILICONFLOW_API_KEY: ''
  })

  const aiSaving = ref(false)
  const aiTesting = ref(false)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const aiTest = ref({ title: '', result: null as any, error: '' })

  async function loadAiStatus() {
    const res = await api.getAiClassifierStatus()
    if (res.code === 200 && res.data) {
      const d = res.data as unknown as AiStatusType
      aiStatus.value.enabled = d.enabled ?? false
      aiStatus.value.engine = d.engine || 'gemini'
      aiForm.value.enabled = d.enabled ?? false
      aiForm.value.engine = d.engine || 'gemini'
    }
  }

  async function saveAiConfig() {
    aiSaving.value = true
    try {
      const res = await api.saveAiConfig(aiForm.value)
      if (res.code === 200 && res.data) {
        const d = res.data as unknown as AiStatusType
        aiStatus.value.enabled = d.enabled ?? aiStatus.value.enabled
        aiStatus.value.engine = d.engine || aiStatus.value.engine
        aiForm.value.GEMINI_API_KEY = ''
        aiForm.value.GROQ_API_KEY = ''
        aiForm.value.SILICONFLOW_API_KEY = ''
      } else {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        ElMessage.error((res as any).message || '保存失败')
      }
    } finally {
      aiSaving.value = false
    }
  }

  async function runAiTest() {
    if (!aiTest.value.title) return
    aiTesting.value = true
    aiTest.value.result = null
    aiTest.value.error = ''
    try {
      const res = await api.testAiClassifier(aiTest.value.title)
      if (res.code === 200) aiTest.value.result = res.data
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      else aiTest.value.error = (res as any).msg || '调用失败'
    } catch (e: unknown) {
      aiTest.value.error = e instanceof Error ? e.message : '调用失败'
    } finally {
      aiTesting.value = false
    }
  }

  onMounted(() => {
    loadAiStatus()
  })
</script>

<style scoped>
  .filter-card {
    padding: 16px;
    background: var(--bg-panel, rgb(255 255 255 / 3%));
    border: 1px solid rgb(255 255 255 / 7%);
    border-radius: var(--radius-lg);
  }

  .filter-card__header {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    justify-content: space-between;
    margin-bottom: 14px;
  }

  .filter-card__title {
    margin-bottom: 2px;
    font-size: 0.875rem;
    font-weight: 600;
    color: var(--text-primary);
  }

  .filter-card__desc {
    font-size: 0.75rem;
    color: var(--text-muted);
  }

  .filter-card__footer {
    display: flex;
    justify-content: flex-end;
    padding-top: 14px;
    margin-top: 14px;
    border-top: 1px solid rgb(255 255 255 / 5%);
  }

  /* AI 过滤相关样式 */
  .ai-status-pill {
    display: inline-flex;
    align-items: center;
    padding: 2px 10px;
    font-size: 0.75rem;
    border-radius: 9999px;
  }

  .ai-status-pill--on {
    color: var(--primary, #409eff);
    background: rgb(64 158 255 / 10%);
    border: 1px solid rgb(64 158 255 / 25%);
  }

  .ai-status-pill--off {
    color: var(--text-muted);
    background: rgb(255 255 255 / 5%);
    border: 1px solid rgb(255 255 255 / 10%);
  }

  .ai-row {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    padding: 10px 0;
    border-bottom: 1px solid rgb(255 255 255 / 4%);
  }

  .ai-row__left {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .ai-row__label {
    font-size: 0.8125rem;
    color: var(--text-secondary);
  }

  .ai-row__hint {
    font-size: 0.6875rem;
    color: var(--text-muted);
  }

  .ai-row__link {
    font-size: 0.6875rem;
    color: var(--primary, #409eff);
    text-decoration: none;
  }

  .ai-row__link:hover {
    text-decoration: underline;
  }

  .ai-keys-grid {
    display: grid;
    grid-template-columns: 1fr;
    gap: 8px;
    padding: 12px 0;
  }

  .ai-key-field {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .ai-key-field__label {
    font-size: 0.75rem;
    color: var(--text-secondary);
  }

  .ai-test-bar {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 8px 0;
  }

  .ai-test-result {
    padding: 10px 12px;
    font-size: 0.8125rem;
    border-radius: 8px;
  }

  .ai-test-result--pass {
    color: var(--success, #67c23a);
    background: rgb(103 194 58 / 8%);
    border: 1px solid rgb(103 194 58 / 20%);
  }

  .ai-test-result--reject {
    color: var(--danger, #f56c6c);
    background: rgb(245 108 108 / 8%);
    border: 1px solid rgb(245 108 108 / 20%);
  }

  .ai-test-result__verdict {
    font-weight: 600;
  }

  .ai-test-result__meta {
    margin-left: 8px;
    font-size: 0.75rem;
    opacity: 0.8;
  }

  /* 通用表单样式 */
  .select-sm {
    padding: 4px 8px;
    font-size: 0.8125rem;
    color: var(--text-primary);
    background: var(--bg-panel, rgb(255 255 255 / 5%));
    border: 1px solid rgb(255 255 255 / 15%);
    border-radius: 6px;
  }

  .input-field {
    padding: 6px 10px;
    font-size: 0.8125rem;
    color: var(--text-primary);
    background: var(--bg-panel, rgb(255 255 255 / 5%));
    border: 1px solid rgb(255 255 255 / 15%);
    border-radius: 6px;
  }

  .input-sm {
    padding: 4px 8px;
    font-size: 0.75rem;
  }

  .font-mono {
    font-family: var(--font-mono);
  }

  .btn-primary {
    padding: 6px 16px;
    font-size: 0.8125rem;
    color: var(--text-inverse);
    cursor: pointer;
    background: var(--primary, #409eff);
    border: none;
    border-radius: 6px;
  }

  .btn-primary:disabled {
    cursor: not-allowed;
    opacity: 0.5;
  }

  .btn-primary.btn-xs {
    padding: 4px 12px;
    font-size: 0.75rem;
  }

  .btn-sm {
    padding: 4px 12px;
    font-size: 0.75rem;
  }

  .text-xs {
    font-size: 0.75rem;
  }

  .text-danger {
    color: var(--danger, #f56c6c);
  }

  .mt-2 {
    margin-top: 8px;
  }

  /* 全局 CSS 变量回退 */
  :deep(.filter-card) {
    /* 确保父级的 filter-card 样式能透传 */
  }
</style>

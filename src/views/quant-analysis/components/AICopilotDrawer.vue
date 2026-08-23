<template>
  <el-drawer
    :model-value="visible"
    :direction="'rtl'"
    :size="420"
    :close-on-click-modal="false"
    :show-close="false"
    :z-index="2500"
    class="ai-copilot-drawer"
    @close="$emit('close')"
  >
    <!-- ── 抽屉头部 ── -->
    <template #header>
      <div class="copilot-header">
        <div class="copilot-header__brand">
          <i class="ri-robot-2-line copilot-header__icon"></i>
          <span class="copilot-header__title">AI Copilot</span>
          <span v-if="isStreaming" class="copilot-header__status copilot-header__status--active">
            <span class="copilot-pulse"></span>
            思考中...
          </span>
          <span v-else class="copilot-header__status copilot-header__status--idle">就绪</span>
        </div>
        <div class="copilot-header__actions">
          <el-tooltip content="新建对话">
            <button class="copilot-icon-btn" @click="newConversation">
              <i class="ri-add-line"></i>
            </button>
          </el-tooltip>
          <el-tooltip content="关闭">
            <button class="copilot-icon-btn" @click="$emit('close')">
              <i class="ri-close-line"></i>
            </button>
          </el-tooltip>
        </div>
      </div>
    </template>

    <div class="copilot-body">
      <!-- ── 快速操作按钮组 ── -->
      <div
        v-if="(quickActions ?? []).length > 0 && messages.length === 0"
        class="copilot-quick-actions"
      >
        <p class="copilot-quick-actions__hint">试试问我：</p>
        <button
          v-for="(qa, idx) in quickActions ?? []"
          :key="idx"
          class="copilot-quick-btn"
          @click="sendQuickAction(qa)"
        >
          <i :class="qa.icon"></i>
          <span>{{ qa.label }}</span>
        </button>
      </div>

      <!-- ── 消息列表 ── -->
      <div ref="messageListRef" class="copilot-messages">
        <div
          v-for="(msg, idx) in messages"
          :key="idx"
          class="copilot-msg"
          :class="`copilot-msg--${msg.role}`"
        >
          <div class="copilot-msg__avatar">
            <i v-if="msg.role === 'user'" class="ri-user-3-line"></i>
            <i v-else class="ri-robot-2-line"></i>
          </div>
          <div class="copilot-msg__bubble">
            <!-- eslint-disable vue/no-v-html -- AI 回复富文本（受信任渲染边界） -->
            <div
              v-if="msg.role === 'assistant'"
              class="copilot-msg__content markdown-body"
              v-html="msg.html"
            ></div>
            <!-- eslint-enable vue/no-v-html -->
            <div v-else class="copilot-msg__content">{{ msg.content }}</div>
            <!-- 操作按钮（仅助手消息） -->
            <div v-if="msg.role === 'assistant' && !msg.isStreaming" class="copilot-msg__actions">
              <button class="copilot-msg__action-btn" @click="copyMessage(msg.content)">
                <i class="ri-file-copy-line"></i>
              </button>
              <button
                v-if="msg.action"
                class="copilot-msg__action-btn copilot-msg__action-btn--primary"
                @click="handleAction(msg.action)"
              >
                <i :class="msg.action.icon"></i>
                {{ msg.action.label }}
              </button>
            </div>
          </div>
        </div>
        <!-- 流式输出占位 -->
        <div v-if="isStreaming" class="copilot-msg copilot-msg--assistant">
          <div class="copilot-msg__avatar">
            <i class="ri-robot-2-line"></i>
          </div>
          <div class="copilot-msg__bubble">
            <!-- eslint-disable vue/no-v-html -- AI 流式回复富文本（受信任渲染边界） -->
            <div class="copilot-msg__content markdown-body" v-html="streamingHtml"></div>
            <!-- eslint-enable vue/no-v-html -->
            <span class="copilot-typing-cursor">|</span>
          </div>
        </div>
      </div>
    </div>

    <!-- ── 输入区域 ── -->
    <div class="copilot-footer">
      <div v-if="modelLabel" class="copilot-footer__model">
        <i class="ri-cpu-line"></i>
        <span>{{ modelLabel }}</span>
      </div>
      <div class="copilot-input-row">
        <textarea
          ref="inputRef"
          v-model="inputText"
          class="copilot-input"
          placeholder="输入问题... (Shift+Enter 换行)"
          :disabled="isStreaming"
          rows="1"
          @keydown.enter.exact.prevent="sendMessage"
          @input="autoResizeInput"
        ></textarea>
        <button
          class="copilot-send-btn"
          :disabled="!inputText.trim() || isStreaming"
          @click="sendMessage"
        >
          <i v-if="!isStreaming" class="ri-send-plane-fill"></i>
          <i v-else class="ri-stop-fill"></i>
        </button>
      </div>
    </div>
  </el-drawer>
</template>

<script setup lang="ts">
  import { ref, computed, watch, nextTick, onMounted } from 'vue'
  import DOMPurify from 'dompurify'
  import { ElMessage } from '@/utils/element'
  import {
    fetchAllUnifiedModels,
    sendUnifiedChatStream,
    type ChatMessage,
    type UnifiedModel
  } from '@/api/other/ai-chat'

  // ── 简单 Markdown 转 HTML（避免引入 marked 依赖） ──
  function simpleMarkdownToHtml(text: string): string {
    return (
      text
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        // 代码块
        .replace(/```(\w*)\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>')
        // 行内代码
        .replace(/`([^`]+)`/g, '<code>$1</code>')
        // 粗体
        .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
        // 斜体
        .replace(/\*([^*]+)\*/g, '<em>$1</em>')
        // 标题
        .replace(/^### (.+)$/gm, '<h4>$1</h4>')
        .replace(/^## (.+)$/gm, '<h3>$1</h3>')
        .replace(/^# (.+)$/gm, '<h2>$1</h2>')
        // 无序列表
        .replace(/^- (.+)$/gm, '<li>$1</li>')
        .replace(/(<li>[\s\S]*?<\/li>)/g, '<ul>$1</ul>')
        // 换行
        .replace(/\n\n/g, '</p><p>')
        .replace(/\n/g, '<br>')
        // 包裹段落
        .replace(/^(.+)$/gm, '<p>$1</p>')
    )
  }

  // ── Props & Emits ──────────────────────────────────────────

  interface QuickAction {
    icon: string
    label: string
    prompt: string
  }

  interface CopilotAction {
    icon: string
    label: string
    type: string
    payload?: Record<string, unknown>
  }

  interface CopilotMessage {
    role: 'user' | 'assistant'
    content: string
    html?: string
    isStreaming?: boolean
    action?: CopilotAction
  }

  const props = defineProps<{
    visible: boolean
    /** 上下文提示（策略/因子页面不同） */
    context?: 'strategy' | 'factor' | 'backtest' | 'trading'
    /** 快速操作列表 */
    quickActions?: QuickAction[]
  }>()

  const emit = defineEmits<{
    close: []
    action: [action: CopilotAction]
  }>()

  // ── 状态 ──────────────────────────────────────────────────

  const messages = ref<CopilotMessage[]>([])
  const inputText = ref('')
  const isStreaming = ref(false)
  const streamingHtml = ref('')
  const streamingBuffer = ref('')
  const models = ref<UnifiedModel[]>([])
  const selectedModel = ref('')
  const messageListRef = ref<HTMLElement>()
  const inputRef = ref<HTMLTextAreaElement>()

  // ── 模型选择 ──────────────────────────────────────────────

  const modelLabel = computed(() => {
    if (!selectedModel.value) return ''
    const m = models.value.find((m) => m.name === selectedModel.value)
    return m?.label || selectedModel.value
  })

  // ── 加载模型列表 ──────────────────────────────────────────

  onMounted(async () => {
    try {
      const result = await fetchAllUnifiedModels()
      models.value = result.models || []
      if (models.value.length > 0) {
        selectedModel.value = models.value[0].name
      }
    } catch {
      // 静默失败，不影响 UI
    }
  })

  // ── 快速操作 ──────────────────────────────────────────────

  function sendQuickAction(qa: QuickAction) {
    inputText.value = qa.prompt
    sendMessage()
  }

  // ── 发送消息 ──────────────────────────────────────────────

  async function sendMessage() {
    const text = inputText.value.trim()
    if (!text || isStreaming.value) return

    // 添加用户消息
    messages.value.push({ role: 'user', content: text })
    inputText.value = ''
    resetInputHeight()
    await scrollToBottom()

    // 添加助手占位
    const assistantIdx = messages.value.length
    messages.value.push({
      role: 'assistant',
      content: '',
      isStreaming: true
    })

    isStreaming.value = true
    streamingHtml.value = ''
    streamingBuffer.value = ''

    try {
      const contextPrompt = buildContextPrompt()
      const chatMessages: ChatMessage[] = [
        { role: 'system', content: contextPrompt },
        ...messages.value
          .filter((m) => m.role !== 'assistant' || !m.isStreaming)
          .map((m) => ({ role: m.role, content: m.content }))
      ]

      const stream = await sendUnifiedChatStream({
        messages: chatMessages,
        model: selectedModel.value || undefined,
        providerSlug: models.value.find((m) => m.name === selectedModel.value)?.providerSlug
      })

      const reader = stream.getReader()
      const decoder = new TextDecoder()

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        const chunk = decoder.decode(value, { stream: true })
        const lines = chunk.split('\n')

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = line.slice(6).trim()
            if (data === '[DONE]') continue

            try {
              const parsed = JSON.parse(data)
              const content = parsed.choices?.[0]?.delta?.content || ''
              if (content) {
                streamingBuffer.value += content
                streamingHtml.value = simpleMarkdownToHtml(streamingBuffer.value)
                await scrollToBottom()
              }
            } catch {
              // 非 JSON 行，忽略
            }
          }
        }
      }

      // 完成流式
      const finalContent = streamingBuffer.value
      const parsedAction = parseAction(finalContent)
      messages.value[assistantIdx] = {
        role: 'assistant',
        content: finalContent,
        html: DOMPurify.sanitize(simpleMarkdownToHtml(finalContent)),
        isStreaming: false,
        action: parsedAction
      }
    } catch (err: unknown) {
      const errorMsg = err instanceof Error ? err.message : '请求失败'
      messages.value[assistantIdx] = {
        role: 'assistant',
        content: `❌ 抱歉，请求出错了：${errorMsg}`,
        html: DOMPurify.sanitize(`<p>❌ 抱歉，请求出错了：${errorMsg}</p>`),
        isStreaming: false
      }
    } finally {
      isStreaming.value = false
      streamingHtml.value = ''
      streamingBuffer.value = ''
      await scrollToBottom()
    }
  }

  // ── 上下文提示构建 ────────────────────────────────────────

  function buildContextPrompt(): string {
    const base =
      '你是 ART 量化交易平台的 AI 助手，帮助用户进行策略研发、因子研究、回测分析和交易管理。回答应简洁专业，使用中文。'

    const contextPrompts: Record<string, string> = {
      strategy:
        base +
        '\n用户当前在"策略研究"页面。可以帮助用户编写策略代码、解释策略逻辑、推荐参数优化方案、分析回测结果。',
      factor:
        base +
        '\n用户当前在"因子研究"页面。可以帮助用户理解因子含义、推荐因子组合、解释IC/IR等指标、指导因子正交化处理。',
      backtest:
        base +
        '\n用户当前在"策略回测"页面。可以帮助用户解读回测报告、分析夏普比率/最大回撤等指标、建议参数调整方向。',
      trading:
        base + '\n用户当前在"交易管理"页面。可以帮助用户设置风控参数、理解交易信号、管理持仓风险。'
    }

    return contextPrompts[props.context || 'strategy'] || base
  }

  // ── 操作解析 ──────────────────────────────────────────────

  function parseAction(content: string): CopilotAction | undefined {
    // 尝试从消息末尾提取 JSON 操作块
    const actionMatch = content.match(/```action\n([\s\S]*?)\n```/)
    if (!actionMatch) return undefined

    try {
      return JSON.parse(actionMatch[1]) as CopilotAction
    } catch {
      return undefined
    }
  }

  function handleAction(action: CopilotAction) {
    emit('action', action)
  }

  // ── 辅助函数 ──────────────────────────────────────────────

  function newConversation() {
    messages.value = []
    inputText.value = ''
  }

  async function copyMessage(content: string) {
    try {
      await navigator.clipboard.writeText(content)
      ElMessage.success('已复制到剪贴板')
    } catch {
      ElMessage.error('复制失败')
    }
  }

  async function scrollToBottom() {
    await nextTick()
    if (messageListRef.value) {
      messageListRef.value.scrollTop = messageListRef.value.scrollHeight
    }
  }

  function autoResizeInput() {
    if (!inputRef.value) return
    inputRef.value.style.height = 'auto'
    inputRef.value.style.height = Math.min(inputRef.value.scrollHeight, 120) + 'px'
  }

  function resetInputHeight() {
    if (!inputRef.value) return
    inputRef.value.style.height = 'auto'
  }

  // ── 自动滚动 ──────────────────────────────────────────────

  watch(
    () => messages.value.length,
    () => scrollToBottom()
  )
</script>

<style lang="scss" scoped>
  @use '../quant-common' as *;

  .ai-copilot-drawer {
    :deep(.el-drawer__header) {
      margin-bottom: 0;
      padding: 0;
    }

    :deep(.el-drawer__body) {
      padding: 0;
      display: flex;
      flex-direction: column;
      height: 100%;
      overflow: hidden;
    }
  }

  // ── 头部 ──
  .copilot-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 14px 16px;
    border-bottom: 1px solid var(--border-color, #e5e7eb);

    &__brand {
      display: flex;
      align-items: center;
      gap: 8px;
    }

    &__icon {
      font-size: 20px;
      color: var(--art-primary, #6366f1);
    }

    &__title {
      font-size: 15px;
      font-weight: 600;
      color: var(--text-primary);
    }

    &__status {
      font-size: 11px;
      padding: 2px 8px;
      border-radius: 10px;
      display: flex;
      align-items: center;
      gap: 4px;

      &--active {
        background: rgba(99, 102, 241, 0.1);
        color: var(--art-primary, #6366f1);
      }

      &--idle {
        background: rgba(16, 185, 129, 0.1);
        color: var(--art-success, #10b981);
      }
    }

    &__actions {
      display: flex;
      gap: 4px;
    }
  }

  .copilot-pulse {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--art-primary, #6366f1);
    animation: copilot-pulse 1.2s ease-in-out infinite;
  }

  @keyframes copilot-pulse {
    0%,
    100% {
      opacity: 1;
    }
    50% {
      opacity: 0.4;
    }
  }

  .copilot-icon-btn {
    width: 30px;
    height: 30px;
    border: none;
    background: transparent;
    border-radius: 6px;
    color: var(--text-secondary);
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 16px;
    transition: all 0.15s;

    &:hover {
      background: var(--bg-hover, #f3f4f6);
      color: var(--text-primary);
    }
  }

  // ── 主体 ──
  .copilot-body {
    flex: 1;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }

  // ── 快速操作 ──
  .copilot-quick-actions {
    padding: 16px;
    border-bottom: 1px solid var(--border-color, #e5e7eb);

    &__hint {
      font-size: 12px;
      color: var(--text-muted);
      margin-bottom: 10px;
    }
  }

  .copilot-quick-btn {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    padding: 10px 12px;
    border: 1px solid var(--border-color, #e5e7eb);
    border-radius: 8px;
    background: var(--bg-card, #fff);
    color: var(--text-primary);
    font-size: 13px;
    cursor: pointer;
    transition: all 0.15s;
    margin-bottom: 6px;

    &:last-child {
      margin-bottom: 0;
    }

    &:hover {
      border-color: var(--art-primary, #6366f1);
      background: rgba(99, 102, 241, 0.04);
    }

    i {
      font-size: 16px;
      color: var(--art-primary, #6366f1);
    }
  }

  // ── 消息列表 ──
  .copilot-messages {
    flex: 1;
    overflow-y: auto;
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 16px;

    &::-webkit-scrollbar {
      width: 4px;
    }

    &::-webkit-scrollbar-thumb {
      background: var(--border-color, #d1d5db);
      border-radius: 2px;
    }
  }

  .copilot-msg {
    display: flex;
    gap: 10px;
    max-width: 100%;

    &--user {
      flex-direction: row-reverse;

      .copilot-msg__avatar {
        background: var(--art-primary, #6366f1);
        color: #fff;
      }

      .copilot-msg__bubble {
        background: var(--art-primary, #6366f1);
        color: #fff;
        border-radius: 12px 4px 12px 12px;
      }
    }

    &--assistant {
      .copilot-msg__avatar {
        background: rgba(99, 102, 241, 0.1);
        color: var(--art-primary, #6366f1);
      }

      .copilot-msg__bubble {
        background: var(--bg-card, #f9fafb);
        border: 1px solid var(--border-color, #e5e7eb);
        border-radius: 4px 12px 12px 12px;
      }
    }

    &__avatar {
      width: 32px;
      height: 32px;
      border-radius: 8px;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 15px;
      flex-shrink: 0;
    }

    &__bubble {
      padding: 10px 14px;
      max-width: calc(100% - 42px);
      word-break: break-word;
      position: relative;
    }

    &__content {
      font-size: 13px;
      line-height: 1.6;

      :deep(p) {
        margin: 0 0 8px;
        &:last-child {
          margin-bottom: 0;
        }
      }
      :deep(pre) {
        background: rgba(0, 0, 0, 0.06);
        padding: 10px 12px;
        border-radius: 6px;
        font-size: 12px;
        overflow-x: auto;
        margin: 8px 0;

        html.dark & {
          background: rgba(255, 255, 255, 0.08);
        }
      }
      :deep(code) {
        font-family: 'Fira Code', 'Cascadia Code', monospace;
        font-size: 12px;
      }
      :deep(ul),
      :deep(ol) {
        padding-left: 18px;
        margin: 4px 0;
      }
      :deep(li) {
        margin-bottom: 2px;
      }
    }

    &__actions {
      display: flex;
      gap: 4px;
      margin-top: 8px;
      padding-top: 8px;
      border-top: 1px solid var(--border-color, #e5e7eb);
    }

    &__action-btn {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 4px 10px;
      border: 1px solid var(--border-color, #d1d5db);
      border-radius: 6px;
      background: var(--bg-card, #fff);
      color: var(--text-secondary);
      font-size: 12px;
      cursor: pointer;
      transition: all 0.15s;

      &:hover {
        border-color: var(--art-primary, #6366f1);
        color: var(--art-primary, #6366f1);
      }

      &--primary {
        background: var(--art-primary, #6366f1);
        color: #fff;
        border-color: var(--art-primary, #6366f1);

        &:hover {
          opacity: 0.9;
        }
      }
    }
  }

  .copilot-typing-cursor {
    display: inline-block;
    animation: copilot-blink 0.8s step-end infinite;
    color: var(--art-primary, #6366f1);
    font-weight: bold;
  }

  @keyframes copilot-blink {
    50% {
      opacity: 0;
    }
  }

  // ── 底部输入 ──
  .copilot-footer {
    border-top: 1px solid var(--border-color, #e5e7eb);
    padding: 12px 16px;

    &__model {
      display: flex;
      align-items: center;
      gap: 4px;
      font-size: 11px;
      color: var(--text-muted);
      margin-bottom: 8px;
    }
  }

  .copilot-input-row {
    display: flex;
    align-items: flex-end;
    gap: 8px;
  }

  .copilot-input {
    flex: 1;
    border: 1px solid var(--border-color, #d1d5db);
    border-radius: 8px;
    padding: 10px 12px;
    font-size: 13px;
    line-height: 1.5;
    resize: none;
    outline: none;
    font-family: inherit;
    background: var(--bg-card, #fff);
    color: var(--text-primary);
    max-height: 120px;
    transition: border-color 0.15s;

    &:focus {
      border-color: var(--art-primary, #6366f1);
    }

    &:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }

    &::placeholder {
      color: var(--text-muted);
    }
  }

  .copilot-send-btn {
    width: 38px;
    height: 38px;
    border: none;
    border-radius: 8px;
    background: var(--art-primary, #6366f1);
    color: #fff;
    font-size: 16px;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    transition: opacity 0.15s;

    &:hover:not(:disabled) {
      opacity: 0.9;
    }

    &:disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }
  }
</style>

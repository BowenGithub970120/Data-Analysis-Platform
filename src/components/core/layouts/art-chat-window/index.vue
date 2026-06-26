<!-- 元澈 AI 聊天窗口 -->
<template>
  <div>
    <div
      v-if="isDrawerVisible && !isMobile"
      class="drawer-resize-handle"
      :class="{ 'is-active': isResizingWidth }"
      :style="{ right: drawerWidth + 'px' }"
      @mousedown.prevent="startWidthResize"
    />
    <ElDrawer
      v-model="isDrawerVisible"
      :size="isMobile ? '100%' : drawerWidth + 'px'"
      :with-header="false"
    >
      <!-- 头部 -->
      <div class="chat-header">
        <div class="flex-c gap-3">
          <div class="bot-avatar">
            <img :src="aiAvatar" alt="元澈" class="bot-avatar-img" />
          </div>
          <div>
            <span class="text-[15px] font-semibold text-g-900">元澈</span>
            <div class="mt-0.5 flex-c gap-1.5">
              <span class="status-dot" :class="isOnline ? 'online' : 'offline'" />
              <span class="text-xs text-g-500">{{ isOnline ? '在线' : '离线' }}</span>
            </div>
          </div>
        </div>
        <div class="flex-c gap-1">
          <ElTooltip content="大模型API设置" placement="bottom">
            <button class="settings-btn" aria-label="LLM设置" @click="openLlmSettings">
              <span class="text-lg" style="line-height: 1">⚙</span>
            </button>
          </ElTooltip>
          <button class="close-btn" aria-label="关闭对话" @click="closeChat">
            <Close />
          </button>
        </div>
      </div>

      <div ref="chatContainer" class="flex h-[calc(100%-56px)] flex-col">
        <!-- 聊天消息区域 -->
        <div ref="messageContainer" class="msg-scroll" :style="{ flex: '1 1 0' }">
          <div v-if="messages.length === 0" class="empty-state">
            <div class="empty-icon-wrapper">
              <div class="empty-icon-ring" />
              <img :src="aiAvatar" alt="元澈" class="empty-icon-img" />
            </div>
            <div class="empty-text-group">
              <span class="empty-title">元澈</span>
              <span class="empty-subtitle"
                >选用 <strong>{{ activeModel }}</strong
                >，开始对话</span
              >
            </div>
          </div>
          <template v-for="(message, index) in messages" :key="message.id ?? index">
            <div :class="['msg-row', message.isMe ? 'msg-row--me' : 'msg-row--bot']">
              <ElAvatar :size="32" :src="message.avatar || defaultAvatar" class="msg-avatar" />
              <div :class="['msg-bubble-wrapper', message.isMe ? 'items-end' : 'items-start']">
                <div :class="['msg-meta', message.isMe ? 'flex-row-reverse' : 'flex-row']">
                  <span class="msg-sender">{{ message.sender }}</span>
                  <span class="msg-time">{{ message.time }}</span>
                </div>
                <div :class="['msg-bubble', message.isMe ? 'msg-bubble--me' : 'msg-bubble--bot']">
                  <span style="white-space: pre-wrap">{{ message.content }}</span>
                  <div v-if="message.attachment" class="mt-2 overflow-hidden rounded-md">
                    <img
                      v-if="message.attachment.type === 'image'"
                      :src="message.attachment.dataUrl"
                      :alt="message.attachment.name"
                      class="max-h-48 max-w-full rounded object-cover"
                    />
                    <div v-else class="flex-c gap-2 rounded bg-g-200/60 px-3 py-1.5 text-xs">
                      <span class="i-ri-file-3-line text-lg"></span>
                      <span class="truncate max-w-[160px]">{{ message.attachment.name }}</span>
                    </div>
                  </div>
                  <span v-if="message.isStreaming" class="ml-0.5 animate-pulse">▍</span>
                </div>
              </div>
            </div>
          </template>
        </div>

        <!-- 拖拽调整分割条 -->
        <div class="resize-bar" @mousedown.prevent="startResize">
          <div class="resize-handle" :class="isResizing ? 'resizing' : ''" />
        </div>

        <!-- 底部工具栏 + 输入区 -->
        <div
          ref="toolbarEl"
          class="chat-footer"
          :style="toolbarHeight > 0 ? { height: toolbarHeight + 'px' } : {}"
        >
          <!-- 工具栏：模型选择 / 清空 / 搜索 -->
          <div class="chat-toolbar">
            <ElSelect
              v-model="activeModel"
              class="!w-[180px]"
              size="small"
              placeholder="选择模型"
              :loading="loadingModels"
              @change="onModelChange"
            >
              <ElOptionGroup
                v-for="(models, slug) in groupedModels"
                :key="slug"
                :label="models[0]?.providerName || slug"
              >
                <ElOption
                  v-for="m in models"
                  :key="`${m.providerSlug}:${m.name}`"
                  :label="m.name"
                  :value="`${m.providerSlug}:${m.name}`"
                />
              </ElOptionGroup>
            </ElSelect>
            <ElDivider direction="vertical" class="toolbar-divider" />
            <ElSelect
              v-model="selectedPromptId"
              class="!w-[140px]"
              size="small"
              placeholder="选择角色模板"
              clearable
              :disabled="messages.length > 0"
            >
              <ElOption v-for="p in promptTemplates" :key="p.id" :label="p.name" :value="p.id" />
            </ElSelect>
            <ElDivider direction="vertical" class="toolbar-divider" />
            <button
              class="toggle-pill"
              :class="{ active: enableRag }"
              :disabled="isLoading"
              @click="enableRag = !enableRag"
            >
              RAG
            </button>
            <button
              class="toggle-pill"
              :class="{ active: enableThinking }"
              :disabled="isLoading"
              @click="enableThinking = !enableThinking"
            >
              推理
            </button>
            <button
              class="toggle-pill"
              :class="{ active: enableSearch }"
              :disabled="isLoading"
              @click="enableSearch = !enableSearch"
            >
              联网
            </button>
            <ElDivider direction="vertical" class="toolbar-divider" />
            <ElButton size="small" text :disabled="messages.length === 0" @click="clearChat"
              >清空对话</ElButton
            >
          </div>

          <!-- 输入区 -->
          <div
            class="chat-input-card relative"
            @click="focusTextarea"
            @dragenter="onDragEnter"
            @dragleave="onDragLeave"
            @dragover="onDragOver"
            @drop="onDrop"
            @paste="onPaste"
          >
            <div v-if="isDragOver" class="drop-zone-overlay">
              <span class="drop-zone-text">释放以发送文件</span>
            </div>
            <!-- 待发送文件预览 -->
            <div v-if="pendingFiles.length" class="flex-c flex-wrap gap-2 px-2 pt-2">
              <div
                v-for="(pf, i) in pendingFiles"
                :key="i"
                class="flex-c gap-1.5 rounded-lg border-d px-2.5 py-1.5 text-xs"
              >
                <img
                  v-if="pf.type === 'image'"
                  :src="pf.dataUrl"
                  class="h-9 w-9 rounded object-cover"
                />
                <span v-else class="i-ri-file-3-line text-base text-g-600"></span>
                <span class="max-w-[100px] truncate text-g-700">{{ pf.name }}</span>
                <ElIcon class="c-p text-g-400 hover:text-danger" :size="14" @click="removeFile(i)">
                  <Close />
                </ElIcon>
              </div>
            </div>
            <div class="chat-input-row">
              <ElInput
                ref="textareaRef"
                v-model="messageText"
                type="textarea"
                class="chat-textarea flex-1"
                :autosize="{ minRows: 1, maxRows: 6 }"
                placeholder="输入消息，Enter 发送... (可粘贴图片/文件)"
                resize="none"
                :disabled="isLoading"
                @keydown.enter.exact="sendMessage"
              />
              <ElButton
                v-if="isLoading"
                v-ripple
                type="danger"
                plain
                class="chat-send-btn"
                @click="stopGeneration"
                >停止</ElButton
              >
              <ElButton
                v-else
                v-ripple
                type="primary"
                class="chat-send-btn"
                :disabled="!messageText.trim() && !pendingFiles.length"
                @click="sendMessage"
                >发送</ElButton
              >
            </div>
            <div class="chat-input-footer">
              <div class="footer-left">
                <ElButton
                  :icon="PictureFilled"
                  size="small"
                  text
                  class="upload-btn"
                  :disabled="isLoading"
                  @click="fileInput?.click()"
                />
                <input
                  ref="fileInput"
                  type="file"
                  accept=".jpg,.jpeg,.png,.gif,.webp,.pdf,.txt,.doc,.docx,.xls,.xlsx,.csv,.json,.xml,.md"
                  class="sr-only"
                  @change="handleFileUpload"
                />
                <span class="shortcut-hint">
                  <kbd>Enter</kbd> 发送 · <kbd>Shift</kbd> + <kbd>Enter</kbd> 换行
                </span>
              </div>
              <span v-if="messageText.length" class="char-count">{{ messageText.length }}</span>
            </div>
          </div>
        </div>
      </div>
    </ElDrawer>
  </div>
</template>

<script setup lang="ts">
  import { Close, PictureFilled } from '@element-plus/icons-vue'
  import { ElInput } from 'element-plus'
  import { mittBus } from '@/utils/sys'
  import { useRouter } from 'vue-router'
  import { useUserStore } from '@/store/modules/user'
  import {
    sendChatMessage,
    sendChatMessageStream,
    preloadModel,
    unloadModel,
    fetchOllamaModels,
    fetchAllModels,
    fetchAllUnifiedModels,
    type AIChatMessage,
    type OllamaModel,
    type OpenAIModel,
    type UnifiedModel,
    type UnifiedProviderModels
  } from '@/api/other/ai-chat'
  import { fetchPromptTemplates, type PromptTemplateItem } from '@/api/system/llm-settings'
  import aiAvatar from '@/assets/images/avatar/yuanche.jpg'
  import defaultAvatar from '@imgs/user/avatar.webp'

  defineOptions({ name: 'ArtChatWindow' })

  // ─── 类型定义 ────────────────────────────────────────────────────
  interface ChatMessage {
    id: number
    sender: string
    content: string
    time: string
    isMe: boolean
    avatar: string
    isStreaming?: boolean
    attachment?: {
      name: string
      type: 'image' | 'file'
      dataUrl?: string
    }
  }

  // ─── 常量 ────────────────────────────────────────────────────────
  const MOBILE_BREAKPOINT = 640
  const SCROLL_DELAY = 100
  const BOT_NAME = '元澈'
  const DRAWER_MIN_WIDTH = 360
  const DRAWER_MAX_WIDTH = 900
  const DRAWER_DEFAULT_WIDTH = 480
  const TOOLBAR_MIN_HEIGHT = 120
  const TOOLBAR_MAX_RATIO = 0.6

  // ─── 用户信息 ────────────────────────────────────────────────────
  const userStore = useUserStore()
  const displayName = computed(() => {
    const u = userStore.info
    return u?.nickName || u?.userName || u?.email || '我'
  })
  const userAvatar = computed(() => userStore.info?.avatar || defaultAvatar)

  // ─── 响应式布局 ──────────────────────────────────────────────────
  const { width } = useWindowSize()
  const isMobile = computed(() => width.value < MOBILE_BREAKPOINT)

  // ─── 组件状态 ────────────────────────────────────────────────────
  const isDrawerVisible = ref(false)
  const isOnline = ref(true)

  // ─── 模型相关 ────────────────────────────────────────────────────
  const activeModel = ref('auto')
  const availableModels = ref<OllamaModel[]>([])
  const ollamaModels = ref<OllamaModel[]>([])
  const openaiModels = ref<OpenAIModel[]>([])
  const unifiedModels = ref<UnifiedModel[]>([])
  const loadingModels = ref(false)

  // ─── 搜索开关 ────────────────────────────────────────────────────
  const enableSearch = ref(false)
  const enableThinking = ref(true)
  const enableRag = ref(false)

  // ─── Prompt 模板 ─────────────────────────────────────────────────
  const promptTemplates = ref<PromptTemplateItem[]>([])
  const selectedPromptId = ref<number | null>(null)

  // ─── 消息状态 ────────────────────────────────────────────────────
  const messageText = ref('')
  const messageId = ref(10)
  const messageContainer = ref<HTMLElement | null>(null)
  const messages = ref<ChatMessage[]>([])
  const chatHistory = ref<AIChatMessage[]>([])
  const isLoading = ref(false)
  const currentAbortController = ref<AbortController | null>(null)
  const fileInput = ref<HTMLInputElement | null>(null)
  const textareaRef = ref<InstanceType<typeof ElInput> | null>(null)
  const pendingFiles = ref<{ name: string; type: 'image' | 'file'; dataUrl: string; file: File }[]>(
    []
  )

  // ─── 面板大小调整 ────────────────────────────────────────────────
  const chatContainer = ref<HTMLElement | null>(null)
  const toolbarEl = ref<HTMLElement | null>(null)
  const toolbarHeight = ref(0)
  const isResizing = ref(false)

  // ─── 抽屉宽度拖拽 ────────────────────────────────────────────────
  const drawerWidth = ref(DRAWER_DEFAULT_WIDTH)
  const isResizingWidth = ref(false)

  // ─── 工具函数 ────────────────────────────────────────────────────
  const formatCurrentTime = (): string => {
    return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  const focusTextarea = (): void => {
    const input = textareaRef.value
    if (input && !isLoading.value) {
      ;(input as any).focus?.()
    }
  }

  const scrollToBottom = (): void => {
    nextTick(() => {
      setTimeout(() => {
        if (messageContainer.value) {
          messageContainer.value.scrollTop = messageContainer.value.scrollHeight
        }
      }, SCROLL_DELAY)
    })
  }

  // ─── 拖拽调整底部面板高度 ────────────────────────────────────────
  const startResize = (e: MouseEvent) => {
    isResizing.value = true
    const startY = e.clientY
    const startHeight = toolbarEl.value?.offsetHeight ?? 200
    const containerHeight = chatContainer.value?.offsetHeight ?? 600

    const onMove = (ev: MouseEvent) => {
      const deltaY = startY - ev.clientY
      const newHeight = Math.round(
        Math.min(
          Math.max(startHeight + deltaY, TOOLBAR_MIN_HEIGHT),
          containerHeight * TOOLBAR_MAX_RATIO
        )
      )
      toolbarHeight.value = newHeight
    }

    const onUp = () => {
      isResizing.value = false
      document.removeEventListener('mousemove', onMove)
      document.removeEventListener('mouseup', onUp)
      document.body.style.cursor = ''
      document.body.style.userSelect = ''
    }

    document.addEventListener('mousemove', onMove)
    document.addEventListener('mouseup', onUp)
    document.body.style.cursor = 'ns-resize'
    document.body.style.userSelect = 'none'
  }

  const startWidthResize = (e: MouseEvent) => {
    isResizingWidth.value = true
    const startX = e.clientX
    const startWidth = drawerWidth.value
    const viewportWidth = window.innerWidth

    const onMove = (ev: MouseEvent) => {
      const deltaX = startX - ev.clientX
      const newWidth = Math.round(
        Math.min(
          Math.max(startWidth + deltaX, DRAWER_MIN_WIDTH),
          Math.min(DRAWER_MAX_WIDTH, viewportWidth - 200)
        )
      )
      drawerWidth.value = newWidth
    }

    const onUp = () => {
      isResizingWidth.value = false
      document.removeEventListener('mousemove', onMove)
      document.removeEventListener('mouseup', onUp)
      document.body.style.cursor = ''
      document.body.style.userSelect = ''
    }

    document.addEventListener('mousemove', onMove)
    document.addEventListener('mouseup', onUp)
    document.body.style.cursor = 'ew-resize'
    document.body.style.userSelect = 'none'
  }

  // ─── 模型加载 ────────────────────────────────────────────────────
  const loadModels = async () => {
    loadingModels.value = true
    try {
      const result = await fetchAllUnifiedModels()
      unifiedModels.value = result.models || []

      // 构建模型选择器列表：每个模型一行 label: "Provider — model"
      availableModels.value = result.models.map((m: UnifiedModel) => ({
        name: `${m.providerSlug}:${m.name}`,
        size: 0,
        modifiedAt: ''
      })) as OllamaModel[]

      // 默认选中第一个
      if (
        availableModels.value.length > 0 &&
        !availableModels.value.find((m) => m.name === activeModel.value)
      ) {
        activeModel.value = availableModels.value[0].name
      }
      isOnline.value = true
    } catch (error: unknown) {
      console.error('[index->all] error:', error)
      isOnline.value = false
      availableModels.value = [{ name: 'auto', size: 0, modifiedAt: '' }]
    } finally {
      loadingModels.value = false
    }
  }

  // ─── 模型名称解析 ────────────────────────────────────────────────
  // activeModel 格式: "providerSlug:modelName" 如 "volcano:doubao-pro-32k"
  const currentProviderSlug = computed(() => activeModel.value.split(':')[0])
  const currentModel = computed(() =>
    activeModel.value.includes(':')
      ? activeModel.value.split(':').slice(1).join(':')
      : activeModel.value
  )

  // 按 Provider 分组模型（供下拉框渲染）
  const groupedModels = computed(() => {
    const groups: Record<string, UnifiedModel[]> = {}
    for (const m of unifiedModels.value) {
      if (!groups[m.providerSlug]) groups[m.providerSlug] = []
      groups[m.providerSlug].push(m)
    }
    return groups
  })

  const onModelChange = () => {
    const info = unifiedModels.value.find(
      (m: UnifiedModel) => `${m.providerSlug}:${m.name}` === activeModel.value
    )
    if (info?.providerType === 'ollama') {
      preloadModel(info.name).catch(() => {})
    }
  }

  const clearChat = () => {
    messages.value = []
    chatHistory.value = []
    toolbarHeight.value = 0
    saveToStorage()
  }

  // ─── 文件上传 ────────────────────────────────────────────────────
  const isDragOver = ref(false)
  let dragCounter = 0

  const addFile = (file: File) => {
    const reader = new FileReader()
    reader.onload = () => {
      const isImage = file.type.startsWith('image/')
      pendingFiles.value.push({
        name: file.name,
        type: isImage ? 'image' : 'file',
        dataUrl: reader.result as string,
        file
      })
    }
    reader.readAsDataURL(file)
  }

  const removeFile = (index: number) => {
    pendingFiles.value.splice(index, 1)
  }

  const handleFileUpload = (e: Event) => {
    const input = e.target as HTMLInputElement
    const file = input.files?.[0]
    if (!file) return
    addFile(file)
    input.value = ''
  }

  const onDragEnter = (e: DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    dragCounter++
    isDragOver.value = true
  }

  const onDragLeave = (e: DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    dragCounter--
    if (dragCounter <= 0) {
      isDragOver.value = false
      dragCounter = 0
    }
  }

  const onDragOver = (e: DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
  }

  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    isDragOver.value = false
    dragCounter = 0
    const files = e.dataTransfer?.files
    if (!files?.length) return
    for (const file of Array.from(files)) {
      addFile(file)
    }
  }

  const onPaste = (e: ClipboardEvent) => {
    const items = e.clipboardData?.items
    if (!items) return

    for (const item of Array.from(items)) {
      if (item.kind === 'file') {
        const file = item.getAsFile()
        if (file) {
          e.preventDefault()
          addFile(file)
          return
        }
      }
    }
    // text paste → let textarea handle it naturally
  }

  // ─── 会话持久化（sessionStorage） ─────────────────────────────────
  const STORAGE_KEY = 'yuanche-chat'

  const saveToStorage = () => {
    try {
      const data = {
        messages: messages.value,
        chatHistory: chatHistory.value,
        messageId: messageId.value,
        activeModel: activeModel.value,
        selectedPromptId: selectedPromptId.value
      }
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(data))
    } catch (error: unknown) {
      console.error('[index->data] error:', error)
      // 存储满时静默失败
    }
  }

  const loadFromStorage = () => {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY)
      if (!raw) return
      const data = JSON.parse(raw)
      if (data.messages?.length) {
        messages.value = data.messages
        messageId.value = data.messageId ?? 10
        activeModel.value = data.activeModel ?? 'auto'
        selectedPromptId.value = data.selectedPromptId ?? null
      }
      if (data.chatHistory?.length) {
        chatHistory.value = data.chatHistory
      }
    } catch (error: unknown) {
      console.error('[index->data] error:', error)
      sessionStorage.removeItem(STORAGE_KEY)
    }
  }

  // 消息变更自动存盘
  watch([messages, chatHistory, selectedPromptId], saveToStorage, { deep: true })

  // ─── 消息发送 ────────────────────────────────────────────────────
  const sendMessage = async (e?: Event): Promise<void> => {
    if (e) {
      if (e instanceof KeyboardEvent && e.shiftKey) return
      e.preventDefault()
    }

    const text = messageText.value.trim()
    const files = Array.from(pendingFiles.value)
    if (!text && !files.length) return
    if (isLoading.value) return

    // 先发送待处理文件
    for (const pf of files) {
      const fileMsg: ChatMessage = {
        id: messageId.value++,
        sender: displayName.value,
        content: pf.type === 'image' ? '[图片]' : `[文件: ${pf.name}]`,
        time: formatCurrentTime(),
        isMe: true,
        avatar: userAvatar.value || '',
        attachment: { name: pf.name, type: pf.type, dataUrl: pf.dataUrl }
      }
      messages.value.push(fileMsg)
      chatHistory.value.push({ role: 'user', content: fileMsg.content })
    }
    pendingFiles.value = []

    const userMsg: ChatMessage = {
      id: messageId.value++,
      sender: displayName.value,
      content: text || (files.length ? '📎 请查看以上文件' : ''),
      time: formatCurrentTime(),
      isMe: true,
      avatar: userAvatar.value || ''
    }
    if (text || files.length) {
      // 如果是新对话且选择了 Prompt 模板，注入 System Prompt
      if (chatHistory.value.length === 0 && selectedPromptId.value) {
        const prompt = promptTemplates.value.find((p) => p.id === selectedPromptId.value)
        if (prompt) {
          chatHistory.value.push({ role: 'system', content: prompt.content })
        }
      }

      messages.value.push(userMsg)
      chatHistory.value.push({ role: 'user', content: userMsg.content })
    }
    messageText.value = ''
    scrollToBottom()

    isLoading.value = true
    const abortController = new AbortController()
    currentAbortController.value = abortController

    const botMsg: ChatMessage = {
      id: messageId.value++,
      sender: BOT_NAME,
      content: '',
      time: formatCurrentTime(),
      isMe: false,
      avatar: aiAvatar,
      isStreaming: true
    }
    messages.value.push(botMsg)
    scrollToBottom()

    try {
      if (enableSearch.value) {
        const resp = await sendChatMessage({
          messages: [...chatHistory.value],
          model: currentModel.value,
          enableSearch: true,
          think: enableThinking.value,
          enableRag: enableRag.value,
          providerSlug: currentProviderSlug.value
        })
        botMsg.content = resp.content
        botMsg.isStreaming = false
        chatHistory.value.push({ role: 'assistant', content: resp.content })
      } else {
        const stream = await sendChatMessageStream(
          {
            messages: [...chatHistory.value],
            model: currentModel.value,
            stream: true,
            think: enableThinking.value,
            enableRag: enableRag.value,
            providerSlug: currentProviderSlug.value
          },
          abortController.signal
        )

        const reader = stream.getReader()
        if (!reader) throw new Error('流式响应不可用')

        const decoder = new TextDecoder()
        let fullContent = ''

        while (true) {
          const { done, value } = await reader.read()
          if (done) break

          const chunkText = decoder.decode(value, { stream: true })
          const lines = chunkText.split('\n')

          for (const line of lines) {
            if (!line.startsWith('data: ')) continue
            const data = line.slice(6).trim()
            if (data === '[DONE]') break

            try {
              const chunk = JSON.parse(data)
              if (chunk.content) {
                fullContent += chunk.content
                botMsg.content = fullContent
                scrollToBottom()
              }
              if (chunk.error) {
                botMsg.content = `错误：${chunk.error}`
                botMsg.isStreaming = false
                break
              }
            } catch (error: unknown) {
              console.error('[index->chunk] error:', error)
              // 非 JSON 行跳过
            }
          }
        }

        botMsg.isStreaming = false
        chatHistory.value.push({ role: 'assistant', content: fullContent })
      }
    } catch (error) {
      // 用户主动停止：静默处理
      if (error instanceof DOMException && error.name === 'AbortError') {
        if (!botMsg.content) botMsg.content = '已停止生成。'
        botMsg.isStreaming = false
        // 已有内容则保留，仅标记结束
        if (botMsg.content && botMsg.content !== '已停止生成。') {
          chatHistory.value.push({ role: 'assistant', content: botMsg.content })
        }
      } else {
        console.error('AI调用失败:', error)
        botMsg.content = '抱歉，Ollama 服务暂不可用。请检查服务是否已启动 (localhost:11434)。'
        botMsg.isStreaming = false
      }
    } finally {
      isLoading.value = false
      currentAbortController.value = null
      scrollToBottom()
    }
  }

  const stopGeneration = () => {
    // 1. 中断底层网络请求（fetch + reader 都会立即收到 AbortError）
    if (currentAbortController.value) {
      currentAbortController.value.abort()
      currentAbortController.value = null
    }
    // 2. 更新 UI 状态
    isLoading.value = false
    const last = messages.value[messages.value.length - 1]
    if (last?.isStreaming) {
      last.isStreaming = false
      // 已有内容则保留，仅标记停止；无内容则显示提示
      if (!last.content) last.content = '已停止生成。'
    }
    // 3. 停止后卸载本地模型，释放内存
    const info = unifiedModels.value.find(
      (m: UnifiedModel) => `${m.providerSlug}:${m.name}` === activeModel.value
    )
    if (info?.providerType === 'ollama') {
      unloadModel(info.name).catch(() => {})
    }
  }

  // ─── 窗口控制 ────────────────────────────────────────────────────
  const openChat = (): void => {
    isDrawerVisible.value = true
    scrollToBottom()
  }

  const router = useRouter()

  const closeChat = (): void => {
    isDrawerVisible.value = false
  }

  const openLlmSettings = () => {
    router.push('/system/llm-settings')
  }

  // ─── 生命周期 ────────────────────────────────────────────────────
  const loadPrompts = async () => {
    try {
      promptTemplates.value = await fetchPromptTemplates()
    } catch (error) {
      console.error('Failed to load prompt templates:', error)
    }
  }

  onMounted(() => {
    mittBus.on('openChat', openChat)
    loadFromStorage()
    loadModels()
    loadPrompts()
  })

  onUnmounted(() => {
    mittBus.off('openChat', openChat)
  })
</script>

<style scoped>
  /* =========================================================
     Drawer resize handle (Width)
     ========================================================= */
  .drawer-resize-handle {
    position: fixed;
    top: 0;
    bottom: 0;
    z-index: 2500;
    display: flex;
    align-items: center;
    justify-content: center;
    width: 8px;
    cursor: ew-resize;
    transition: background 0.15s ease;
  }

  .drawer-resize-handle:hover,
  .drawer-resize-handle.is-active {
    background: var(--el-color-primary-light-8);
  }

  .drawer-resize-handle::after {
    width: 3px;
    height: 40px;
    content: '';
    background: var(--el-border-color);
    border-radius: 2px;
    transition: all 0.15s ease;
  }

  .drawer-resize-handle:hover::after,
  .drawer-resize-handle.is-active::after {
    height: 56px;
    background: var(--el-color-primary);
  }

  /* =========================================================
     Header
     ========================================================= */
  .chat-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 4px 8px 12px;
    margin-bottom: 0;
    border-bottom: 1px solid var(--art-card-border);
  }

  .bot-avatar {
    position: relative;
    width: 36px;
    height: 36px;
    overflow: hidden;
    background: linear-gradient(
      135deg,
      oklch(70% 0.23 260deg / 12%),
      oklch(72% 0.19 231.6deg / 8%)
    );
    border-radius: var(--radius-md);
  }

  .dark .bot-avatar {
    background: linear-gradient(
      135deg,
      oklch(70% 0.23 260deg / 18%),
      oklch(72% 0.19 231.6deg / 10%)
    );
  }

  .bot-avatar-img {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }

  .status-dot {
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    transition: background-color 0.3s ease;
  }

  .status-dot.online {
    background: var(--art-success);
    box-shadow: 0 0 6px oklch(78% 0.17 166.1deg / 40%);
  }

  .status-dot.offline {
    background: var(--art-gray-400);
  }

  .close-btn {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    padding: 0;
    color: var(--text-muted);
    cursor: pointer;
    background: transparent;
    border: none;
    border-radius: var(--radius-sm);
    transition: all 0.15s ease;
  }

  .close-btn:hover {
    color: var(--text-primary);
    background: var(--art-hover-color);
  }

  .close-btn :deep(svg) {
    width: 18px;
    height: 18px;
  }

  .settings-btn {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    padding: 0;
    color: var(--text-muted);
    cursor: pointer;
    background: transparent;
    border: none;
    border-radius: var(--radius-sm);
    transition: all 0.15s ease;
  }

  .settings-btn:hover {
    color: var(--text-primary);
    background: var(--art-hover-color);
  }

  /* =========================================================
     Message scroll area
     ========================================================= */
  .msg-scroll {
    flex: 1 1 0;
    min-height: 60px;
    padding: 16px 12px;
    overflow-y: auto;
    scroll-behavior: smooth;
  }

  .msg-scroll::-webkit-scrollbar {
    width: 4px;
  }

  .msg-scroll::-webkit-scrollbar-track {
    background: transparent;
  }

  .msg-scroll::-webkit-scrollbar-thumb {
    background: var(--art-gray-300);
    border-radius: 2px;
  }

  .dark .msg-scroll::-webkit-scrollbar-thumb {
    background: var(--art-gray-400);
  }

  .msg-scroll::-webkit-scrollbar-thumb:hover {
    background: var(--art-gray-400);
  }

  /* =========================================================
     Empty state
     ========================================================= */
  .empty-state {
    display: flex;
    flex-direction: column;
    gap: 20px;
    align-items: center;
    justify-content: center;
    height: 100%;
    padding-bottom: 40px;
  }

  .empty-icon-wrapper {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    width: 72px;
    height: 72px;
  }

  .empty-icon-ring {
    position: absolute;
    inset: 0;
    border: 2px solid oklch(70% 0.23 260deg / 12%);
    border-radius: 50%;
    animation: ring-pulse 3s ease-in-out infinite;
  }

  .dark .empty-icon-ring {
    border-color: oklch(70% 0.23 260deg / 20%);
  }

  @keyframes ring-pulse {
    0%,
    100% {
      opacity: 0.6;
      transform: scale(1);
    }

    50% {
      opacity: 1;
      transform: scale(1.08);
    }
  }

  .empty-icon-emoji {
    font-size: 36px;
    line-height: 1;
    filter: grayscale(0.1);
  }

  .empty-text-group {
    display: flex;
    flex-direction: column;
    gap: 4px;
    align-items: center;
  }

  .empty-title {
    font-size: 16px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .empty-subtitle {
    font-size: 13px;
    color: var(--text-muted);
  }

  .empty-subtitle strong {
    font-weight: 600;
    color: var(--art-primary);
  }

  /* =========================================================
     Message rows
     ========================================================= */
  .msg-row {
    display: flex;
    gap: 10px;
    align-items: flex-start;
    width: 100%;
    margin-bottom: 20px;
    animation: msg-enter 0.25s ease-out;
  }

  .msg-row--bot {
    flex-direction: row;
  }

  .msg-row--me {
    flex-direction: row-reverse;
  }

  @keyframes msg-enter {
    from {
      opacity: 0;
      transform: translateY(8px);
    }

    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  .msg-avatar {
    flex-shrink: 0;
    box-shadow: var(--shadow-xs);
  }

  .msg-bubble-wrapper {
    display: flex;
    flex-direction: column;
    max-width: 70%;
  }

  .msg-meta {
    display: flex;
    gap: 8px;
    margin-bottom: 4px;
    font-size: 12px;
  }

  .msg-sender {
    font-weight: 600;
    color: var(--text-secondary);
  }

  .msg-time {
    color: var(--text-faint);
  }

  .msg-bubble {
    padding: 10px 14px;
    font-size: 14px;
    line-height: 1.65;
    color: var(--text-primary);
    word-break: break-word;
  }

  .msg-bubble--bot {
    background: var(--art-gray-200);
    border-radius: 4px var(--radius-md) var(--radius-md) var(--radius-md);
  }

  .dark .msg-bubble--bot {
    background: var(--art-gray-300);
  }

  .msg-bubble--me {
    background: oklch(70% 0.23 260deg / 10%);
    border-radius: var(--radius-md) 4px var(--radius-md) var(--radius-md);
  }

  .dark .msg-bubble--me {
    background: oklch(70% 0.23 260deg / 15%);
  }

  /* =========================================================
     Resize bar (Height)
     ========================================================= */
  .resize-bar {
    display: flex;
    flex-shrink: 0;
    align-items: center;
    justify-content: center;
    height: 16px;
    cursor: ns-resize;
    border-top: 1px solid var(--art-card-border);
  }

  .resize-bar:hover .resize-handle,
  .resize-bar:active .resize-handle {
    width: 44px;
    background: oklch(70% 0.23 260deg / 40%);
  }

  .resize-handle {
    width: 32px;
    height: 5px;
    background: var(--art-gray-300);
    border-radius: 3px;
    transition: all 0.2s ease;
  }

  .dark .resize-handle {
    background: var(--art-gray-400);
  }

  .resize-handle.resizing {
    width: 44px;
    background: oklch(70% 0.23 260deg / 50%);
  }

  /* =========================================================
     Chat footer (Toolbar + Input)
     ========================================================= */
  .chat-footer {
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    padding: 10px 16px 14px;
    overflow: hidden;
    background: var(--default-box-color);
  }

  /* =========================================================
     Toolbar row
     ========================================================= */
  .chat-toolbar {
    display: flex;
    flex-shrink: 0;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
    margin-bottom: 8px;
  }

  .toolbar-divider {
    height: 18px !important;
    margin: 0 4px !important;
  }

  .toggle-pill {
    display: inline-flex;
    gap: 2px;
    align-items: center;
    height: 26px;
    padding: 0 10px;
    font-family: inherit;
    font-size: 12px;
    font-weight: 500;
    line-height: 1;
    color: var(--text-muted);
    white-space: nowrap;
    cursor: pointer;
    user-select: none;
    background: transparent;
    border: 1px solid var(--art-gray-300);
    border-radius: 13px;
    transition:
      color 0.15s ease,
      background 0.15s ease,
      border-color 0.15s ease;
  }

  .dark .toggle-pill {
    border-color: var(--art-gray-400);
  }

  .toggle-pill:hover:not(:disabled) {
    color: var(--text-secondary);
    background: var(--art-hover-color);
    border-color: var(--art-gray-400);
  }

  .toggle-pill.active {
    color: var(--el-color-primary);
    background: var(--el-color-primary-light-9);
    border-color: var(--el-color-primary);
  }

  .dark .toggle-pill.active {
    background: oklch(70% 0.23 260deg / 15%);
    border-color: oklch(70% 0.23 260deg / 50%);
  }

  .toggle-pill:disabled {
    cursor: not-allowed;
    opacity: 0.45;
  }

  /* =========================================================
     Input card
     ========================================================= */
  .chat-input-card {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-height: 0;
    padding: 6px 10px;
    overflow: hidden;
    cursor: text;
    background: var(--default-box-color);
    border: 1px solid var(--el-border-color-light);
    border-radius: var(--radius-lg);
    transition:
      border-color 0.2s ease,
      box-shadow 0.2s ease;
  }

  .chat-input-card:focus-within {
    border-color: var(--el-color-primary);
    box-shadow: 0 0 0 3px var(--el-color-primary-light-8);
  }

  .chat-input-row {
    display: flex;
    flex: 1;
    gap: 8px;
    align-items: flex-end;
    min-height: 0;
  }

  .chat-textarea {
    flex: 1;
  }

  .chat-input-card .chat-textarea :deep(.el-textarea__inner) {
    padding: 5px 4px;
    font-size: 14px;
    line-height: 1.6;
    resize: none;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
  }

  .chat-send-btn {
    flex-shrink: 0;
    align-self: flex-end;
    min-width: 64px;
    height: 36px;
    padding: 0 16px !important;
    font-weight: 500;
    border-radius: var(--radius-md) !important;
  }

  /* =========================================================
     Input footer (Upload + Shortcuts)
     ========================================================= */
  .chat-input-footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    height: 24px;
    padding: 0 4px;
    margin-top: 6px;
  }

  .footer-left {
    display: flex;
    gap: 6px;
    align-items: center;
  }

  .shortcut-hint {
    display: flex;
    gap: 3px;
    align-items: center;
    font-size: 11px;
    color: var(--text-faint);
    user-select: none;
    opacity: 0.65;
  }

  .shortcut-hint kbd {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 18px;
    height: 18px;
    padding: 0 5px;
    font-family: inherit;
    font-size: 10px;
    line-height: 1;
    color: var(--text-muted);
    background: var(--art-gray-200);
    border: 1px solid var(--art-gray-300);
    border-radius: 4px;
  }

  .dark .shortcut-hint kbd {
    background: var(--art-gray-300);
    border-color: var(--art-gray-400);
  }

  .char-count {
    font-size: 11px;
    font-variant-numeric: tabular-nums;
    color: var(--text-faint);
    opacity: 0.5;
  }

  .upload-btn {
    padding: 2px 4px !important;
    color: var(--text-faint);
    opacity: 0.65;
    transition:
      color 0.15s ease,
      opacity 0.15s ease;
  }

  .upload-btn:hover {
    color: var(--art-primary);
    opacity: 1;
  }

  .drop-zone-overlay {
    position: absolute;
    inset: 0;
    z-index: 10;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    background: color-mix(in srgb, var(--art-primary) 8%, transparent);
    backdrop-filter: blur(2px);
    border: 2px dashed var(--art-primary);
    border-radius: 14px;
  }

  .drop-zone-text {
    font-size: 14px;
    font-weight: 500;
    color: var(--art-primary);
  }
</style>

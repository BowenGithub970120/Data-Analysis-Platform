import { ref, watch, nextTick, computed } from 'vue'
import type { Ref } from 'vue'
import {
  sendChatMessage,
  sendChatMessageStream,
  type AIChatMessage,
  type UnifiedModel
} from '@/api/other/ai-chat'
import type { PromptTemplateItem } from '@/api/system/llm-settings'
import aiAvatar from '@/assets/images/avatar/yuanche.jpg'
import { useWindowSize } from '@vueuse/core'

interface ChatMessage {
  id: number
  sender: string
  content: string
  time: string
  isMe: boolean
  avatar: string
  isStreaming?: boolean
  attachment?: { name: string; type: 'image' | 'file'; dataUrl?: string }
}

const MOBILE_BREAKPOINT = 640,
  SCROLL_DELAY = 100,
  BOT_NAME = '元澈'
const DRAWER_MIN_WIDTH = 360,
  DRAWER_MAX_WIDTH = 900,
  DRAWER_DEFAULT_WIDTH = 480
const TOOLBAR_MIN_HEIGHT = 120,
  TOOLBAR_MAX_RATIO = 0.6
const STORAGE_KEY = 'yuanche-chat'

export function useChatLogic(
  displayName: Ref<string>,
  userAvatar: Ref<string>,
  unifiedModels: Ref<UnifiedModel[]>,
  promptTemplates: Ref<PromptTemplateItem[]>
) {
  const messageContainer = ref<HTMLElement | null>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const textareaRef = ref<any>(null)
  const chatContainer = ref<HTMLElement | null>(null)
  const toolbarEl = ref<HTMLElement | null>(null)
  const messageText = ref('')
  const messageId = ref(10)
  const messages = ref<ChatMessage[]>([])
  const chatHistory = ref<AIChatMessage[]>([])
  const isLoading = ref(false)
  const currentAbortController = ref<AbortController | null>(null)
  const pendingFiles = ref<{ name: string; type: 'image' | 'file'; dataUrl: string; file: File }[]>(
    []
  )
  const isDragOver = ref(false)
  let dragCounter = 0

  const toolbarHeight = ref(0),
    isResizing = ref(false)
  const drawerWidth = ref(DRAWER_DEFAULT_WIDTH),
    isResizingWidth = ref(false)

  const { width } = useWindowSize()
  const isMobile = computed(() => width.value < MOBILE_BREAKPOINT)

  const formatCurrentTime = () =>
    new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })

  const scrollToBottom = () => {
    nextTick(() =>
      setTimeout(() => {
        if (messageContainer.value)
          messageContainer.value.scrollTop = messageContainer.value.scrollHeight
      }, SCROLL_DELAY)
    )
  }

  const focusTextarea = () => {
    if (textareaRef.value && !isLoading.value) (textareaRef.value as HTMLElement | null)?.focus?.()
  }

  // ─── 拖拽调整 ───────────────────
  const startResize = (e: MouseEvent) => {
    isResizing.value = true
    const startY = e.clientY
    const startHeight = toolbarEl.value?.offsetHeight ?? 200
    const containerHeight = chatContainer.value?.offsetHeight ?? 600
    const onMove = (ev: MouseEvent) => {
      const h = Math.round(
        Math.min(
          Math.max(startHeight + startY - ev.clientY, TOOLBAR_MIN_HEIGHT),
          containerHeight * TOOLBAR_MAX_RATIO
        )
      )
      toolbarHeight.value = h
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
    const vw = window.innerWidth
    const onMove = (ev: MouseEvent) => {
      drawerWidth.value = Math.round(
        Math.min(
          Math.max(startWidth + startX - ev.clientX, DRAWER_MIN_WIDTH),
          Math.min(DRAWER_MAX_WIDTH, vw - 200)
        )
      )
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

  // ─── 文件上传 ───────────────────
  const addFile = (file: File) => {
    const r = new FileReader()
    r.onload = () =>
      pendingFiles.value.push({
        name: file.name,
        type: file.type.startsWith('image/') ? 'image' : 'file',
        dataUrl: r.result as string,
        file
      })
    r.readAsDataURL(file)
  }
  const removeFile = (i: number) => {
    pendingFiles.value.splice(i, 1)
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
    if (files?.length) for (const f of Array.from(files)) addFile(f)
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
  }

  // ─── 会话持久化 ───────────────────
  const saveToStorage = () => {
    try {
      sessionStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          messages: messages.value,
          chatHistory: chatHistory.value,
          messageId: messageId.value
        })
      )
    } catch {}
  }
  const loadFromStorage = () => {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY)
      if (raw) {
        const d = JSON.parse(raw)
        if (d.messages?.length) {
          messages.value = d.messages
          messageId.value = d.messageId ?? 10
        }
        if (d.chatHistory?.length) chatHistory.value = d.chatHistory
      }
    } catch {
      sessionStorage.removeItem(STORAGE_KEY)
    }
  }
  watch([messages, chatHistory], saveToStorage, { deep: true })

  const clearChat = () => {
    messages.value = []
    chatHistory.value = []
    toolbarHeight.value = 0
    saveToStorage()
  }

  // ─── 消息发送 ───────────────────
  const sendMessage = async (
    activeModel: string,
    enableSearch: boolean,
    enableThinking: boolean,
    enableRag: boolean,
    selectedPromptId: Ref<number | null>
  ) => {
    const text = messageText.value.trim()
    const files = Array.from(pendingFiles.value)
    if (!text && !files.length) return
    if (isLoading.value) return

    for (const pf of files) {
      const m: ChatMessage = {
        id: messageId.value++,
        sender: displayName.value,
        content: pf.type === 'image' ? '[图片]' : `[文件: ${pf.name}]`,
        time: formatCurrentTime(),
        isMe: true,
        avatar: userAvatar.value || '',
        attachment: { name: pf.name, type: pf.type, dataUrl: pf.dataUrl }
      }
      messages.value.push(m)
      chatHistory.value.push({ role: 'user', content: m.content })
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
      if (chatHistory.value.length === 0 && selectedPromptId.value) {
        const p = promptTemplates.value.find((x) => x.id === selectedPromptId.value)
        if (p) chatHistory.value.push({ role: 'system', content: p.content })
      }
      messages.value.push(userMsg)
      chatHistory.value.push({ role: 'user', content: userMsg.content })
    }
    messageText.value = ''
    scrollToBottom()
    isLoading.value = true
    const abortController = new AbortController()
    currentAbortController.value = abortController

    const [slug, model] = activeModel.includes(':')
      ? [activeModel.split(':')[0], activeModel.split(':').slice(1).join(':')]
      : ['', activeModel]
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
      if (enableSearch) {
        const resp = await sendChatMessage({
          messages: [...chatHistory.value],
          model,
          enableSearch: true,
          think: enableThinking,
          enableRag,
          providerSlug: slug
        })
        botMsg.content = resp.content
        botMsg.isStreaming = false
        chatHistory.value.push({ role: 'assistant', content: resp.content })
      } else {
        const stream = await sendChatMessageStream(
          {
            messages: [...chatHistory.value],
            model,
            stream: true,
            think: enableThinking,
            enableRag,
            providerSlug: slug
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
          const lines = decoder.decode(value, { stream: true }).split('\n')
          for (const line of lines) {
            if (!line.startsWith('data: ')) continue
            const d = line.slice(6).trim()
            if (d === '[DONE]') break
            try {
              const chunk = JSON.parse(d)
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
            } catch {}
          }
        }
        botMsg.isStreaming = false
        chatHistory.value.push({ role: 'assistant', content: fullContent })
      }
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        if (!botMsg.content) botMsg.content = '已停止生成。'
        botMsg.isStreaming = false
        if (botMsg.content && botMsg.content !== '已停止生成。')
          chatHistory.value.push({ role: 'assistant', content: botMsg.content })
      } else {
        botMsg.content = '抱歉，Ollama 服务暂不可用。请检查服务是否已启动 (localhost:11434)。'
        botMsg.isStreaming = false
      }
    } finally {
      isLoading.value = false
      currentAbortController.value = null
      scrollToBottom()
    }
  }

  const stopGeneration = (_activeModel: string) => {
    if (currentAbortController.value) {
      currentAbortController.value.abort()
      currentAbortController.value = null
    }
    isLoading.value = false
    const last = messages.value[messages.value.length - 1]
    if (last?.isStreaming) {
      last.isStreaming = false
      if (!last.content) last.content = '已停止生成。'
    }
  }

  return {
    messageContainer,
    textareaRef,
    chatContainer,
    toolbarEl,
    messageText,
    messages,
    chatHistory,
    isLoading,
    pendingFiles,
    isDragOver,
    toolbarHeight,
    isResizing,
    drawerWidth,
    isResizingWidth,
    isMobile,
    scrollToBottom,
    focusTextarea,
    startResize,
    startWidthResize,
    addFile,
    removeFile,
    onDragEnter,
    onDragLeave,
    onDragOver,
    onDrop,
    onPaste,
    saveToStorage,
    loadFromStorage,
    clearChat,
    sendMessage,
    stopGeneration
  }
}

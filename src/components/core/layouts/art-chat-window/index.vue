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
      <ChatHeader :is-online="isOnline" @open-llm-settings="openLlmSettings" @close="closeChat" />

      <div ref="chatContainer" class="flex h-[calc(100%-56px)] flex-col">
        <div ref="messageContainer" class="msg-scroll" :style="{ flex: '1 1 0' }">
          <ChatMessage :messages="messages" :active-model="activeModel" />
        </div>

        <div class="resize-bar" @mousedown.prevent="startResize">
          <div class="resize-handle" :class="isResizing ? 'resizing' : ''" />
        </div>

        <ChatInput
          :active-model="activeModel"
          :loading-models="loadingModels"
          :has-messages="messages.length > 0"
          :is-loading="isLoading"
          :is-drag-over="isDragOver"
          :toolbar-height="toolbarHeight"
          :enable-rag="enableRag"
          :enable-thinking="enableThinking"
          :enable-search="enableSearch"
          :selected-prompt-id="selectedPromptId"
          :prompt-templates="promptTemplates"
          :grouped-models="groupedModels"
          :pending-files="pendingFiles"
          :message-text="messageText"
          @model-change="onModelChange"
          @toggle-rag="enableRag = !enableRag"
          @toggle-thinking="enableThinking = !enableThinking"
          @toggle-search="enableSearch = !enableSearch"
          @clear="clearChat"
          @send="handleSend"
          @stop="stopGeneration"
          @focus="focusTextarea"
          @file-click="fileInput?.click()"
          @drag-enter="onDragEnter"
          @drag-leave="onDragLeave"
          @drag-over="onDragOver"
          @drop="onDrop"
          @paste="onPaste"
          @remove-file="removeFile"
          @update:active-model="activeModel = $event"
          @update:selected-prompt-id="selectedPromptId = $event"
          @update:message-text="messageText = $event"
        />
      </div>
    </ElDrawer>

    <input
      ref="fileInput"
      type="file"
      accept=".jpg,.jpeg,.png,.gif,.webp,.pdf,.txt,.doc,.docx,.xls,.xlsx,.csv,.json,.xml,.md"
      class="sr-only"
      @change="handleFileUpload"
    />
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, onMounted, onUnmounted } from 'vue'
  import { useRouter } from 'vue-router'
  import { useWindowSize } from '@vueuse/core'
  import { mittBus } from '@/utils/sys'
  import { useUserStore } from '@/store/modules/user'
  import { fetchAllUnifiedModels, type UnifiedModel } from '@/api/other/ai-chat'
  import { fetchPromptTemplates, type PromptTemplateItem } from '@/api/system/llm-settings'
  import defaultAvatar from '@imgs/user/avatar.webp'
  import ChatHeader from './ChatHeader.vue'
  import ChatMessage from './ChatMessage.vue'
  import ChatInput from './ChatInput.vue'
  import { useChatLogic } from './useChatLogic'

  defineOptions({ name: 'ArtChatWindow' })

  const userStore = useUserStore()
  const displayName = computed(() => {
    const u = userStore.info
    return u?.nickName || u?.userName || u?.email || '我'
  })
  const userAvatar = computed(() => userStore.info?.avatar || defaultAvatar)
  const { width } = useWindowSize()

  const fileInput = ref<HTMLInputElement | null>(null)

  const isDrawerVisible = ref(false),
    isOnline = ref(true)
  const activeModel = ref('auto'),
    loadingModels = ref(false)
  const unifiedModels = ref<UnifiedModel[]>([])
  const enableSearch = ref(false),
    enableThinking = ref(true),
    enableRag = ref(false)
  const promptTemplates = ref<PromptTemplateItem[]>([])
  const selectedPromptId = ref<number | null>(null)

  const {
    messageContainer,
    textareaRef,
    chatContainer,
    toolbarEl,
    messages,
    isLoading,
    isDragOver,
    toolbarHeight,
    isResizing,
    drawerWidth,
    isResizingWidth,
    isMobile,
    pendingFiles,
    messageText,
    startResize,
    startWidthResize,
    scrollToBottom,
    focusTextarea,
    onDragEnter,
    onDragLeave,
    onDragOver,
    onDrop,
    onPaste,
    addFile,
    removeFile,
    clearChat,
    loadFromStorage,
    stopGeneration,
    sendMessage
  } = useChatLogic(displayName, userAvatar, unifiedModels, promptTemplates)

  const groupedModels = computed(() => {
    const groups: Record<string, UnifiedModel[]> = {}
    for (const m of unifiedModels.value) {
      if (!groups[m.providerSlug]) groups[m.providerSlug] = []
      groups[m.providerSlug].push(m)
    }
    return groups
  })

  const onModelChange = (v: string) => {
    activeModel.value = v
    const info = unifiedModels.value.find((m) => `${m.providerSlug}:${m.name}` === v)
    if (info?.providerType === 'ollama') {
      /* preload */
    }
  }

  const handleSend = () =>
    sendMessage(
      activeModel.value,
      enableSearch.value,
      enableThinking.value,
      enableRag.value,
      selectedPromptId
    )

  const handleFileUpload = (e: Event) => {
    const input = e.target as HTMLInputElement
    const file = input.files?.[0]
    if (file) {
      addFile(file)
      input.value = ''
    }
  }

  const loadModels = async () => {
    loadingModels.value = true
    try {
      const r = await fetchAllUnifiedModels()
      unifiedModels.value = r.models || []
      if (
        unifiedModels.value.length > 0 &&
        !unifiedModels.value.find((m) => `${m.providerSlug}:${m.name}` === activeModel.value)
      )
        activeModel.value = `${unifiedModels.value[0].providerSlug}:${unifiedModels.value[0].name}`
      isOnline.value = true
    } catch {
      isOnline.value = false
    } finally {
      loadingModels.value = false
    }
  }
  const loadPrompts = async () => {
    try {
      promptTemplates.value = await fetchPromptTemplates()
    } catch {}
  }

  const openChat = () => {
    isDrawerVisible.value = true
    scrollToBottom()
  }
  const router = useRouter()
  const closeChat = () => {
    isDrawerVisible.value = false
  }
  const openLlmSettings = () => router.push('/system/llm-settings')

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
    border-radius: var(--radius-xs);
    transition: all 0.15s ease;
  }

  .drawer-resize-handle:hover::after,
  .drawer-resize-handle.is-active::after {
    height: 56px;
    background: var(--el-color-primary);
  }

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
    border-radius: var(--radius-xs);
  }

  .dark .msg-scroll::-webkit-scrollbar-thumb {
    background: var(--art-gray-400);
  }

  .msg-scroll::-webkit-scrollbar-thumb:hover {
    background: var(--art-gray-400);
  }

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
    border-radius: var(--radius-xs);
    transition: all 0.2s ease;
  }

  .dark .resize-handle {
    background: var(--art-gray-400);
  }

  .resize-handle.resizing {
    width: 44px;
    background: oklch(70% 0.23 260deg / 50%);
  }
</style>

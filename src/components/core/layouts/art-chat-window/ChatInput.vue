<template>
  <div
    ref="toolbarEl"
    class="chat-footer"
    :style="toolbarHeight > 0 ? { height: toolbarHeight + 'px' } : {}"
  >
    <!-- 工具栏 -->
    <div class="chat-toolbar">
      <ElSelect
        v-model="activeModelVal"
        class="!w-[180px]"
        size="small"
        placeholder="选择模型"
        :loading="loadingModels"
        @change="$emit('model-change', $event)"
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
        v-model="selectedPromptIdVal"
        class="!w-[140px]"
        size="small"
        placeholder="选择角色模板"
        clearable
        :disabled="hasMessages"
      >
        <ElOption v-for="p in promptTemplates" :key="p.id" :label="p.name" :value="p.id" />
      </ElSelect>
      <ElDivider direction="vertical" class="toolbar-divider" />
      <button
        class="toggle-pill"
        :class="{ active: enableRag }"
        :disabled="isLoading"
        @click="$emit('toggle-rag')"
        >RAG</button
      >
      <button
        class="toggle-pill"
        :class="{ active: enableThinking }"
        :disabled="isLoading"
        @click="$emit('toggle-thinking')"
        >推理</button
      >
      <button
        class="toggle-pill"
        :class="{ active: enableSearch }"
        :disabled="isLoading"
        @click="$emit('toggle-search')"
        >联网</button
      >
      <ElDivider direction="vertical" class="toolbar-divider" />
      <ElButton size="small" text :disabled="!hasMessages" @click="$emit('clear')"
        >清空对话</ElButton
      >
    </div>

    <!-- 输入区 -->
    <div
      class="chat-input-card relative"
      @click="$emit('focus')"
      @dragenter="$emit('drag-enter', $event)"
      @dragleave="$emit('drag-leave', $event)"
      @dragover="$emit('drag-over', $event)"
      @drop="$emit('drop', $event)"
      @paste="$emit('paste', $event)"
    >
      <div v-if="isDragOver" class="drop-zone-overlay"
        ><span class="drop-zone-text">释放以发送文件</span></div
      >
      <div v-if="pendingFiles.length" class="flex-c flex-wrap gap-2 px-2 pt-2">
        <div
          v-for="(pf, i) in pendingFiles"
          :key="i"
          class="flex-c gap-1.5 rounded-lg border-d px-2.5 py-1.5 text-xs"
        >
          <img v-if="pf.type === 'image'" :src="pf.dataUrl" class="h-9 w-9 rounded object-cover" />
          <span v-else class="i-ri-file-3-line text-base text-g-600"></span>
          <span class="max-w-[100px] truncate text-g-700">{{ pf.name }}</span>
          <ElIcon
            class="c-p text-g-400 hover:text-danger"
            :size="14"
            @click="$emit('remove-file', i)"
            ><Close
          /></ElIcon>
        </div>
      </div>
      <div class="chat-input-row">
        <ElInput
          ref="textareaRef"
          v-model="messageTextVal"
          type="textarea"
          class="chat-textarea flex-1"
          :autosize="{ minRows: 1, maxRows: 6 }"
          placeholder="输入消息，Enter 发送... (可粘贴图片/文件)"
          resize="none"
          :disabled="isLoading"
          @keydown.enter.exact="$emit('send')"
        />
        <ElButton
          v-if="isLoading"
          v-ripple
          type="danger"
          plain
          class="chat-send-btn"
          @click="$emit('stop')"
          >停止</ElButton
        >
        <ElButton
          v-else
          v-ripple
          type="primary"
          class="chat-send-btn"
          :disabled="!messageTextVal.trim() && !pendingFiles.length"
          @click="$emit('send')"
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
            @click="$emit('file-click')"
          />
          <span class="shortcut-hint"
            ><kbd>Enter</kbd> 发送 · <kbd>Shift</kbd> + <kbd>Enter</kbd> 换行</span
          >
        </div>
        <span v-if="messageTextVal.length" class="char-count">{{ messageTextVal.length }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { Close, PictureFilled } from '@element-plus/icons-vue'
  import type { PromptTemplateItem } from '@/api/system/llm-settings'
  import type { UnifiedModel } from '@/api/other/ai-chat'

  const props = defineProps<{
    activeModel: string
    loadingModels: boolean
    hasMessages: boolean
    isLoading: boolean
    isDragOver: boolean
    toolbarHeight: number
    enableRag: boolean
    enableThinking: boolean
    enableSearch: boolean
    selectedPromptId: number | null
    promptTemplates: PromptTemplateItem[]
    groupedModels: Record<string, UnifiedModel[]>
    pendingFiles: { name: string; type: 'image' | 'file'; dataUrl: string; file: File }[]
    messageText: string
  }>()

  const emit = defineEmits<{
    (e: 'model-change', v: string): void
    (e: 'toggle-rag'): void
    (e: 'toggle-thinking'): void
    (e: 'toggle-search'): void
    (e: 'clear'): void
    (e: 'send'): void
    (e: 'stop'): void
    (e: 'focus'): void
    (e: 'file-click'): void
    (e: 'drag-enter', ev: DragEvent): void
    (e: 'drag-leave', ev: DragEvent): void
    (e: 'drag-over', ev: DragEvent): void
    (e: 'drop', ev: DragEvent): void
    (e: 'paste', ev: ClipboardEvent): void
    (e: 'remove-file', i: number): void
    (e: 'update:activeModel', v: string): void
    (e: 'update:selectedPromptId', v: number | null): void
    (e: 'update:messageText', v: string): void
  }>()

  const activeModelVal = computed({
    get: () => props.activeModel,
    set: (v) => emit('update:activeModel', v)
  })
  const selectedPromptIdVal = computed({
    get: () => props.selectedPromptId,
    set: (v) => emit('update:selectedPromptId', v)
  })
  const messageTextVal = computed({
    get: () => props.messageText,
    set: (v) => emit('update:messageText', v)
  })
</script>

<style scoped>
  .chat-footer {
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    padding: 10px 16px 14px;
    overflow: hidden;
    background: var(--default-box-color);
  }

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
    border-radius: var(--radius-lg);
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
    border-radius: var(--radius-lg);
  }

  .drop-zone-text {
    font-size: 14px;
    font-weight: 500;
    color: var(--art-primary);
  }
</style>

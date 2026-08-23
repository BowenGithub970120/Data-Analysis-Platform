<template>
  <div>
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
</template>

<script setup lang="ts">
  import aiAvatar from '@/assets/images/avatar/yuanche.jpg'
  import defaultAvatar from '@imgs/user/avatar.webp'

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

  defineProps<{ messages: ChatMessage[]; activeModel: string }>()
</script>

<style scoped>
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
  .empty-icon-img {
    width: 36px;
    height: 36px;
    border-radius: 50%;
    object-fit: cover;
    position: relative;
    z-index: 1;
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
</style>

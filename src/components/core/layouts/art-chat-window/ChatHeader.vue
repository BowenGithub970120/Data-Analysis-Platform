<template>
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
        <button class="settings-btn" aria-label="LLM设置" @click="$emit('open-llm-settings')">
          <span class="text-lg" style="line-height: 1">⚙</span>
        </button>
      </ElTooltip>
      <button class="close-btn" aria-label="关闭对话" @click="$emit('close')">
        <Close />
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { Close } from '@element-plus/icons-vue'
  import aiAvatar from '@/assets/images/avatar/yuanche.jpg'

  defineProps<{ isOnline: boolean }>()
  defineEmits<{ (e: 'open-llm-settings'): void; (e: 'close'): void }>()
</script>

<style scoped>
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
    box-shadow: 0 0 6px var(--art-success);
  }
  .status-dot.offline {
    background: var(--art-gray-400);
  }
  .close-btn,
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
  .close-btn:hover,
  .settings-btn:hover {
    color: var(--text-primary);
    background: var(--art-hover-color);
  }
  .close-btn :deep(svg) {
    width: 18px;
    height: 18px;
  }
</style>

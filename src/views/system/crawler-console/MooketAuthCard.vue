<template>
  <div class="mk-auth cc-kit-card">
    <span
      class="cc-kit-dot"
      :class="authStatus.has_auth ? 'cc-kit-dot--ok' : 'cc-kit-dot--warn'"
      aria-hidden="true"
    />
    <span
      class="mk-auth__state"
      :class="authStatus.has_auth ? 'mk-auth__state--ok' : 'mk-auth__state--warn'"
    >
      {{ authStatus.has_auth ? '已登录' : '未登录' }}
    </span>
    <span v-if="authStatus.has_auth && authStatus.captured_at" class="mk-auth__time">
      · {{ authStatus.captured_at.slice(0, 16).replace('T', ' ') }}
    </span>
    <span class="mk-auth__spacer" />
    <button
      v-auth="'system:crawler-console:auth'"
      type="button"
      class="cc-kit-btn"
      @click="emit('open-login')"
    >
      授权登录
    </button>
    <ElPopconfirm
      v-if="authStatus.has_auth"
      title="确认清除牧集授权数据？清除后需重新扫码或短信登录"
      confirm-button-text="确认清除"
      cancel-button-text="取消"
      @confirm="emit('clear-auth')"
    >
      <template #reference>
        <button
          v-auth="'system:crawler-console:auth'"
          type="button"
          class="cc-kit-btn cc-kit-btn--stop"
          :disabled="clearing"
        >
          {{ clearing ? '清除中...' : '清除认证' }}
        </button>
      </template>
    </ElPopconfirm>
  </div>
</template>

<script setup lang="ts">
  /**
   * MooketAuthCard — 牧集授权卡片（SPEC §0.5.3 / UX-SPEC §1.8 牧集·授权）
   * 授权状态 + 授权入口 + 清除认证（二次确认）；清除后需重新扫码或短信登录。
   */
  import type { MooketAuthStatus } from '@/api/system/crawler-manage'

  defineProps<{
    authStatus: MooketAuthStatus
    clearing?: boolean
  }>()

  const emit = defineEmits<{
    (e: 'open-login'): void
    (e: 'clear-auth'): void
  }>()
</script>

<style scoped lang="scss">
  .mk-auth {
    display: flex;
    gap: 8px;
    align-items: center;
    min-height: 40px;
    padding: 4px 12px;
  }

  .mk-auth__state {
    font-size: 11px;
    font-weight: 600;

    &--ok {
      color: var(--cc-success);
    }

    &--warn {
      color: var(--cc-warn);
    }
  }

  .mk-auth__time {
    font-family: var(--cc-font-mono);
    font-size: 10px;
    color: var(--cc-ink-3);
  }

  .mk-auth__spacer {
    flex: 1;
  }
</style>

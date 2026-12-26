<template>
  <div class="mk-auth">
    <span
      class="mk-auth__dot"
      :class="authStatus.has_auth ? 'mk-auth__dot--ok' : 'mk-auth__dot--warn'"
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
      class="mk-auth__btn"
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
          class="mk-auth__btn mk-auth__btn--danger"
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
    min-height: 32px;
    padding: 4px 0;
    border-top: 1px solid var(--default-border);
  }

  .mk-auth__dot {
    flex-shrink: 0;
    width: 6px;
    height: 6px;
    border-radius: 0;
  }

  .mk-auth__dot--ok {
    background: var(--state-success);
  }

  .mk-auth__dot--warn {
    background: var(--state-warning);
  }

  .mk-auth__state {
    font-size: 12px;
    font-weight: 500;

    &--ok {
      color: var(--state-success);
    }

    &--warn {
      color: var(--state-warning);
    }
  }

  .mk-auth__time {
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .mk-auth__spacer {
    flex: 1;
  }

  .mk-auth__btn {
    padding: 4px 12px;
    font-size: 12px;
    color: var(--art-gray-700);
    cursor: pointer;
    background: transparent;
    border: 1px solid var(--default-border);
    border-radius: 0;

    &:hover:not(:disabled) {
      color: var(--art-gray-900);
      border-color: var(--art-gray-500);
    }

    &--danger {
      color: var(--state-error);

      &:hover:not(:disabled) {
        color: var(--state-error);
        border-color: var(--state-error);
      }
    }

    &:disabled {
      cursor: not-allowed;
      opacity: 0.5;
    }
  }

  .mk-auth__btn:focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  @media (prefers-reduced-motion: reduce) {
    .mk-auth * {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>

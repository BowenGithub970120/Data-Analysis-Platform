<template>
  <div class="art-page-loading-wrap">
    <slot />
    <Transition name="art-loading-fade">
      <div v-show="loading" class="art-page-loading-mask">
        <div class="art-page-loading-content">
          <div class="art-page-loading-spinner">
            <div class="art-page-loading-ring art-page-loading-ring-outer" />
            <div class="art-page-loading-ring art-page-loading-ring-inner" />
            <div class="art-page-loading-dot" />
          </div>
          <p class="art-page-loading-text">{{ text }}</p>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ArtPageLoading' })

  withDefaults(
    defineProps<{
      loading?: boolean
      text?: string
    }>(),
    {
      loading: false,
      text: '加载中...'
    }
  )
</script>

<style scoped lang="scss">
  .art-page-loading-wrap {
    position: relative;
    min-height: 120px;
  }

  .art-page-loading-mask {
    position: absolute;
    inset: 0;
    z-index: 10;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgba(255, 255, 255, 0.85);
    backdrop-filter: blur(4px);
    border-radius: 8px;
  }

  .art-page-loading-content {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 16px;
  }

  .art-page-loading-spinner {
    position: relative;
    width: 56px;
    height: 56px;
  }

  .art-page-loading-ring {
    position: absolute;
    inset: 0;
    border-radius: 50%;
    border: 3px solid transparent;
  }

  .art-page-loading-ring-outer {
    border-top-color: var(--el-color-primary);
    border-right-color: rgba(64, 158, 255, 0.25);
    animation: art-loading-spin 0.9s cubic-bezier(0.5, 0, 0.5, 1) infinite;
  }

  .art-page-loading-ring-inner {
    inset: 6px;
    border-bottom-color: var(--el-color-primary);
    border-left-color: rgba(64, 158, 255, 0.25);
    animation: art-loading-spin 0.9s cubic-bezier(0.5, 0, 0.5, 1) infinite reverse;
  }

  .art-page-loading-dot {
    position: absolute;
    top: 50%;
    left: 50%;
    width: 8px;
    height: 8px;
    margin: -4px 0 0 -4px;
    background: var(--el-color-primary);
    border-radius: 50%;
    animation: art-loading-pulse 0.9s ease-in-out infinite;
  }

  .art-page-loading-text {
    margin: 0;
    font-size: 14px;
    color: var(--el-text-color-secondary);
    letter-spacing: 0.05em;
  }

  @keyframes art-loading-spin {
    0% {
      transform: rotate(0deg);
    }
    100% {
      transform: rotate(360deg);
    }
  }

  @keyframes art-loading-pulse {
    0%,
    100% {
      opacity: 1;
      transform: scale(1);
    }
    50% {
      opacity: 0.5;
      transform: scale(0.85);
    }
  }

  .art-loading-fade-enter-active,
  .art-loading-fade-leave-active {
    transition: opacity 0.2s ease;
  }

  .art-loading-fade-enter-from,
  .art-loading-fade-leave-to {
    opacity: 0;
  }
</style>

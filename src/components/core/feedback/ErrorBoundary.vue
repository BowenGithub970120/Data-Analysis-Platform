<template>
  <div class="error-boundary-wrapper">
    <slot v-if="!error" />
    <div v-else class="error-boundary-fallback">
      <div class="error-boundary-content">
        <el-icon :size="48" color="var(--el-color-error)">
          <WarningFilled />
        </el-icon>
        <h3>{{ fallbackTitle }}</h3>
        <p class="error-message">{{ errorMessage }}</p>
        <el-button type="primary" @click="retry">刷新重试</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * ErrorBoundary — 组件级错误边界
   *
   * 使用 Vue 3 的 onErrorCaptured 钩子捕获子组件树中的错误，
   * 阻止错误向上冒泡导致整个页面白屏。
   *
   * 用法：用 <ErrorBoundary> 包裹可能出错的组件
   *
   * @example
   * <ErrorBoundary fallback-title="代码编辑器加载失败">
   *   <SomeRiskyComponent />
   * </ErrorBoundary>
   */
  import { ref, onErrorCaptured } from 'vue'
  import { WarningFilled } from '@element-plus/icons-vue'

  withDefaults(
    defineProps<{
      /** 降级时显示的标题，默认"组件加载异常" */
      fallbackTitle?: string
    }>(),
    {
      fallbackTitle: '组件加载异常'
    }
  )

  const error = ref<Error | null>(null)
  const errorMessage = ref('页面遇到了问题')

  onErrorCaptured((err: Error, _instance, info: string) => {
    error.value = err
    errorMessage.value = err.message || `未知错误（${info}）`
    console.error('[ErrorBoundary]', err, info)
    // 返回 false 阻止错误继续向上传播
    return false
  })

  function retry() {
    error.value = null
    errorMessage.value = '页面遇到了问题'
  }
</script>

<style scoped>
  .error-boundary-fallback {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    padding: 32px;
  }

  .error-boundary-content {
    display: flex;
    flex-direction: column;
    gap: 12px;
    align-items: center;
    text-align: center;
  }

  .error-boundary-content h3 {
    margin: 0;
    font-size: 16px;
    color: var(--el-text-color-primary);
  }

  .error-message {
    max-width: 400px;
    margin: 0;
    font-size: 14px;
    color: var(--el-text-color-secondary);
    word-break: break-word;
  }
</style>

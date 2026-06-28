<template>
  <div class="chart-error-boundary">
    <div v-if="hasError" class="chart-error-boundary__fallback">
      <ElEmpty :description="errorMessage">
        <ElButton type="primary" @click="handleRetry">重新加载</ElButton>
      </ElEmpty>
    </div>
    <template v-else>
      <slot />
    </template>
  </div>
</template>

<script setup lang="ts">
  import { ref } from 'vue'
  import { ElEmpty, ElButton } from 'element-plus'

  const hasError = ref(false)
  const errorMessage = ref('图表渲染失败')

  const emit = defineEmits<{
    (e: 'retry'): void
  }>()

  onErrorCaptured((error, _instance, info) => {
    console.warn('[ChartErrorBoundary] 捕获图表错误:', error, info)
    hasError.value = true
    errorMessage.value = error?.message?.slice(0, 120) || '图表渲染失败，请重试'
    // 阻止错误继续向上传播
    return false
  })

  const handleRetry = () => {
    hasError.value = false
    errorMessage.value = '图表渲染失败'
    emit('retry')
  }
</script>

<style scoped>
  .chart-error-boundary__fallback {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 100%;
    min-height: 320px;
    background: var(--el-fill-color-blank, var(--art-gray-100));
    border-radius: 8px;
  }
</style>

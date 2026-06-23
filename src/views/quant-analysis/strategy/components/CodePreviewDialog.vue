<template>
  <el-dialog
    v-model="visible"
    :title="title"
    width="70%"
    :close-on-click-modal="false"
    class="sr-code-preview-dialog"
    :z-index="3100"
  >
    <div class="sr-code-preview-content">
      <div v-if="loading" class="sr-code-preview-loading">
        <el-icon class="is-loading"><Loading /></el-icon>
        <span>加载中...</span>
      </div>
      <pre v-else class="sr-code-preview-pre"><code>{{ content }}</code></pre>
    </div>
    <template #footer>
      <div class="sr-code-preview-footer">
        <el-button @click="handleCopy">复制代码</el-button>
        <el-button type="primary" @click="visible = false">关闭</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  import { ref, watch } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { Loading } from '@element-plus/icons-vue'

  const props = defineProps<{
    modelValue: boolean
    title?: string
    content?: string
    loading?: boolean
  }>()

  const emit = defineEmits<{
    'update:modelValue': [value: boolean]
  }>()

  const visible = ref(props.modelValue)

  watch(
    () => props.modelValue,
    (val) => {
      visible.value = val
    }
  )

  watch(visible, (val) => {
    emit('update:modelValue', val)
  })

  function handleCopy(): void {
    if (props.content) {
      navigator.clipboard.writeText(props.content).then(() => {
        ElMessage.success('代码已复制到剪贴板')
      })
    }
  }
</script>

<style lang="scss" scoped>
  .sr-code-preview-content {
    background: #1e1e1e;
    border-radius: 8px;
    padding: 16px;
    max-height: 60vh;
    overflow: auto;
  }

  .sr-code-preview-loading {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    color: var(--el-text-color-placeholder, #888);
    padding: 40px;
  }

  .sr-code-preview-pre {
    margin: 0;
    font-family: var(--quant-font-mono);
    font-size: 13px;
    line-height: 1.6;
    color: #d4d4d4;
    white-space: pre-wrap;
    word-break: break-all;

    code {
      display: block;
    }
  }

  .sr-code-preview-footer {
    display: flex;
    justify-content: flex-end;
    gap: 12px;
  }
</style>

<style>
  .sr-code-preview-dialog .el-dialog__header {
    border-bottom: 1px solid var(--el-border-color);
    padding-bottom: 12px;
  }

  .sr-code-preview-dialog .el-dialog__body {
    padding: 0;
  }
</style>

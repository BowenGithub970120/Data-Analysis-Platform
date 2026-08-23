<!-- 代码预览面板 -->
<template>
  <div class="preview-panel">
    <!-- 操作栏 -->
    <div class="preview-actions">
      <ElButton type="primary" :loading="previewLoading" v-auth="'gen-codes:preview'" @click="handlePreview">
        <ArtSvgIcon icon="ri:eye-line" class="text-sm mr-1.5" />
        预览代码
      </ElButton>
      <ElButton
        type="success"
        :loading="buildLoading"
        :disabled="!previewFiles.length"
        v-auth="'gen-codes:generate'"
        @click="handleBuild"
      >
        <ArtSvgIcon icon="ri:rocket-line" class="text-sm mr-1.5" />
        {{ buildStatusText || '执行生成' }}
      </ElButton>
    </div>

    <!-- 预览内容 -->
    <div v-if="previewFiles.length" class="preview-content">
      <ElTabs v-model="activeTab" type="border-card" class="preview-tabs">
        <ElTabPane
          v-for="file in previewFiles"
          :key="file.path"
          :label="getFileName(file.path)"
          :name="file.path"
        >
          <div class="file-path-bar">
            <ArtSvgIcon icon="ri:file-code-line" class="text-sm mr-1.5" />
            <span>{{ file.path }}</span>
            <ElButton size="small" text class="ml-auto" @click="copyCode(file.content)">
              <ArtSvgIcon icon="ri:file-copy-line" class="text-sm mr-1" />
              复制
            </ElButton>
          </div>
          <div class="code-block">
            <pre><code>{{ file.content }}</code></pre>
          </div>
        </ElTabPane>
      </ElTabs>
    </div>

    <!-- 空状态 -->
    <div v-else class="preview-empty">
      <ArtSvgIcon
        icon="ri:code-s-slash-line"
        class="text-5xl"
        style="color: var(--el-text-color-placeholder)"
      />
      <p>点击"预览代码"按钮查看将要生成的文件</p>
    </div>
  </div>
</template>

<script setup lang="ts">
// 审计#9批次2: 类型错误已修复
  import { ElNotification } from '@/utils/element'
  import ArtSvgIcon from '@/components/core/base/art-svg-icon/index.vue'
  import { useClipboard } from '@vueuse/core'
  import {
    fetchGenCodesPreview,
    fetchGenCodesBuild,
    fetchGenCodesEdit,
    fetchGenCodesPublishFrontend,
    type GenCodeConfig
  } from '@/api/backend/develop/gen-codes'

  const props = defineProps<{ formData: Record<string, unknown> }>()
  const emit = defineEmits<{ (e: 'generated'): void }>()

  const previewLoading = ref(false)
  const buildLoading = ref(false)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const previewFiles = ref<any[]>([])
  const activeTab = ref('')

  const refresh = () => handlePreview()
  defineExpose({ refresh })

  const { copy } = useClipboard()

  const getFileName = (path: string) => path.split('/').pop() || path

  const copyCode = async (content: string) => {
    try {
      await copy(content)
      ElMessage.success('已复制到剪贴板')
    } catch (error: unknown) {
      console.error('[preview-panel->copyCode] error:', error)
      ElMessage.error('复制失败')
    }
  }

  const handlePreview = async () => {
    previewLoading.value = true
    try {
      const res = await fetchGenCodesPreview(props.formData as GenCodeConfig)
      previewFiles.value = res.files || []
      if (previewFiles.value.length) {
        activeTab.value = previewFiles.value[0].path
      }
    } catch (e) {
      console.error('预览失败:', e)
    } finally {
      previewLoading.value = false
    }
  }

  const buildStatusText = ref('')

  const handleBuild = async () => {
    buildLoading.value = true
    try {
      buildStatusText.value = '保存配置...'
      await fetchGenCodesEdit(props.formData as GenCodeConfig)

      buildStatusText.value = '生成后端代码...'
      await fetchGenCodesBuild(props.formData as GenCodeConfig).catch(() => {})

      buildStatusText.value = '发布前端文件...'
      try {
        await fetchGenCodesPublishFrontend()
      } catch (error: unknown) {
        console.error('[preview-panel->handleBuild] error:', error)
        /* ignore */
      }

      ElNotification({ title: '生成成功', message: '代码已生成', type: 'success', duration: 2000 })
      buildStatusText.value = ''
      emit('generated')
    } catch (e) {
      console.error('生成失败:', e)
      ElMessage.error('生成失败')
      buildStatusText.value = ''
    } finally {
      buildLoading.value = false
    }
  }
</script>

<style scoped>
  .preview-actions {
    display: flex;
    gap: 12px;
    margin-bottom: 16px;
  }

  .preview-tabs {
    border-radius: 8px;
    overflow: hidden;
  }

  .file-path-bar {
    display: flex;
    align-items: center;
    padding: 8px 14px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
    background: var(--el-fill-color-lighter);
    border-radius: 4px 4px 0 0;
    margin-bottom: 0;
  }

  .code-block {
    background: var(--art-gray-200);
    border-radius: 0 0 4px 4px;
    overflow: auto;
    max-height: 460px;
  }

  .code-block pre {
    margin: 0;
    padding: 16px 20px;
    font-size: 13px;
    line-height: 1.6;
    color: var(--art-gray-300);
    font-family: var(--font-mono);
    white-space: pre;
    tab-size: 4;
  }

  .preview-empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 80px 0;
    color: var(--el-text-color-placeholder);
  }

  .preview-empty p {
    margin-top: 16px;
    font-size: 14px;
  }
</style>

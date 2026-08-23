<template>
  <div class="code-preview">
    <!-- 工具栏 -->
    <div class="mb-4 flex justify-between items-center">
      <h3 class="text-lg font-medium">
        <Document class="w-5 h-5 inline mr-2 text-primary" />
        代码预览
        <el-tag class="ml-2" size="small">{{ templateType }}</el-tag>
      </h3>
      <el-button
        v-auth="'system:code-generator:generate'"
        type="primary"
        :loading="generating"
        @click="handleGenerate"
      >
        <Download class="w-4 h-4 mr-1" />
        生成代码
      </el-button>
    </div>

    <!-- 文件列表 -->
    <el-tabs v-if="Object.keys(previewFiles).length > 0" v-model="activeFile">
      <el-tab-pane
        v-for="(content, filename) in previewFiles"
        :key="filename"
        :label="filename"
        :name="filename"
      >
        <div class="code-block rounded-lg overflow-hidden">
          <div class="bg-code-bg px-4 py-2 text-xs text-gray-400 flex justify-between">
            <span>{{ filename }}</span>
            <button class="hover:text-white" @click="copyCode(content)">
              <CopyDocument class="w-4 h-4" />
            </button>
          </div>
          <pre
            class="bg-code-bg p-4 overflow-auto max-h-[500px] text-sm"
          ><code>{{ content }}</code></pre>
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 空状态 -->
    <el-empty v-else-if="!loading" description="点击「生成预览」查看代码">
      <el-button type="primary" :loading="loading" @click="handlePreview"> 生成预览 </el-button>
    </el-empty>

    <!-- 加载状态 -->
    <el-button
      v-if="Object.keys(previewFiles).length === 0 && !generating"
      type="primary"
      :loading="loading"
      class="mt-4"
      @click="handlePreview"
    >
      生成预览
    </el-button>

    <!-- 底部按钮 -->
    <div class="mt-4 flex justify-between">
      <el-button @click="$emit('back')">上一步</el-button>
      <el-button
        type="success"
        :disabled="Object.keys(previewFiles).length === 0"
        @click="$emit('next')"
      >
        完成
        <Check class="w-4 h-4 ml-1" />
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, onMounted } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { Document, Download, CopyDocument, Check } from '@element-plus/icons-vue'
  import { previewCode, buildCode } from '@/api/system/code-generator'

  defineOptions({ name: 'CodePreview' })

  const props = defineProps<{
    tableName: string
    templateType: 'fastapi' | 'vue'
  }>()

  defineEmits<{
    back: []
    next: []
  }>()

  // 状态
  const loading = ref(false)
  const generating = ref(false)
  const activeFile = ref('')
  const previewFiles = ref<Record<string, string>>({})

  // 生成预览
  async function handlePreview() {
    loading.value = true
    try {
      const res = await previewCode(props.tableName, props.templateType)
      if (res.code === 200 && res.data?.files) {
        previewFiles.value = res.data.files
        const filenames = Object.keys(res.data.files)
        if (filenames.length > 0) {
          activeFile.value = filenames[0]
        }
      }
    } catch (e) {
      console.error('生成预览失败:', e)
      ElMessage.error('生成预览失败')
    } finally {
      loading.value = false
    }
  }

  // 生成代码
  async function handleGenerate() {
    generating.value = true
    try {
      const res = await buildCode(props.tableName, props.templateType)
      if (res.code === 200 && res.data?.success) {
        ElMessage.success('代码生成成功')
        await handlePreview() // 刷新预览
      }
    } catch (e) {
      console.error('生成代码失败:', e)
      ElMessage.error('生成代码失败')
    } finally {
      generating.value = false
    }
  }

  // 复制代码
  async function copyCode(code: string) {
    try {
      await navigator.clipboard.writeText(code)
      ElMessage.success('已复制到剪贴板')
    } catch (error: unknown) {
      console.error('[CodePreview->copyCode] error:', error)
      ElMessage.error('复制失败')
    }
  }

  onMounted(() => {
    handlePreview()
  })
</script>

<style scoped>
  .code-block code {
    font-family: var(--font-mono);
    color: #d4d4d4;
    tab-size: 2;
    white-space: pre;
  }
</style>

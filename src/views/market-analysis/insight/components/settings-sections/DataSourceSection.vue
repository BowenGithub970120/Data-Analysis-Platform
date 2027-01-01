<template>
  <SectionShell title="数据源" badge="3 项" :active="active" @toggle="$emit('toggle')">
    <div class="drawer-guide">预测基于已导入的历史进口量表，更换数据源后需要重新训练。</div>
    <ElForm label-position="top" @submit.prevent>
      <ElFormItem label="当前数据源">
        <div class="drawer-help-text">{{ sourceSummary }}</div>
      </ElFormItem>
      <ElFormItem label="数据覆盖">
        <div class="drawer-help-text">{{ coverageSummary }}</div>
      </ElFormItem>
      <ElFormItem label="上传新数据">
        <div class="upload-row">
          <input
            ref="fileInputRef"
            type="file"
            accept=".xlsx,.xls"
            class="upload-input"
            @change="onFileChange"
          />
          <ElButton :loading="uploading" @click="pickFile">
            {{ uploading ? '上传中…' : '选择 xlsx 文件' }}
          </ElButton>
          <span v-if="uploadedFileName" class="upload-result"> 已上传 {{ uploadedFileName }} </span>
        </div>
        <div class="drawer-help-text"
          >上传成功后请点击页头「训练模型」重新训练，旧缓存不会被自动覆盖。</div
        >
      </ElFormItem>
    </ElForm>
  </SectionShell>
</template>

<script setup lang="ts">
  import { computed, ref } from 'vue'
  import { ElButton, ElForm, ElFormItem } from 'element-plus'
  import { ElMessage } from '@/utils/element'
  import { uploadMarketInsightSource } from '@/api/market/market-insight'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import SectionShell from './SectionShell.vue'

  defineProps<{ active: boolean }>()
  defineEmits<{ toggle: [] }>()

  const store = useMarketInsightStore()

  const fileInputRef = ref<HTMLInputElement>()
  const uploading = ref(false)
  const uploadedFileName = ref('')

  const sourceSummary = computed(() => {
    if (uploadedFileName.value) return uploadedFileName.value
    if (!store.summary) return '尚未生成训练结果，使用后端默认数据源'
    const used = store.summary.used_columns?.length ?? 0
    return `后端默认数据源 · 本次训练使用 ${used} 个指标列`
  })

  const coverageSummary = computed(() => {
    const latest = store.insightControls?.latest_actual_month || '—'
    const target = store.summary?.target_month || '—'
    return `历史数据截至 ${latest}，目标月份 ${target}`
  })

  const pickFile = () => fileInputRef.value?.click()

  const onFileChange = async (event: Event) => {
    const input = event.target as HTMLInputElement
    const file = input.files?.[0]
    if (!file) return
    uploading.value = true
    try {
      const result = await uploadMarketInsightSource(file)
      if (result.error) throw new Error(result.error)
      uploadedFileName.value = result.data?.uploaded_filename || file.name
      const tableCount = Object.keys(result.data?.tables || {}).length
      ElMessage.success(
        tableCount > 0
          ? `数据源已上传（${tableCount} 张表），请点击「训练模型」重新训练`
          : '数据源已上传，请点击「训练模型」重新训练'
      )
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '上传数据源失败')
    } finally {
      uploading.value = false
      input.value = ''
    }
  }
</script>

<style lang="scss" scoped>
  @use './shared';

  .upload-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }

  .upload-input {
    display: none;
  }

  .upload-result {
    font-size: 12px;
    color: var(--state-success);
  }
</style>

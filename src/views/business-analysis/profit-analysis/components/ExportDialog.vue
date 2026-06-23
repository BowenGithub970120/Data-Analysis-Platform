<!-- 导出数据对话框组件 -->
<template>
  <ElDialog v-model="dialogVisible" title="导出数据" width="500px">
    <ElForm label-width="100px">
      <ElFormItem label="导出格式">
        <ElRadioGroup v-model="exportFormat">
          <ElRadio value="excel">
            <ArtSvgIcon icon="ri:file-excel-2-line" class="mr-1" />
            Excel (.xlsx)
          </ElRadio>
          <ElRadio value="csv">
            <ArtSvgIcon icon="ri:file-text-line" class="mr-1" />
            CSV (.csv)
          </ElRadio>
        </ElRadioGroup>
      </ElFormItem>

      <ElFormItem label="数据范围">
        <ElRadioGroup v-model="exportRange">
          <ElRadio value="all">全部数据 (共 {{ tableDataCount }} 条)</ElRadio>
          <ElRadio value="current">当前筛选结果 (共 {{ filteredDataCount }} 条)</ElRadio>
        </ElRadioGroup>
      </ElFormItem>
    </ElForm>

    <template #footer>
      <ElButton @click="dialogVisible = false">取消</ElButton>
      <ElButton type="primary" @click="handleConfirm">
        <ArtSvgIcon icon="ri:download-line" class="mr-1" />
        确认导出
      </ElButton>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'

  /** 组件 props */
  const props = defineProps<{
    visible: boolean
    tableDataCount: number
    filteredDataCount: number
  }>()

  /** 组件 emits */
  const emit = defineEmits<{
    (e: 'update:visible', value: boolean): void
    (e: 'confirm', format: string, range: string): void
  }>()

  /** 导出格式：excel | csv */
  const exportFormat = ref<'excel' | 'csv'>('excel')

  /** 导出范围：all | current */
  const exportRange = ref<'all' | 'current'>('all')

  /** 双向绑定 visible */
  const dialogVisible = computed({
    get: () => props.visible,
    set: (val: boolean) => emit('update:visible', val)
  })

  /** 点击确认导出 */
  const handleConfirm = () => {
    emit('confirm', exportFormat.value, exportRange.value)
  }
</script>

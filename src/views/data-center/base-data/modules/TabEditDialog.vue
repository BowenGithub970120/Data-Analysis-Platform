<template>
  <ElDialog
    :model-value="visible"
    :title="title"
    width="700px"
    @update:model-value="$emit('update:visible', $event)"
    @close="handleClose"
  >
    <ElForm :model="formData" label-width="120px">
      <ElFormItem label="Tab 名称" required>
        <ElInput v-model="formData.label" placeholder="例如：银行费率" />
      </ElFormItem>
      <ElFormItem label="数据键名" required>
        <ElInput
          v-model="formData.name"
          placeholder="例如：bank_fees（英文，下划线分隔）"
          :disabled="isEditing"
        />
      </ElFormItem>
      <ElFormItem label="数据类型" required>
        <ElRadioGroup v-model="formData.dataType">
          <ElRadio value="list">列表（简单值）</ElRadio>
          <ElRadio value="dict">字典（键值对）</ElRadio>
        </ElRadioGroup>
      </ElFormItem>
      <ElFormItem label="列配置">
        <div class="columns-config">
          <div
            v-for="(col, index) in formData.columns"
            :key="col.prop ?? index"
            class="column-item"
          >
            <ElInput v-model="col.prop" placeholder="字段名" style="width: 100px" />
            <ElInput v-model="col.label" placeholder="显示名称" style="width: 100px" />
            <ElSelect v-model="col.type" placeholder="类型" style="width: 90px">
              <ElOption label="文本" value="text" />
              <ElOption label="数字" value="number" />
              <ElOption label="日期" value="date" />
              <ElOption label="时间" value="datetime" />
            </ElSelect>
            <ElInputNumber
              v-if="col.type === 'number'"
              v-model="col.precision"
              :min="0"
              :max="10"
              placeholder="小数位"
              style="width: 90px"
              size="small"
            />
            <ElSelect
              v-if="col.type === 'date' || col.type === 'datetime'"
              v-model="col.format"
              placeholder="格式"
              style="width: 130px"
              size="small"
            >
              <ElOption v-if="col.type === 'date'" label="YYYY-MM-DD" value="YYYY-MM-DD" />
              <ElOption v-if="col.type === 'date'" label="YYYY/MM/DD" value="YYYY/MM/DD" />
              <ElOption v-if="col.type === 'date'" label="DD/MM/YYYY" value="DD/MM/YYYY" />
              <ElOption
                v-if="col.type === 'datetime'"
                label="YYYY-MM-DD HH:mm:ss"
                value="YYYY-MM-DD HH:mm:ss"
              />
              <ElOption
                v-if="col.type === 'datetime'"
                label="YYYY-MM-DD HH:mm"
                value="YYYY-MM-DD HH:mm"
              />
            </ElSelect>
            <ElCheckbox v-model="col.editable" size="small">可编辑</ElCheckbox>
            <ElButton type="danger" size="small" text @click="removeColumn(index)">
              <ArtSvgIcon icon="ri:delete-bin-line" />
            </ElButton>
          </div>
          <ElButton type="primary" size="small" plain @click="addColumn">
            <ArtSvgIcon icon="ri:add-line" class="mr-1" />
            添加列
          </ElButton>
        </div>
      </ElFormItem>
    </ElForm>
    <template #footer>
      <ElButton @click="$emit('update:visible', false)">取消</ElButton>
      <ElButton type="primary" @click="handleConfirm">确定</ElButton>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import { ref, watch } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { getAccessToken } from '@/services/auth/auth-service'
  import { saveBaseData } from '@/api/other/data-center'
  import { API_PREFIX } from '@/config/app.config'

  defineOptions({ name: 'TabEditDialog' })

  import type { ColumnDef, TabConfig } from '../types'

  interface Props {
    visible: boolean
    title: string
    isEditing: boolean
    editingTab: TabConfig | null
  }

  const props = defineProps<Props>()
  const emit = defineEmits<{
    'update:visible': [value: boolean]
    success: [tab: Partial<TabConfig>]
  }>()

  async function getAuthToken(): Promise<string> {
    return (await getAccessToken()) ?? ''
  }

  async function authFetch(url: string, options: Record<string, unknown> = {}): Promise<Response> {
    const token = await getAuthToken()
    const headers: Record<string, string> = {
      ...(options.headers as Record<string, string>),
      ...(token ? { Authorization: `Bearer ${token}` } : {})
    }
    return fetch(url, { ...options, headers })
  }

  const defaultFormData: TabConfig = {
    name: '',
    label: '',
    dataType: 'dict',
    columns: [
      { prop: 'key', label: '键名', width: 200, editable: false, type: 'text' },
      {
        prop: 'value',
        label: '值',
        editable: true,
        type: 'text',
        precision: 2,
        format: 'YYYY-MM-DD'
      }
    ]
  }

  const formData = ref<TabConfig>({ ...defaultFormData })

  watch(
    () => props.editingTab,
    (tab) => {
      if (tab) {
        formData.value = JSON.parse(JSON.stringify(tab))
      } else {
        formData.value = {
          ...defaultFormData,
          columns: [
            { prop: 'key', label: '键名', width: 200, editable: false, type: 'text' },
            {
              prop: 'value',
              label: '值',
              editable: true,
              type: 'text',
              precision: 2,
              format: 'YYYY-MM-DD'
            }
          ]
        }
      }
    },
    { immediate: true }
  )

  const addColumn = () => {
    formData.value.columns.push({
      prop: '',
      label: '',
      type: 'text',
      editable: true,
      precision: 2,
      format: 'YYYY-MM-DD'
    })
  }

  const removeColumn = (index: number) => {
    formData.value.columns.splice(index, 1)
  }

  const handleConfirm = async () => {
    if (!formData.value.name || !formData.value.label) {
      ElMessage.warning('请填写 Tab 名称和数据键名')
      return
    }
    if (formData.value.columns.length === 0) {
      ElMessage.warning('请至少添加一列')
      return
    }
    try {
      const response = await authFetch(`${API_PREFIX.BASE_DATA}/create-tab`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          dataKey: formData.value.name,
          dataType: formData.value.dataType
        })
      })
      if (!response.ok) throw new Error('创建失败')
      emit('success', { ...formData.value })
      emit('update:visible', false)
      ElMessage.success(props.isEditing ? '更新成功' : '创建成功')
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : '操作失败'
      ElMessage.error(message)
    }
  }

  const handleClose = () => {
    formData.value = { ...defaultFormData }
  }
</script>

<style scoped lang="scss">
  .columns-config {
    width: 100%;

    .column-item {
      display: flex;
      gap: 10px;
      align-items: center;
      margin-bottom: 10px;
    }
  }
</style>

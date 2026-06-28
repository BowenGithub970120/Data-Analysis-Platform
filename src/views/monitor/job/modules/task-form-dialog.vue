<!-- 新建/编辑任务对话框 -->
<template>
  <ElDialog
    :model-value="visible"
    :title="editTask ? '编辑任务' : '新建任务'"
    width="560px"
    destroy-on-close
    @update:model-value="$emit('update:visible', $event)"
    @open="handleOpen"
  >
    <ElForm
      ref="formRef"
      :model="formData"
      :rules="rules"
      label-width="100px"
      label-position="right"
    >
      <ElFormItem label="任务名称" prop="name">
        <ElInput v-model="formData.name" placeholder="输入任务名称" maxlength="50" />
      </ElFormItem>
      <ElFormItem label="函数名" prop="func_name">
        <ElSelect
          v-model="formData.func_name"
          placeholder="选择任务函数"
          filterable
          style="width: 100%"
        >
          <ElOption
            v-for="fn in functions"
            :key="fn.name"
            :label="fn.description ? `${fn.name} (${fn.description})` : fn.name"
            :value="fn.name"
          />
        </ElSelect>
      </ElFormItem>
      <ElFormItem label="Cron 表达式" prop="cron_expression">
        <ElInput v-model="formData.cron_expression" placeholder="如: */5 * * * *">
          <template #append>
            <ElTooltip content="每分钟 | 每小时 | 每天 | 每月" placement="top">
              <ElButton
                :icon="showCronHelper ? 'ArrowUp' : 'ArrowDown'"
                @click="showCronHelper = !showCronHelper"
              />
            </ElTooltip>
          </template>
        </ElInput>
        <div v-if="showCronHelper" class="cron-helper mt-2">
          <ElSpace wrap :size="6">
            <ElTag
              v-for="preset in cronPresets"
              :key="preset.value"
              class="cron-preset"
              effect="plain"
              style="cursor: pointer"
              @click="formData.cron_expression = preset.value"
              >{{ preset.label }}</ElTag
            >
          </ElSpace>
        </div>
      </ElFormItem>
      <ElFormItem label="参数 (JSON)" prop="args">
        <ElInput
          v-model="formData.args"
          type="textarea"
          :rows="3"
          placeholder='可选，如: {"key": "value"}'
        />
      </ElFormItem>
      <ElFormItem label="任务描述" prop="description">
        <ElInput
          v-model="formData.description"
          type="textarea"
          :rows="2"
          placeholder="任务描述"
          maxlength="200"
          show-word-limit
        />
      </ElFormItem>
      <ElFormItem label="启用">
        <ElSwitch v-model="formData.enabled" />
      </ElFormItem>
    </ElForm>

    <template #footer>
      <ElButton @click="$emit('update:visible', false)">取消</ElButton>
      <ElButton type="primary" :loading="submitting" @click="handleSubmit">确定</ElButton>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import {
    ElDialog,
    ElForm,
    ElFormItem,
    ElInput,
    ElSelect,
    ElOption,
    ElButton,
    ElSwitch,
    ElTag,
    ElSpace,
    ElTooltip,
    type FormInstance,
    type FormRules
  } from 'element-plus'
  import type { ScheduledTask } from '@/api/system/scheduler'

  defineOptions({ name: 'TaskFormDialog' })

  const props = defineProps<{
    visible: boolean
    editTask: ScheduledTask | null
    functions: Array<{ name: string; module: string; description?: string }>
  }>()

  const emit = defineEmits<{
    (e: 'update:visible', val: boolean): void
    (e: 'submit', payload: Record<string, unknown>): void
  }>()

  const formRef = ref<FormInstance>()
  const submitting = ref(false)
  const showCronHelper = ref(false)

  const formData = ref({
    name: '',
    func_name: '',
    cron_expression: '',
    args: '',
    description: '',
    enabled: true
  })

  const rules: FormRules = {
    name: [{ required: true, message: '请输入任务名称', trigger: 'blur' }],
    func_name: [{ required: true, message: '请选择函数名', trigger: 'change' }],
    cron_expression: [{ required: true, message: '请输入 Cron 表达式', trigger: 'blur' }]
  }

  const cronPresets = [
    { label: '每分钟', value: '* * * * *' },
    { label: '每5分钟', value: '*/5 * * * *' },
    { label: '每10分钟', value: '*/10 * * * *' },
    { label: '每30分钟', value: '*/30 * * * *' },
    { label: '每小时', value: '0 * * * *' },
    { label: '每天0点', value: '0 0 * * *' },
    { label: '每天8点', value: '0 8 * * *' },
    { label: '每周一0点', value: '0 0 * * 1' },
    { label: '每月1日0点', value: '0 0 1 * *' }
  ]

  const handleOpen = () => {
    if (props.editTask) {
      formData.value = {
        name: props.editTask.name,
        func_name: props.editTask.func_name,
        cron_expression: props.editTask.cron_expression,
        args: props.editTask.args || '',
        description: props.editTask.description || '',
        enabled: props.editTask.enabled
      }
    } else {
      formData.value = {
        name: '',
        func_name: '',
        cron_expression: '',
        args: '',
        description: '',
        enabled: true
      }
    }
    showCronHelper.value = false
  }

  const handleSubmit = async () => {
    if (!formRef.value) return
    const valid = await formRef.value.validate().catch(() => false)
    if (!valid) return

    submitting.value = true
    try {
      const payload: Record<string, unknown> = {
        name: formData.value.name,
        func_name: formData.value.func_name,
        cron_expression: formData.value.cron_expression,
        enabled: formData.value.enabled
      }
      if (formData.value.args.trim()) {
        payload.args = formData.value.args.trim()
      }
      if (formData.value.description.trim()) {
        payload.description = formData.value.description.trim()
      }
      emit('submit', payload)
    } finally {
      submitting.value = false
    }
  }
</script>

<style scoped>
  .cron-helper {
    padding: 8px;
    background: var(--el-fill-color-lighter);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 6px;
  }

  .cron-preset:hover {
    opacity: 0.8;
  }
</style>

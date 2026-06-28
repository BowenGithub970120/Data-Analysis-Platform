<template>
  <ElDialog
    :model-value="visible"
    :title="title"
    width="500px"
    @update:model-value="$emit('update:visible', $event)"
  >
    <ElForm ref="formRef" :model="formData" :rules="rules" label-width="80px">
      <ElFormItem label="标签名称" prop="name">
        <ElInput
          v-model="formData.name"
          placeholder="请输入标签名称"
          maxlength="20"
          show-word-limit
        />
      </ElFormItem>
      <ElFormItem label="标签颜色" prop="color">
        <ElColorPicker v-model="formData.color" />
        <span class="color-preview" :style="{ backgroundColor: formData.color }">
          {{ formData.name || '预览' }}
        </span>
      </ElFormItem>
    </ElForm>
    <template #footer>
      <ElButton @click="$emit('update:visible', false)">取消</ElButton>
      <ElButton type="primary" :loading="submitting" @click="handleSubmit">确定</ElButton>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import { ref, watch } from 'vue'
  import { ElMessage, type FormInstance, type FormRules } from '@/utils/element'
  import { createTag, updateTag, type ArticleTag } from '@/api/beef/article-sqlite'

  defineOptions({ name: 'ArticleTagDialog' })

  interface Props {
    visible: boolean
    title: string
    editingTag: ArticleTag | null
  }

  const props = defineProps<Props>()
  const emit = defineEmits<{
    'update:visible': [value: boolean]
    success: []
  }>()

  const formRef = ref<FormInstance>()
  const submitting = ref(false)

  const defaultFormData = {
    name: '',
    color: '#409EFF'
  }

  const formData = ref({ ...defaultFormData })

  const rules: FormRules = {
    name: [
      { required: true, message: '请输入标签名称', trigger: 'blur' },
      { min: 1, max: 20, message: '长度在 1 到 20 个字符', trigger: 'blur' }
    ],
    color: [{ required: true, message: '请选择标签颜色', trigger: 'change' }]
  }

  watch(
    () => props.editingTag,
    (tag) => {
      if (tag) {
        formData.value = {
          name: tag.name,
          color: tag.color || '#409EFF'
        }
      } else {
        formData.value = { ...defaultFormData }
      }
    },
    { immediate: true }
  )

  const handleSubmit = async () => {
    if (!formRef.value) return
    await formRef.value.validate(async (valid) => {
      if (!valid) return
      submitting.value = true
      try {
        if (props.editingTag) {
          await updateTag(props.editingTag.id!, formData.value)
          ElMessage.success('更新成功')
        } else {
          await createTag(formData.value)
          ElMessage.success('创建成功')
        }
        emit('success')
        emit('update:visible', false)
      } catch (error) {
        console.error('提交失败:', error)
        ElMessage.error('操作失败')
      } finally {
        submitting.value = false
      }
    })
  }
</script>

<style scoped lang="scss">
  .color-preview {
    padding: 4px 12px;
    margin-left: 12px;
    font-size: 14px;
    color: white;
    border-radius: 4px;
  }
</style>

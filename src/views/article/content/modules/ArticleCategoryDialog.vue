<template>
  <ElDialog
    :model-value="visible"
    :title="title"
    width="500px"
    @update:model-value="$emit('update:visible', $event)"
  >
    <ElForm ref="formRef" :model="formData" :rules="rules" label-width="80px">
      <ElFormItem label="分类名称" prop="name">
        <ElInput
          v-model="formData.name"
          placeholder="请输入分类名称"
          maxlength="20"
          show-word-limit
        />
      </ElFormItem>
      <ElFormItem label="分类编码" prop="code">
        <ElInput
          v-model="formData.code"
          placeholder="请输入分类编码"
          maxlength="20"
          show-word-limit
        />
      </ElFormItem>
      <ElFormItem label="排序" prop="sort">
        <ElInputNumber v-model="formData.sort" :min="0" :max="999" controls-position="right" />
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
  import { createCategory, updateCategory, type ArticleCategory } from '@/api/beef/article-sqlite'

  defineOptions({ name: 'ArticleCategoryDialog' })

  interface Props {
    visible: boolean
    title: string
    editingCategory: ArticleCategory | null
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
    code: '',
    sort: 0
  }

  const formData = ref({ ...defaultFormData })

  const rules: FormRules = {
    name: [
      { required: true, message: '请输入分类名称', trigger: 'blur' },
      { min: 1, max: 20, message: '长度在 1 到 20 个字符', trigger: 'blur' }
    ],
    code: [
      { required: true, message: '请输入分类编码', trigger: 'blur' },
      { min: 1, max: 20, message: '长度在 1 到 20 个字符', trigger: 'blur' }
    ]
  }

  watch(
    () => props.editingCategory,
    (category) => {
      if (category) {
        formData.value = {
          name: category.name,
          code: category.code || '',
          sort: category.sort || 0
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
        if (props.editingCategory) {
          await updateCategory(props.editingCategory.id!, formData.value)
          ElMessage.success('更新成功')
        } else {
          await createCategory(formData.value)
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

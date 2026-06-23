<template>
  <div class="{{ module_name }}-edit-container">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>{{ isEdit ? '编辑' : '新增' }}{{ table_comment }}</span>
          <el-button @click="handleBack">返回</el-button>
        </div>
      </template>
      <el-form ref="formRef" :model="formData" :rules="rules" label-width="100px" style="max-width: 600px">
        <el-form-item label="名称" prop="name">
          <el-input v-model="formData.name" placeholder="请输入名称" />
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input v-model="formData.description" type="textarea" :rows="3" placeholder="请输入描述" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSubmit" :loading="submitting">保存</el-button>
          <el-button @click="handleBack">取消</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { get{{ class_name }}, save{{ class_name }} } from './api'
import type { {{ class_name }}SaveRequest } from './types'

const route = useRoute()
const router = useRouter()
const formRef = ref()
const submitting = ref(false)

const isEdit = computed(() => !!route.query.id)

const formData = reactive<{{ class_name }}SaveRequest>({
  id: '',
  name: '',
  description: '',
})

const rules = {
  name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
}

async function fetchData() {
  if (!route.query.id) return
  const res = await get{{ class_name }}(route.query.id as string)
  if (res.data?.data) {
    Object.assign(formData, res.data.data)
  }
}

async function handleSubmit() {
  await formRef.value?.validate()
  submitting.value = true
  try {
    await save{{ class_name }}(formData)
    handleBack()
  } finally {
    submitting.value = false
  }
}

function handleBack() {
  router.back()
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped>
.{{ module_name }}-edit-container {
  padding: 16px;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>

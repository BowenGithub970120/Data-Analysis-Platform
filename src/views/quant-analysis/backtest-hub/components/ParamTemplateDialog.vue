<script setup lang="ts">
  import { ref, watch } from 'vue'

  const props = defineProps<{
    modelValue: boolean
  }>()

  const emit = defineEmits<{
    (e: 'update:modelValue', value: boolean): void
    (e: 'confirm', name: string): void
  }>()

  const saveName = ref('')

  // 当对话框打开时，重置 saveName
  watch(
    () => props.modelValue,
    (val) => {
      if (val) saveName.value = ''
    }
  )

  const handleConfirm = () => {
    if (!saveName.value.trim()) return
    emit('confirm', saveName.value.trim())
  }
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    title="保存为参数模板"
    width="min(400px, calc(100vw - 32px))"
    append-to-body
    :close-on-click-modal="false"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <el-form>
      <el-form-item label="模板名称">
        <el-input v-model="saveName" placeholder="如: 沪深300日线回测" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" @click="handleConfirm"> 保存 </el-button>
    </template>
  </el-dialog>
</template>

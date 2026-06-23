<template>
  <el-dialog
    :model-value="modelValue"
    title="工作流校验结果"
    width="480px"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="validateResult">
      <el-alert
        v-if="validateResult.valid"
        title="校验通过"
        type="success"
        show-icon
        :closable="false"
        style="margin-bottom: 12px"
      />
      <el-alert
        v-else
        title="校验未通过"
        type="error"
        show-icon
        :closable="false"
        style="margin-bottom: 12px"
      />
      <div v-if="validateResult.errors.length">
        <h4 style="color: var(--el-color-danger); margin-bottom: 8px">错误</h4>
        <div
          v-for="(err, i) in validateResult.errors"
          :key="i"
          class="wf-validate-item wf-validate-item--error"
        >
          <i class="ri-close-circle-line"></i> {{ err }}
        </div>
      </div>
      <div v-if="validateResult.warnings.length" style="margin-top: 12px">
        <h4 style="color: var(--el-color-warning); margin-bottom: 8px">警告</h4>
        <div
          v-for="(warn, i) in validateResult.warnings"
          :key="i"
          class="wf-validate-item wf-validate-item--warn"
        >
          <i class="ri-alert-line"></i> {{ warn }}
        </div>
      </div>
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
  defineOptions({ name: 'WorkflowValidateDialog' })

  defineProps<{
    modelValue: boolean
    validateResult: { valid: boolean; errors: string[]; warnings: string[] } | null
  }>()

  const emit = defineEmits<{
    'update:modelValue': [value: boolean]
  }>()
</script>

<style lang="scss" scoped>
  .wf-validate-item {
    padding: 6px 10px;
    margin-bottom: 4px;
    border-radius: 4px;
    font-size: 13px;
    display: flex;
    align-items: center;
    gap: 6px;

    &--error {
      background: rgba(245, 108, 108, 0.08);
      color: var(--el-color-danger);
    }

    &--warn {
      background: rgba(230, 162, 60, 0.08);
      color: var(--el-color-warning);
    }
  }
</style>

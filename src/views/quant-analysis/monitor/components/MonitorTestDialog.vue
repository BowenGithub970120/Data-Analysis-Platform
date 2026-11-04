<template>
  <el-dialog
    :model-value="testDialogVisible"
    title="测试告警规则"
    width="min(420px, calc(100vw - 32px))"
    @update:model-value="$emit('update:testDialogVisible', $event)"
  >
    <div v-if="testingRule" class="mon-test-panel">
      <p
        >规则：<strong>{{ testingRule.name }}</strong></p
      >
      <p
        >条件：指标 <code>{{ testingRule.metric }}</code> {{ testingRule.operator }}
        {{ testingRule.threshold }}</p
      >
      <el-divider />
      <el-form label-width="80px">
        <el-form-item label="测试收件人">
          <el-input-number
            :model-value="testValue"
            :step="0.01"
            style="width: 100%"
            @update:model-value="$emit('update:testValue', $event as number)"
          />
        </el-form-item>
      </el-form>
      <div
        v-if="testResult !== null"
        class="mon-test-result"
        :class="testResult ? 'is-triggered' : 'is-normal'"
      >
        <i :class="testResult ? 'ri-alarm-warning-fill' : 'ri-checkbox-circle-fill'"></i>
        {{ testResult ? '告警会被触发' : '不会触发告警' }}
      </div>
    </div>
    <template #footer>
      <el-button @click="$emit('update:testDialogVisible', false)">关闭</el-button>
      <el-button type="warning" :loading="testingLoading" @click="$emit('run-test')">
        运行测试
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  interface Props {
    testDialogVisible: boolean
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    testingRule: any
    testValue: number
    testResult: boolean | null
    testingLoading: boolean
  }

  defineProps<Props>()

  defineEmits<{
    'update:testDialogVisible': [value: boolean]
    'update:testValue': [value: number]
    'run-test': []
  }>()
</script>

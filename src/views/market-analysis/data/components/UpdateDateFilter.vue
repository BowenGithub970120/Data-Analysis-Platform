<template>
  <ElRow :gutter="20" style="margin-top: 16px">
    <ElCol :xs="24" :sm="12" :lg="8">
      <ElFormItem label="更新时间">
        <ElDatePicker
          :model-value="modelValue"
          type="daterange"
          range-separator="至"
          start-placeholder="开始"
          end-placeholder="结束"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          style="width: 100%"
          @update:model-value="$emit('update:modelValue', $event)"
        />
      </ElFormItem>
    </ElCol>
  </ElRow>
</template>

<script setup lang="ts">
  defineProps<{ modelValue: [string, string] | null }>()
  defineEmits<{ 'update:modelValue': [v: [string, string] | null] }>()
</script>

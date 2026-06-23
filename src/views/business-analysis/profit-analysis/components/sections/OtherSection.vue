<template>
  <!-- eslint-disable vue/no-mutating-props -->
  <div class="form-section">
    <div class="section-title">
      <i class="ri-more-line"></i>
      <span>其他信息</span>
    </div>
    <ElRow :gutter="16">
      <ElCol :xs="24">
        <ElFormItem label="备注说明" prop="other.remarks">
          <ElInput
            v-model="form.other.remarks"
            type="textarea"
            :rows="3"
            placeholder="请输入备注"
          />
        </ElFormItem>
      </ElCol>
    </ElRow>
  </div>
</template>

<script setup lang="ts">
  import type { ProfitFormData } from '../../utils/types'

  defineProps<{
    form: ProfitFormData
  }>()
</script>

<style scoped lang="scss">
  @use '../../styles/common.scss' as *;
</style>

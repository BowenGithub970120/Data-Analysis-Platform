<template>
  <!-- eslint-disable vue/no-mutating-props -->
  <div class="form-section">
    <div class="section-title">
      <i class="ri-building-4-line"></i>
      <span>仓储成本</span>
    </div>
    <ElRow :gutter="16">
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem prop="goods.warehouseDate">
          <template #label>
            <span class="form-label">
              入库日期
              <ElTooltip content="用于计算仓储天数和货龄" placement="top">
                <i class="ri-information-line form-label__hint"></i>
              </ElTooltip>
            </span>
          </template>
          <ElDatePicker
            v-model="form.goods.warehouseDate"
            type="date"
            placeholder="选择日期"
            class="w-full"
            format="YYYY/MM/DD"
            @change="handleWarehouseDateChange"
          />
        </ElFormItem>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem prop="warehouse.paymentDate">
          <template #label>
            <span class="form-label">
              仓储费支付日期
              <ElTooltip content="默认为 min(今天, 结算日期)" placement="top">
                <i class="ri-information-line form-label__hint"></i>
              </ElTooltip>
            </span>
          </template>
          <ElDatePicker
            v-model="form.warehouse.paymentDate"
            type="date"
            placeholder="选择日期"
            class="w-full"
            format="YYYY/MM/DD"
          />
        </ElFormItem>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem label="仓储单价（元/吨/天）" prop="warehouse.unitPrice">
          <ElInputNumber
            v-model="form.warehouse.unitPrice"
            :precision="2"
            :controls="false"
            :min="0"
            class="w-full"
            placeholder="请输入"
          />
        </ElFormItem>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem label="出入库费（元/吨）" prop="warehouse.inOutFee">
          <ElInputNumber
            v-model="form.warehouse.inOutFee"
            :precision="2"
            :controls="false"
            :min="0"
            class="w-full"
            placeholder="请输入"
          />
        </ElFormItem>
      </ElCol>
    </ElRow>
  </div>
</template>

<script setup lang="ts">
  /* eslint-disable vue/no-mutating-props -- form sections use two-way binding via prop mutation */
  import { watch } from 'vue'
  import { calculateDefaultPaymentDate } from '../../utils/helpers'
  import type { ProfitFormData } from '../../utils/types'

  const props = defineProps<{
    form: ProfitFormData
  }>()

  // 当入库日期改变时，自动设置仓储费支付日期
  const handleWarehouseDateChange = (value: Date | string | null) => {
    if (value && !props.form.warehouse.paymentDate) {
      props.form.warehouse.paymentDate = calculateDefaultPaymentDate(
        props.form.settlement?.date ? new Date(props.form.settlement.date) : null
      )
    }
  }

  // 监听结算日期变化，自动更新仓储费支付日期
  watch(
    () => props.form.settlement?.date,
    (newDate) => {
      if (newDate && !props.form.warehouse.paymentDate) {
        props.form.warehouse.paymentDate = calculateDefaultPaymentDate(new Date(newDate))
      }
    }
  )
</script>

<style scoped lang="scss">
  @use '../../styles/common.scss' as *;

  .form-label {
    display: inline-flex;
    gap: 4px;
    align-items: center;

    &__hint {
      font-size: 14px;
      color: var(--art-gray-500);
      cursor: help;
      transition: color 0.15s ease;

      &:hover {
        color: var(--art-primary);
      }
    }
  }
</style>

<template>
  <!-- eslint-disable vue/no-mutating-props -->
  <div class="form-section">
    <div class="section-title">
      <i class="ri-file-list-3-line"></i>
      <span>税费信息</span>
    </div>

    <!-- 税率显示 -->
    <div v-if="matchedTaxRates" class="tax-rates-display">
      <ElAlert type="success" :closable="false">
        <template #title>
          <div class="tax-rates-info">
            <i class="ri-check-line"></i>
            <span>已匹配税率：</span>
            <strong>关税率 {{ (matchedTaxRates.tariff_rate * 100).toFixed(2) }}%</strong>
            <span class="separator">|</span>
            <strong>增值税率 {{ (matchedTaxRates.vat_rate * 100).toFixed(2) }}%</strong>
          </div>
        </template>
      </ElAlert>
    </div>

    <ElRow :gutter="16">
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem label="税款-支付日期" prop="tax.paymentDate">
          <ElDatePicker
            v-model="form.tax.paymentDate"
            type="date"
            placeholder="选择日期"
            class="w-full"
            format="YYYY/MM/DD"
          />
        </ElFormItem>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem label="印花税我司是否承担（采购）">
          <ElCheckbox v-model="form.tax.stampPurchasePaid">我司承担</ElCheckbox>
        </ElFormItem>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem label="印花税我司是否承担（销售）">
          <ElCheckbox v-model="form.tax.stampSalesPaid">我司承担</ElCheckbox>
        </ElFormItem>
      </ElCol>
    </ElRow>

    <ElRow :gutter="16">
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem>
          <template #label>
            <span class="form-label">
              清关费（元）
              <ElTooltip content="清关代理费、报关费等" placement="top">
                <i class="ri-information-line form-label__hint"></i>
              </ElTooltip>
            </span>
          </template>
          <ElInputNumber
            v-model="form.customs.clearanceFee"
            :precision="2"
            :controls="false"
            :min="0"
            class="w-full"
            placeholder="请输入清关费"
          />
        </ElFormItem>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem>
          <template #label>
            <span class="form-label">
              滞纳金（元）
              <ElTooltip content="税款延迟缴纳产生的滞纳金" placement="top">
                <i class="ri-information-line form-label__hint"></i>
              </ElTooltip>
            </span>
          </template>
          <ElInputNumber
            v-model="form.customs.lateFee"
            :precision="2"
            :controls="false"
            :min="0"
            class="w-full"
            placeholder="请输入滞纳金"
          />
        </ElFormItem>
      </ElCol>
    </ElRow>
  </div>
</template>

<script setup lang="ts">
  import { ref, watch } from 'vue'
  import { getTaxRates } from '../../utils/matchingData'
  import type { ProfitFormData, TaxRateInfo } from '../../utils/types'

  const props = defineProps<{
    form: ProfitFormData
  }>()

  const matchedTaxRates = ref<TaxRateInfo | null>(null)

  // 监听国别和品类变化，自动获取税率
  watch(
    [() => props.form.supplier?.country, () => props.form.goods?.category],
    async ([country, category]) => {
      if (country && category) {
        try {
          const rates = await getTaxRates(country, category)
          matchedTaxRates.value = rates
        } catch (error) {
          console.error('获取税率失败:', error)
          matchedTaxRates.value = null
        }
      } else {
        matchedTaxRates.value = null
      }
    },
    { immediate: true }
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

  .tax-rates-display {
    margin-bottom: 20px;

    .tax-rates-info {
      display: flex;
      gap: 12px;
      align-items: center;
      font-size: 14px;

      i {
        font-size: 18px;
        color: var(--el-color-success);
      }

      strong {
        font-weight: 600;
        color: var(--el-color-success);
      }

      .separator {
        color: var(--el-text-color-secondary);
      }
    }
  }

  .field-tip {
    margin-top: 4px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }
</style>

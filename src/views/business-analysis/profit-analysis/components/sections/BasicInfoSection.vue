<template>
  <!-- eslint-disable vue/no-mutating-props -->
  <div class="form-section">
    <div class="section-title">
      <i class="ri-information-line"></i>
      <span>基础信息</span>
    </div>
    <ElRow :gutter="16">
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem prop="goods.factoryNumber">
          <template #label>
            <span class="form-label">
              厂号
              <ElTooltip
                content="选项来源：综合价格 factory_code 列；无匹配项时可手动输入"
                placement="top"
              >
                <i class="ri-information-line form-label__hint"></i>
              </ElTooltip>
            </span>
          </template>
          <ElSelect
            v-model="form.goods.factoryNumber"
            placeholder="请选择或输入厂号"
            filterable
            allow-create
            default-first-option
            clearable
            class="w-full"
          >
            <ElOption v-for="fc in factoryCodes" :key="fc" :label="fc" :value="fc" />
          </ElSelect>
        </ElFormItem>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem prop="goods.category">
          <template #label>
            <span class="form-label">
              品类
              <ElTooltip
                content="与销售信息品类同源（综合价格 product_category），同时用于匹配关税与增值税率"
                placement="top"
              >
                <i class="ri-information-line form-label__hint"></i>
              </ElTooltip>
            </span>
          </template>
          <ElSelect
            v-model="form.goods.category"
            placeholder="请选择品类"
            filterable
            clearable
            class="w-full"
          >
            <ElOption v-for="cat in categories" :key="cat" :label="cat" :value="cat" />
          </ElSelect>
        </ElFormItem>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem label="来源国家" prop="supplier.country">
          <ElSelect
            v-model="form.supplier.country"
            placeholder="请选择国家"
            filterable
            clearable
            class="w-full"
            @change="handleCountryChange"
          >
            <ElOption
              v-for="country in countries"
              :key="country"
              :label="country"
              :value="country"
            />
          </ElSelect>
        </ElFormItem>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem label="预计到港日期" prop="goods.arrivalDate">
          <ElDatePicker
            v-model="form.goods.arrivalDate"
            type="date"
            placeholder="选择日期"
            class="w-full"
            format="YYYY/MM/DD"
            @change="handleArrivalDateChange"
          />
        </ElFormItem>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem label="合同重量（吨）" prop="purchase.contractWeight">
          <ElInputNumber
            v-model="form.purchase.contractWeight"
            :precision="3"
            :controls="false"
            :min="0"
            class="w-full"
            placeholder="请输入"
          />
        </ElFormItem>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem label="结算日期" prop="settlement.date">
          <ElDatePicker
            v-model="form.settlement.date"
            type="date"
            placeholder="选择日期"
            class="w-full"
            format="YYYY/MM/DD"
          />
        </ElFormItem>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem prop="settlement.fundAssessmentRate">
          <template #label>
            <span class="form-label">
              资金考核费率（年化%）
              <ElTooltip content="用于计算所有资金成本和收益" placement="top">
                <i class="ri-information-line form-label__hint"></i>
              </ElTooltip>
            </span>
          </template>
          <ElInputNumber
            v-model="form.settlement.fundAssessmentRate"
            :precision="2"
            :controls="false"
            :min="0"
            :max="100"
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
  import { getCountryPaymentDays } from '../../utils/matchingData'

  import type { ProfitFormData } from '../../utils/types'

  const props = defineProps<{
    form: ProfitFormData
    countries: string[]
    categories: string[]
    factoryCodes: string[]
  }>()

  // 计算税款支付日期：到港日期 + 国别默认付款天数
  const calculateTaxPaymentDate = async () => {
    if (!props.form.goods.arrivalDate || !props.form.supplier.country) {
      return
    }

    try {
      // 获取国别的默认付款天数
      const paymentDays = await getCountryPaymentDays(props.form.supplier.country)

      // 计算税款支付日期
      const arrivalDate = new Date(props.form.goods.arrivalDate)
      const taxPaymentDate = new Date(arrivalDate)
      taxPaymentDate.setDate(taxPaymentDate.getDate() + paymentDays)

      // 只在税款支付日期未设置时自动填充
      if (!props.form.tax.paymentDate) {
        props.form.tax.paymentDate = taxPaymentDate
      }
    } catch (error) {
      console.error('获取国别付款天数失败:', error)
    }
  }

  // 当来源国家改变时
  const handleCountryChange = () => {
    calculateTaxPaymentDate()
  }

  // 当到港日期改变时
  const handleArrivalDateChange = () => {
    calculateTaxPaymentDate()
  }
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

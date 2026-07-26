<template>
  <!-- eslint-disable vue/no-mutating-props -->
  <div class="form-section">
    <div class="section-title">
      <i class="ri-bank-card-line"></i>
      <span>采购成本</span>
      <button
        type="button"
        class="add-payment-button"
        title="点击新增付款环节（不限次数）"
        @click="addPayment"
      >
        <span class="plus-icon">+</span>
      </button>
    </div>

    <!-- 采购单价 -->
    <ElRow :gutter="16" style="margin-bottom: 16px">
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem label="采购单价（外币）" prop="purchase.unitPrice">
          <ElInputNumber
            v-model="form.purchase.unitPrice"
            :precision="2"
            :controls="false"
            :min="0"
            class="w-full"
            placeholder="请输入"
          />
        </ElFormItem>
      </ElCol>
    </ElRow>

    <!-- 付款信息 -->
    <div v-for="(payment, index) in payments" :key="index" class="payment-block">
      <div class="payment-header">
        <span class="payment-title">{{ getPaymentTitle(index) }}</span>
        <ElButton
          v-if="payments.length > 1"
          type="danger"
          size="small"
          text
          @click="removePayment(index)"
        >
          <i class="ri-delete-bin-line"></i> 删除
        </ElButton>
      </div>

      <ElRow :gutter="16">
        <ElCol :xs="24" :sm="12" :md="8">
          <ElFormItem :label="`时间`">
            <ElDatePicker
              v-model="payment.time"
              type="date"
              placeholder="选择日期"
              class="w-full"
              format="YYYY/MM/DD"
            />
          </ElFormItem>
        </ElCol>
        <ElCol :xs="24" :sm="12" :md="8">
          <ElFormItem :label="`比例（%）`">
            <ElInputNumber
              v-model="payment.ratio"
              :min="0"
              :max="100"
              :precision="2"
              :controls="false"
              class="w-full"
              placeholder="请输入"
            />
          </ElFormItem>
        </ElCol>
        <ElCol :xs="24" :sm="12" :md="8">
          <ElFormItem label="汇率">
            <ElInputNumber
              v-model="payment.exchangeRate"
              :precision="4"
              :controls="false"
              :min="0"
              class="w-full"
              placeholder="请输入"
            />
          </ElFormItem>
        </ElCol>
        <ElCol :xs="24" :sm="12" :md="8">
          <ElFormItem label="付款银行">
            <ElSelect
              v-model="payment.bank"
              placeholder="请选择银行"
              filterable
              clearable
              class="w-full"
            >
              <ElOption v-for="bank in banks" :key="bank" :label="bank" :value="bank" />
            </ElSelect>
          </ElFormItem>
        </ElCol>
        <ElCol :xs="24" :sm="12" :md="8">
          <ElFormItem label="使用优惠汇率">
            <ElCheckbox v-model="payment.useDiscountSpread">使用优惠汇率</ElCheckbox>
          </ElFormItem>
        </ElCol>
        <ElCol :xs="24" :sm="12" :md="8">
          <ElFormItem label="手续费是否支付">
            <ElCheckbox v-model="payment.handlingFeePaid">已支付手续费</ElCheckbox>
          </ElFormItem>
        </ElCol>
        <ElCol :xs="24" :sm="12" :md="8">
          <ElFormItem label="电报费是否支付">
            <ElCheckbox v-model="payment.telegramFeePaid">已支付电报费</ElCheckbox>
          </ElFormItem>
        </ElCol>
        <ElCol :xs="24" :sm="12" :md="8">
          <ElFormItem label="其他手续费">
            <ElInputNumber
              v-model="payment.otherFees"
              :precision="2"
              :controls="false"
              :min="0"
              class="w-full"
              placeholder="请输入"
            />
          </ElFormItem>
        </ElCol>
      </ElRow>

      <!-- 第一次付款特别提示 -->
      <ElAlert v-if="index === 0" type="info" :closable="false" class="first-payment-tip">
        <template #title>
          <i class="ri-information-line"></i>
          第一次付款的汇率将用于税款计算（关税和增值税）
        </template>
      </ElAlert>
    </div>

    <div v-if="remainingRatio !== 0" class="remaining-ratio-tip">
      <ElAlert
        :title="`剩余比例：${remainingRatio.toFixed(2)}%`"
        :type="remainingRatio > 0 ? 'warning' : 'error'"
        :closable="false"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { calculateDefaultRatio } from '../../utils/helpers'
  import type { PaymentInfo, ProfitFormData } from '../../utils/types'

  type RatioItem = {
    ratio?: number | null
    [key: string]: unknown
  }

  const props = defineProps<{
    form: ProfitFormData
    payments: PaymentInfo[]
    remainingRatio: number
    banks: string[]
  }>()

  const emit = defineEmits(['update:payments'])

  const getPaymentTitle = (index: number) => {
    return `第 ${index + 1} 次付款`
  }

  const addPayment = () => {
    // 不限制付款次数，使用公共工具函数计算默认比例
    const defaultRatio = calculateDefaultRatio(props.payments as unknown as RatioItem[], 'ratio')
    const newPayments = [
      ...props.payments,
      {
        time: null,
        ratio: defaultRatio,
        exchangeRate: 1, // 默认为1，表示不涉及货币换算
        bank: '',
        otherFees: null,
        useDiscountSpread: false,
        handlingFeePaid: true,
        telegramFeePaid: true
      }
    ]
    emit('update:payments', newPayments)
  }

  const removePayment = (index: number) => {
    if (props.payments.length > 1) {
      const newPayments = [...props.payments]
      newPayments.splice(index, 1)
      emit('update:payments', newPayments)
    }
  }
</script>

<style scoped lang="scss">
  @use '../../styles/common.scss' as *;

  .payment-block {
    padding: 16px;
    margin-bottom: 20px;
    background: var(--el-bg-color);
    border: 1px solid var(--el-border-color);
    border-radius: 6px;

    &:last-child {
      margin-bottom: 0;
    }
  }

  .payment-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 8px;
    margin-bottom: 12px;
    border-bottom: 1px dashed var(--el-border-color);

    .payment-title {
      font-weight: 600;
      color: var(--el-color-primary);
    }
  }

  .remaining-ratio-tip {
    margin-top: 16px;
  }

  .first-payment-tip {
    margin-top: 12px;

    :deep(.el-alert__title) {
      display: flex;
      gap: 6px;
      align-items: center;
      font-size: 13px;
    }
  }

  .field-tip {
    margin-top: 4px;
    font-size: 12px;
    font-weight: 500;
    color: var(--el-color-primary);
  }

  .add-payment-button {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    margin-left: auto;
    cursor: pointer;
    background: var(--el-color-primary);
    border: none;
    border-radius: 50%;
    box-shadow: 0 2px 8px var(--art-primary);
    transition: all 0.3s ease;

    &:hover {
      box-shadow: 0 4px 12px var(--art-primary);
      transform: scale(1.1);
    }

    &:active {
      transform: scale(0.95);
    }

    .plus-icon {
      font-size: 24px;
      font-weight: bold;
      line-height: 1;
      color: white;
    }
  }
</style>

<template>
  <!-- eslint-disable vue/no-mutating-props -->
  <div class="form-section">
    <div class="section-title">
      <i class="ri-money-cny-circle-line"></i>
      <span>销售信息</span>
    </div>

    <!-- 业务模式选择 -->
    <ElRow :gutter="16">
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem label="业务模式">
          <ElRadioGroup v-model="form.sales.businessMode">
            <ElRadio value="self">自营</ElRadio>
            <ElRadio value="agent">代理</ElRadio>
          </ElRadioGroup>
        </ElFormItem>
      </ElCol>

      <!-- 自营业务显示销售单价 -->
      <ElCol v-if="form.sales.businessMode === 'self'" :xs="24" :sm="12" :md="8">
        <ElFormItem label="销售单价（RMB/吨，含税）" prop="sales.unitPrice">
          <ElInputNumber
            v-model="form.sales.unitPrice"
            :precision="2"
            :controls="false"
            :min="0"
            class="w-full"
            placeholder="请输入"
          />
        </ElFormItem>
      </ElCol>

      <!-- 代理业务显示客户服务费率 -->
      <ElCol v-if="form.sales.businessMode === 'agent'" :xs="24" :sm="12" :md="8">
        <ElFormItem label="客户服务费率（年化%）" prop="sales.clientServiceFeeRate">
          <ElInputNumber
            v-model="form.sales.clientServiceFeeRate"
            :precision="2"
            :controls="false"
            :min="0"
            :max="100"
            class="w-full"
            placeholder="请输入"
          />
          <div class="field-tip"> 用于计算代理业务的服务费收益 </div>
        </ElFormItem>
      </ElCol>

      <!-- 品类选择 -->
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem label="品类">
          <ElSelect
            v-model="form.sales.category"
            placeholder="默认等于基础信息品类"
            filterable
            clearable
            class="w-full"
          >
            <ElOption v-for="cat in categories" :key="cat" :label="cat" :value="cat" />
          </ElSelect>
          <div class="field-tip"
            >当前：{{ form.sales.category || form.goods?.category || '未设置' }}</div
          >
        </ElFormItem>
      </ElCol>
    </ElRow>

    <!-- 代理业务：服务费计算配置 -->
    <div v-if="form.sales.businessMode === 'agent'" class="service-fee-config">
      <div class="config-header">
        <i class="ri-settings-3-line"></i>
        <span class="config-title">服务费计算配置</span>
        <ElTooltip content="选择哪些成本项计入服务费收益计算" placement="top">
          <i class="ri-question-line help-icon"></i>
        </ElTooltip>
      </div>
      <div class="config-content">
        <ElCheckboxGroup v-model="form.sales.serviceFeeIncludes">
          <ElCheckbox value="customsFees" label="海关费用（清关费+滞纳金）" />
          <ElCheckbox value="constructionTax" label="城建税" />
          <ElCheckbox value="warehouse" label="仓储费用" />
          <ElCheckbox value="bankFees" label="银行费用" />
          <ElCheckbox value="stampTax" label="印花税" />
        </ElCheckboxGroup>
        <div class="config-tip">
          <i class="ri-information-line"></i>
          <span
            >固定计入：货款、关税、进口增值税。以上为可选项，不勾选则需从服务费收益中扣除。</span
          >
        </div>
      </div>
    </div>

    <!-- 代理业务：向客户收取的费用 -->
    <div v-if="form.sales.businessMode === 'agent'" class="client-fees-config">
      <div class="config-header">
        <i class="ri-money-dollar-circle-line"></i>
        <span class="config-title">向客户收取的费用</span>
        <ElTooltip content="设置向客户收取的各项费用，差额计入收益" placement="top">
          <i class="ri-question-line help-icon"></i>
        </ElTooltip>
      </div>
      <div class="config-content">
        <ElRow :gutter="16">
          <ElCol :xs="24" :sm="12" :md="8">
            <ElFormItem label="其他费用（元）">
              <ElInputNumber
                v-model="form.sales.clientOtherFees"
                :precision="2"
                :controls="false"
                :min="0"
                class="w-full"
                placeholder="请输入"
              />
              <div class="field-tip"> 用于抵减银行费用和清关费用 </div>
            </ElFormItem>
          </ElCol>
          <ElCol :xs="24" :sm="12" :md="8">
            <ElFormItem label="仓储单价（元/吨/天）">
              <ElInputNumber
                v-model="form.sales.clientWarehouseUnitPrice"
                :precision="2"
                :controls="false"
                :min="0"
                class="w-full"
                :placeholder="`默认：${form.warehouse?.unitPrice || 0}`"
              />
              <div class="field-tip"> 默认等于仓储成本中的仓储单价 </div>
            </ElFormItem>
          </ElCol>
          <ElCol :xs="24" :sm="12" :md="8">
            <ElFormItem label="出入库费（元/吨）">
              <ElInputNumber
                v-model="form.sales.clientInOutFee"
                :precision="2"
                :controls="false"
                :min="0"
                class="w-full"
                :placeholder="`默认：${form.warehouse?.inOutFee || 0}`"
              />
              <div class="field-tip"> 默认等于仓储成本中的出入库费 </div>
            </ElFormItem>
          </ElCol>
        </ElRow>
      </div>
    </div>

    <!-- 收款信息 -->
    <div class="receipts-container">
      <div class="receipts-header">
        <span class="receipts-title">收款信息</span>
        <button
          type="button"
          class="add-receipt-button"
          title="点击新增收款环节（不限次数）"
          @click="addReceipt"
        >
          <span class="plus-icon">+</span>
        </button>
      </div>

      <div v-for="(receipt, index) in form.sales.receipts" :key="index" class="receipt-block">
        <div class="receipt-header">
          <span class="receipt-title">第 {{ index + 1 }} 次收款</span>
          <ElButton
            v-if="form.sales.receipts.length > 1"
            type="danger"
            size="small"
            text
            @click="removeReceipt(index)"
          >
            <i class="ri-delete-bin-line"></i> 删除
          </ElButton>
        </div>

        <ElRow :gutter="16">
          <ElCol :xs="24" :sm="12" :md="6">
            <ElFormItem label="收款比例（%）">
              <ElInputNumber
                v-model="receipt.depositRatio"
                :min="0"
                :precision="2"
                :controls="false"
                class="w-full"
                placeholder="请输入收款比例"
              />
            </ElFormItem>
          </ElCol>
          <ElCol :xs="24" :sm="12" :md="6">
            <ElFormItem label="收款汇率">
              <ElInputNumber
                v-model="receipt.depositExchangeRate"
                :precision="4"
                :controls="false"
                :min="0"
                class="w-full"
                placeholder="请输入汇率"
              />
            </ElFormItem>
          </ElCol>
          <ElCol :xs="24" :sm="12" :md="6">
            <ElFormItem label="收款日期">
              <ElDatePicker
                v-model="receipt.depositDate"
                type="date"
                placeholder="选择日期"
                class="w-full"
                format="YYYY/MM/DD"
              />
            </ElFormItem>
          </ElCol>
          <ElCol :xs="24" :sm="12" :md="6">
            <ElFormItem label="收款银行">
              <ElSelect
                v-model="receipt.depositBank"
                placeholder="请选择银行"
                filterable
                clearable
                class="w-full"
              >
                <ElOption v-for="bank in banks" :key="bank" :label="bank" :value="bank" />
              </ElSelect>
            </ElFormItem>
          </ElCol>
        </ElRow>
      </div>

      <!-- 收款比例提示（仅提示，不强制） -->
      <div v-if="remainingReceiptRatio !== 0" class="receipt-ratio-tip">
        <ElAlert
          :title="`提示：收款比例当前合计为 ${totalReceiptRatio.toFixed(2)}%，剩余 ${remainingReceiptRatio.toFixed(2)}%`"
          type="info"
          :closable="false"
        >
          <template #default> 收款比例不强制要求合计为100%，可根据实际业务情况填写 </template>
        </ElAlert>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  /* eslint-disable vue/no-mutating-props -- form sections use two-way binding via prop mutation */
  import { watch, computed } from 'vue'
  import { calculateDefaultRatio } from '../../utils/helpers'
  import type { PaymentInfo, ProfitFormData, ReceiptInfo } from '../../utils/types'

  type RatioItem = {
    depositRatio?: number | null
    [key: string]: unknown
  }

  const props = defineProps<{
    form: ProfitFormData
    categories: string[]
    banks: string[]
    firstPayment: PaymentInfo
  }>()

  // 计算收款比例总和
  const totalReceiptRatio = computed(() => {
    return props.form.sales.receipts.reduce((sum: number, receipt: ReceiptInfo) => {
      const ratio = receipt.depositRatio !== null ? receipt.depositRatio : 0
      return sum + ratio
    }, 0)
  })

  // 收款比例剩余
  const remainingReceiptRatio = computed(() => {
    return 100 - totalReceiptRatio.value
  })

  watch(
    () => props.form.goods?.category,
    (newVal) => {
      if (!props.form.sales.category) {
        props.form.sales.category = newVal
      }
    }
  )

  const addReceipt = () => {
    // 不限制收款次数，使用公共工具函数计算默认比例
    const defaultRatio = calculateDefaultRatio(
      props.form.sales.receipts as unknown as RatioItem[],
      'depositRatio'
    )
    props.form.sales.receipts.push({
      depositRatio: defaultRatio,
      depositExchangeRate: 1, // 默认为1，表示不涉及货币换算
      depositDate: null,
      depositBank: ''
    })
  }

  const removeReceipt = (index: number) => {
    if (props.form.sales.receipts.length > 1) {
      props.form.sales.receipts.splice(index, 1)
    }
  }
</script>

<style scoped lang="scss">
  @use '../../styles/common.scss' as *;

  .receipts-container {
    padding: 16px;
    margin-top: 20px;
    background: rgb(255 255 255 / 50%);
    border-radius: 6px;
  }

  .receipts-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 16px;

    .receipts-title {
      font-size: 15px;
      font-weight: 600;
      color: var(--el-color-primary);
    }
  }

  .receipt-block {
    padding: 12px;
    margin-bottom: 16px;
    background: var(--el-bg-color);
    border: 1px solid var(--el-border-color-light);
    border-radius: 6px;

    &:last-child {
      margin-bottom: 0;
    }
  }

  .receipt-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 8px;
    margin-bottom: 12px;
    border-bottom: 1px dashed var(--el-border-color-lighter);

    .receipt-title {
      font-size: 14px;
      font-weight: 600;
      color: var(--el-text-color-regular);
    }
  }

  .field-tip {
    margin-top: 4px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }

  .receipt-ratio-tip {
    margin-top: 16px;
  }

  .add-receipt-button {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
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

  .service-fee-config,
  .client-fees-config {
    padding: 16px;
    margin-top: 20px;
    background: linear-gradient(135deg, var(--art-gray-200) 0%, var(--art-hover-color) 100%);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 8px;

    .config-header {
      display: flex;
      gap: 8px;
      align-items: center;
      margin-bottom: 12px;

      i {
        font-size: 18px;
        color: var(--el-color-primary);
      }

      .config-title {
        font-size: 15px;
        font-weight: 600;
        color: var(--el-text-color-primary);
      }

      .help-icon {
        margin-left: auto;
        font-size: 16px;
        color: var(--el-text-color-secondary);
        cursor: help;
      }
    }

    .config-content {
      :deep(.el-checkbox-group) {
        display: flex;
        flex-wrap: wrap;
        gap: 16px;

        .el-checkbox {
          margin-right: 0;
        }
      }

      .config-tip {
        display: flex;
        gap: 6px;
        align-items: center;
        padding: 8px 12px;
        margin-top: 12px;
        font-size: 13px;
        color: var(--el-text-color-secondary);
        background: rgb(255 255 255 / 80%);
        border-radius: 4px;

        i {
          font-size: 16px;
          color: var(--el-color-info);
        }
      }
    }
  }

  .client-fees-config {
    background: linear-gradient(135deg, var(--art-gray-200) 0%, var(--art-hover-color) 100%);

    .config-header i {
      color: var(--el-color-primary);
    }
  }
</style>

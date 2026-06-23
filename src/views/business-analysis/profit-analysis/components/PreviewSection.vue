<!-- 预览与提交步骤组件 -->
<template>
  <!-- 加载匹配数据状态 -->
  <div v-if="loadingMatchedData" class="loading-matched-data">
    <ElSkeleton :rows="6" animated />
    <div class="loading-text">
      <i class="ri-loader-4-line rotating"></i>
      正在加载匹配数据，请稍候...
    </div>
  </div>

  <!-- 预览内容 -->
  <div v-else class="preview-section">
    <div class="preview-title">
      <i class="ri-eye-line"></i>
      <span>数据预览与校验</span>
    </div>

    <ElAlert
      v-if="validationErrors.length > 0"
      type="error"
      :closable="false"
      class="validation-alert"
    >
      <template #title>
        <div class="alert-title">请完善以下必填项：</div>
      </template>
      <ul class="error-list">
        <li v-for="(error, index) in validationErrors" :key="index">{{ error }}</li>
      </ul>
    </ElAlert>

    <!-- 录入字段 -->
    <div class="preview-section-title">
      <i class="ri-edit-line"></i>
      <span>录入字段</span>
    </div>
    <div class="preview-grid">
      <div class="preview-card">
        <div class="card-title">基础信息</div>
        <div class="card-content">
          <div class="info-row"
            ><span>厂号：</span><strong>{{ form.goods.factoryNumber || '-' }}</strong></div
          >
          <div class="info-row"
            ><span>品类：</span><strong>{{ form.goods.category || '-' }}</strong></div
          >
          <div class="info-row"
            ><span>来源国家：</span><strong>{{ form.supplier.country || '-' }}</strong></div
          >
          <div class="info-row"
            ><span>预计到港日期：</span
            ><strong>{{ formatDate(form.goods.arrivalDate) }}</strong></div
          >
          <div class="info-row"
            ><span>合同重量：</span
            ><strong>{{ form.purchase.contractWeight || '-' }} 吨</strong></div
          >
          <div class="info-row"
            ><span>入库日期：</span
            ><strong>{{ formatDate(form.goods.warehouseDate) }}</strong></div
          >
          <div class="info-row"
            ><span>结算日期：</span
            ><strong>{{ formatDate(form.settlement.date) }}</strong></div
          >
          <div class="info-row"
            ><span>资金考核费率：</span
            ><strong>{{ form.settlement.fundAssessmentRate || '-' }}%</strong></div
          >
          <div v-if="form.customs?.clearanceFee" class="info-row"
            ><span>清关费：</span><strong>{{ form.customs.clearanceFee }} 元</strong></div
          >
        </div>
      </div>

      <div class="preview-card">
        <div class="card-title">采购成本</div>
        <div class="card-content">
          <div class="info-row"
            ><span>采购单价：</span
            ><strong>{{ form.purchase.unitPrice || '-' }} 外币</strong></div
          >
          <div class="info-row"
            ><span>合同金额：</span
            ><strong>{{ calculateContractAmount() }} 外币</strong></div
          >
          <div class="info-row"
            ><span>付款环节：</span><strong>{{ form.payments.length }} 次</strong></div
          >
          <div class="info-row"
            ><span>付款比例：</span
            ><strong :class="{ 'text-danger': remainingRatio !== 0 }"
              >{{ 100 - remainingRatio }}%</strong
            ></div
          >
        </div>
      </div>

      <div class="preview-card">
        <div class="card-title">付款明细</div>
        <div class="card-content">
          <div v-for="(payment, index) in form.payments" :key="index" class="payment-item">
            <div class="payment-header">第 {{ index + 1 }} 次付款</div>
            <div class="info-row"
              ><span>时间：</span><strong>{{ formatDate(payment.time) }}</strong></div
            >
            <div class="info-row"
              ><span>比例：</span><strong>{{ payment.ratio || '-' }}%</strong></div
            >
            <div class="info-row"
              ><span>汇率：</span><strong>{{ payment.exchangeRate || '-' }}</strong></div
            >
            <div class="info-row"
              ><span>使用优惠汇率：</span
              ><strong>{{ payment.useDiscountSpread ? '是' : '否' }}</strong></div
            >
            <div class="info-row"
              ><span>银行：</span><strong>{{ payment.bank || '-' }}</strong></div
            >
            <div class="info-row"
              ><span>手续费是否支付：</span
              ><strong>{{ payment.handlingFeePaid === false ? '否' : '是' }}</strong></div
            >
            <div class="info-row"
              ><span>电报费是否支付：</span
              ><strong>{{ payment.telegramFeePaid === false ? '否' : '是' }}</strong></div
            >
            <div v-if="payment.otherFees" class="info-row"
              ><span>其他手续费：</span><strong>{{ payment.otherFees }} 元</strong></div
            >
          </div>
        </div>
      </div>

      <div class="preview-card">
        <div class="card-title">税款与仓储</div>
        <div class="card-content">
          <div class="info-row"
            ><span>税款支付日期：</span
            ><strong>{{ formatDate(form.tax.paymentDate) }}</strong></div
          >
          <div v-if="form.tax.stampPurchasePaid" class="info-row"
            ><span>印花税(采购)：</span
            ><strong class="text-success">将参与计算</strong></div
          >
          <div v-if="form.tax.stampSalesPaid" class="info-row"
            ><span>印花税(销售)：</span
            ><strong class="text-success">将参与计算</strong></div
          >
          <div class="info-row"
            ><span>仓储单价：</span
            ><strong>{{ form.warehouse.unitPrice || '-' }} 元/吨/天</strong></div
          >
          <div class="info-row"
            ><span>出入库费：</span
            ><strong>{{ form.warehouse.inOutFee || '-' }} 元/吨</strong></div
          >
        </div>
      </div>

      <div class="preview-card">
        <div class="card-title">销售信息</div>
        <div class="card-content">
          <div class="info-row"
            ><span>业务模式：</span
            ><strong>{{
              form.sales.businessMode === 'self' ? '自营' : '代理'
            }}</strong></div
          >
          <div v-if="form.sales.businessMode === 'self'" class="info-row"
            ><span>销售单价：</span
            ><strong>{{ form.sales.unitPrice || '-' }} RMB/吨</strong></div
          >
          <div class="info-row"
            ><span>销售品类：</span
            ><strong>{{ form.sales.category || form.goods.category || '-' }}</strong></div
          >
          <div class="info-row"
            ><span>收款环节：</span
            ><strong>{{ form.sales.receipts.length }} 次</strong></div
          >
          <div class="info-row">
            <span>收款比例合计：</span>
            <strong :class="{ 'text-warning': remainingReceiptRatio !== 0 }"
              >{{ 100 - remainingReceiptRatio }}%</strong
            >
          </div>
          <div v-if="remainingReceiptRatio !== 0" class="info-row">
            <span class="text-info">提示：</span>
            <span class="text-info">收款比例不强制要求100%</span>
          </div>
        </div>
      </div>

      <div class="preview-card">
        <div class="card-title">收款明细</div>
        <div class="card-content">
          <div
            v-for="(receipt, index) in form.sales.receipts"
            :key="index"
            class="payment-item"
          >
            <div class="payment-header">第 {{ index + 1 }} 次收款</div>
            <div class="info-row"
              ><span>比例：</span><strong>{{ receipt.depositRatio || '-' }}%</strong></div
            >
            <div class="info-row"
              ><span>汇率：</span
              ><strong>{{ receipt.depositExchangeRate || '-' }}</strong></div
            >
            <div class="info-row"
              ><span>日期：</span
              ><strong>{{ formatDate(receipt.depositDate) }}</strong></div
            >
            <div v-if="receipt.depositBank" class="info-row"
              ><span>银行：</span><strong>{{ receipt.depositBank }}</strong></div
            >
          </div>
        </div>
      </div>
    </div>

    <!-- 匹配字段 -->
    <div class="preview-section-title matched-section">
      <i class="ri-database-2-line"></i>
      <span>数据库匹配字段</span>
      <ElTag type="info" size="small">自动获取</ElTag>
    </div>
    <div class="preview-grid">
      <div class="preview-card matched-card">
        <div class="card-title">税率信息</div>
        <div class="card-content">
          <div class="info-row">
            <span>关税率：</span>
            <strong class="matched-value">{{
              matchedData.tariffRate
                ? (matchedData.tariffRate * 100).toFixed(2) + '%'
                : '加载中...'
            }}</strong>
          </div>
          <div class="info-row">
            <span>增值税率：</span>
            <strong class="matched-value">{{
              matchedData.vatRate
                ? (matchedData.vatRate * 100).toFixed(2) + '%'
                : '加载中...'
            }}</strong>
          </div>
          <div class="info-row">
            <span>匹配依据：</span>
            <span class="match-source"
              >{{ form.supplier.country }} + {{ form.goods.category }}</span
            >
          </div>
        </div>
      </div>

      <div class="preview-card matched-card">
        <div class="card-title">销售税率</div>
        <div class="card-content">
          <div class="info-row">
            <span>销售税率：</span>
            <strong class="matched-value">{{
              matchedData.salesVatRate
                ? (matchedData.salesVatRate * 100).toFixed(2) + '%'
                : '加载中...'
            }}</strong>
          </div>
          <div class="info-row">
            <span>匹配依据：</span>
            <span class="match-source">{{
              form.sales.category || form.goods.category
            }}</span>
          </div>
        </div>
      </div>

      <div class="preview-card matched-card">
        <div class="card-title">付款汇总</div>
        <div class="card-content">
          <div class="info-row">
            <span>付款金额（RMB）：</span>
            <strong class="matched-value">{{ calculateTotalPaymentAmount() }} 元</strong>
          </div>
          <div class="info-row">
            <span>资金考核费率（年化%）：</span>
            <strong class="matched-value"
              >{{ form.settlement.fundAssessmentRate || 0 }}%</strong
            >
          </div>
          <div class="info-row">
            <span>手续费合计：</span>
            <strong class="matched-value">{{ calculateTotalHandlingFee() }} 元</strong>
          </div>
          <div class="info-row">
            <span>电报费合计：</span>
            <strong class="matched-value">{{ calculateTotalTelegramFee() }} 元</strong>
          </div>
          <div class="info-row">
            <span>其他手续费合计：</span>
            <strong>{{ calculateTotalOtherFees() }} 元</strong>
          </div>
        </div>
      </div>
    </div>

    <ElAlert
      v-if="matchedDataError"
      type="warning"
      :closable="false"
      class="validation-alert"
      style="margin-top: 20px"
    >
      <template #title>
        <div class="alert-title">⚠️ 匹配数据获取异常</div>
      </template>
      <div>{{ matchedDataError }}</div>
      <div style="margin-top: 8px; font-size: 12px"
        >将使用默认值进行计算，可能影响结果准确性。</div
      >
    </ElAlert>
  </div>
</template>

<script setup lang="ts">
  import {
    previewContractAmount,
    previewPaymentAmount,
    previewBankHandlingFee
  } from '../utils/previewCalculations'
  import { formatAmount } from '../utils/helpers'
  import type { ProfitFormData, BankFeeInfo } from '../utils/types'

  /** 匹配数据类型 */
  interface MatchedData {
    tariffRate: number | null
    vatRate: number | null
    salesVatRate: number | null
    bankFees: BankFeeInfo[]
  }

  /** 组件 props */
  const props = defineProps<{
    form: ProfitFormData
    validationErrors: string[]
    loadingMatchedData: boolean
    matchedData: MatchedData
    matchedDataError: string
    remainingRatio: number
    remainingReceiptRatio: number
  }>()

  /** 格式化日期 */
  const formatDate = (d: Date | string | null): string => {
    if (!d) return '-'
    return new Date(d).toLocaleDateString('zh-CN')
  }

  /** 计算合同金额（外币） */
  const calculateContractAmount = (): string => previewContractAmount(props.form)

  /** 计算单次付款金额（RMB） */
  const calculatePaymentAmount = (index: number): string =>
    previewPaymentAmount(props.form, props.form.payments[index], props.matchedData.bankFees[index])

  /** 计算单次银行手续费 */
  const calculateBankFee = (index: number): string => {
    if (props.form.payments[index]?.handlingFeePaid === false) return formatAmount(0)
    const amt = parseFloat(calculatePaymentAmount(index).replace(/,/g, ''))
    return previewBankHandlingFee(amt, props.matchedData.bankFees[index])
  }

  /** 付款金额合计 */
  const calculateTotalPaymentAmount = (): string => {
    let t = 0
    for (let i = 0; i < props.form.payments.length; i++)
      t += parseFloat(calculatePaymentAmount(i).replace(/,/g, ''))
    return formatAmount(t)
  }

  /** 手续费合计 */
  const calculateTotalHandlingFee = (): string => {
    let t = 0
    for (let i = 0; i < props.form.payments.length; i++)
      t += parseFloat(calculateBankFee(i).replace(/,/g, ''))
    return formatAmount(t)
  }

  /** 电报费合计 */
  const calculateTotalTelegramFee = (): string => {
    let t = 0
    for (let i = 0; i < props.form.payments.length; i++) {
      if (props.form.payments[i]?.telegramFeePaid === false) continue
      t += props.matchedData.bankFees[i]?.电报费 || 0
    }
    return formatAmount(t)
  }

  /** 其他手续费合计 */
  const calculateTotalOtherFees = (): string => {
    let t = 0
    for (const p of props.form.payments) t += p.otherFees || 0
    return formatAmount(t)
  }
</script>

<style scoped lang="scss">
  .loading-matched-data {
    padding: 40px;
    text-align: center;
    background: var(--el-fill-color-light);
    border-radius: 12px;

    .loading-text {
      margin-top: 20px;
      color: var(--el-color-primary);
      font-size: 15px;
      font-weight: 500;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;

      i {
        font-size: 20px;
      }
    }
  }

  .rotating {
    animation: rotate 1s linear infinite;
  }

  @keyframes rotate {
    from {
      transform: rotate(0deg);
    }
    to {
      transform: rotate(360deg);
    }
  }

  .preview-section {
    padding: 24px;
    background: var(--el-fill-color-light);
    border-radius: 12px;
  }

  .preview-title {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 18px;
    font-weight: 600;
    color: var(--el-text-color-primary);
    margin-bottom: 20px;

    i {
      font-size: 24px;
      color: var(--el-color-primary);
    }
  }

  .preview-section-title {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 16px;
    font-weight: 600;
    color: var(--el-text-color-primary);
    margin: 24px 0 16px 0;
    padding-bottom: 8px;
    border-bottom: 2px solid var(--el-border-color);

    i {
      font-size: 20px;
      color: var(--el-color-primary);
    }

    &.matched-section {
      i {
        color: var(--el-color-success);
      }
    }
  }

  .validation-alert {
    margin-bottom: 20px;

    .alert-title {
      font-weight: 600;
      margin-bottom: 8px;
    }

    .error-list {
      margin: 0;
      padding-left: 20px;

      li {
        margin: 4px 0;
      }
    }
  }

  .preview-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    gap: 16px;
  }

  .preview-card {
    background: white;
    border-radius: 8px;
    padding: 20px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
    transition: all 0.3s ease;

    &:hover {
      box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12);
      transform: translateY(-2px);
    }

    &.matched-card {
      border-left: 4px solid var(--el-color-success);
      background: linear-gradient(135deg, var(--art-color) 0%, var(--art-gray-100) 100%);
    }

    .card-title {
      font-size: 16px;
      font-weight: 600;
      color: var(--el-color-primary);
      margin-bottom: 16px;
      padding-bottom: 12px;
      border-bottom: 2px solid var(--el-border-color);
    }

    .card-content {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    .info-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 14px;

      span {
        color: var(--el-text-color-secondary);
      }

      strong {
        color: var(--el-text-color-primary);
        font-weight: 600;

        &.matched-value {
          color: var(--el-color-success);
          font-weight: 700;
        }

        &.calculated-value {
          color: var(--el-color-warning);
          font-weight: 700;
        }
      }

      .match-source {
        color: var(--el-color-info);
        font-size: 12px;
        font-style: italic;
      }

      &.total-row {
        margin-top: 8px;
        padding-top: 8px;
        border-top: 1px dashed var(--el-border-color);
        font-weight: 600;

        span {
          color: var(--el-text-color-primary);
          font-weight: 600;
        }

        strong {
          font-size: 15px;
          color: var(--el-color-primary);
        }
      }
    }

    .payment-item {
      padding: 12px;
      background: var(--el-fill-color-lighter);
      border-radius: 6px;
      margin-bottom: 8px;

      &:last-child {
        margin-bottom: 0;
      }

      .payment-header {
        font-weight: 600;
        color: var(--el-color-primary);
        margin-bottom: 8px;
        padding-bottom: 6px;
        border-bottom: 1px dashed var(--el-border-color);
      }
    }
  }

  .text-danger {
    color: var(--el-color-danger) !important;
  }

  .text-warning {
    color: var(--el-color-warning) !important;
  }

  .text-info {
    color: var(--el-color-info) !important;
    font-size: 13px;
  }

  .text-success {
    color: var(--el-color-success) !important;
    font-weight: 600;
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .preview-grid {
      grid-template-columns: 1fr;
    }
  }
</style>

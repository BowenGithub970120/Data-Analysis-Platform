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
    <!-- 校验状态条：一行紧凑提示，替代整块告警卡片 -->
    <div class="status-bar" :class="validationErrors.length > 0 ? 'is-warn' : 'is-ok'">
      <div class="status-line">
        <i
          :class="validationErrors.length > 0 ? 'ri-error-warning-line' : 'ri-checkbox-circle-line'"
        ></i>
        <span>{{
          validationErrors.length > 0
            ? '待完善 ' + validationErrors.length + ' 项必填'
            : '全部必填项已完善'
        }}</span>
      </div>
      <ul v-if="validationErrors.length > 0" class="status-list">
        <li v-for="(error, index) in validationErrors" :key="index">{{ error }}</li>
      </ul>
    </div>

    <!-- 录入字段 -->
    <section class="preview-group">
      <div class="group-head">
        <span class="group-title"><i class="ri-edit-line"></i>录入字段</span>
        <span class="group-desc">核对各步骤已填写的数据</span>
      </div>
      <div class="preview-grid">
        <div class="preview-card">
          <div class="card-title"><i class="ri-information-line"></i>基础信息</div>
          <div class="info-row">
            <span class="info-label">厂号</span>
            <strong class="info-value">{{ form.goods.factoryNumber || '-' }}</strong>
          </div>
          <div class="info-row">
            <span class="info-label">品类</span>
            <strong class="info-value">{{ form.goods.category || '-' }}</strong>
          </div>
          <div class="info-row">
            <span class="info-label">来源国家</span>
            <strong class="info-value">{{ form.supplier.country || '-' }}</strong>
          </div>
          <div class="info-row">
            <span class="info-label">预计到港日期</span>
            <strong class="info-value">{{ formatDate(form.goods.arrivalDate) }}</strong>
          </div>
          <div class="info-row">
            <span class="info-label">合同重量</span>
            <strong class="info-value">{{ form.purchase.contractWeight || '-' }} 吨</strong>
          </div>
          <div class="info-row">
            <span class="info-label">入库日期</span>
            <strong class="info-value">{{ formatDate(form.goods.warehouseDate) }}</strong>
          </div>
          <div class="info-row">
            <span class="info-label">结算日期</span>
            <strong class="info-value">{{ formatDate(form.settlement.date) }}</strong>
          </div>
          <div class="info-row">
            <span class="info-label">资金考核费率</span>
            <strong class="info-value">{{ form.settlement.fundAssessmentRate || '-' }}%</strong>
          </div>
          <div v-if="form.customs?.clearanceFee" class="info-row">
            <span class="info-label">清关费</span>
            <strong class="info-value">{{ form.customs.clearanceFee }} 元</strong>
          </div>
        </div>

        <div class="preview-card">
          <div class="card-title"><i class="ri-shopping-cart-line"></i>采购成本</div>
          <div class="info-row">
            <span class="info-label">采购单价</span>
            <strong class="info-value">{{ form.purchase.unitPrice || '-' }} 外币</strong>
          </div>
          <div class="info-row">
            <span class="info-label">合同金额</span>
            <strong class="info-value">{{ calculateContractAmount() }} 外币</strong>
          </div>
          <div class="info-row">
            <span class="info-label">付款环节</span>
            <strong class="info-value">{{ form.payments.length }} 次</strong>
          </div>
          <div class="info-row">
            <span class="info-label">付款比例</span>
            <strong class="info-value" :class="{ 'text-danger': remainingRatio !== 0 }"
              >{{ 100 - remainingRatio }}%</strong
            >
          </div>
        </div>

        <div class="preview-card">
          <div class="card-title"><i class="ri-bank-card-line"></i>付款明细</div>
          <div v-for="(payment, index) in form.payments" :key="index" class="detail-group">
            <div class="detail-title">第 {{ index + 1 }} 次付款</div>
            <div class="info-row">
              <span class="info-label">时间</span>
              <strong class="info-value">{{ formatDate(payment.time) }}</strong>
            </div>
            <div class="info-row">
              <span class="info-label">比例</span>
              <strong class="info-value">{{ payment.ratio || '-' }}%</strong>
            </div>
            <div class="info-row">
              <span class="info-label">汇率</span>
              <strong class="info-value">{{ payment.exchangeRate || '-' }}</strong>
            </div>
            <div class="info-row">
              <span class="info-label">使用优惠汇率</span>
              <strong class="info-value">{{ payment.useDiscountSpread ? '是' : '否' }}</strong>
            </div>
            <div class="info-row">
              <span class="info-label">银行</span>
              <strong class="info-value">{{ payment.bank || '-' }}</strong>
            </div>
            <div class="info-row">
              <span class="info-label">手续费是否支付</span>
              <strong class="info-value">{{
                payment.handlingFeePaid === false ? '否' : '是'
              }}</strong>
            </div>
            <div class="info-row">
              <span class="info-label">电报费是否支付</span>
              <strong class="info-value">{{
                payment.telegramFeePaid === false ? '否' : '是'
              }}</strong>
            </div>
            <div v-if="payment.otherFees" class="info-row">
              <span class="info-label">其他手续费</span>
              <strong class="info-value">{{ payment.otherFees }} 元</strong>
            </div>
          </div>
        </div>

        <div class="preview-card">
          <div class="card-title"><i class="ri-percent-line"></i>税款与仓储</div>
          <div class="info-row">
            <span class="info-label">税款支付日期</span>
            <strong class="info-value">{{ formatDate(form.tax.paymentDate) }}</strong>
          </div>
          <div v-if="form.tax.stampPurchasePaid" class="info-row">
            <span class="info-label">印花税(采购)</span>
            <strong class="info-value text-success">将参与计算</strong>
          </div>
          <div v-if="form.tax.stampSalesPaid" class="info-row">
            <span class="info-label">印花税(销售)</span>
            <strong class="info-value text-success">将参与计算</strong>
          </div>
          <div class="info-row">
            <span class="info-label">仓储单价</span>
            <strong class="info-value">{{ form.warehouse.unitPrice || '-' }} 元/吨/天</strong>
          </div>
          <div class="info-row">
            <span class="info-label">出入库费</span>
            <strong class="info-value">{{ form.warehouse.inOutFee || '-' }} 元/吨</strong>
          </div>
        </div>

        <div class="preview-card">
          <div class="card-title"><i class="ri-store-2-line"></i>销售信息</div>
          <div class="info-row">
            <span class="info-label">业务模式</span>
            <strong class="info-value">{{
              form.sales.businessMode === 'self' ? '自营' : '代理'
            }}</strong>
          </div>
          <div v-if="form.sales.businessMode === 'self'" class="info-row">
            <span class="info-label">销售单价</span>
            <strong class="info-value">{{ form.sales.unitPrice || '-' }} RMB/吨</strong>
          </div>
          <div class="info-row">
            <span class="info-label">销售品类</span>
            <strong class="info-value">{{
              form.sales.category || form.goods.category || '-'
            }}</strong>
          </div>
          <div class="info-row">
            <span class="info-label">收款环节</span>
            <strong class="info-value">{{ form.sales.receipts.length }} 次</strong>
          </div>
          <div class="info-row">
            <span class="info-label">收款比例合计</span>
            <strong class="info-value" :class="{ 'text-warning': remainingReceiptRatio !== 0 }"
              >{{ 100 - remainingReceiptRatio }}%</strong
            >
          </div>
          <div v-if="remainingReceiptRatio !== 0" class="info-row">
            <span class="info-label">提示</span>
            <span class="info-value text-info">收款比例不强制要求100%</span>
          </div>
        </div>

        <div class="preview-card">
          <div class="card-title"><i class="ri-wallet-3-line"></i>收款明细</div>
          <div v-for="(receipt, index) in form.sales.receipts" :key="index" class="detail-group">
            <div class="detail-title">第 {{ index + 1 }} 次收款</div>
            <div class="info-row">
              <span class="info-label">比例</span>
              <strong class="info-value">{{ receipt.depositRatio || '-' }}%</strong>
            </div>
            <div class="info-row">
              <span class="info-label">汇率</span>
              <strong class="info-value">{{ receipt.depositExchangeRate || '-' }}</strong>
            </div>
            <div class="info-row">
              <span class="info-label">日期</span>
              <strong class="info-value">{{ formatDate(receipt.depositDate) }}</strong>
            </div>
            <div v-if="receipt.depositBank" class="info-row">
              <span class="info-label">银行</span>
              <strong class="info-value">{{ receipt.depositBank }}</strong>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 匹配字段 -->
    <section class="preview-group">
      <div class="group-head">
        <span class="group-title"><i class="ri-database-2-line"></i>数据库匹配字段</span>
        <span class="group-desc"
          >按国别、品类等条件自动匹配<ElTag type="info" size="small">自动获取</ElTag></span
        >
      </div>
      <div class="preview-grid">
        <div class="preview-card">
          <div class="card-title"><i class="ri-percent-line"></i>税率信息</div>
          <div class="info-row">
            <span class="info-label">关税率</span>
            <strong class="info-value">{{
              matchedData.tariffRate ? (matchedData.tariffRate * 100).toFixed(2) + '%' : '加载中...'
            }}</strong>
          </div>
          <div class="info-row">
            <span class="info-label">增值税率</span>
            <strong class="info-value">{{
              matchedData.vatRate ? (matchedData.vatRate * 100).toFixed(2) + '%' : '加载中...'
            }}</strong>
          </div>
          <div class="info-row">
            <span class="info-label">匹配依据</span>
            <span class="info-note">{{ form.supplier.country }} + {{ form.goods.category }}</span>
          </div>
        </div>

        <div class="preview-card">
          <div class="card-title"><i class="ri-percent-line"></i>销售税率</div>
          <div class="info-row">
            <span class="info-label">销售税率</span>
            <strong class="info-value">{{
              matchedData.salesVatRate
                ? (matchedData.salesVatRate * 100).toFixed(2) + '%'
                : '加载中...'
            }}</strong>
          </div>
          <div class="info-row">
            <span class="info-label">匹配依据</span>
            <span class="info-note">{{ form.sales.category || form.goods.category }}</span>
          </div>
        </div>

        <div class="preview-card">
          <div class="card-title"><i class="ri-calculator-line"></i>付款汇总</div>
          <div class="info-row">
            <span class="info-label">付款金额（RMB）</span>
            <strong class="info-value">{{ calculateTotalPaymentAmount() }} 元</strong>
          </div>
          <div class="info-row">
            <span class="info-label">资金考核费率（年化%）</span>
            <strong class="info-value">{{ form.settlement.fundAssessmentRate || 0 }}%</strong>
          </div>
          <div class="info-row">
            <span class="info-label">手续费合计</span>
            <strong class="info-value">{{ calculateTotalHandlingFee() }} 元</strong>
          </div>
          <div class="info-row">
            <span class="info-label">电报费合计</span>
            <strong class="info-value">{{ calculateTotalTelegramFee() }} 元</strong>
          </div>
          <div class="info-row">
            <span class="info-label">其他手续费合计</span>
            <strong class="info-value">{{ calculateTotalOtherFees() }} 元</strong>
          </div>
        </div>
      </div>
    </section>

    <!-- 匹配异常提示：与状态条同一套警告条样式 -->
    <div v-if="matchedDataError" class="status-bar is-warn">
      <div class="status-line">
        <i class="ri-error-warning-line"></i>
        <span>匹配数据获取异常</span>
      </div>
      <div class="status-desc">{{ matchedDataError }}</div>
      <div class="status-desc">将使用默认值进行计算，可能影响结果准确性。</div>
    </div>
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
    padding: 32px 24px;
    text-align: center;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;

    .loading-text {
      display: flex;
      gap: 6px;
      align-items: center;
      justify-content: center;
      margin-top: 16px;
      font-size: 12.5px;
      color: var(--art-gray-500);

      i {
        font-size: 14px;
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

  /* 预览区：只做纵向排布，视觉重量交给卡片本身 */
  .preview-section {
    display: flex;
    flex-direction: column;
    gap: 18px;
  }

  /* 状态条：一行紧凑提示，替代原来的大色块告警 */
  .status-bar {
    padding: 10px 14px;
    font-size: 13px;
    border: 1px solid var(--default-border);
    border-radius: 8px;

    &.is-ok {
      background: color-mix(in oklch, var(--state-success) 8%, transparent);
      border-color: color-mix(in oklch, var(--state-success) 22%, transparent);

      .status-line {
        color: var(--state-success);
      }
    }

    &.is-warn {
      background: color-mix(in oklch, var(--state-warning) 9%, transparent);
      border-color: color-mix(in oklch, var(--state-warning) 24%, transparent);

      .status-line {
        color: var(--state-warning);
      }
    }
  }

  .status-line {
    display: flex;
    gap: 6px;
    align-items: center;
    font-weight: 500;

    i {
      font-size: 14px;
    }
  }

  .status-list {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0 16px;
    padding-left: 22px;
    margin: 6px 0 0;
    font-size: 12px;
    line-height: 1.9;
    color: var(--state-warning);
  }

  .status-desc {
    margin-top: 4px;
    font-size: 12px;
    line-height: 1.7;
    color: var(--art-gray-600);
  }

  /* 分组标题行 */
  .group-head {
    display: flex;
    gap: 10px;
    align-items: baseline;
    justify-content: space-between;
    margin-bottom: 10px;
  }

  .group-title {
    display: flex;
    gap: 6px;
    align-items: center;
    font-size: 14px;
    font-weight: 600;
    color: var(--art-gray-900);

    i {
      font-size: 14px;
      color: var(--art-gray-400);
    }
  }

  .group-desc {
    display: flex;
    gap: 8px;
    align-items: center;
    font-size: 11.5px;
    color: var(--art-gray-500);
  }

  .preview-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
  }

  /* 卡片：沿用 .form-section 的白底 + 单层细边线语言，无阴影无侧色条 */
  .preview-card {
    padding: 14px 16px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
  }

  .card-title {
    display: flex;
    gap: 6px;
    align-items: center;
    padding-bottom: 8px;
    margin-bottom: 6px;
    font-size: 13px;
    font-weight: 600;
    color: var(--art-gray-900);
    border-bottom: 1px solid var(--default-border);

    i {
      font-size: 14px;
      color: var(--art-gray-400);
    }
  }

  /* 键值行：两端对齐，数字等宽右对齐，行间不加分隔线 */
  .info-row {
    display: flex;
    gap: 12px;
    align-items: baseline;
    justify-content: space-between;
    padding: 4px 0;
    font-size: 12.5px;
  }

  .info-label {
    flex: 0 0 auto;
    color: var(--art-gray-500);
  }

  .info-value {
    font-weight: 500;
    font-variant-numeric: tabular-nums;
    color: var(--art-gray-900);
    text-align: right;
    overflow-wrap: anywhere;
  }

  .info-note {
    font-size: 11.5px;
    color: var(--art-gray-500);
    text-align: right;
  }

  /* 明细：小号分组标题 + 上方虚线，替代原来的嵌套色块 */
  .detail-group + .detail-group {
    margin-top: 2px;
  }

  .detail-title {
    padding-top: 10px;
    margin-bottom: 2px;
    font-size: 12px;
    color: var(--art-gray-500);
    border-top: 1px dashed var(--default-border);
  }

  .text-danger {
    color: var(--state-error);
  }

  .text-warning {
    color: var(--state-warning);
  }

  .text-success {
    color: var(--state-success);
  }

  .text-info {
    font-size: 11.5px;
    color: var(--art-gray-500);
  }

  @media (width < 1200px) {
    .preview-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }

  @media (width < 768px) {
    .preview-grid,
    .status-list {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>

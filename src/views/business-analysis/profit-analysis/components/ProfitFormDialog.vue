<!-- 利润分析表单弹窗 - 优化版 -->
<template>
  <ElDialog
    v-model="visible"
    :title="dialogTitle"
    width="95%"
    :close-on-click-modal="false"
    class="profit-dialog"
    top="5vh"
    @close="handleClose"
  >
    <!-- 加载状态 -->
    <div v-if="loading" class="loading-container">
      <ElSkeleton :rows="8" animated />
      <div class="loading-text">正在加载基础数据...</div>
    </div>

    <!-- 表单内容 -->
    <div v-else>
      <!-- 进度指示器 -->
      <div class="progress-indicator">
        <div class="progress-steps">
          <div
            v-for="(step, index) in steps"
            :key="index"
            :class="['step-item', { active: currentStep >= index, completed: currentStep > index }]"
            @click="handleStepClick(index)"
          >
            <div class="step-number">{{ index + 1 }}</div>
            <div class="step-label">{{ step }}</div>
          </div>
        </div>
      </div>

      <ElForm ref="formRef" :model="form" :rules="rules" label-position="top" class="profit-form">
        <!-- 步骤1: 基础信息 -->
        <div v-show="currentStep === 0" class="form-step">
          <BasicInfoSection v-model:form="form" :countries="countries" :categories="categories" />
          <div class="step-actions">
            <ElButton type="primary" @click="nextStep">
              下一步：采购成本
              <i class="ri-arrow-right-line"></i>
            </ElButton>
          </div>
        </div>

        <!-- 步骤2: 采购成本 -->
        <div v-show="currentStep === 1" class="form-step">
          <PurchaseCostSection
            v-model:form="form"
            v-model:payments="form.payments"
            :remaining-ratio="remainingRatio"
            :banks="banks"
          />
          <div class="step-actions">
            <ElButton @click="prevStep">
              <i class="ri-arrow-left-line"></i>
              上一步
            </ElButton>
            <ElButton type="primary" @click="nextStep">
              下一步：税款与仓储
              <i class="ri-arrow-right-line"></i>
            </ElButton>
          </div>
        </div>

        <!-- 步骤3: 税款与仓储 -->
        <div v-show="currentStep === 2" class="form-step">
          <TaxSection v-model:form="form" />
          <WarehouseSection v-model:form="form" />
          <div class="step-actions">
            <ElButton @click="prevStep">
              <i class="ri-arrow-left-line"></i>
              上一步
            </ElButton>
            <ElButton type="primary" @click="nextStep">
              下一步：销售信息
              <i class="ri-arrow-right-line"></i>
            </ElButton>
          </div>
        </div>

        <!-- 步骤4: 销售信息 -->
        <div v-show="currentStep === 3" class="form-step">
          <SalesSection
            v-model:form="form"
            :categories="priceCategories"
            :factory-codes="priceFactoryCodes"
            :origins="priceOrigins"
            :product-names="priceProductNames"
            :banks="banks"
            :first-payment="form.payments[0]"
          />
          <OtherSection v-model:form="form" />
          <div class="step-actions">
            <ElButton @click="prevStep">
              <i class="ri-arrow-left-line"></i>
              上一步
            </ElButton>
            <ElButton type="primary" @click="nextStep">
              下一步：预览与提交
              <i class="ri-arrow-right-line"></i>
            </ElButton>
          </div>
        </div>

        <!-- 步骤5: 预览与提交 -->
        <div v-show="currentStep === 4" class="form-step">
          <PreviewSection
            :form="form"
            :validation-errors="validationErrors"
            :loading-matched-data="loadingMatchedData"
            :matched-data="matchedData"
            :matched-data-error="matchedDataError"
            :remaining-ratio="remainingRatio"
            :remaining-receipt-ratio="remainingReceiptRatio"
          />

          <div class="step-actions">
            <ElButton @click="prevStep">
              <i class="ri-arrow-left-line"></i>
              上一步
            </ElButton>
            <ElButton type="success" :loading="submitting" size="large" @click="handleSubmit">
              <i class="ri-calculator-line"></i>
              计算并提交
            </ElButton>
          </div>
        </div>
      </ElForm>
    </div>

    <template #footer>
      <div class="dialog-footer-info">
        <div class="footer-tips">
          <i class="ri-information-line"></i>
          <span>提示：所有带 <span class="required-mark">*</span> 的字段为必填项</span>
          <span class="separator">|</span>
          <span class="shortcut-tip"
            >快捷键：Ctrl+← 上一步，Ctrl+→ 下一步，Ctrl+S 保存草稿，Ctrl+Enter 提交</span
          >
        </div>
        <div class="footer-actions">
          <ElButton :loading="savingDraft" :disabled="submitting" @click="handleManualSaveDraft">
            <i class="ri-save-line"></i>
            保存草稿
          </ElButton>
          <ElButton :disabled="submitting" @click="handleCancel">取消</ElButton>
        </div>
      </div>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import { ref, reactive, computed, watch, onMounted, nextTick } from 'vue'
  import { ElMessage, ElMessageBox } from '@/utils/element'
  import BasicInfoSection from './sections/BasicInfoSection.vue'
  import PurchaseCostSection from './sections/PurchaseCostSection.vue'
  import TaxSection from './sections/TaxSection.vue'
  import WarehouseSection from './sections/WarehouseSection.vue'
  import SalesSection from './sections/SalesSection.vue'
  import OtherSection from './sections/OtherSection.vue'
  import PreviewSection from './PreviewSection.vue'
  import { performCalculations } from '../utils/calculations'
  import { calculateRemainingRatio } from '../utils/helpers'
  import {
    AUTO_SAVE_DELAY,
    DEFAULT_SETTLEMENT_DAYS,
    FULL_PERCENTAGE,
    SALES_PRICE_SOURCES
  } from '../utils/constants'
  import type { PaymentInfo, ProfitFormData, ReceiptInfo } from '../utils/types'
  import { createDefaultForm, formRules } from '../utils/profitFormDefaults'
  import { useUserStore } from '@/store/modules/user'
  import { fetchDraft, saveDraft, deleteDraft } from '@/api/business/profit-analysis'
  import { getMarketPriceDistinct } from '@/api/market/market-price'
  import { useProfitFormDraft } from '../composables/useProfitFormDraft'
  import { useProfitFormMatching } from '../composables/useProfitFormMatching'
  import { useProfitFormSettlement } from '../composables/useProfitFormSettlement'
  import { useProfitFormKeyboard } from '../composables/useProfitFormKeyboard'

  // --- Props / Emits ---
  const props = defineProps({
    visible: Boolean,
    formData: Object,
    isEdit: Boolean
  })
  const emit = defineEmits(['update:visible', 'submit', 'draft-deleted'])

  const visible = computed({
    get: () => props.visible,
    set: (v) => emit('update:visible', v)
  })

  //// --- 基础状态 ---
  const userStore = useUserStore()
  const formRef = ref()
  const submitting = ref(false)
  const loading = ref(true)
  const currentStep = ref(0)

  const countries = ref<string[]>([])
  const categories = ref<string[]>([])
  const products = ref<string[]>([])
  const banks = ref<string[]>([])
  const priceCategories = ref<string[]>([])
  const priceFactoryCodes = ref<string[]>([])
  const priceOrigins = ref<string[]>([])
  const priceProductNames = ref<string[]>([])

  const currentUser = computed(() => {
    const uid = userStore.info.userId
    const email = userStore.info.userEmail || userStore.info.email
    if (uid == null || !email) return { userId: null as null, userEmail: null as null }
    return { userId: uid, userEmail: email }
  })

  const steps = ['基础信息', '采购成本', '税款仓储', '销售信息', '预览提交']
  const dialogTitle = computed(() =>
    props.isEdit ? '编辑业务' : `新建业务 - ${steps[currentStep.value]}`
  )

  let form = reactive<ProfitFormData>(createDefaultForm())
  const rules = formRules

  // --- 计算属性 ---
  const remainingRatio = computed(() => calculateRemainingRatio(form.payments, 'ratio'))
  const remainingReceiptRatio = computed(() =>
    calculateRemainingRatio(form.sales.receipts, 'depositRatio')
  )

  const validationErrors = computed(() => {
    const errors: string[] = []
    if (!form.goods.factoryNumber) errors.push('请输入厂号')
    if (!form.goods.category) errors.push('请选择品类')
    if (!form.supplier.country) errors.push('请选择来源国家')
    if (!form.goods.arrivalDate) errors.push('请选择预计到港日期')
    if (!form.purchase.contractWeight) errors.push('请输入合同重量')
    if (!form.purchase.unitPrice) errors.push('请输入采购单价')
    if (!form.goods.warehouseDate) errors.push('请选择入库日期')
    if (!form.settlement.date) errors.push('请选择结算日期')
    if (!form.settlement.fundAssessmentRate) errors.push('请输入资金考核费率')
    if (form.sales.businessMode === 'agent' && !form.sales.clientServiceFeeRate)
      errors.push('代理模式下，请输入客户服务费率')
    if (form.sales.businessMode === 'self' && form.sales.unitPrice == null)
      errors.push('自营模式下，销售单价无法根据品类/厂号/产地/产品名称取到，请检查筛选条件或综合价格数据')
    if (remainingRatio.value !== 0)
      errors.push(`付款比例总和必须为100%（当前：${FULL_PERCENTAGE - remainingRatio.value}%）`)
    return errors
  })

  // --- Composables ---
  const { savingDraft, handleManualSaveDraft, loadDraftFromDb } = useProfitFormDraft(
    form,
    currentStep,
    () => visible.value,
    () => props.isEdit,
    () => currentUser.value,
    emit as (event: string, ...args: unknown[]) => void
  )

  const { loadingMatchedData, matchedDataError, matchedData, loadMatchedData } =
    useProfitFormMatching(form)

  const { calculateSettlementDate } = useProfitFormSettlement(form)

  // 键盘快捷键（传递步骤导航函数）
  function nextStep() {
    if (currentStep.value < steps.length - 1) {
      currentStep.value++
      if (currentStep.value === 4 && !loadingMatchedData.value) {
        loadingMatchedData.value = true
        loadMatchedData().finally(() => {
          loadingMatchedData.value = false
        })
      }
    }
  }

  function prevStep() {
    if (currentStep.value > 0) currentStep.value--
  }

  async function handleStepClick(index: number) {
    currentStep.value = index
    if (index === 4 && currentStep.value !== 4) {
      loadingMatchedData.value = true
      await loadMatchedData()
      loadingMatchedData.value = false
    }
  }

  useProfitFormKeyboard(
    () => visible.value,
    () => currentStep.value,
    steps.length,
    nextStep,
    prevStep,
    handleSubmit,
    handleCancel,
    () => currentUser.value,
    handleManualSaveDraft
  )

  // --- 初始化 ---
  onMounted(async () => {
    loading.value = true
    try {
      const m = await import('../utils/matchingData')
      const [c, cat, p, b] = await Promise.all([
        m.loadCountries(),
        m.loadCategories(),
        m.loadProducts(),
        m.loadBankFees()
      ])
      countries.value = c
      categories.value = cat
      products.value = p
      banks.value = b
      // 拉取全部 distinct 品类/厂号/产地/产品名称 给下拉选项使用（不受 pageSize 限制）
      try {
        await loadCascadeOptions()
      } catch (e) {
        console.error('加载综合价格筛选维度失败:', e)
      }
      ElMessage.success('基础数据加载成功')
    } catch (error) {
      console.error('加载基础数据失败:', error)
      ElMessage.error('加载基础数据失败，请检查后端服务')
    } finally {
      loading.value = false
    }
  })

  // 拉取级联筛选项（按当前已选上游条件收窄；无参时返回全局去重）
  async function loadCascadeOptions() {
    try {
      const distinct = await getMarketPriceDistinct({
        productCategory: form.sales.category || undefined,
        origin: form.sales.origin || undefined,
        factoryCode: form.sales.factoryCode || undefined,
        productName: form.sales.productName || undefined,
        dataSource: SALES_PRICE_SOURCES
      })
      priceCategories.value = (distinct.product_category || []).sort()
      priceOrigins.value = (distinct.origin || []).sort()
      priceFactoryCodes.value = (distinct.factory_code || []).sort()
      priceProductNames.value = (distinct.product_name || []).sort()
    } catch (e) {
      console.error('加载级联筛选项失败:', e)
    }
  }

  // 上游条件变化刷新选项列表（清空下游选择由 SalesSection 的 @change handler 负责）
  watch(
    () => [form.sales.category, form.sales.origin, form.sales.factoryCode],
    () => {
      void loadCascadeOptions()
    }
  )

  // 回填表单数据（编辑模式）
  function fillFormData(newVal: { _formData?: Partial<ProfitFormData> } | null | undefined) {
    if (!newVal?._formData) return
    const d = newVal._formData
    if (d.goods)
      Object.assign(form.goods, {
        factoryNumber: d.goods.factoryNumber ?? '',
        category: d.goods.category ?? '',
        warehouseDate: d.goods.warehouseDate ?? null,
        arrivalDate: d.goods.arrivalDate ?? null
      })
    if (d.supplier) form.supplier.country = d.supplier.country ?? ''
    if (d.customs) {
      form.customs.clearanceFee = d.customs.clearanceFee ?? null
      form.customs.lateFee = d.customs.lateFee ?? null
    }
    if (d.purchase) {
      form.purchase.contractWeight = d.purchase.contractWeight ?? null
      form.purchase.unitPrice = d.purchase.unitPrice ?? null
    }
    if (d.payments?.length)
      form.payments = d.payments.map((p: Partial<PaymentInfo>) => ({
        time: p.time ?? null,
        ratio: p.ratio ?? null,
        exchangeRate: p.exchangeRate ?? 1,
        bank: p.bank ?? '',
        otherFees: p.otherFees ?? null,
        useDiscountSpread: p.useDiscountSpread ?? false,
        handlingFeePaid: p.handlingFeePaid ?? true,
        telegramFeePaid: p.telegramFeePaid ?? true
      }))
    if (d.tax) {
      form.tax.paymentDate = d.tax.paymentDate ?? null
      form.tax.stampPurchasePaid = d.tax.stampPurchasePaid ?? false
      form.tax.stampSalesPaid = d.tax.stampSalesPaid ?? false
    }
    if (d.warehouse) {
      form.warehouse.unitPrice = d.warehouse.unitPrice ?? null
      form.warehouse.inOutFee = d.warehouse.inOutFee ?? null
      form.warehouse.paymentDate = d.warehouse.paymentDate ?? null
    }
    if (d.settlement) {
      form.settlement.date = d.settlement.date ?? null
      form.settlement.serviceFeeRate = d.settlement.serviceFeeRate ?? null
      form.settlement.fundAssessmentRate = d.settlement.fundAssessmentRate ?? null
    }
    if (d.sales) {
      Object.assign(form.sales, {
        businessMode: d.sales.businessMode ?? 'self',
        unitPrice: d.sales.unitPrice ?? null,
        category: d.sales.category ?? '',
        origin: d.sales.origin ?? '',
        factoryCode: d.sales.factoryCode ?? '',
        productName: d.sales.productName ?? '',
        customerName: d.sales.customerName ?? '',
        clientServiceFeeRate: d.sales.clientServiceFeeRate ?? null,
        serviceFeeIncludes: d.sales.serviceFeeIncludes ?? [
          'customsFees',
          'constructionTax',
          'warehouse',
          'bankFees',
          'stampTax'
        ],
        clientOtherFees: d.sales.clientOtherFees ?? null,
        clientWarehouseUnitPrice: d.sales.clientWarehouseUnitPrice ?? null,
        clientInOutFee: d.sales.clientInOutFee ?? null,
        receipts:
          d.sales.receipts?.map((r: Partial<ReceiptInfo>) => ({
            depositRatio: r.depositRatio ?? null,
            depositExchangeRate: r.depositExchangeRate ?? 1,
            depositDate: r.depositDate ?? null,
            depositBank: r.depositBank ?? ''
          })) ?? form.sales.receipts
      })
    }
    if (d.other) form.other.remarks = d.other.remarks ?? ''
  }

  watch(
    () => props.visible,
    (v) => {
      if (v && props.isEdit) fillFormData(props.formData)
      else if (v && !props.isEdit) {
        currentStep.value = 0
        Object.assign(form, createDefaultForm())
      }
    }
  )

  // --- 提交 / 取消 ---
  async function handleSubmit() {
    if (validationErrors.value.length > 0) {
      ElMessage.error('请完善必填项')
      return
    }
    submitting.value = true
    try {
      ElMessage.info('正在计算，请稍候...')
      const calculatedData = await performCalculations(form)
      emit('submit', { id: props.formData?.id || Date.now(), ...calculatedData, _formData: form })
      ElMessage.success('计算完成！')
      if (currentUser.value.userId) await deleteDraft(String(currentUser.value.userId))
      visible.value = false
    } catch (error) {
      console.error(error)
      ElMessage.error('计算过程出现错误，请检查输入数据')
    } finally {
      submitting.value = false
    }
  }

  function handleCancel() {
    if (currentStep.value > 0 || Object.values(form.goods).some((v) => !!v)) {
      ElMessageBox.confirm('是否放弃当前已录入内容，关闭表单？', '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })
        .then(() => {
          visible.value = false
          currentStep.value = 0
        })
        .catch(() => {})
    } else {
      visible.value = false
    }
  }

  function handleClose() {
    formRef.value?.resetFields()
    currentStep.value = 0
  }
</script>

<style scoped lang="scss">
  .profit-dialog {
    :deep(.el-dialog__body) {
      padding: 20px 24px;
    }
  }

  .loading-container {
    padding: 40px;
    text-align: center;

    .loading-text {
      margin-top: 20px;
      font-size: 14px;
      color: var(--el-text-color-secondary);
    }
  }

  .progress-indicator {
    padding: 20px;
    margin-bottom: 30px;
    background: var(--el-bg-color);
    border: 1px solid var(--el-border-color);
    border-radius: 12px;
    box-shadow: var(--shadow-sm);
  }

  .progress-steps {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: space-between;

    &::before {
      position: absolute;
      top: 20px;
      right: 40px;
      left: 40px;
      z-index: 0;
      height: 2px;
      content: '';
      background: var(--el-border-color);
    }
  }

  .step-item {
    position: relative;
    z-index: 1;
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: 8px;
    align-items: center;
    cursor: pointer;
    transition: all 0.3s ease;

    &:hover {
      transform: translateY(-2px);
    }

    .step-number {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 40px;
      height: 40px;
      font-size: 16px;
      font-weight: 600;
      color: var(--el-text-color-secondary);
      background: var(--el-fill-color-light);
      border: 2px solid var(--el-border-color);
      border-radius: 50%;
      transition: all 0.3s ease;
    }

    .step-label {
      font-size: 13px;
      font-weight: 500;
      color: var(--el-text-color-secondary);
      transition: all 0.3s ease;
    }

    &.active {
      .step-number {
        color: #fff;
        background: var(--art-primary);
        border-color: var(--art-primary);
        box-shadow: 0 4px 12px rgb(from var(--art-primary) r g b / 35%);
        transform: scale(1.1);
      }

      .step-label {
        font-weight: 600;
        color: var(--art-primary);
      }
    }

    &.completed {
      .step-number {
        color: #fff;
        background: var(--el-color-success);
        border-color: var(--el-color-success);

        &::after {
          content: '✓';
        }
      }

      .step-label {
        color: var(--el-text-color-primary);
      }
    }
  }

  .profit-form {
    min-height: 400px;
  }

  .form-step {
    animation: fadeIn 0.3s ease;
  }

  @keyframes fadeIn {
    from {
      opacity: 0;
      transform: translateY(10px);
    }

    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  .step-actions {
    display: flex;
    gap: 16px;
    justify-content: center;
    padding-top: 24px;
    margin-top: 32px;
    border-top: 2px dashed var(--el-border-color);
  }

  .dialog-footer-info {
    display: flex;
    align-items: center;
    justify-content: space-between;
    width: 100%;

    .footer-tips {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      font-size: 13px;
      color: var(--el-text-color-secondary);

      i {
        color: var(--el-color-info);
      }

      .required-mark {
        font-weight: bold;
        color: var(--el-color-danger);
      }

      .separator {
        margin: 0 4px;
        color: var(--el-border-color);
      }

      .shortcut-tip {
        font-size: 12px;
        color: var(--el-text-color-placeholder);
      }
    }

    .footer-actions {
      display: flex;
      gap: 12px;
    }
  }

  .calculation-date-selector {
    display: flex;
    gap: 12px;
    align-items: center;
    padding: 16px;
    margin-bottom: 20px;
    background: linear-gradient(135deg, var(--art-primary) 0%, var(--chart-4) 100%);
    border-radius: 8px;
    box-shadow: 0 4px 12px var(--art-primary);

    .selector-label {
      display: flex;
      gap: 6px;
      align-items: center;
      font-size: 15px;
      font-weight: 600;
      color: white;

      i {
        font-size: 18px;
      }
    }

    :deep(.el-date-editor) {
      .el-input__wrapper {
        background: var(--el-bg-color);
        box-shadow: var(--shadow-md);
      }
    }

    .date-tip {
      display: flex;
      gap: 6px;
      align-items: center;
      margin-left: auto;
      font-size: 13px;
      color: rgb(255 255 255 / 90%);

      i {
        font-size: 16px;
      }
    }
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .progress-steps {
      flex-wrap: wrap;
      gap: 16px;

      &::before {
        display: none;
      }
    }

    .step-item {
      flex: 0 0 calc(50% - 8px);
    }

    .profit-dialog {
      :deep(.el-dialog) {
        width: 95% !important;
        margin: 0 auto;
      }
    }
  }
</style>

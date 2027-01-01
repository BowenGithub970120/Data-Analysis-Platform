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

    <div v-else class="dialog-body">
      <!-- 左栏：竖向步骤轨 -->
      <nav class="step-rail">
        <div class="rail-label">流程</div>
        <div
          v-for="(step, index) in steps"
          :key="step"
          class="rail-item"
          :class="{ 'is-done': currentStep > index, 'is-active': currentStep === index }"
          @click="handleStepClick(index)"
        >
          <span class="rail-idx">
            <i v-if="currentStep > index" class="ri-check-line"></i>
            <template v-else>{{ index + 1 }}</template>
          </span>
          <span class="rail-text">
            <strong>{{ step }}</strong>
            <em>{{ stepHints[index] }}</em>
          </span>
        </div>
      </nav>

      <!-- 中栏：步骤内容 -->
      <div class="pane">
        <div class="pane-head">
          <h3>{{ steps[currentStep] }}</h3>
          <span class="pane-hint">{{ stepHints[currentStep] }}</span>
          <span class="pane-spacer"></span>
          <span class="pane-counter">第 {{ currentStep + 1 }} 步 / 共 {{ steps.length }} 步</span>
        </div>

        <ElForm ref="formRef" :model="form" :rules="rules" label-position="top" class="profit-form">
          <!-- 步骤1: 基础信息 -->
          <div v-show="currentStep === 0" class="form-step">
            <BasicInfoSection
              v-model:form="form"
              :countries="countries"
              :categories="categories"
              :factory-codes="priceFactoryCodes"
            />
          </div>

          <!-- 步骤2: 采购成本 -->
          <div v-show="currentStep === 1" class="form-step">
            <PurchaseCostSection
              v-model:form="form"
              v-model:payments="form.payments"
              :remaining-ratio="remainingRatio"
              :banks="banks"
            />
          </div>

          <!-- 步骤3: 税款与仓储 -->
          <div v-show="currentStep === 2" class="form-step">
            <TaxSection v-model:form="form" />
            <WarehouseSection v-model:form="form" />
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
          </div>
        </ElForm>
      </div>

      <!-- 右栏：实时测算 -->
      <aside class="estimate-side">
        <div class="side-head">
          <i class="ri-line-chart-line"></i>
          <span>实时测算</span>
        </div>
        <div v-if="!estimate" class="side-pending">
          <p class="pending-title">还差 {{ validationErrors.length }} 项必填，完成后自动测算</p>
          <ul class="pending-list">
            <li v-for="msg in validationErrors.slice(0, 4)" :key="msg">{{ msg }}</li>
            <li v-if="validationErrors.length > 4">…</li>
          </ul>
        </div>
        <template v-else>
          <div class="kpi-card">
            <div class="kpi-label">总成本</div>
            <div class="kpi-value">{{ estimate ? estimate.totalCost : '—' }}</div>
            <div class="kpi-sub">含税费与资金占用成本</div>
          </div>
          <div class="kpi-card kpi-card--accent">
            <div class="kpi-label">预估净利润</div>
            <div class="kpi-value" :class="{ 'is-negative': isEstimateLoss }">
              {{ estimate ? estimate.netProfit : '—' }}
            </div>
            <div class="kpi-sub">{{ estimateProfitSub }}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">保本销售单价</div>
            <div class="kpi-value">{{ estimate ? estimate.minSalesPrice : '—' }}</div>
            <div class="kpi-sub">含税 RMB/吨 · 低于此价即亏损</div>
          </div>
        </template>
        <p class="side-note">
          测算基于当前已填数据，变更后实时刷新；缺少必填项时不参与计算，避免展示误导性的 0。
        </p>
      </aside>
    </div>

    <!-- 统一底部操作栏 -->
    <template #footer>
      <div class="dialog-footer">
        <div class="foot-tips">
          <span><span class="required-mark">*</span> 为必填项</span>
          <span class="sep"></span>
          <span class="shortcut">
            <kbd>Ctrl</kbd>+<kbd>←</kbd> 上一步 · <kbd>Ctrl</kbd>+<kbd>→</kbd> 下一步 ·
            <kbd>Ctrl</kbd>+<kbd>S</kbd> 保存草稿 · <kbd>Ctrl</kbd>+<kbd>Enter</kbd> 提交
          </span>
        </div>
        <div class="foot-actions">
          <ElButton :loading="savingDraft" :disabled="submitting" @click="handleManualSaveDraft">
            <i class="ri-save-line"></i>
            保存草稿
          </ElButton>
          <ElButton :disabled="submitting" @click="handleCancel">取消</ElButton>
          <ElButton :disabled="currentStep === 0 || submitting" @click="prevStep">
            <i class="ri-arrow-left-line"></i>
            上一步
          </ElButton>
          <ElButton v-if="!isLastStep" type="primary" :disabled="submitting" @click="nextStep">
            {{ nextButtonText }}
            <i class="ri-arrow-right-line"></i>
          </ElButton>
          <ElButton v-else type="success" :loading="submitting" @click="handleSubmit">
            <i class="ri-calculator-line"></i>
            计算并提交
          </ElButton>
        </div>
      </div>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import { ref, reactive, computed, watch, onMounted, onUnmounted } from 'vue'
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
  import { FULL_PERCENTAGE, SALES_PRICE_SOURCES } from '../utils/constants'
  import type { PaymentInfo, ProfitFormData, ReceiptInfo } from '../utils/types'
  import { createDefaultForm, formRules } from '../utils/profitFormDefaults'
  import { useUserStore } from '@/store/modules/user'
  import { deleteDraft } from '@/api/business/profit-analysis'
  import { getMarketPriceDistinct } from '@/api/market/market-price'
  import { useProfitFormDraft } from '../composables/useProfitFormDraft'
  import { useProfitFormMatching } from '../composables/useProfitFormMatching'
  import { useProfitFormSettlement } from '../composables/useProfitFormSettlement'
  import { useProfitFormKeyboard } from '../composables/useProfitFormKeyboard'

  // --- Props / Emits ---
  const props = defineProps({
    visible: Boolean,
    formData: { type: Object, default: () => ({}) },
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

  // 步骤副标题（竖向步骤轨 / 内容区标题展示）
  const stepHints = [
    '厂号 · 品类 · 国别',
    '单价 · 付款计划',
    '关税 · 印花税 · 仓储',
    '售价 · 费用 · 收款',
    '核对 · 计算'
  ]

  const isLastStep = computed(() => currentStep.value === steps.length - 1)

  const nextButtonText = computed(() => {
    const next = steps[currentStep.value + 1]
    return next ? '下一步：' + next : '下一步'
  })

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
      errors.push(
        '自营模式下，销售单价无法根据品类/厂号/产地/产品名称取到，请检查筛选条件或综合价格数据'
      )
    if (remainingRatio.value !== 0)
      errors.push(`付款比例总和必须为100%（当前：${FULL_PERCENTAGE - remainingRatio.value}%）`)
    return errors
  })

  // --- 实时测算（复用 performCalculations，缺必填项时不参与计算） ---
  interface LiveEstimate {
    totalCost: string
    netProfit: string
    netProfitRaw: number
    profitRate: string
    minSalesPrice: string
  }

  const ESTIMATE_DEBOUNCE = 500

  const estimate = ref<LiveEstimate | null>(null)
  const isEstimateLoss = computed(() => (estimate.value?.netProfitRaw ?? 0) < 0)
  const estimateProfitSub = computed(() =>
    estimate.value ? '净利率 ' + estimate.value.profitRate + '%' : '填写必填项后自动测算'
  )

  // 依赖快照：未打开 / 加载中 / 必填缺失时返回 null，避免用 0 误导用户
  const estimateSnapshot = computed(() => {
    if (!visible.value || loading.value) return null
    if (validationErrors.value.length > 0) return null
    return JSON.stringify(form)
  })

  let estimateTimer: ReturnType<typeof setTimeout> | null = null
  let estimateTaskId = 0

  async function runEstimate() {
    if (!estimateSnapshot.value) {
      estimate.value = null
      return
    }
    const taskId = ++estimateTaskId
    try {
      const calculated = await performCalculations(form)
      if (taskId !== estimateTaskId) return
      estimate.value = {
        totalCost: calculated.totalCost,
        netProfit: calculated.netProfit,
        netProfitRaw: calculated._raw.netProfit,
        profitRate: calculated.profitRate,
        minSalesPrice: calculated.minSalesPrice
      }
    } catch (error) {
      if (taskId !== estimateTaskId) return
      console.error('实时测算失败:', error)
      estimate.value = null
    }
  }

  watch(
    estimateSnapshot,
    (snapshot) => {
      if (estimateTimer) clearTimeout(estimateTimer)
      if (!snapshot) {
        estimate.value = null
        return
      }
      estimateTimer = setTimeout(() => {
        void runEstimate()
      }, ESTIMATE_DEBOUNCE)
    },
    { immediate: true }
  )

  onUnmounted(() => {
    if (estimateTimer) clearTimeout(estimateTimer)
  })

  // --- Composables ---
  const { savingDraft, handleManualSaveDraft } = useProfitFormDraft(
    form,
    currentStep,
    () => visible.value,
    () => props.isEdit,
    () => currentUser.value,
    emit as (event: string, ...args: unknown[]) => void
  )

  const { loadingMatchedData, matchedDataError, matchedData, loadMatchedData } =
    useProfitFormMatching(form)

  useProfitFormSettlement(form)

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
      const [c, cat, b] = await Promise.all([
        m.loadCountries(),
        m.loadCategories(),
        m.loadBankFees()
      ])
      countries.value = c
      categories.value = cat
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
  /* 弹窗根节点（.el-dialog）由 Teleport 渲染到 body，不带本组件 scoped 属性，
     其尺寸与三段式布局统一放在文件末尾的全局样式块中 */

  .loading-container {
    flex: 1;
    min-width: 0;
    padding: 40px;
    text-align: center;

    .loading-text {
      margin-top: 20px;
      font-size: 14px;
      color: var(--art-gray-600);
    }
  }

  /* 三栏骨架：步骤轨 / 内容 / 实时测算 */
  .dialog-body {
    display: grid;
    flex: 1;
    grid-template-rows: minmax(0, 1fr);
    grid-template-columns: 196px minmax(0, 1fr) 272px;
    min-height: 0;
    overflow: hidden;
  }

  /* 左栏：竖向步骤轨 */
  .step-rail {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-height: 0;
    padding: 18px 12px;
    overflow-y: auto;
    overscroll-behavior: contain;
    background: var(--art-gray-100);
    border-right: 1px solid var(--default-border);
  }

  .rail-label {
    padding: 0 8px 10px;
    font-size: 11px;
    color: var(--art-gray-500);
    text-transform: uppercase;
    letter-spacing: 0.6px;
  }

  .rail-item {
    position: relative;
    display: flex;
    gap: 10px;
    padding: 10px 8px;
    color: var(--art-gray-700);
    cursor: pointer;
    border-radius: 8px;
    transition: background 0.15s ease;

    &:hover {
      background: color-mix(in oklch, var(--art-primary) 5%, transparent);
    }

    &.is-active {
      background: var(--default-box-color);
      box-shadow: 0 1px 2px color-mix(in oklch, var(--art-gray-900) 12%, transparent);

      &::after {
        position: absolute;
        top: 10px;
        bottom: 10px;
        left: -12px;
        width: 2px;
        content: '';
        background: var(--art-primary);
        border-radius: 2px;
      }

      .rail-idx {
        color: var(--el-color-white);
        background: var(--art-primary);
        border-color: transparent;
      }

      .rail-text strong {
        color: var(--art-gray-900);
      }
    }

    &.is-done {
      .rail-idx {
        color: var(--state-success);
        background: color-mix(in oklch, var(--art-success) 16%, transparent);
        border-color: transparent;
      }
    }
  }

  .rail-idx {
    display: grid;
    flex: none;
    place-items: center;
    width: 20px;
    height: 20px;
    font-size: 11px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--art-gray-600);
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 50%;
  }

  .rail-text {
    display: flex;
    flex-direction: column;
    gap: 1px;
    min-width: 0;

    strong {
      font-size: 13px;
      font-weight: 500;
      color: var(--art-gray-700);
    }

    em {
      font-size: 11px;
      font-style: normal;
      color: var(--art-gray-500);
    }
  }

  /* 中栏：内容区 */
  .pane {
    min-width: 0;
    min-height: 0;
    padding: 20px 22px 16px;
    overflow-y: auto;
    overscroll-behavior: contain;
  }

  .pane-head {
    display: flex;
    gap: 10px;
    align-items: center;
    margin-bottom: 16px;

    h3 {
      margin: 0;
      font-size: 15px;
      font-weight: 600;
      color: var(--art-gray-900);
    }

    .pane-hint {
      font-size: 12px;
      color: var(--art-gray-500);
    }

    .pane-spacer {
      flex: 1;
    }

    .pane-counter {
      font-size: 11.5px;
      font-variant-numeric: tabular-nums;
      color: var(--art-gray-400);
    }
  }

  .profit-form {
    min-height: 100%;
  }

  .form-step {
    animation: fade-in 0.2s ease;
  }

  @keyframes fade-in {
    from {
      opacity: 0;
      transform: translateY(4px);
    }

    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  /* 右栏：实时测算 */
  .estimate-side {
    display: flex;
    flex-direction: column;
    gap: 12px;
    min-height: 0;
    padding: 18px 16px;
    overflow-y: auto;
    overscroll-behavior: contain;
    background: var(--art-gray-100);
    border-left: 1px solid var(--default-border);
  }

  .side-head {
    display: flex;
    gap: 6px;
    align-items: center;
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .side-pending {
    padding: 12px 14px;
    background: var(--default-box-color);
    border: 1px dashed var(--default-border);
    border-radius: 8px;
  }

  .pending-title {
    margin: 0 0 8px;
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .pending-list {
    padding-left: 16px;
    margin: 0;
    font-size: 11.5px;
    line-height: 1.8;
    color: var(--art-gray-500);
  }

  .kpi-card {
    padding: 12px 14px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
  }

  .kpi-label {
    font-size: 11.5px;
    color: var(--art-gray-600);
  }

  .kpi-value {
    margin-top: 4px;
    font-size: 20px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--art-gray-900);
    letter-spacing: -0.2px;
  }

  .kpi-sub {
    margin-top: 2px;
    font-size: 11.5px;
    color: var(--art-gray-500);
  }

  .kpi-card--accent {
    background:
      linear-gradient(
        180deg,
        color-mix(in oklch, var(--art-primary) 10%, transparent),
        transparent 70%
      ),
      var(--default-box-color);
    border-color: color-mix(in oklch, var(--art-primary) 32%, transparent);

    .kpi-value {
      color: var(--el-color-primary-text);
    }

    .kpi-value.is-negative {
      color: var(--state-error);
    }
  }

  .side-note {
    margin: 0;
    font-size: 11.5px;
    line-height: 1.6;
    color: var(--art-gray-500);
  }

  /* 底部操作栏 */
  .dialog-footer {
    display: flex;
    gap: 12px;
    align-items: center;
    width: 100%;
  }

  .foot-tips {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    min-width: 0;
    font-size: 11.5px;
    color: var(--art-gray-500);

    .required-mark {
      color: var(--state-error);
    }

    .sep {
      width: 1px;
      height: 12px;
      background: var(--default-border);
    }

    .shortcut {
      display: inline-flex;
      flex-wrap: wrap;
      gap: 4px;
      align-items: center;
    }

    kbd {
      padding: 1px 5px;
      font-family: inherit;
      font-size: 10.5px;
      color: var(--art-gray-600);
      background: var(--art-gray-100);
      border: 1px solid var(--default-border);
      border-radius: 4px;
    }
  }

  .foot-actions {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-left: auto;
  }

  @media (width <= 1180px) {
    .dialog-body {
      grid-template-columns: 176px minmax(0, 1fr);
    }

    .estimate-side {
      display: none;
    }
  }
</style>
<style lang="scss">
  /* 非 scoped：ElDialog 通过 Teleport 渲染到 body，根节点 .el-dialog 不携带本组件的
     data-v 属性，因此弹窗自身的定高与三段式布局只能写成全局样式。
     .profit-dialog 为唯一类名，作用范围仅限本弹窗，不会外溢到其它页面。 */
  .el-dialog.profit-dialog {
    display: flex;
    flex-direction: column;
    height: 90vh;
    padding: 0;
    margin: 5vh auto 0;
    overflow: hidden;

    .el-dialog__header {
      flex: none;
      padding: 16px 48px 16px 20px;
      margin: 0;
      border-bottom: 1px solid var(--default-border);
    }

    .el-dialog__body {
      display: flex;
      flex: 1;
      min-height: 0;
      padding: 0;
    }

    .el-dialog__footer {
      flex: none;
      padding: 12px 20px;
      border-top: 1px solid var(--default-border);
    }
  }
</style>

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
          <ElRadioGroup v-model="form.sales.businessMode" @change="onBusinessModeChange">
            <ElRadio value="self">自营</ElRadio>
            <ElRadio value="agent">代理</ElRadio>
          </ElRadioGroup>
        </ElFormItem>
      </ElCol>

      <!-- 自营业务：产地选择 + 销售单价自动取数 -->
      <ElCol v-if="form.sales.businessMode === 'self'" :xs="24" :sm="12" :md="8">
        <ElFormItem prop="sales.origin">
          <template #label>
            <span class="form-label">
              产地
              <ElTooltip content="销售取数维度：综合价格 origin" placement="top">
                <i class="ri-information-line form-label__hint"></i>
              </ElTooltip>
            </span>
          </template>
          <ElSelect
            v-model="form.sales.origin"
            placeholder="请选择产地"
            filterable
            clearable
            class="w-full"
            @change="onOriginChange"
          >
            <ElOption v-for="o in origins" :key="o" :label="o" :value="o" />
          </ElSelect>
        </ElFormItem>
      </ElCol>

      <ElCol v-if="form.sales.businessMode === 'self'" :xs="24" :sm="12" :md="8">
        <ElFormItem label="销售单价（RMB/吨，含税）">
          <ElInput
            :model-value="
              typeof form.sales.unitPrice === 'number' && !Number.isNaN(form.sales.unitPrice)
                ? form.sales.unitPrice.toFixed(2)
                : ''
            "
            readonly
            class="w-full"
            placeholder="根据品类/厂号/产地/产品名称自动取数"
          />
          <div class="field-tip">{{ priceSource || '请先选择品类、厂号、产地、产品名称' }}</div>
        </ElFormItem>
      </ElCol>

      <!-- 代理业务显示客户服务费率 -->
      <ElCol v-if="form.sales.businessMode === 'agent'" :xs="24" :sm="12" :md="8">
        <ElFormItem prop="sales.clientServiceFeeRate">
          <template #label>
            <span class="form-label">
              客户服务费率（年化%）
              <ElTooltip content="用于计算代理业务的服务费收益" placement="top">
                <i class="ri-information-line form-label__hint"></i>
              </ElTooltip>
            </span>
          </template>
          <ElInputNumber
            v-model="form.sales.clientServiceFeeRate"
            :precision="2"
            :controls="false"
            :min="0"
            :max="100"
            class="w-full"
            placeholder="请输入"
          />
        </ElFormItem>
      </ElCol>

      <!-- 品类选择（综合价格 product_category 大类） -->
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem>
          <template #label>
            <span class="form-label">
              品类（综合价格）
              <ElTooltip content="销售取数维度：综合价格 product_category" placement="top">
                <i class="ri-information-line form-label__hint"></i>
              </ElTooltip>
            </span>
          </template>
          <ElSelect
            v-model="form.sales.category"
            placeholder="请选择品类"
            filterable
            clearable
            class="w-full"
            @change="onCategoryChange"
          >
            <ElOption v-for="cat in categories" :key="cat" :label="cat" :value="cat" />
          </ElSelect>
        </ElFormItem>
      </ElCol>

      <!-- 厂号选择（综合价格 factory_code 下拉） -->
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem>
          <template #label>
            <span class="form-label">
              厂号（综合价格）
              <ElTooltip content="销售取数维度：综合价格 factory_code" placement="top">
                <i class="ri-information-line form-label__hint"></i>
              </ElTooltip>
            </span>
          </template>
          <ElSelect
            v-model="form.sales.factoryCode"
            placeholder="请选择厂号"
            filterable
            clearable
            class="w-full"
            @change="onFactoryCodeChange"
          >
            <ElOption v-for="fc in factoryCodes" :key="fc" :label="fc" :value="fc" />
          </ElSelect>
        </ElFormItem>
      </ElCol>

      <!-- 产品名称选择（综合价格 product_name 下拉，第4级级联） -->
      <ElCol :xs="24" :sm="12" :md="8">
        <ElFormItem>
          <template #label>
            <span class="form-label">
              产品名称
              <ElTooltip content="销售取数维度：综合价格 product_name" placement="top">
                <i class="ri-information-line form-label__hint"></i>
              </ElTooltip>
            </span>
          </template>
          <ElSelect
            v-model="form.sales.productName"
            placeholder="请选择产品名称"
            filterable
            clearable
            class="w-full"
            @change="onProductNameChange"
          >
            <ElOption v-for="pn in productNames" :key="pn" :label="pn" :value="pn" />
          </ElSelect>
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
            <ElFormItem>
              <template #label>
                <span class="form-label">
                  其他费用（元）
                  <ElTooltip content="用于抵减银行费用和清关费用" placement="top">
                    <i class="ri-information-line form-label__hint"></i>
                  </ElTooltip>
                </span>
              </template>
              <ElInputNumber
                v-model="form.sales.clientOtherFees"
                :precision="2"
                :controls="false"
                :min="0"
                class="w-full"
                placeholder="请输入"
              />
            </ElFormItem>
          </ElCol>
          <ElCol :xs="24" :sm="12" :md="8">
            <ElFormItem>
              <template #label>
                <span class="form-label">
                  仓储单价（元/吨/天）
                  <ElTooltip content="默认等于仓储成本中的仓储单价" placement="top">
                    <i class="ri-information-line form-label__hint"></i>
                  </ElTooltip>
                </span>
              </template>
              <ElInputNumber
                v-model="form.sales.clientWarehouseUnitPrice"
                :precision="2"
                :controls="false"
                :min="0"
                class="w-full"
                :placeholder="`默认：${form.warehouse?.unitPrice || 0}`"
              />
            </ElFormItem>
          </ElCol>
          <ElCol :xs="24" :sm="12" :md="8">
            <ElFormItem>
              <template #label>
                <span class="form-label">
                  出入库费（元/吨）
                  <ElTooltip content="默认等于仓储成本中的出入库费" placement="top">
                    <i class="ri-information-line form-label__hint"></i>
                  </ElTooltip>
                </span>
              </template>
              <ElInputNumber
                v-model="form.sales.clientInOutFee"
                :precision="2"
                :controls="false"
                :min="0"
                class="w-full"
                :placeholder="`默认：${form.warehouse?.inOutFee || 0}`"
              />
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
  import { ref, computed } from 'vue'
  import { calculateDefaultRatio } from '../../utils/helpers'
  import type { PaymentInfo, ProfitFormData, ReceiptInfo } from '../../utils/types'
  import { getMarketPrices } from '@/api/market/market-price'
  import { SALES_PRICE_SOURCES } from '../../utils/constants'

  type RatioItem = {
    depositRatio?: number | null
    [key: string]: unknown
  }

  const props = defineProps<{
    form: ProfitFormData
    categories: string[] // 综合价格 product_category（大类）
    factoryCodes: string[] // 综合价格 factory_code
    origins: string[] // 综合价格 origin（限定 3 源）
    productNames: string[] // 综合价格 product_name（第4级级联）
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

  // 销售单价自动取数：品类 + 厂号 + 产地 → 综合价格数据（限定 阿巴圭/必孚数据/牧集数据）
  const priceSource = ref<string>('')
  const fetchToken = ref(0)
  let fetchTimer: ReturnType<typeof setTimeout> | null = null

  function scheduleFetch() {
    if (fetchTimer) clearTimeout(fetchTimer)
    fetchTimer = setTimeout(() => {
      void fetchSalesUnitPrice()
    }, 300)
  }

  async function fetchSalesUnitPrice() {
    const token = ++fetchToken.value
    if (props.form.sales.businessMode !== 'self') {
      priceSource.value = ''
      return
    }
    const category = props.form.sales.category
    const factoryCode = props.form.sales.factoryCode
    const origin = props.form.sales.origin
    const productName = props.form.sales.productName
    if (!category || !factoryCode || !origin || !productName) {
      props.form.sales.unitPrice = null
      priceSource.value = ''
      return
    }
    try {
      const res = await getMarketPrices({
        dataSource: SALES_PRICE_SOURCES,
        productCategory: category,
        factoryCode,
        origin,
        productName,
        pageSize: 5000,
        current: 1,
        sortBy: 'date',
        sortOrder: 'desc'
      })
      if (token !== fetchToken.value) return // 过期响应丢弃，避免竞态覆盖
      const rows = res.data || []
      if (!rows.length) {
        props.form.sales.unitPrice = null
        priceSource.value = '未匹配到价格数据，请检查筛选条件（品类/厂号/产地/产品名称）'
        return
      }
      // 同一天多源（阿巴圭/必孚数据/牧集数据）取算术平均；
      // 取综合价格数据中最新一期非空价格（自动跳过无价格日期），同一天多源取算术平均
      const byDate = new Map<string, number[]>()
      for (const r of rows) {
        if (r.price == null) continue
        const arr = byDate.get(r.date) || []
        arr.push(r.price)
        byDate.set(r.date, arr)
      }
      const sorted = [...byDate.entries()].sort(
        (a, b) => new Date(a[0]).getTime() - new Date(b[0]).getTime()
      )
      const latest = sorted[sorted.length - 1]
      if (latest) {
        const avg = latest[1].reduce((s: number, x: number) => s + x, 0) / latest[1].length
        props.form.sales.unitPrice = Number(avg.toFixed(2))
        priceSource.value = `已匹配 ${sorted.length} 期有价数据，取最新一期 ${latest[0]}（三源均值）`
      }
    } catch (_e) {
      if (token !== fetchToken.value) return
      props.form.sales.unitPrice = null
      priceSource.value = '价格取数失败，请稍后重试'
    }
  }

  // 仅用户主动修改筛选条件时取数：@change 由 Element Plus 在用户交互时触发，
  // 程序化 v-model 赋值（编辑回填、createDefaultForm、级联清空下游）不 emit change，
  // 因此编辑模式打开时不会触发自动取数，保留用户保存的销售单价；用户改条件才刷新。
  // 级联：上级变化清空下游已选值（程序化赋值，不会递归触发 @change）。
  // 维度顺序：品类 → 产地 → 厂号 → 产品名称（四级级联）
  const CASCADE_FIELDS = ['category', 'origin', 'factoryCode', 'productName'] as const

  // 清空 fromLevel 之后的所有下游字段。沿用原 handler 的程序化赋值（不 emit change），
  // 因此编辑回填（fillFormData 的 Object.assign）后不会触发取数，保留用户保存的销售单价。
  function clearDownstream(fromLevel: number) {
    for (let i = fromLevel + 1; i < CASCADE_FIELDS.length; i++) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
      ;(props.form.sales as any)[CASCADE_FIELDS[i]] = ''
    }
  }

  function onCategoryChange() {
    clearDownstream(0)
    scheduleFetch()
  }

  function onOriginChange() {
    clearDownstream(1)
    scheduleFetch()
  }

  function onFactoryCodeChange() {
    clearDownstream(2)
    scheduleFetch()
  }

  function onProductNameChange() {
    scheduleFetch()
  }

  function onBusinessModeChange() {
    if (props.form.sales.businessMode === 'self') {
      scheduleFetch()
    } else {
      priceSource.value = ''
    }
  }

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

<template>
  <div class="break-even-analysis">
    <div class="page-header">
      <h1 class="page-title">盈亏平衡分析计算器</h1>
      <p class="page-desc">基于联营业务-公司安全垫模型，实时计算盈亏平衡点</p>
    </div>

    <div class="main-container">
      <!-- 左侧：方案列表 -->
      <div class="sidebar">
        <div class="sidebar-header">
          <h3>方案列表</h3>
          <AuthButton type="primary" size="small" action="add" @click="createNewScenario">
            <el-icon><Plus /></el-icon>新建
          </AuthButton>
        </div>
        <div class="scenario-list">
          <div
            v-for="scenario in scenarios"
            :key="scenario.id"
            class="scenario-item"
            :class="{ active: currentScenario?.id === scenario.id }"
            @click="loadScenario(scenario)"
          >
            <div class="scenario-name">{{ scenario.name }}</div>
            <div class="scenario-date">{{ formatDate(scenario.created_at) }}</div>
            <AuthButton
              type="danger"
              link
              size="small"
              class="delete-btn"
              action="delete"
              @click.stop="handleDelete(scenario)"
            >
              <el-icon><Delete /></el-icon>
            </AuthButton>
          </div>
          <el-empty v-if="scenarios.length === 0" description="暂无方案" />
        </div>
      </div>

      <!-- 右侧：主计算区域 -->
      <div class="content-area">
        <!-- 参数配置面板 -->
        <el-card class="param-card">
          <template #header>
            <div class="card-header">
              <span>参数配置</span>
              <div class="header-actions">
                <AuthButton type="success" action="export" @click="exportData">
                  <el-icon><Download /></el-icon>导出数据
                </AuthButton>
                <AuthButton type="primary" :loading="saving" action="save" @click="saveScenario">
                  <el-icon><Check /></el-icon>保存方案
                </AuthButton>
                <AuthButton action="reset" @click="resetForm">
                  <el-icon><RefreshRight /></el-icon>重置
                </AuthButton>
              </div>
            </div>
          </template>

          <el-tabs v-model="activeTab">
            <!-- 基础参数 -->
            <el-tab-pane label="基础参数" name="base">
              <BaseParamsForm v-model="form.baseParams" @calculate="handleCalculate" />
            </el-tab-pane>

            <!-- 货物信息 -->
            <el-tab-pane label="货物信息" name="goods">
              <el-form :model="form.goodsInfo" label-width="120px" class="param-form">
                <el-row :gutter="20">
                  <el-col :span="12">
                    <el-form-item label="货物单价 (元/吨)">
                      <el-input-number
                        v-model="form.goodsInfo.unitPrice"
                        :min="0"
                        :precision="2"
                        :step="1000"
                        @change="handleCalculate"
                      />
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="货物数量 (吨)">
                      <el-input-number
                        v-model="form.goodsInfo.quantity"
                        :min="0"
                        :precision="2"
                        @change="handleCalculate"
                      />
                    </el-form-item>
                  </el-col>
                </el-row>
                <el-row :gutter="20">
                  <el-col :span="12">
                    <el-form-item label="总货值">
                      <el-statistic :value="totalValue" :precision="2" prefix="¥" />
                    </el-form-item>
                  </el-col>
                </el-row>
              </el-form>
            </el-tab-pane>

            <!-- 成本参数 -->
            <el-tab-pane label="成本参数" name="cost">
              <el-form :model="form.costParams" label-width="140px" class="param-form">
                <el-row :gutter="20">
                  <el-col :span="12">
                    <el-form-item label="仓储成本单价">
                      <el-input-number
                        v-model="form.costParams.storageUnitCost"
                        :min="0"
                        :precision="4"
                        :step="0.1"
                        @change="handleCalculate"
                      >
                        <template #suffix>元/吨/天</template>
                      </el-input-number>
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="清关费用">
                      <el-input-number
                        v-model="form.costParams.customsFee"
                        :min="0"
                        :precision="2"
                        :step="100"
                        @change="handleCalculate"
                      >
                        <template #suffix>元</template>
                      </el-input-number>
                    </el-form-item>
                  </el-col>
                </el-row>
                <el-row :gutter="20">
                  <el-col :span="12">
                    <el-form-item label="其他费用">
                      <el-input-number
                        v-model="form.costParams.otherFees"
                        :min="0"
                        :precision="2"
                        :step="100"
                        @change="handleCalculate"
                      >
                        <template #suffix>元</template>
                      </el-input-number>
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="资金日利率">
                      <el-input-number
                        v-model="form.costParams.dailyInterestRate"
                        :min="0"
                        :max="1"
                        :precision="6"
                        :step="0.00001"
                        @change="handleCalculate"
                      />
                    </el-form-item>
                  </el-col>
                </el-row>
              </el-form>
            </el-tab-pane>
          </el-tabs>
        </el-card>

        <!-- 计算结果展示 -->
        <el-card class="result-card">
          <template #header>
            <div class="card-header">
              <span>计算结果</span>
            </div>
          </template>

          <div class="result-grid">
            <div class="result-item highlight">
              <div class="result-label">最低涨幅（盈亏平衡点）</div>
              <div
                class="result-value"
                :class="{
                  positive: results.profitAnalysis.breakEvenRate > 0,
                  negative: results.profitAnalysis.breakEvenRate < 0
                }"
              >
                {{ formatPercent(results.profitAnalysis.breakEvenRate) }}
              </div>
            </div>
            <div class="result-item highlight">
              <div class="result-label">净利润</div>
              <div
                class="result-value"
                :class="{
                  positive: results.profitAnalysis.netProfit > 0,
                  negative: results.profitAnalysis.netProfit < 0
                }"
              >
                {{ formatMoney(results.profitAnalysis.netProfit) }}
              </div>
            </div>
            <div class="result-item">
              <div class="result-label">营业收入</div>
              <div class="result-value">{{
                formatMoney(results.profitAnalysis.operatingIncome)
              }}</div>
            </div>
            <div class="result-item">
              <div class="result-label">公司利润</div>
              <div class="result-value">{{
                formatMoney(results.profitAnalysis.companyProfit)
              }}</div>
            </div>
            <div class="result-item">
              <div class="result-label">合作方利润</div>
              <div class="result-value">{{
                formatMoney(results.profitAnalysis.partnerProfit)
              }}</div>
            </div>
            <div class="result-item">
              <div class="result-label">总成本</div>
              <div class="result-value">{{ formatMoney(results.totalCost) }}</div>
            </div>
          </div>

          <el-divider />

          <div class="detail-section">
            <h4>成本明细</h4>
            <el-descriptions :column="2" border>
              <el-descriptions-item label="总货值">{{
                formatMoney(results.intermediate.totalValue)
              }}</el-descriptions-item>
              <el-descriptions-item label="仓储成本">{{
                formatMoney(results.intermediate.storageCost)
              }}</el-descriptions-item>
              <el-descriptions-item label="资金成本">{{
                formatMoney(results.fundCost.totalFundCost)
              }}</el-descriptions-item>
              <el-descriptions-item label="保证金收入">{{
                formatMoney(results.margin.marginIncome)
              }}</el-descriptions-item>
            </el-descriptions>
          </div>

          <el-divider />

          <div class="detail-section">
            <h4>委托业务</h4>
            <el-descriptions :column="2" border>
              <el-descriptions-item label="委托营业收入">{{
                formatMoney(results.entrusted.entrustedIncome)
              }}</el-descriptions-item>
              <el-descriptions-item label="委托保证金">{{
                formatMoney(results.entrusted.entrustedMargin)
              }}</el-descriptions-item>
              <el-descriptions-item label="委托保证金收入">{{
                formatMoney(results.entrusted.entrustedMarginIncome)
              }}</el-descriptions-item>
            </el-descriptions>
          </div>

          <el-divider />

          <!-- 图表展示 -->
          <BreakEvenCharts :results="results" />
        </el-card>
      </div>
    </div>

    <!-- 保存方案对话框 -->
    <el-dialog v-model="saveDialogVisible" title="保存方案" width="400px">
      <el-form :model="saveForm" label-width="80px">
        <el-form-item label="方案名称" required>
          <el-input v-model="saveForm.name" placeholder="请输入方案名称" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="saveForm.description"
            type="textarea"
            :rows="3"
            placeholder="可选：输入方案描述"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="saveDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="confirmSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BreakEvenAnalysis' })
  import { ref, computed, onMounted, watch } from 'vue'
  import { ElMessage, ElMessageBox } from '@/utils/element'
  import { Plus, Delete, Check, RefreshRight, Download } from '@element-plus/icons-vue'
  import { performCalculations, formatMoney } from './utils/calculations'
  import { formatPercent } from '@/utils/format'
  import { DEFAULT_FORM_DATA, type BreakEvenFormData, type BreakEvenScenario } from './utils/types'
  import {
    getScenarios,
    createScenario,
    updateScenario,
    deleteScenario
  } from '@/api/business/break-even-analysis'
  import BreakEvenCharts from './components/BreakEvenCharts.vue'
  import BaseParamsForm from './components/BaseParamsForm.vue'
  import AuthButton from '@/components/AuthButton.vue'

  // 当前激活的标签页
  const activeTab = ref('base')

  // 表单数据
  const form = ref<BreakEvenFormData>(JSON.parse(JSON.stringify(DEFAULT_FORM_DATA)))

  // 计算结果
  const results = ref(performCalculations(form.value))

  // 方案列表
  const scenarios = ref<BreakEvenScenario[]>([])
  const currentScenario = ref<BreakEvenScenario | null>(null)

  // 保存对话框
  const saveDialogVisible = ref(false)
  const saving = ref(false)
  const saveForm = ref({
    name: '',
    description: ''
  })

  // 总货值计算
  const totalValue = computed(() => {
    return form.value.goodsInfo.unitPrice * form.value.goodsInfo.quantity
  })

  // 执行计算
  const handleCalculate = () => {
    try {
      results.value = performCalculations(form.value)
    } catch (error) {
      console.error('计算错误:', error)
    }
  }

  // 监听表单变化自动计算
  watch(
    form,
    () => {
      handleCalculate()
    },
    { deep: true }
  )

  // 重置表单
  const resetForm = () => {
    form.value = JSON.parse(JSON.stringify(DEFAULT_FORM_DATA))
    currentScenario.value = null
    handleCalculate()
    ElMessage.success('已重置为默认值')
  }

  // 创建新方案
  const createNewScenario = () => {
    resetForm()
  }

  // 加载方案
  const loadScenario = (scenario: BreakEvenScenario) => {
    currentScenario.value = scenario
    form.value = {
      baseParams: {
        advancePaymentDays: scenario.advance_payment_days,
        finalPaymentDays: scenario.final_payment_days,
        taxDays: scenario.tax_days,
        storageDays: scenario.storage_days,
        customsStorageProfit: scenario.customs_storage_profit,
        dividendRatio: scenario.dividend_ratio,
        jointVentureRate: scenario.joint_venture_rate,
        entrustedRate: scenario.entrusted_rate,
        jointMarginRatio: scenario.joint_margin_ratio,
        entrustedMarginRatio: scenario.entrusted_margin_ratio,
        supplierAdvanceRatio: scenario.supplier_advance_ratio,
        taxRate: scenario.tax_rate
      },
      goodsInfo: {
        unitPrice: scenario.unit_price,
        quantity: scenario.quantity
      },
      costParams: {
        storageUnitCost: scenario.storage_unit_cost,
        customsFee: scenario.customs_fee,
        otherFees: scenario.other_fees,
        dailyInterestRate: scenario.daily_interest_rate
      }
    }
    handleCalculate()
  }

  // 保存方案
  const saveScenario = () => {
    if (currentScenario.value) {
      saveForm.value.name = currentScenario.value.name
      saveForm.value.description = currentScenario.value.description || ''
    } else {
      saveForm.value.name = ''
      saveForm.value.description = ''
    }
    saveDialogVisible.value = true
  }

  // 确认保存
  const confirmSave = async () => {
    if (!saveForm.value.name.trim()) {
      ElMessage.warning('请输入方案名称')
      return
    }

    saving.value = true
    try {
      const scenarioData = {
        name: saveForm.value.name,
        description: saveForm.value.description,
        advance_payment_days: form.value.baseParams.advancePaymentDays,
        final_payment_days: form.value.baseParams.finalPaymentDays,
        tax_days: form.value.baseParams.taxDays,
        storage_days: form.value.baseParams.storageDays,
        customs_storage_profit: form.value.baseParams.customsStorageProfit,
        dividend_ratio: form.value.baseParams.dividendRatio,
        joint_venture_rate: form.value.baseParams.jointVentureRate,
        entrusted_rate: form.value.baseParams.entrustedRate,
        joint_margin_ratio: form.value.baseParams.jointMarginRatio,
        entrusted_margin_ratio: form.value.baseParams.entrustedMarginRatio,
        supplier_advance_ratio: form.value.baseParams.supplierAdvanceRatio,
        tax_rate: form.value.baseParams.taxRate,
        unit_price: form.value.goodsInfo.unitPrice,
        quantity: form.value.goodsInfo.quantity,
        storage_unit_cost: form.value.costParams.storageUnitCost,
        customs_fee: form.value.costParams.customsFee,
        other_fees: form.value.costParams.otherFees,
        daily_interest_rate: form.value.costParams.dailyInterestRate,
        calculated_results: results.value
      }

      if (currentScenario.value?.id) {
        await updateScenario(currentScenario.value.id, scenarioData)
        ElMessage.success('方案已更新')
      } else {
        const newScenario = await createScenario(scenarioData)
        currentScenario.value = newScenario
        ElMessage.success('方案已创建')
      }

      saveDialogVisible.value = false
      await loadScenarios()
    } catch (error) {
      console.error('保存失败:', error)
      ElMessage.error('保存失败，请检查后端服务')
    } finally {
      saving.value = false
    }
  }

  // 删除方案
  const handleDelete = async (scenario: BreakEvenScenario) => {
    try {
      await ElMessageBox.confirm('确定要删除该方案吗？', '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })

      if (scenario.id) {
        await deleteScenario(scenario.id)
        ElMessage.success('方案已删除')
        if (currentScenario.value?.id === scenario.id) {
          resetForm()
        }
        await loadScenarios()
      }
    } catch (error) {
      if (error !== 'cancel') {
        console.error('删除失败:', error)
        ElMessage.error('删除失败')
      }
    }
  }

  // 加载方案列表
  const loadScenarios = async () => {
    try {
      scenarios.value = await getScenarios()
    } catch (error) {
      console.error('加载方案列表失败:', error)
    }
  }

  // 格式化日期
  const formatDate = (dateStr?: string) => {
    if (!dateStr) return ''
    const date = new Date(dateStr)
    return date.toLocaleDateString('zh-CN')
  }

  // 导出数据为 CSV
  const exportData = () => {
    const timestamp = new Date().toISOString().slice(0, 19).replace(/:/g, '-')
    const filename = `盈亏平衡分析_${timestamp}.csv`

    // 构建 CSV 内容
    const csvContent = [
      ['盈亏平衡分析计算结果'],
      ['生成时间', new Date().toLocaleString('zh-CN')],
      [''],
      ['=== 基础参数 ==='],
      ['预付款天数', form.value.baseParams.advancePaymentDays],
      ['尾款天数', form.value.baseParams.finalPaymentDays],
      ['税金天数', form.value.baseParams.taxDays],
      ['仓储天数', form.value.baseParams.storageDays],
      ['分红比例', form.value.baseParams.dividendRatio],
      ['联营费率', form.value.baseParams.jointVentureRate],
      ['委托业务考核费率', form.value.baseParams.entrustedRate],
      ['联营保证金比例', form.value.baseParams.jointMarginRatio],
      ['委托保证金比例', form.value.baseParams.entrustedMarginRatio],
      ['供应商预付比例', form.value.baseParams.supplierAdvanceRatio],
      ['关税增值税比例', form.value.baseParams.taxRate],
      ['清关仓储利润', form.value.baseParams.customsStorageProfit],
      [''],
      ['=== 货物信息 ==='],
      ['货物单价（元/吨）', form.value.goodsInfo.unitPrice],
      ['货物数量（吨）', form.value.goodsInfo.quantity],
      ['总货值（元）', results.value.intermediate.totalValue],
      [''],
      ['=== 成本参数 ==='],
      ['仓储成本单价（元/吨/天）', form.value.costParams.storageUnitCost],
      ['清关费用（元）', form.value.costParams.customsFee],
      ['其他费用（元）', form.value.costParams.otherFees],
      ['资金日利率', form.value.costParams.dailyInterestRate],
      [''],
      ['=== 中间计算结果 ==='],
      ['供应商预付款（元）', results.value.intermediate.supplierAdvance],
      ['尾款金额（元）', results.value.intermediate.finalPayment],
      ['关税增值税（元）', results.value.intermediate.taxAmount],
      ['仓储成本（元）', results.value.intermediate.storageCost],
      [''],
      ['=== 资金成本 ==='],
      ['预付款资金成本（元）', results.value.fundCost.advanceFundCost],
      ['尾款资金成本（元）', results.value.fundCost.finalFundCost],
      ['税金资金成本（元）', results.value.fundCost.taxFundCost],
      ['总资金成本（元）', results.value.fundCost.totalFundCost],
      [''],
      ['=== 保证金 ==='],
      ['联营保证金（元）', results.value.margin.jointMargin],
      ['保证金收入（元）', results.value.margin.marginIncome],
      [''],
      ['=== 盈亏分析 ==='],
      ['总成本（元）', results.value.totalCost],
      ['最低涨幅（%）', results.value.profitAnalysis.breakEvenRate],
      ['营业收入（元）', results.value.profitAnalysis.operatingIncome],
      ['公司利润（元）', results.value.profitAnalysis.companyProfit],
      ['合作方利润（元）', results.value.profitAnalysis.partnerProfit],
      ['净利润（元）', results.value.profitAnalysis.netProfit],
      [''],
      ['=== 委托业务 ==='],
      ['委托营业收入（元）', results.value.entrusted.entrustedIncome],
      ['委托保证金（元）', results.value.entrusted.entrustedMargin],
      ['委托保证金收入（元）', results.value.entrusted.entrustedMarginIncome]
    ]
      .map((row) => row.map((cell) => `"${cell}"`).join(','))
      .join('\n')

    // 添加 BOM 以支持 Excel 中文显示
    const blob = new Blob(['\ufeff' + csvContent], { type: 'text/csv;charset=utf-8;' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = filename
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)

    ElMessage.success('数据已导出')
  }

  // 初始化
  onMounted(() => {
    loadScenarios()
    handleCalculate()
  })
</script>

<style scoped lang="scss">
  .break-even-analysis {
    height: 100%;
    padding: 20px;
    overflow: auto;
  }

  .page-header {
    margin-bottom: 20px;

    .page-title {
      margin: 0 0 8px;
      font-size: 24px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    .page-desc {
      margin: 0;
      font-size: 14px;
      color: var(--el-text-color-secondary);
    }
  }

  .main-container {
    display: flex;
    gap: 20px;
    height: calc(100% - 80px);
  }

  .sidebar {
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    width: 260px;
    background: var(--el-bg-color);
    border: 1px solid var(--el-border-color-light);
    border-radius: 8px;

    .sidebar-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 16px;
      border-bottom: 1px solid var(--el-border-color-light);

      h3 {
        margin: 0;
        font-size: 16px;
        font-weight: 600;
      }
    }

    .scenario-list {
      flex: 1;
      padding: 8px;
      overflow-y: auto;

      .scenario-item {
        position: relative;
        padding: 12px;
        margin-bottom: 8px;
        cursor: pointer;
        border-radius: 6px;
        transition: all 0.2s;

        &:hover {
          background: var(--el-fill-color-light);

          .delete-btn {
            opacity: 1;
          }
        }

        &.active {
          background: var(--el-color-primary-light-9);
          border-left: 3px solid var(--el-color-primary);
        }

        .scenario-name {
          margin-bottom: 4px;
          font-weight: 500;
          color: var(--el-text-color-primary);
        }

        .scenario-date {
          font-size: 12px;
          color: var(--el-text-color-secondary);
        }

        .delete-btn {
          position: absolute;
          top: 50%;
          right: 8px;
          opacity: 0;
          transition: opacity 0.2s;
          transform: translateY(-50%);
        }
      }
    }
  }

  .content-area {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: 20px;
    overflow-y: auto;
  }

  .param-card,
  .result-card {
    .card-header {
      display: flex;
      align-items: center;
      justify-content: space-between;

      .header-actions {
        display: flex;
        gap: 8px;
      }
    }
  }

  .param-form {
    padding: 20px 0;
  }

  .result-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 20px;
    margin-bottom: 20px;

    .result-item {
      padding: 20px;
      text-align: center;
      background: var(--el-fill-color-light);
      border-radius: 8px;

      &.highlight {
        background: var(--el-color-primary-light-9);
        border: 1px solid var(--el-color-primary-light-5);
      }

      .result-label {
        margin-bottom: 8px;
        font-size: 14px;
        color: var(--el-text-color-secondary);
      }

      .result-value {
        font-size: 24px;
        font-weight: 600;
        color: var(--el-text-color-primary);

        &.positive {
          color: var(--el-color-success);
        }

        &.negative {
          color: var(--el-color-danger);
        }
      }
    }
  }

  .detail-section {
    h4 {
      margin: 0 0 16px;
      font-size: 16px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }
  }
</style>

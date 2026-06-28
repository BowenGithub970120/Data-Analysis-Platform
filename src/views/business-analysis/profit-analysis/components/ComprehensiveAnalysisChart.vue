<template>
  <ErrorBoundary fallback-title="综合分析图表加载失败">
    <div class="comprehensive-analysis-chart">
      <div class="chart-header">
        <div class="header-left">
          <i class="ri-bar-chart-box-line"></i>
          <span class="title">综合分析 - {{ businessData?.goodsFactoryNumber || '未知厂号' }}</span>
        </div>
        <div class="header-right">
          <ElButton link @click="$emit('close')">
            <i class="ri-close-line"></i>
            收起
          </ElButton>
        </div>
      </div>

      <div class="chart-content">
        <ElTabs v-model="activeTab" @tab-change="handleTabChange">
          <!-- 成本分析 -->
          <ElTabPane label="成本分析" name="cost">
            <CostAnalysisTab
              v-model:chart-mode="chartMode"
              v-model:weight-unit="weightUnit"
              v-model:chart-ref="costChartRef"
              :cost-start-date="costStartDate"
              :cost-end-date="costEndDate"
              :cost-total-days="costTotalDays"
              :total-cost="totalCost"
              :cost-per-ton="costPerTon"
              :cost-per-kg="costPerKg"
              :display-breakdown="displayBreakdown"
            />
          </ElTabPane>

          <!-- 资金利润率分析 -->
          <ElTabPane label="资金利润率分析" name="fundRate">
            <FundRateTab
              v-model:chart-ref="fundRateChartRef"
              :loading="loading"
              :loading-progress="loadingProgress"
              :loading-total="loadingTotal"
              :cost-start-date="costStartDate"
              :cost-end-date="costEndDate"
              :cost-total-days="costTotalDays"
              :current-rate="currentRate"
              :current-rate-class="currentRateClass"
            />
          </ElTabPane>

          <!-- 目标利润反算 -->
          <ElTabPane label="目标利润反算" name="reverse">
            <div class="tab-content">
              <ReverseCalculationPanel
                :form-data="businessData._formData"
                @apply="handleApplyReverse"
              />

              <!-- 应用反算结果的确认按钮 -->
              <div v-if="pendingReverseResult" class="apply-confirmation">
                <div class="confirmation-header">
                  <i class="ri-information-line"></i>
                  <span>反算结果已准备好，是否应用到表单？</span>
                </div>
                <div class="confirmation-actions">
                  <ElButton type="success" size="large" @click="handleConfirmApply">
                    <i class="ri-check-line"></i>
                    应用到表单
                  </ElButton>
                  <ElButton size="large" @click="handleCancelApply">
                    <i class="ri-close-line"></i>
                    取消
                  </ElButton>
                </div>
              </div>
            </div>
          </ElTabPane>

          <!-- 总利润构成分析 -->
          <ElTabPane label="总利润构成分析" name="profitComposition">
            <ProfitCompositionTab
              v-model:chart-ref="profitCompositionChartRef"
              :loading="loading"
              :loading-progress="loadingProgress"
              :loading-total="loadingTotal"
              :cost-start-date="costStartDate"
              :cost-end-date="costEndDate"
              :cost-total-days="costTotalDays"
              :calculation-date-display="businessData?.calculationDateDisplay || '-'"
              :business-mode="businessData?.businessMode || ''"
              :client-service-fee-revenue="String(businessData?.clientServiceFeeRevenue ?? 0)"
              :exchange-rate-benefit="String(businessData?.exchangeRateBenefit ?? 0)"
              :other-fees-revenue="String(businessData?.otherFeesRevenue ?? 0)"
              :warehouse-fees-revenue="String(businessData?.warehouseFeesRevenue ?? 0)"
              :actual-net-profit="actualNetProfit"
              :actual-profit-class="actualProfitClass"
              :fund-revenue="fundRevenue"
              :profit-breakdown="profitBreakdown"
            />
          </ElTabPane>

          <!-- 敏感性分析 -->
          <ElTabPane label="敏感性分析" name="sensitivity">
            <SensitivityTab
              v-model:sensitivity-target="sensitivityTarget"
              v-model:display-metric="displayMetric"
              v-model:chart-ref="sensitivityChartRef"
              v-model:sensitivity-config="sensitivityConfig"
              :loading="loading"
              :loading-progress="loadingProgress"
              :loading-total="loadingTotal"
              :cost-start-date="costStartDate"
              :cost-end-date="costEndDate"
              :cost-total-days="costTotalDays"
              @recalculate="loadSensitivityData"
            />
          </ElTabPane>

          <!-- 交易频次分析 -->
          <ElTabPane label="交易频次分析" name="tradingFreq">
            <TradingFrequencyTab :business-data="businessData" />
          </ElTabPane>
        </ElTabs>
      </div>
    </div>
  </ErrorBoundary>
</template>

<script setup lang="ts">
  import { ref, onMounted, onUnmounted, computed, nextTick } from 'vue'
  import { ElMessage } from '@/utils/element'
  import type { TabPaneName } from '@/utils/element'
  import { clearCalculationCache } from '../utils/sensitivityAnalysis'
  import ErrorBoundary from '@/components/core/feedback/ErrorBoundary.vue'
  import type { ReverseCalculationResult } from '../utils/types/reverseTypes'
  import ReverseCalculationPanel from './ReverseCalculationPanel.vue'
  import TradingFrequencyTab from './TradingFrequencyTab.vue'
  import CostAnalysisTab from './tabs/CostAnalysisTab.vue'
  import FundRateTab from './tabs/FundRateTab.vue'
  import ProfitCompositionTab from './tabs/ProfitCompositionTab.vue'
  import SensitivityTab from './tabs/SensitivityTab.vue'
  import type { BusinessTableRow } from '../composables/sharedChartTypes'

  import { useCostChart } from '../composables/useCostChart'
  import { useFundRateChart } from '../composables/useFundRateChart'
  import { useProfitComposition } from '../composables/useProfitComposition'
  import { useSensitivityChart } from '../composables/useSensitivityChart'
  import { useTradingFrequencyChart } from '../composables/useTradingFrequencyChart'

  const props = defineProps<{
    businessData: BusinessTableRow
  }>()

  const emit = defineEmits<{
    close: []
    applyReverse: [result: ReverseCalculationResult]
  }>()

  // ─── 业务数据引用 ───────────────────────────────────────────────
  const businessData = computed(() => props.businessData)

  // ─── 标签页状态 ─────────────────────────────────────────────────
  const activeTab = ref('cost')
  const loading = ref(false)
  const loadingProgress = ref(0)
  const loadingTotal = ref(0)

  // ─── 反算相关 ───────────────────────────────────────────────────
  const pendingReverseResult = ref<ReverseCalculationResult | null>(null)

  // ─── Composables ────────────────────────────────────────────────

  const {
    chartMode,
    weightUnit,
    costChartRef,
    costStartDate,
    costEndDate,
    costTotalDays,
    totalCost,
    costPerTon,
    costPerKg,
    displayBreakdown,
    initCostChart,
    costChartInstance: getCostInstance
  } = useCostChart(businessData)

  const {
    fundRateChartRef,
    timeSeriesData,
    currentRate,
    currentRateClass,
    loadTimeSeriesData: _loadTimeSeriesData,
    disposeFundRateChart,
    resizeFundRateChart
  } = useFundRateChart(businessData)

  const {
    profitCompositionChartRef,
    profitCompositionTimeSeriesData,
    actualNetProfit,
    fundRevenue,
    actualProfitClass,
    profitBreakdown,
    loadProfitCompositionData: _loadProfitCompositionData,
    disposeProfitCompositionChart,
    resizeProfitCompositionChart
  } = useProfitComposition(businessData)

  const {
    sensitivityChartRef,
    sensitivityTimeSeriesData,
    sensitivityTarget,
    displayMetric,
    sensitivityConfig,
    loadSensitivityData: _loadSensitivityData,
    disposeSensitivityChart,
    resizeSensitivityChart
  } = useSensitivityChart(businessData)

  const { initFreqChart, disposeFreqChart, resizeFreqChart } = useTradingFrequencyChart(
    businessData,
    activeTab
  )

  // ─── 模板包装函数 ───────────────────────────────────────────────

  const loadSensitivityData = () => {
    _loadSensitivityData(loading, loadingProgress, loadingTotal)
  }

  // ─── 事件处理 ───────────────────────────────────────────────────

  const handleTabChange = async (tabName: TabPaneName) => {
    if (tabName === 'fundRate' && timeSeriesData.value.length === 0) {
      await _loadTimeSeriesData(loading, loadingProgress, loadingTotal)
    } else if (tabName === 'sensitivity' && sensitivityTimeSeriesData.value.length === 0) {
      await _loadSensitivityData(loading, loadingProgress, loadingTotal)
    } else if (
      tabName === 'profitComposition' &&
      profitCompositionTimeSeriesData.value.length === 0
    ) {
      await _loadProfitCompositionData(loading, loadingProgress, loadingTotal)
    } else if (tabName === 'tradingFreq') {
      await nextTick()
      initFreqChart()
    }
  }

  const handleApplyReverse = (result: ReverseCalculationResult) => {
    pendingReverseResult.value = result
    ElMessage.success('反算结果已准备好，请点击下方"应用到表单"按钮进行回填')
  }

  const handleConfirmApply = () => {
    if (!pendingReverseResult.value) return
    emit('applyReverse', pendingReverseResult.value)
    pendingReverseResult.value = null
  }

  const handleCancelApply = () => {
    pendingReverseResult.value = null
    ElMessage.info('已取消应用反算结果')
  }

  // ─── 生命周期 ───────────────────────────────────────────────────

  const handleResize = () => {
    resizeFundRateChart()
    resizeSensitivityChart()
    resizeProfitCompositionChart()
    resizeFreqChart()
    getCostInstance()?.resize()
  }

  onMounted(() => {
    initCostChart()
    window.addEventListener('resize', handleResize)
  })

  onUnmounted(() => {
    window.removeEventListener('resize', handleResize)
    clearCalculationCache()
    getCostInstance()?.dispose()
    disposeFundRateChart()
    disposeSensitivityChart()
    disposeProfitCompositionChart()
    disposeFreqChart()
  })
</script>

<style scoped lang="scss">
  .comprehensive-analysis-chart {
    padding: 20px;
    margin-top: 16px;
    background: linear-gradient(
      135deg,
      var(--el-color-primary) 0%,
      var(--el-color-primary-dark-2) 100%
    );
    border-radius: calc(var(--custom-radius) * 1rem + 4px);
    box-shadow: 0 8px 32px rgb(0 0 0 / 10%);
    animation: slideDown 0.3s ease-out;
  }

  @keyframes slideDown {
    from {
      opacity: 0;
      transform: translateY(-20px);
    }

    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  .chart-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 16px;
    margin-bottom: 20px;
    border-bottom: 2px solid rgb(255 255 255 / 20%);

    .header-left {
      display: flex;
      gap: 12px;
      align-items: center;
      color: white;

      i {
        font-size: 28px;
      }

      .title {
        font-size: 20px;
        font-weight: 600;
      }
    }

    .header-right {
      :deep(.el-button) {
        font-size: 16px;
        color: white;

        &:hover {
          color: rgb(255 255 255 / 80%);
        }
      }
    }
  }

  .chart-content {
    padding: 20px;
    background: var(--default-box-color, white);
    border-radius: calc(var(--custom-radius) * 1rem);

    :deep(.el-tabs__header) {
      margin-bottom: 20px;
    }

    :deep(.el-tabs__item) {
      font-size: 15px;
      font-weight: 500;
    }
  }

  .tab-content {
    min-height: 400px;
  }

  // 应用确认区域
  .apply-confirmation {
    padding: 24px;
    margin-top: 32px;
    background: linear-gradient(
      135deg,
      var(--el-color-success-light-9) 0%,
      var(--el-color-success-light-7) 100%
    );
    border: 2px solid var(--el-color-success-light-5);
    border-radius: 12px;
    animation: slideIn 0.3s ease-out;

    .confirmation-header {
      display: flex;
      gap: 12px;
      align-items: center;
      margin-bottom: 20px;
      font-size: 16px;
      font-weight: 600;
      color: var(--el-color-success);

      i {
        font-size: 24px;
      }
    }

    .confirmation-actions {
      display: flex;
      gap: 16px;
      justify-content: center;

      .el-button {
        min-width: 160px;
        height: 48px;
        font-size: 15px;
        font-weight: 600;
        border-radius: 24px;

        i {
          margin-right: 6px;
          font-size: 18px;
        }
      }
    }
  }

  @keyframes slideIn {
    from {
      opacity: 0;
      transform: translateY(-10px);
    }

    to {
      opacity: 1;
      transform: translateY(0);
    }
  }
</style>

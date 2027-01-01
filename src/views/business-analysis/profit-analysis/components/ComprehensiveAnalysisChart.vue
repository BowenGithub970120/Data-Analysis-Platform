<template>
  <ErrorBoundary fallback-title="综合分析图表加载失败">
    <div ref="rootRef" class="comprehensive-analysis-chart">
      <div class="chart-header">
        <div class="header-main">
          <div class="header-title">
            <span class="header-title__main">综合分析 · {{ factoryLabel }}</span>
            <span class="header-title__sub">
              计算日期 {{ calculationDateLabel }} · 持有 {{ holdingDaysLabel }} 天
            </span>
          </div>
          <div v-if="businessModeLabel || originCategoryLabel" class="header-tags">
            <span v-if="businessModeLabel" class="header-tag">{{ businessModeLabel }}</span>
            <span v-if="originCategoryLabel" class="header-tag is-neutral">
              {{ originCategoryLabel }}
            </span>
          </div>
        </div>

        <div v-if="headerKpis.length > 0" class="header-kpis">
          <div v-for="kpi in headerKpis" :key="kpi.label" class="kpi-chip">
            <span class="kpi-chip__label">{{ kpi.label }}</span>
            <span class="kpi-chip__value" :class="kpi.tone">{{ kpi.value }}</span>
          </div>
        </div>

        <div class="header-actions">
          <span class="tabs-hint">{{ viewRangeHint }}</span>
          <ElButton link @click="$emit('close')">
            <i class="ri-close-line"></i>
            收起
          </ElButton>
        </div>
      </div>

      <div class="chart-tabs">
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
              :total-cost="totalCost"
              :fund-revenue="fundRevenue"
              :assessment-rate="fundAssessmentRate"
            />
          </ElTabPane>

          <!-- 目标利润反算 -->
          <ElTabPane label="目标利润反算" name="reverse">
            <div class="analysis-grid" :class="{ 'is-single': !pendingReverseResult }">
              <AnalysisCard title="反算条件" sub="按目标净利润 / 净利率 / 资金利润率反推收费项">
                <ReverseCalculationPanel
                  :form-data="businessData._formData"
                  @apply="handleApplyReverse"
                />
              </AnalysisCard>

              <!-- 应用反算结果的确认信息 -->
              <AnalysisCard v-if="pendingReverseResult" title="反算结果" sub="待确认">
                <div class="apply-confirmation">
                  <div class="confirmation-header">
                    <i class="ri-information-line"></i>
                    <span>反算结果已准备好，是否应用到表单？</span>
                  </div>
                  <div class="confirmation-actions">
                    <ElButton type="success" @click="handleConfirmApply">
                      <i class="ri-check-line"></i>
                      应用到表单
                    </ElButton>
                    <ElButton @click="handleCancelApply">
                      <i class="ri-close-line"></i>
                      取消
                    </ElButton>
                  </div>
                  <p class="analysis-note">
                    确认后回写表单字段；取消则保留当前录入值，不修改任何数据。
                  </p>
                </div>
              </AnalysisCard>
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
              :ranking="sensitivityRanking"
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
  import {
    calculateCostSensitivityAnalysis,
    clearCalculationCache
  } from '../utils/sensitivityAnalysis'
  import ErrorBoundary from '@/components/core/feedback/ErrorBoundary.vue'
  import type { ReverseCalculationResult } from '../utils/types/reverseTypes'
  import ReverseCalculationPanel from './ReverseCalculationPanel.vue'
  import AnalysisCard from './analysis/AnalysisCard.vue'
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

  // ─── 头部展示字段（仅取现有字段做格式化，不新增计算） ───────────
  const factoryLabel = computed(() => props.businessData?.goodsFactoryNumber || '未知厂号')

  const calculationDateLabel = computed(() => props.businessData?.calculationDateDisplay || '-')

  const holdingDaysLabel = computed(() => props.businessData?.holdingPeriodDays || '-')

  /** 资金考核费率：仅从原始表单透出，供 Hero 展示与对照，不参与计算 */
  const fundAssessmentRate = computed(() => {
    const rate = props.businessData?._formData?.settlement?.fundAssessmentRate
    return typeof rate === 'number' ? rate : null
  })

  const businessModeLabel = computed(() => {
    const mode = props.businessData?.businessMode
    if (!mode) return ''
    return mode === 'agent' || mode === '代理' ? '代理' : '自营'
  })

  const originCategoryLabel = computed(() => {
    const country = props.businessData?._formData?.supplier?.country
    const category = props.businessData?.goodsCategory
    return [country, category].filter((item): item is string => Boolean(item)).join(' · ')
  })

  /** 头部关键指标：净利润 / 净利率 / 资金利润率（吨均利润无既有字段，按约束不渲染） */
  interface HeaderKpi {
    label: string
    value: string
    tone: 'is-up' | 'is-down' | ''
  }

  const headerKpis = computed<HeaderKpi[]>(() => {
    const row = props.businessData
    if (!row) return []

    const toneOf = (raw?: string): HeaderKpi['tone'] => {
      const numeric = Number.parseFloat(String(raw ?? '').replace(/,/g, ''))
      if (!Number.isFinite(numeric) || numeric === 0) return ''
      return numeric > 0 ? 'is-up' : 'is-down'
    }

    const kpis: HeaderKpi[] = []
    if (row.netProfit) {
      kpis.push({ label: '净利润', value: `¥${row.netProfit}`, tone: toneOf(row.netProfit) })
    }
    if (row.profitRate) {
      kpis.push({ label: '净利率', value: `${row.profitRate}%`, tone: toneOf(row.profitRate) })
    }
    if (row.fundProfitRate) {
      kpis.push({
        label: '资金利润率',
        value: `${row.fundProfitRate}%`,
        tone: toneOf(row.fundProfitRate)
      })
    }

    // 吨均利润 = 净利润 / 合同重量（两个字段均为既有数据，仅做除法展示）
    const weight = Number.parseFloat(
      String(row.purchaseWeight ?? row._formData?.purchase?.contractWeight ?? '')
    )
    const netProfit = Number.parseFloat(String(row.netProfit ?? '').replace(/,/g, ''))
    if (Number.isFinite(weight) && weight > 0 && Number.isFinite(netProfit)) {
      kpis.push({
        label: '吨均利润',
        value: `¥${(netProfit / weight).toFixed(0)}`,
        tone: netProfit > 0 ? 'is-up' : netProfit < 0 ? 'is-down' : ''
      })
    }
    return kpis
  })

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

  // ─── Tab 栏右侧视图区间说明 ─────────────────────────────────────
  const viewRangeHint = computed(() => {
    const start = costStartDate.value || '-'
    const end = costEndDate.value || '-'
    return `视图 · ${start} – ${end}（${costTotalDays.value || 0} 天）`
  })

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

  /** 敏感度排序：[{ name, elasticity }]，来自 calculateCostSensitivityAnalysis 的降序结果 */
  const sensitivityRanking = ref<Array<{ name: string; elasticity: number }>>([])

  const loadSensitivityData = async () => {
    await _loadSensitivityData(loading, loadingProgress, loadingTotal)

    const formData = businessData.value?._formData
    if (!formData) return

    try {
      const calculationDate = businessData.value?.calculationDate
        ? new Date(businessData.value.calculationDate)
        : undefined
      const results = await calculateCostSensitivityAnalysis(
        formData,
        calculationDate,
        sensitivityConfig.value
      )
      sensitivityRanking.value = results.map((item) => ({
        name: item.costName,
        elasticity: item.fundProfitRate.elasticity
      }))
    } catch (error) {
      console.error('加载敏感度排序失败:', error)
    }
  }

  // ─── 事件处理 ───────────────────────────────────────────────────

  const handleTabChange = async (tabName: TabPaneName) => {
    if (tabName === 'fundRate' && timeSeriesData.value.length === 0) {
      await _loadTimeSeriesData(loading, loadingProgress, loadingTotal)
    } else if (tabName === 'sensitivity' && sensitivityTimeSeriesData.value.length === 0) {
      await loadSensitivityData()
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

  /** 容器尺寸变化（Tab 切换、内容撑高、侧栏折叠）时重算画布，窗口 resize 事件覆盖不到这些场景 */
  const rootRef = ref<HTMLElement>()
  let resizeObserver: ResizeObserver | null = null
  let resizeFrame = 0

  onMounted(() => {
    initCostChart()
    window.addEventListener('resize', handleResize)
    if (typeof ResizeObserver !== 'undefined' && rootRef.value) {
      resizeObserver = new ResizeObserver(() => {
        if (resizeFrame) cancelAnimationFrame(resizeFrame)
        resizeFrame = requestAnimationFrame(() => {
          resizeFrame = 0
          handleResize()
        })
      })
      resizeObserver.observe(rootRef.value)
    }
  })

  onUnmounted(() => {
    window.removeEventListener('resize', handleResize)
    resizeObserver?.disconnect()
    resizeObserver = null
    if (resizeFrame) cancelAnimationFrame(resizeFrame)
    clearCalculationCache()
    getCostInstance()?.dispose()
    disposeFundRateChart()
    disposeSensitivityChart()
    disposeProfitCompositionChart()
    disposeFreqChart()
  })
</script>

<style scoped lang="scss">
  @use '../styles/analysis.scss' as *;

  .comprehensive-analysis-chart {
    margin-top: 16px;
    overflow: hidden;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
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

  // 头部：标题 + 标签 + 关键指标 + 收起
  .chart-header {
    display: flex;
    gap: 14px;
    align-items: center;
    padding: 14px 18px;
    border-bottom: 1px solid var(--default-border);
  }

  .header-main {
    display: flex;
    gap: 12px;
    align-items: center;
    min-width: 0;
  }

  .header-title {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
  }

  .header-title__main {
    font-size: 15px;
    font-weight: 600;
    color: var(--art-gray-900);
  }

  .header-title__sub {
    font-size: 12px;
    font-variant-numeric: tabular-nums;
    color: var(--art-gray-500);
  }

  .header-tags {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  // 标签：业务模式用主色淡底，国别/品类用中性底
  .header-tag {
    display: inline-flex;
    align-items: center;
    height: 20px;
    padding: 0 8px;
    font-size: 11.5px;
    color: var(--art-primary);
    background: color-mix(in oklch, var(--art-primary) 10%, transparent);
    border-radius: 4px;

    &.is-neutral {
      color: var(--art-gray-600);
      background: color-mix(in oklch, var(--art-gray-400) 16%, transparent);
    }
  }

  // 关键指标：紧凑分隔条，不切 Tab 也能看到结论
  .header-kpis {
    display: flex;
    gap: 1px;
    align-items: stretch;
    margin-left: auto;
    overflow: hidden;
    background: var(--default-border);
    border-radius: 8px;
  }

  .kpi-chip {
    display: flex;
    flex-direction: column;
    gap: 1px;
    min-width: 104px;
    padding: 7px 14px;
    background: var(--default-box-color);
  }

  .kpi-chip__label {
    font-size: 11px;
    color: var(--art-gray-500);
    white-space: nowrap;
  }

  .kpi-chip__value {
    font-size: 15px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--art-gray-900);
    letter-spacing: -0.2px;

    &.is-up {
      color: var(--state-success);
    }

    &.is-down {
      color: var(--state-error);
    }
  }

  .header-actions {
    flex: 0 0 auto;

    :deep(.el-button) {
      font-size: 12.5px;
      color: var(--art-gray-500);

      &:hover {
        color: var(--art-gray-900);
      }

      i {
        margin-right: 4px;
        font-size: 14px;
      }
    }
  }

  .chart-tabs {
    position: relative;

    :deep(.el-tabs__header) {
      padding: 0 14px;
      margin: 0;
    }

    :deep(.el-tabs__item) {
      font-size: 13px;
    }

    :deep(.el-tabs__content) {
      padding: 14px 14px 18px;
    }
  }

  // 视图区间说明：跟随头部右侧，不再压住 Tab 栏
  .tabs-hint {
    font-size: 11.5px;
    font-variant-numeric: tabular-nums;
    color: var(--art-gray-500);
    white-space: nowrap;
  }

  // 反算 Tab：无待确认结果时收为单栏
  .analysis-grid.is-single {
    grid-template-columns: minmax(0, 1fr);
  }

  // 反算面板自带卡片外框，嵌入分析卡后去掉重复外壳
  .analysis-grid .analysis-card :deep(.reverse-panel) {
    padding: 0;
    background: transparent;
    border-radius: 0;
    box-shadow: none;
  }

  // 应用确认区域：仅在有待确认结果时出现在右栏
  .apply-confirmation {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 12px;
    background: color-mix(in oklch, var(--state-success) 8%, transparent);
    border: 1px solid color-mix(in oklch, var(--state-success) 22%, transparent);
    border-radius: 6px;
    animation: slideIn 0.3s ease-out;

    .analysis-note {
      margin: 0;
    }
  }

  .confirmation-header {
    display: flex;
    gap: 8px;
    align-items: flex-start;
    font-size: 12.5px;
    font-weight: 500;
    line-height: 1.5;
    color: var(--state-success);

    i {
      margin-top: 1px;
      font-size: 14px;
    }
  }

  .confirmation-actions {
    display: flex;
    flex-direction: column;
    gap: 8px;

    :deep(.el-button) {
      width: 100%;
      margin-left: 0;
      font-size: 12.5px;

      i {
        margin-right: 4px;
        font-size: 14px;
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

  // 窄屏：收掉指标条与区间说明，保证标题与 Tab 完整
  @media (width <= 1080px) {
    .header-kpis {
      display: none;
    }

    .tabs-hint {
      display: none;
    }

    .chart-tabs :deep(.el-tabs__header) {
      padding-right: 0;
    }
  }
</style>

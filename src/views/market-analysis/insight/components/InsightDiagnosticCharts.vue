<template>
  <div v-if="hasAnyTimeSeriesDiagnostics" class="diagnostic-chart-section">
    <!-- 模型可见性 chips：默认全选，用户可按需关掉 -->
    <ModelVisibilityChips
      :candidate-model-keys="candidateModelKeys"
      :visible-model-keys="visibleModelKeys"
      :color-of="colorOf"
      :label-of="labelOf"
      :is-all-visible="isAllVisible"
      @toggle-model="visibility.toggleModel"
      @toggle-all="visibility.setAllVisible"
      @reset="visibility.resetToDefault"
    />

    <!-- P0-1: 残差诊断（直方图 + 时序图 并列） -->
    <div class="diagnostic-chart-grid">
      <DiagnosticChartCard
        title="残差分布对比"
        subtitle="各模型残差 KDE 密度曲线叠加"
        badge="KDE"
        empty-description="所选模型暂无可用的残差 KDE 数据"
        :is-empty="!hasMultiResiduals"
      >
        <div ref="histogramChartRef" class="echarts-container"></div>
      </DiagnosticChartCard>

      <DiagnosticChartCard
        title="残差时序对比"
        subtitle="各模型逐期残差叠加，零线参考"
        badge="Residual Timeline"
        empty-description="所选模型暂无可用的残差时序数据"
        :is-empty="!hasMultiResidualDates"
      >
        <div ref="residualTimelineChartRef" class="echarts-container"></div>
      </DiagnosticChartCard>
    </div>

    <!-- P0-2: 残差 ACF -->
    <div class="diagnostic-chart-grid">
      <DiagnosticChartCard
        title="残差自相关对比 (ACF)"
        subtitle="各模型残差 ACF 柱状图分组"
        badge="ACF"
        empty-description="所选模型暂无可用的残差 ACF 数据"
        :is-empty="!hasMultiResidualAcf"
      >
        <div ref="residualAcfChartRef" class="echarts-container"></div>
      </DiagnosticChartCard>

      <DiagnosticChartCard
        title="滚动预测绝对误差对比"
        subtitle="各模型逐期 |预测−实际| 折线叠加"
        badge="MAE Compare"
        empty-description="所选模型暂无可用的滚动误差数据"
        :is-empty="!hasMultiRollingAe"
      >
        <div ref="rollingAeChartRef" class="echarts-container"></div>
      </DiagnosticChartCard>
    </div>

    <!-- P1-1 / P1-2: 原始序列 ACF/PACF + 相空间 -->
    <div class="diagnostic-chart-grid">
      <DiagnosticChartCard
        title="原始序列 ACF & PACF 对比"
        subtitle="各模型序列自相关与偏自相关分组"
        badge="ACF/PACF"
        empty-description="所选模型暂无可用的序列 ACF/PACF 数据"
        :is-empty="!hasMultiSeriesAcf"
      >
        <div ref="acfpacfChartRef" class="echarts-container"></div>
      </DiagnosticChartCard>

      <DiagnosticChartCard
        title="相空间对比"
        subtitle="各模型 y_t vs y_{t-1} 散点"
        badge="Phase Space"
        empty-description="所选模型暂无可用的相空间数据"
        :is-empty="!hasMultiPhaseSpace"
      >
        <div ref="phaseSpaceChartRef" class="echarts-container"></div>
      </DiagnosticChartCard>
    </div>

    <!-- P1-3 / P2-2: Q-Q + 滞后项系数 -->
    <div class="diagnostic-chart-grid">
      <DiagnosticChartCard
        title="Q-Q 正态检验对比"
        subtitle="各模型样本分位数 vs 理论正态分位数"
        badge="Q-Q Plot"
        empty-description="所选模型样本量不足（需≥3），无法生成 Q-Q 图"
        :is-empty="!hasMultiQQ"
      >
        <div ref="qqChartRef" class="echarts-container"></div>
      </DiagnosticChartCard>

      <DiagnosticChartCard
        v-if="hasMultiLagCoefficients"
        title="滞后项系数对比"
        subtitle="各模型滞后项系数分组柱状图"
        badge="Lag Coeff"
        empty-description=""
        :is-empty="false"
      >
        <div ref="lagCoefChartRef" class="echarts-container"></div>
      </DiagnosticChartCard>
    </div>

    <!-- 联动下钻提示 -->
    <div v-if="showDrilldownHint" class="diagnostic-drilldown-hint">
      <ElTag size="small" type="info" closable @close="showDrilldownHint = false">
        点击图表数据点可联动偏差复盘表
      </ElTag>
    </div>
  </div>

  <!-- 至少有一个时间序列族模型无诊断数据 -->
  <div v-else-if="candidateModelKeys.length > 0" class="diagnostic-not-applicable">
    <ElCard shadow="never" class="art-custom-card">
      <ElEmpty description="当前所选模型中暂无时间序列族诊断数据。" :image-size="60" />
    </ElCard>
  </div>

  <!-- 无任何候选模型 -->
  <div v-else class="diagnostic-not-applicable">
    <ElCard shadow="never" class="art-custom-card">
      <ElEmpty description="暂无模型诊断数据，请先完成模型训练。" :image-size="60" />
    </ElCard>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import { ElCard, ElEmpty, ElTag } from 'element-plus'
  import type { ModelDiagnosticsMap } from '@/api/market/market-insight'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { useMultiModelVisibility } from '../composables/useMultiModelVisibility'
  import { useMultiModelChartRenderer } from '../composables/useMultiModelChartRenderer'
  import DiagnosticChartCard from './DiagnosticChartCard.vue'
  import ModelVisibilityChips from './ModelVisibilityChips.vue'

  const props = defineProps<{
    /** 多模型诊断数据：modelKey → 该模型完整诊断 */
    diagnosticsMap: ModelDiagnosticsMap | null | undefined
    /** 可选：用于在 chips 显示人类可读名（默认从 store.modelDetailMap 取 model_name） */
    labelResolver?: (key: string) => string
  }>()

  const emit = defineEmits<{
    (e: 'drilldown', payload: { chartType: string; dataPoint: Record<string, unknown> }): void
  }>()

  const store = useMarketInsightStore()

  // ── 透传 prop 为 ComputedRef，喂给 composable ───────────────
  const _map = computed<ModelDiagnosticsMap>(() => props.diagnosticsMap ?? {})

  /** 默认 label 解析：store.modelDetailMap[modelKey].model_name → fallback 到 modelKey */
  const labelFromStore = (key: string): string => {
    const detail = store.modelDetailMap?.[key]
    return detail?.model_name || key
  }

  const visibility = useMultiModelVisibility(_map, {
    labelResolver: props.labelResolver ?? labelFromStore
  })

  // 暴露给模板使用
  const { candidateModelKeys, visibleModelKeys, colorOf, labelOf, isAllVisible } = visibility

  const showDrilldownHint = ref(true)

  // ── 多模型图渲染（共享同一组 chart instances）────────────
  const {
    histogramChartRef,
    residualTimelineChartRef,
    residualAcfChartRef,
    rollingAeChartRef,
    acfpacfChartRef,
    phaseSpaceChartRef,
    qqChartRef,
    lagCoefChartRef,
    hasMultiResiduals,
    hasMultiResidualDates,
    hasMultiResidualAcf,
    hasMultiRollingAe,
    hasMultiSeriesAcf,
    hasMultiPhaseSpace,
    hasMultiQQ,
    hasMultiLagCoefficients,
    hasAnyTimeSeriesDiagnostics
  } = useMultiModelChartRenderer(
    _map,
    {
      visibleModelKeys: visibility.visibleModelKeys,
      colorOf: visibility.colorOf,
      labelOf: visibility.labelOf
    },
    (payload) => emit('drilldown', payload)
  )
</script>

<style lang="scss" scoped>
  @use '@/views/market-analysis/insight/styles/diagnostic-charts' as *;
</style>

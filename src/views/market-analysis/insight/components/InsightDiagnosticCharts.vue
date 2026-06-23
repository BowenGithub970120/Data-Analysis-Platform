<template>
  <div class="diagnostic-chart-section" v-if="isTimeSeries">
    <!-- P0-1: 残差诊断（直方图 + 时序图 并列） -->
    <div class="diagnostic-chart-grid">
      <DiagnosticChartCard
        title="残差分布直方图"
        subtitle="残差频数分布与KDE密度曲线"
        badge="Histogram"
        empty-description="暂无可用的残差数据"
        :is-empty="!hasResiduals"
      >
        <div class="echarts-container" ref="histogramChartRef"></div>
      </DiagnosticChartCard>

      <DiagnosticChartCard
        title="残差时序图"
        subtitle="逐期残差，零线参考"
        badge="Residual Timeline"
        empty-description="暂无可用的残差时序数据"
        :is-empty="!hasResidualDates"
      >
        <div class="echarts-container" ref="residualTimelineChartRef"></div>
      </DiagnosticChartCard>
    </div>

    <!-- P0-2: 残差 ACF -->
    <div class="diagnostic-chart-grid">
      <DiagnosticChartCard
        title="残差自相关 (ACF)"
        subtitle="检验残差白噪声，虚线为95%置信带"
        badge="ACF"
        empty-description="暂无可用的ACF数据"
        :is-empty="!hasResidualAcf"
      >
        <div class="echarts-container" ref="residualAcfChartRef"></div>
      </DiagnosticChartCard>

      <DiagnosticChartCard
        title="滚动预测绝对误差"
        :subtitle="'逐期 |预测−实际|，虚线为MAE'"
        :badge="'MAE: ' + (diagnostics.rolling_ae_mae?.toFixed(0) ?? '—')"
        empty-description="暂无可用的滚动误差数据"
        :is-empty="!hasRollingAe"
      >
        <div class="echarts-container" ref="rollingAeChartRef"></div>
      </DiagnosticChartCard>
    </div>

    <!-- P1-1: ACF + PACF 原始序列 -->
    <div class="diagnostic-chart-grid">
      <DiagnosticChartCard
        title="原始序列 ACF & PACF"
        subtitle="识别序列自回归与偏自相关结构"
        badge="ACF/PACF"
        empty-description="暂无可用的序列ACF/PACF数据"
        :is-empty="!hasSeriesAcf"
      >
        <div class="echarts-container" ref="acfpacfChartRef"></div>
      </DiagnosticChartCard>

      <DiagnosticChartCard
        title="相空间图"
        subtitle="y_t vs y_{t-1}，虚线为线性回归"
        badge="Phase Space"
        empty-description="暂无可用的相空间数据"
        :is-empty="!hasPhaseSpace"
      >
        <div class="echarts-container" ref="phaseSpaceChartRef"></div>
      </DiagnosticChartCard>
    </div>

    <!-- P1-3: Q-Q 图 (前端计算) -->
    <div class="diagnostic-chart-grid">
      <DiagnosticChartCard
        title="Q-Q 正态检验图"
        subtitle="样本分位数 vs 理论正态分位数，检测残差正态性"
        badge="Q-Q Plot"
        empty-description="样本量不足（需≥3），无法生成Q-Q图"
        :is-empty="!hasResidualsForQQ"
      >
        <div class="echarts-container" ref="qqChartRef"></div>
      </DiagnosticChartCard>

      <!-- P2-2: 滞后项系数 -->
      <DiagnosticChartCard
        v-if="hasLagCoefficients"
        title="滞后项系数"
        subtitle="各滞后阶数的系数估计及置信区间"
        badge="Lag Coeff"
        empty-description=""
        :is-empty="false"
      >
        <div class="echarts-container" ref="lagCoefChartRef"></div>
      </DiagnosticChartCard>
    </div>

    <!-- P2-1: Bootstrap 置信区间（独占整行） -->
    <div class="diagnostic-chart-grid" v-if="bootstrap">
      <DiagnosticChartCard
        title="Bootstrap 预测置信区间"
        :subtitle="'基于残差重采样 (N=' + bootstrap.n_iterations + ') 的 ' + (bootstrap.confidence_level * 100).toFixed(0) + '% 置信带'"
        badge="Bootstrap"
        empty-description=""
        :is-empty="false"
        :full-width="true"
      >
        <div class="echarts-container" ref="bootstrapChartRef"></div>
      </DiagnosticChartCard>
    </div>

    <!-- P2-3: 联动下钻提示 -->
    <div class="diagnostic-drilldown-hint" v-if="showDrilldownHint">
      <ElTag size="small" type="info" @close="showDrilldownHint = false" closable>
        点击图表数据点可联动偏差复盘表
      </ElTag>
    </div>
  </div>

  <!-- 非时间序列族：不渲染图表区 -->
  <div v-else-if="diagnostics && !diagnostics.is_time_series" class="diagnostic-not-applicable">
    <ElCard shadow="never" class="art-custom-card">
      <ElEmpty
        :description="'当前模型「' + diagnostics.model_family + '」不属于时间序列族，不提供诊断图表。'"
        :image-size="60"
      />
    </ElCard>
  </div>

  <!-- 无诊断数据 -->
  <div v-else class="diagnostic-not-applicable">
    <ElCard shadow="never" class="art-custom-card">
      <ElEmpty description="暂无模型诊断数据，请先完成模型训练。" :image-size="60" />
    </ElCard>
  </div>
</template>

<script setup lang="ts">
import { toRef } from 'vue'
import { ElCard, ElEmpty, ElTag } from 'element-plus'
import type { ModelDiagnosticsData, BootstrapBandData } from '@/api/market/market-insight'
import { useDiagnosticChartRenderer } from '../composables/useDiagnosticChartRenderer'
import DiagnosticChartCard from './DiagnosticChartCard.vue'

const props = defineProps<{
  diagnostics: ModelDiagnosticsData | null | undefined
  bootstrap?: BootstrapBandData | null
}>()

const emit = defineEmits<{
  (e: 'drilldown', payload: { chartType: string; dataPoint: Record<string, unknown> }): void
}>()

const {
  histogramChartRef,
  residualTimelineChartRef,
  residualAcfChartRef,
  rollingAeChartRef,
  acfpacfChartRef,
  phaseSpaceChartRef,
  qqChartRef,
  bootstrapChartRef,
  lagCoefChartRef,
  isTimeSeries,
  hasResiduals,
  hasResidualDates,
  hasResidualAcf,
  hasRollingAe,
  hasSeriesAcf,
  hasPhaseSpace,
  hasResidualsForQQ,
  hasLagCoefficients,
  showDrilldownHint
} = useDiagnosticChartRenderer(
  toRef(props, 'diagnostics'),
  toRef(props, 'bootstrap'),
  emit
)
</script>

<style lang="scss" scoped>
@use '@/views/market-analysis/insight/styles/diagnostic-charts' as *;
</style>

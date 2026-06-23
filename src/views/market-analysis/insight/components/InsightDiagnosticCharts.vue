<template>
  <!-- 时间序列族多模型诊断（按"残差基础分析 → 自相关与误差 → 序列与正态性"分组） -->
  <div v-if="hasAnyTimeSeriesDiagnostics" class="diagnostic-chart-section">
    <!-- §0 模型可见性 chips：默认全选，用户可按需关掉 -->
    <div class="diagnostic-chart-section__toolbar">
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
    </div>

    <!-- §1 残差基础分析 -->
    <section v-if="hasResidualSection" class="diagnostic-section">
      <header class="diagnostic-section__header">
        <span class="diagnostic-section__index">01</span>
        <div class="diagnostic-section__title-group">
          <h3 class="diagnostic-section__title">残差基础分析</h3>
          <p class="diagnostic-section__desc"
            >观察残差的分布形态与时序结构，理想情况下残差应近似白噪声</p
          >
        </div>
      </header>
      <div class="diagnostic-chart-grid">
        <DiagnosticChartCard
          title="残差分布对比"
          subtitle="各模型残差 KDE 密度曲线叠加，越接近正态分布越好"
          badge="KDE"
          empty-description="所选模型暂无可用的残差 KDE 数据"
          :is-empty="!hasMultiResiduals"
        >
          <div ref="histogramChartRef" class="echarts-container"></div>
        </DiagnosticChartCard>
        <DiagnosticChartCard
          title="残差时序对比"
          subtitle="各模型逐期残差叠加，零线为参考；残差围绕零波动即合格"
          badge="Residual Timeline"
          empty-description="所选模型暂无可用的残差时序数据"
          :is-empty="!hasMultiResidualDates"
        >
          <div ref="residualTimelineChartRef" class="echarts-container"></div>
        </DiagnosticChartCard>
      </div>
    </section>

    <!-- §2 自相关与误差演化 -->
    <section v-if="hasAutocorrSection" class="diagnostic-section">
      <header class="diagnostic-section__header">
        <span class="diagnostic-section__index">02</span>
        <div class="diagnostic-section__title-group">
          <h3 class="diagnostic-section__title">自相关与误差演化</h3>
          <p class="diagnostic-section__desc"
            >ACF 判断残差是否仍含未解释结构；滚动绝对误差反映稳定性</p
          >
        </div>
      </header>
      <div class="diagnostic-chart-grid">
        <DiagnosticChartCard
          title="残差自相关对比 (ACF)"
          subtitle="各模型残差 ACF 柱状图分组，柱条超出 95% 置信带即为显著"
          badge="ACF"
          empty-description="所选模型暂无可用的残差 ACF 数据"
          :is-empty="!hasMultiResidualAcf"
        >
          <div ref="residualAcfChartRef" class="echarts-container"></div>
        </DiagnosticChartCard>
        <DiagnosticChartCard
          title="滚动预测绝对误差对比"
          subtitle="各模型逐期 |预测−实际| 折线叠加，水平线为该模型 MAE"
          badge="MAE Compare"
          empty-description="所选模型暂无可用的滚动误差数据"
          :is-empty="!hasMultiRollingAe"
        >
          <div ref="rollingAeChartRef" class="echarts-container"></div>
        </DiagnosticChartCard>
      </div>
    </section>

    <!-- §3 序列结构与正态性 -->
    <section v-if="hasNormalitySection" class="diagnostic-section">
      <header class="diagnostic-section__header">
        <span class="diagnostic-section__index">03</span>
        <div class="diagnostic-section__title-group">
          <h3 class="diagnostic-section__title">序列结构与正态性</h3>
          <p class="diagnostic-section__desc"
            >ACF/PACF 看序列相关结构；相空间看动力系统；Q-Q 图判断残差正态性</p
          >
        </div>
      </header>
      <div class="diagnostic-chart-grid">
        <DiagnosticChartCard
          title="原始序列 ACF & PACF 对比"
          subtitle="各模型序列自相关与偏自相关分组，2N 条柱并列"
          badge="ACF/PACF"
          empty-description="所选模型暂无可用的序列 ACF/PACF 数据"
          :is-empty="!hasMultiSeriesAcf"
        >
          <div ref="acfpacfChartRef" class="echarts-container"></div>
        </DiagnosticChartCard>
        <DiagnosticChartCard
          title="相空间对比"
          subtitle="各模型 y_t vs y_{t-1} 散点叠加，反映序列动力学结构"
          badge="Phase Space"
          empty-description="所选模型暂无可用的相空间数据"
          :is-empty="!hasMultiPhaseSpace"
        >
          <div ref="phaseSpaceChartRef" class="echarts-container"></div>
        </DiagnosticChartCard>
      </div>
      <div v-if="hasMultiSeriesAcf || hasMultiPhaseSpace" class="diagnostic-chart-grid">
        <DiagnosticChartCard
          title="Q-Q 正态检验对比"
          subtitle="各模型样本分位数 vs 理论正态分位数；点越靠近 45° 参考线越接近正态"
          badge="Q-Q Plot"
          empty-description="所选模型样本量不足（需≥3），无法生成 Q-Q 图"
          :is-empty="!hasMultiQQ"
        >
          <div ref="qqChartRef" class="echarts-container"></div>
        </DiagnosticChartCard>
        <DiagnosticChartCard
          v-if="hasMultiLagCoefficients"
          title="滞后项系数对比"
          subtitle="各模型滞后项系数分组柱状图，仅 AR 族 / SARIMA 族有结果"
          badge="Lag Coeff"
          empty-description="当前所选模型均无滞后项系数"
          :is-empty="false"
        >
          <div ref="lagCoefChartRef" class="echarts-container"></div>
        </DiagnosticChartCard>
        <div v-else class="diagnostic-section__info-card">
          <div class="info-card">
            <div class="info-card__icon">i</div>
            <div class="info-card__body">
              <strong>滞后项系数说明</strong>
              <p
                >滞后项系数仅 ARIMA / SARIMA / 自回归
                等含自回归结构的模型会输出。若当前所选模型均不包含该结构，此图不展示。</p
              >
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- §4 预测置信区间（Bootstrap 重采样 → 全部 15 模型同图对比） -->
    <section v-if="hasBootstrapSection" class="diagnostic-section">
      <header class="diagnostic-section__header">
        <span class="diagnostic-section__index">04</span>
        <div class="diagnostic-section__title-group">
          <h3 class="diagnostic-section__title">预测置信区间</h3>
          <p class="diagnostic-section__desc"
            >基于残差 Bootstrap 重采样（100 轮）得到 95% 置信区间，颜色对应模型主色</p
          >
        </div>
      </header>
      <div class="diagnostic-chart-grid">
        <DiagnosticChartCard
          title="Bootstrap 预测置信区间"
          subtitle="各模型未来若干期点预测 + 95% 置信带叠加；同色域不同模型用透明度区分"
          badge="Bootstrap"
          empty-description="所选模型预测值数据不足（需≥2 期），无法生成 Bootstrap 置信区间"
          :is-empty="!hasMultiBootstrap"
        >
          <div ref="bootstrapChartRef" class="echarts-container"></div>
        </DiagnosticChartCard>
        <div class="diagnostic-section__info-card">
          <div class="info-card">
            <div class="info-card__icon">i</div>
            <div class="info-card__body">
              <strong>Bootstrap 说明</strong>
              <p
                >对每个模型的残差做有放回抽样，加到点预测上模拟若干次未来路径，取 2.5% / 97.5%
                分位数作为 95% 置信区间。区间越窄代表模型越稳定。</p
              >
            </div>
          </div>
        </div>
      </div>
    </section>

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
    bootstrapChartRef,
    hasMultiResiduals,
    hasMultiResidualDates,
    hasMultiResidualAcf,
    hasMultiRollingAe,
    hasMultiSeriesAcf,
    hasMultiPhaseSpace,
    hasMultiQQ,
    hasMultiLagCoefficients,
    hasMultiBootstrap,

    candidateHasResiduals,
    candidateHasResidualDates,
    candidateHasResidualAcf,
    candidateHasRollingAe,
    candidateHasSeriesAcf,
    candidateHasPhaseSpace,
    candidateHasQQ,
    candidateHasLagCoefficients,
    candidateHasBootstrap,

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

  /** 各小节是否有可展示内容（用于按需隐藏整段） */
  // 使用 candidate 系列变量，确保全不选时 DOM 结构保留（不导致图表消失），而是内部触发 isEmpty 占位
  const hasResidualSection = computed(
    () => candidateHasResiduals.value || candidateHasResidualDates.value
  )
  const hasAutocorrSection = computed(
    () => candidateHasResidualAcf.value || candidateHasRollingAe.value
  )
  const hasNormalitySection = computed(
    () =>
      candidateHasSeriesAcf.value ||
      candidateHasPhaseSpace.value ||
      candidateHasQQ.value ||
      candidateHasLagCoefficients.value
  )
  /** §4 预测置信区间：是否显示 */
  const hasBootstrapSection = computed(() => candidateHasBootstrap.value)
</script>

<style lang="scss" scoped>
  .diagnostic-chart-section {
    display: flex;
    flex-direction: column;
    gap: 20px;
    margin-bottom: 16px;

    &__toolbar {
      position: sticky;
      top: 0;
      z-index: 5;
      background: var(--el-bg-color-page);
      padding: 4px 0;
    }
  }

  .diagnostic-chart-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 16px;

    @media (max-width: 1024px) {
      grid-template-columns: 1fr;
    }
  }

  .diagnostic-section {
    display: flex;
    flex-direction: column;
    gap: 12px;

    &__header {
      display: flex;
      align-items: center;
      gap: 12px;
      padding-bottom: 8px;
      border-bottom: 1px dashed var(--el-border-color-lighter);
    }

    &__index {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 32px;
      height: 32px;
      border-radius: 6px;
      background: linear-gradient(
        135deg,
        var(--el-color-primary-light-5) 0%,
        var(--el-color-primary) 100%
      );
      color: #fff;
      font-weight: 700;
      font-size: 13px;
      font-family: var(--el-font-family-monospace, monospace);
      flex-shrink: 0;
    }

    &__title-group {
      display: flex;
      flex-direction: column;
      gap: 2px;
    }

    &__title {
      margin: 0;
      font-size: 15px;
      font-weight: 600;
      color: var(--el-text-color-primary);
      line-height: 1.4;
    }

    &__desc {
      margin: 0;
      font-size: 12px;
      color: var(--el-text-color-secondary);
      line-height: 1.5;
    }

    &__info-card {
      min-height: 320px;
    }
  }

  .info-card {
    display: flex;
    gap: 12px;
    padding: 16px 20px;
    height: 100%;
    min-height: 320px;
    align-items: flex-start;
    background: var(--el-fill-color-blank);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 6px;

    &__icon {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 28px;
      height: 28px;
      border-radius: 50%;
      background: var(--el-color-info-light-9);
      color: var(--el-color-info);
      font-weight: 700;
      font-style: italic;
      flex-shrink: 0;
    }

    &__body {
      display: flex;
      flex-direction: column;
      gap: 6px;
      font-size: 12px;
      line-height: 1.6;
      color: var(--el-text-color-regular);

      strong {
        font-size: 13px;
        color: var(--el-text-color-primary);
      }

      p {
        margin: 0;
      }
    }
  }

  .diagnostic-drilldown-hint {
    display: flex;
    justify-content: center;
    margin-top: 4px;
  }

  :deep(.echarts-container) {
    width: 100%;
    height: 320px;
  }
</style>

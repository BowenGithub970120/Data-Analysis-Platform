<template>
  <!-- eslint-disable vue/no-mutating-props -->
  <!-- 因子分析面板 -->
  <FactorAnalysisPanel />

  <ElCard shadow="never" class="art-custom-card mb-4 chart-card">
    <template #header>
      <div class="panel-header panel-header--stack">
        <div>
          <span>季节分解诊断</span>
          <span class="panel-subtitle"
            >行情叙事视角 · 趋势项 / 季节项 / 残差冲击对进口量的业务含义</span
          >
        </div>
        <div class="seasonal-header-actions">
          <span class="panel-badge panel-badge--insight-layer">Insight 层</span>
          <ElTreeSelect
            v-model="store.selectedSeasonalSeries"
            multiple
            show-checkbox
            check-on-click-node
            :data="featureColumnTree"
            :render-after-expand="false"
            class="seasonal-selector"
            placeholder="选择分解序列"
            node-key="value"
            :props="{ label: 'label', children: 'children' }"
            collapse-tags
            collapse-tags-tooltip
            :max-collapse-tags="3"
          />
          <button class="settings-trigger" type="button" @click="store.settingsPanelVisible = true"
            >调整分解设置</button
          >
        </div>
      </div>
    </template>
    <div class="seasonal-layout seasonal-layout--stacked">
      <div class="chart-shell chart-shell--seasonal-wrap">
        <ChartErrorBoundary chart-name="季节分解诊断">
          <div ref="localSeasonalChartRef" class="chart-shell chart-shell--seasonal"></div>
        </ChartErrorBoundary>
      </div>
    </div>
  </ElCard>
</template>

<script setup lang="ts">
  // @ts-nocheck
  /* eslint-disable vue/no-mutating-props */
  import { onMounted, ref } from 'vue'
  import FactorAnalysisPanel from '@/components/market-insight/FactorAnalysisPanel.vue'
  import ChartErrorBoundary from './ChartErrorBoundary.vue'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { useInsightFormatters } from '../composables/useInsightFormatters'
  import { useInsightComputed } from '../composables/useInsightComputed'
  import type { useInsightCharts } from '../composables/useInsightCharts'

  const props = defineProps<{
    chartsModule: ReturnType<typeof useInsightCharts>
    actionsModule: {
      calculateForecastHorizon: (selectedTargetMonth?: string | string[]) => number
    }
  }>()

  const store = useMarketInsightStore()
  const { buildMonthRangeFromList } = useInsightFormatters()

  const computedResults = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: props.actionsModule.calculateForecastHorizon
  })

  const { featureColumnTree, currentSeasonalLabel } = computedResults

  // Vue 3 模板 ref 必须通过本地变量接收，再塞给 chartsModule.seasonalChartRef
  // 模板中 ref="localSeasonalChartRef" 会自动绑定到这个本地 ref
  const localSeasonalChartRef = ref<HTMLElement | null>(null)

  onMounted(() => {
    // 将真实 DOM 元素传递给 chartsModule，这样 initSeasonalChart 才能拿到容器
    if (localSeasonalChartRef.value) {
      props.chartsModule.seasonalChartRef.value = localSeasonalChartRef.value
    }
  })
</script>

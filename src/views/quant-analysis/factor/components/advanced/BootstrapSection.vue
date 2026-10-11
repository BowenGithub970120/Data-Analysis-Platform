<template>
  <div v-if="result || loading" class="glass-card p-4 mb-4">
    <div class="ap-section-header">
      <h4 class="sp-section-title"><i class="ri-shuffle-line" /> Bootstrap IC 检验</h4>
      <span
        v-if="result"
        class="ap-phase-badge"
        :class="result.bootstrap.significant ? 'ap-phase-badge--stable' : 'ap-phase-badge--unknown'"
      >
        {{ result.bootstrap.significant ? 'p < 0.05 显著' : 'p ≥ 0.05 不显著' }}
      </span>
      <el-button
        size="small"
        :type="loading ? 'info' : 'warning'"
        plain
        :loading="loading"
        @click="run"
      >
        {{ loading ? '计算中...' : '运行' }}
      </el-button>
    </div>

    <div v-if="result" class="ap-bootstrap-stats">
      <div class="ap-kpi-row">
        <div class="ap-kpi-item">
          <span class="ap-kpi-label">观测 IC 均值</span>
          <span class="ap-kpi-value">{{ result.bootstrap.observed_mean?.toFixed(4) ?? '-' }}</span>
        </div>
        <div class="ap-kpi-item">
          <span class="ap-kpi-label">Bootstrap 均值</span>
          <span class="ap-kpi-value">{{ result.bootstrap.bootstrap_mean?.toFixed(4) ?? '-' }}</span>
        </div>
        <div class="ap-kpi-item">
          <span class="ap-kpi-label">p-value</span>
          <span class="ap-kpi-value" :class="pValueClass">{{
            result.bootstrap.p_value?.toFixed(4) ?? '-'
          }}</span>
        </div>
        <div class="ap-kpi-item">
          <span class="ap-kpi-label">95% CI</span>
          <span class="ap-kpi-value">
            [{{ result.bootstrap.ci_lower?.toFixed(4) ?? '-' }},
            {{ result.bootstrap.ci_upper?.toFixed(4) ?? '-' }}]
          </span>
        </div>
      </div>
    </div>

    <div ref="chartRef" class="sp-chart"></div>
  </div>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  import { ref, computed, nextTick, onBeforeUnmount } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { ElMessage } from '@/utils/element'
  import { factorApi } from '@/api/quant/factor'

  const props = defineProps<{
    symbol: string
    factorName: string
    period: string
    count: number
    forwardDays: number
  }>()

  const emit = defineEmits<{ complete: [] }>()

  const loading = ref(false)
  const result = ref<Awaited<ReturnType<typeof factorApi.bootstrapAnalysis>> | null>(null)
  const chartRef = ref<HTMLElement>()
  let chart: ReturnType<typeof echarts.init> | null = null

  const pValueClass = computed(() => {
    const p = result.value?.bootstrap.p_value
    if (p == null) return ''
    return p < 0.05 ? 'ic-positive' : 'ic-negative'
  })

  function safeInit(): ReturnType<typeof echarts.init> | null {
    const el = chartRef.value
    if (!el) return null
    if (chart) chart.dispose()
    const { clientWidth, clientHeight } = el
    if (clientWidth > 0 && clientHeight > 0) return echarts.init(el)
    return null
  }

  function renderChart() {
    if (!chartRef.value || !result.value) return
    chart = safeInit()
    if (!chart) return

    const dist = result.value.bootstrap.distribution
    if (!dist || dist.length === 0) return

    const xData = dist.map((d) =>
      typeof d[0] === 'number' ? (d[0] as number).toFixed(3) : String(d[0])
    )
    const yData = dist.map((d) => d[1] as number)

    const observed = result.value.bootstrap.observed_mean
    const ciLower = result.value.bootstrap.ci_lower
    const ciUpper = result.value.bootstrap.ci_upper

    const markLineData: Array<Record<string, unknown>> = []
    if (observed != null) {
      markLineData.push({
        xAxis: observed.toFixed(3),
        lineStyle: { color: 'var(--art-error)', type: 'solid', width: 2 },
        label: { formatter: `观测值 ${observed.toFixed(3)}`, fontSize: 10 }
      })
    }
    if (ciLower != null) {
      markLineData.push({
        xAxis: ciLower.toFixed(3),
        lineStyle: { color: getCssVar('--art-warning') || '#f59e0b', type: 'dashed', width: 1 },
        label: { formatter: 'CI下界', fontSize: 9 }
      })
    }
    if (ciUpper != null) {
      markLineData.push({
        xAxis: ciUpper.toFixed(3),
        lineStyle: { color: getCssVar('--art-warning') || '#f59e0b', type: 'dashed', width: 1 },
        label: { formatter: 'CI上界', fontSize: 9 }
      })
    }

    chart.setOption({
      tooltip: {
        trigger: 'axis',
        formatter: (p: Array<{ name?: string; value?: number }>) =>
          `IC均值: ${p[0]?.name}, 密度: ${(p[0]?.value ?? 0).toFixed(2)}`
      },
      grid: { left: '10%', right: '4%', top: '8%', bottom: '15%' },
      xAxis: { type: 'category', data: xData, axisLabel: { rotate: 30, fontSize: 9 } },
      yAxis: { type: 'value', name: '密度' },
      series: [
        {
          type: 'bar',
          data: yData,
          itemStyle: { color: getCssVar('--chart-8') || '#6366f1', borderRadius: [3, 3, 0, 0] },
          markLine: { silent: true, data: markLineData, symbol: 'none' }
        }
      ]
    })
  }

  async function run() {
    loading.value = true
    result.value = null
    try {
      const res = await factorApi.bootstrapAnalysis({
        symbol: props.symbol,
        factor_name: props.factorName,
        period: props.period,
        count: Math.max(props.count, 250),
        forward_days: props.forwardDays
      })
      result.value = res
      emit('complete')
      ElMessage.success('Bootstrap 检验完成')
      await nextTick()
      renderChart()
    } catch (err: unknown) {
      ElMessage.error(err instanceof Error ? err.message : 'Bootstrap 检验失败')
    } finally {
      loading.value = false
    }
  }

  function resize() {
    chart?.resize()
  }

  defineExpose({ run, resize })

  onBeforeUnmount(() => {
    chart?.dispose()
  })

  defineOptions({ name: 'BootstrapSection' })
</script>

<style lang="scss" scoped>
  @use '../../factor-common';

  .ap-section-header {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 10px;
  }

  .sp-section-title {
    display: flex;
    gap: 6px;
    align-items: center;
    margin: 0;
    font-size: 13px;
    font-weight: 700;
    color: var(--art-gray-800);

    i {
      color: var(--el-color-primary);
    }
  }

  .ap-phase-badge {
    padding: 2px 10px;
    font-size: 12px;
    font-weight: 700;
    border-radius: 6px;

    &--stable {
      color: var(--art-error);
      background: rgb(239 68 68 / 10%);
      border: 1px solid rgb(239 68 68 / 30%);
    }

    &--unknown {
      color: #94a3b8;
      background: rgb(148 163 184 / 10%);
      border: 1px solid rgb(148 163 184 / 30%);
    }
  }

  .ap-bootstrap-stats {
    margin-bottom: 8px;
  }

  .ap-kpi-row {
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
  }

  .ap-kpi-item {
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 6px 12px;
    background: rgb(99 102 241 / 4%);
    border: 1px solid rgb(99 102 241 / 8%);
    border-radius: 8px;
  }

  .ap-kpi-label {
    font-size: 11px;
    color: var(--art-gray-500);
  }

  .ap-kpi-value {
    font-family: var(--font-mono);
    font-size: 14px;
    font-weight: 700;
    color: var(--art-gray-800);
  }

  .sp-chart {
    width: 100%;
    height: 280px;
  }

  :deep(.ic-positive) {
    font-weight: 600;
    color: var(--art-error);
  }

  :deep(.ic-negative) {
    font-weight: 600;
    color: var(--art-success);
  }
</style>

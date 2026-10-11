<template>
  <div v-if="result || loading" class="glass-card p-4 mb-4">
    <div class="ap-section-header">
      <h4 class="sp-section-title"><i class="ri-pulse-line" /> 因子生命周期（PELT 变点检测）</h4>
      <span
        v-if="result"
        class="ap-phase-badge"
        :class="`ap-phase-badge--${result.lifecycle.current_phase}`"
      >
        {{ phaseLabel }}
      </span>
      <el-button
        size="small"
        :type="loading ? 'info' : 'primary'"
        plain
        :loading="loading"
        @click="run"
      >
        {{ loading ? '分析中...' : '运行' }}
      </el-button>
    </div>

    <div v-if="result" class="ap-lifecycle-summary">
      <table class="sp-table">
        <thead>
          <tr>
            <th>分段</th>
            <th>IC 均值</th>
            <th>ICIR</th>
            <th>样本数</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(seg, idx) in result.changepoints.segments" :key="idx">
            <td class="sp-td-window">{{ seg.start }} → {{ seg.end }}</td>
            <td :class="seg.ic_mean != null ? getICClass(seg.ic_mean) : ''">
              {{ seg.ic_mean != null ? seg.ic_mean.toFixed(4) : '-' }}
            </td>
            <td :class="seg.icir != null ? getICIRClass(seg.icir) : ''">
              {{ seg.icir != null ? seg.icir.toFixed(4) : '-' }}
            </td>
            <td>{{ seg.n }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="result" class="ap-changepoint-info">
      <span
        >变点数: <b>{{ result.changepoints.changepoints.length }}</b></span
      >
      <span
        >稳定期占比:
        <b
          >{{
            ((result.lifecycle.stable_periods / result.lifecycle.total_periods) * 100).toFixed(1)
          }}%</b
        >
      </span>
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
  import { useFactorFormatters } from '../../composables/core/useFactorFormatters'
  import { getAnalysisCache, isCacheMatch } from '../../composables/core/useAnalysisCache'

  const props = defineProps<{
    symbol: string
    factorName: string
    period: string
    count: number
    forwardDays: number
  }>()

  const emit = defineEmits<{ complete: [] }>()

  const { getICClass, getICIRClass } = useFactorFormatters()

  const loading = ref(false)
  const result = ref<Awaited<ReturnType<typeof factorApi.lifecycleAnalysis>> | null>(null)
  const chartRef = ref<HTMLElement>()
  let chart: ReturnType<typeof echarts.init> | null = null

  const phaseLabel = computed(() => {
    const phase = result.value?.lifecycle.current_phase
    const map: Record<string, string> = {
      stable: '稳定期',
      declining: '衰退期',
      recovering: '恢复期',
      unknown: '未知'
    }
    return map[phase ?? 'unknown'] ?? '未知'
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

    const ic = result.value.rolling_ic.ic_series
    const cps = result.value.changepoints.changepoints
    const lineData = ic.map((v, i) => [i, v]).filter(([, v]) => v != null)

    chart.setOption({
      tooltip: {
        trigger: 'axis',
        formatter: (p: Array<{ value: [number, number | null] }>) =>
          `第 ${p[0]?.value[0] + 1} 根: ${p[0]?.value[1]?.toFixed(4) ?? '-'}`
      },
      grid: { left: '8%', right: '4%', top: '8%', bottom: '12%' },
      xAxis: { type: 'value', name: 'K线序号', nameTextStyle: { fontSize: 11 } },
      yAxis: { type: 'value', name: 'IC', axisLabel: { formatter: (v: number) => v.toFixed(2) } },
      series: [
        {
          type: 'line',
          data: lineData,
          lineStyle: { color: getCssVar('--chart-8') || '#6366f1', width: 1.5 },
          symbol: 'none',
          smooth: true,
          areaStyle: { color: 'rgba(99,102,241,0.08)' },
          markLine: {
            silent: true,
            data: cps.map((cp) => ({
              xAxis: cp,
              lineStyle: { color: getCssVar('--art-error') || '#ef4444', type: 'solid', width: 2 },
              label: { formatter: 'CP', fontSize: 10, color: getCssVar('--art-error') || '#ef4444' }
            })),
            symbol: 'none'
          }
        }
      ]
    })
  }

  async function run() {
    loading.value = true
    result.value = null
    // #3 修复：如果有匹配的分析缓存，先用缓存 IC 数据渲染占位图
    const cache = getAnalysisCache()
    const cacheHit = isCacheMatch({
      symbol: props.symbol,
      factorName: props.factorName,
      period: props.period
    })
    if (cacheHit && cache?.icSeries?.length) {
      renderCachedICChart(cache.icSeries)
    }
    try {
      const res = await factorApi.lifecycleAnalysis({
        symbol: props.symbol,
        factor_name: props.factorName,
        period: props.period,
        count: Math.max(props.count, 250),
        forward_days: props.forwardDays
      })
      result.value = res
      emit('complete')
      ElMessage.success('生命周期分析完成')
      await nextTick()
      renderChart()
    } catch (err: unknown) {
      ElMessage.error(err instanceof Error ? err.message : '生命周期分析失败')
    } finally {
      loading.value = false
    }
  }

  /** 用缓存的 IC 数据渲染占位图（API 返回前即可看到 IC 趋势） */
  function renderCachedICChart(icData: number[]) {
    if (!chartRef.value) return
    chart = safeInit()
    if (!chart) return
    const lineData = icData.map((v, i) => [i, v]).filter(([, v]) => Number.isFinite(v))
    chart.setOption({
      title: {
        text: 'IC 时序（来自单因子缓存，等待变点检测…）',
        left: 'center',
        textStyle: { fontSize: 12, color: '#94a3b8' }
      },
      tooltip: {
        trigger: 'axis',
        formatter: (p: Array<{ value: [number, number] }>) =>
          `第 ${p[0]?.value[0] + 1} 根: ${p[0]?.value[1]?.toFixed(4) ?? '-'}`
      },
      grid: { left: '8%', right: '4%', top: '14%', bottom: '12%' },
      xAxis: { type: 'value', name: 'K线序号', nameTextStyle: { fontSize: 11 } },
      yAxis: { type: 'value', name: 'IC', axisLabel: { formatter: (v: number) => v.toFixed(2) } },
      series: [
        {
          type: 'line',
          data: lineData,
          lineStyle: { color: '#94a3b8', width: 1, type: 'dashed' },
          symbol: 'none',
          smooth: true,
          areaStyle: { color: 'rgba(148,163,184,0.05)' }
        }
      ]
    })
  }

  function resize() {
    chart?.resize()
  }

  defineExpose({ run, resize })

  onBeforeUnmount(() => {
    chart?.dispose()
  })

  defineOptions({ name: 'LifecycleSection' })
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
      color: var(--art-success);
      background: rgb(34 197 94 / 10%);
      border: 1px solid rgb(34 197 94 / 30%);
    }

    &--declining {
      color: var(--art-error);
      background: rgb(239 68 68 / 10%);
      border: 1px solid rgb(239 68 68 / 30%);
    }

    &--recovering {
      color: #3b82f6;
      background: rgb(59 130 246 / 10%);
      border: 1px solid rgb(59 130 246 / 30%);
    }

    &--unknown {
      color: #94a3b8;
      background: rgb(148 163 184 / 10%);
      border: 1px solid rgb(148 163 184 / 30%);
    }
  }

  .ap-lifecycle-summary {
    margin: 8px 0;
  }

  .ap-changepoint-info {
    display: flex;
    gap: 16px;
    margin-bottom: 6px;
    font-size: 12px;
    color: var(--art-gray-500);

    b {
      font-family: var(--font-mono);
      color: var(--art-gray-700);
    }
  }

  .sp-table {
    width: 100%;
    font-size: 12px;
    border-collapse: collapse;

    th,
    td {
      padding: 7px 12px;
      text-align: center;
      border-bottom: 1px solid rgb(148 163 184 / 15%);
    }

    th {
      font-weight: 700;
      color: var(--el-text-color-secondary, #64748b);
      background: rgb(99 102 241 / 4%);
    }
  }

  .sp-td-window {
    font-family: var(--font-mono);
    font-weight: 700;
    color: #6366f1;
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

  :deep(.icir-good) {
    font-weight: 600;
    color: var(--art-success);
  }

  :deep(.icir-warn) {
    font-weight: 600;
    color: var(--art-error);
  }
</style>

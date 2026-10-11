<template>
  <div v-if="result || loading" class="glass-card p-4 mb-4">
    <div class="ap-section-header">
      <h4 class="sp-section-title"><i class="ri-flashlight-line" /> 事件驱动分析</h4>
      <span v-if="result" class="ap-event-summary">
        共 {{ result.impact.n_events }} 次事件 | 正向 {{ result.impact.positive_events }} | 负向
        {{ result.impact.negative_events }}
      </span>
      <el-button
        size="small"
        :type="loading ? 'info' : 'success'"
        plain
        :loading="loading"
        @click="run"
      >
        {{ loading ? '计算中...' : '运行' }}
      </el-button>
    </div>

    <div v-if="result" class="ap-event-stats">
      <div class="ap-kpi-row">
        <div class="ap-kpi-item">
          <span class="ap-kpi-label">平均前向收益</span>
          <span
            class="ap-kpi-value"
            :class="
              result.impact.avg_fwd_return != null ? getICClass(result.impact.avg_fwd_return) : ''
            "
          >
            {{
              result.impact.avg_fwd_return != null ? result.impact.avg_fwd_return.toFixed(4) : '-'
            }}
          </span>
        </div>
        <div class="ap-kpi-item">
          <span class="ap-kpi-label">平均反向收益</span>
          <span
            class="ap-kpi-value"
            :class="
              result.impact.avg_bwd_return != null ? getICClass(result.impact.avg_bwd_return) : ''
            "
          >
            {{
              result.impact.avg_bwd_return != null ? result.impact.avg_bwd_return.toFixed(4) : '-'
            }}
          </span>
        </div>
        <div class="ap-kpi-item">
          <span class="ap-kpi-label">正向事件占比</span>
          <span class="ap-kpi-value">
            {{
              result.impact.n_events > 0
                ? ((result.impact.positive_events / result.impact.n_events) * 100).toFixed(1) + '%'
                : '-'
            }}
          </span>
        </div>
      </div>

      <div v-if="result.impact.events.length > 0" class="ap-event-table-wrap">
        <table class="sp-table">
          <thead>
            <tr>
              <th>序号</th>
              <th>因子值</th>
              <th>前向收益</th>
              <th>方向</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(evt, idx) in result.impact.events.slice(0, 10)" :key="idx">
              <td>{{ evt.index }}</td>
              <td>{{ evt.factor_value?.toFixed(4) ?? '-' }}</td>
              <td :class="evt.fwd_return != null ? getICClass(evt.fwd_return) : ''">
                {{ evt.fwd_return != null ? evt.fwd_return.toFixed(4) : '-' }}
              </td>
              <td>
                <span class="ap-event-dir" :class="`ap-event-dir--${evt.direction}`">
                  {{
                    evt.direction === 'positive'
                      ? '正向'
                      : evt.direction === 'negative'
                        ? '负向'
                        : '中性'
                  }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div ref="chartRef" class="sp-chart"></div>
  </div>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  import { ref, nextTick, onBeforeUnmount } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { ElMessage } from '@/utils/element'
  import { factorApi } from '@/api/quant/factor'
  import { useFactorFormatters } from '../../composables/core/useFactorFormatters'

  const props = defineProps<{
    symbol: string
    factorName: string
    period: string
    count: number
  }>()

  const emit = defineEmits<{ complete: [] }>()

  const { getICClass } = useFactorFormatters()

  const loading = ref(false)
  const result = ref<Awaited<ReturnType<typeof factorApi.eventStudy>> | null>(null)
  const chartRef = ref<HTMLElement>()
  let chart: ReturnType<typeof echarts.init> | null = null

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

    const curve = result.value.curve
    const dates = curve.dates
    const pos = curve.positive
    const neg = curve.negative
    const all = curve.all

    chart.setOption({
      tooltip: { trigger: 'axis' },
      legend: { data: ['正向事件', '负向事件', '全部事件'], top: 0 },
      grid: { left: '10%', right: '4%', top: '14%', bottom: '15%' },
      xAxis: { type: 'category', data: dates, axisLabel: { fontSize: 10, rotate: 30 } },
      yAxis: {
        type: 'value',
        name: '累计收益',
        axisLabel: { formatter: (v: number) => v.toFixed(3) }
      },
      series: [
        {
          name: '正向事件',
          type: 'line',
          data: pos,
          lineStyle: { color: getCssVar('--art-error') || '#ef4444', width: 1.5 },
          symbol: 'none',
          smooth: true
        },
        {
          name: '负向事件',
          type: 'line',
          data: neg,
          lineStyle: { color: getCssVar('--art-success') || '#22c55e', width: 1.5 },
          symbol: 'none',
          smooth: true
        },
        {
          name: '全部事件',
          type: 'line',
          data: all,
          lineStyle: { color: getCssVar('--chart-8') || '#6366f1', width: 2, type: 'dashed' },
          symbol: 'none',
          smooth: true
        }
      ]
    })
  }

  async function run() {
    loading.value = true
    result.value = null
    try {
      const res = await factorApi.eventStudy({
        symbol: props.symbol,
        factor_name: props.factorName,
        period: props.period,
        count: Math.max(props.count, 250)
      })
      result.value = res
      emit('complete')
      ElMessage.success('事件驱动分析完成')
      await nextTick()
      renderChart()
    } catch (err: unknown) {
      ElMessage.error(err instanceof Error ? err.message : '事件驱动分析失败')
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

  defineOptions({ name: 'EventDrivenSection' })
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

  .ap-event-summary {
    font-size: 12px;
    font-weight: 600;
    color: var(--art-gray-500);
  }

  .ap-event-stats {
    margin: 8px 0;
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

  .ap-event-table-wrap {
    max-height: 200px;
    margin-top: 10px;
    overflow-y: auto;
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

  .ap-event-dir {
    padding: 1px 8px;
    font-size: 11px;
    font-weight: 600;
    border-radius: 4px;

    &--positive {
      color: var(--art-error);
      background: rgb(239 68 68 / 10%);
    }

    &--negative {
      color: var(--art-success);
      background: rgb(34 197 94 / 10%);
    }

    &--neutral {
      color: #94a3b8;
      background: rgb(148 163 184 / 10%);
    }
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

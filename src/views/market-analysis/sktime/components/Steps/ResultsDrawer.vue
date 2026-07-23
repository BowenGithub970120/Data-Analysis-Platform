<template>
  <el-drawer
    v-model="visible"
    title="📊 完整结果面板"
    direction="btt"
    :size="'65vh'"
    :with-header="true"
    class="sktime-results-drawer"
  >
    <el-tabs v-model="activeTab" class="sktime-results-drawer__tabs">
      <!-- 排行榜 Tab -->
      <el-tab-pane label="🏆 排行榜" name="leaderboard">
        <div class="drawer-tab-content">
          <div class="drawer-tab-header">
            <el-select v-model="sortKey" size="small" style="width: 110px">
              <el-option label="MAPE" value="mape" />
              <el-option label="RMSE" value="rmse" />
              <el-option label="MAE" value="mae" />
            </el-select>
            <el-button
              v-auth="'market-analysis:sktime:export'"
              size="small"
              @click="exportLeaderboard"
            >
              <el-icon><Download /></el-icon>
              导出 CSV
            </el-button>
          </div>
          <el-table :data="sortedLeaderboard" stripe size="small" style="width: 100%">
            <el-table-column label="#" width="48">
              <template #default="{ $index }">
                <span v-if="$index === 0">🥇</span>
                <span v-else-if="$index === 1">🥈</span>
                <span v-else-if="$index === 2">🥉</span>
                <span v-else>{{ $index + 1 }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="model_key" label="模型标识" width="160" show-overflow-tooltip />
            <el-table-column prop="model_label" label="模型名称" min-width="140" />
            <el-table-column label="MAPE" width="100">
              <template #default="{ row }">
                <span class="metric-cell" :class="metricClass(row.metrics?.mape)">
                  {{ formatMetric(row.metrics?.mape) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="RMSE" width="100">
              <template #default="{ row }">
                {{ formatMetric(row.metrics?.rmse) }}
              </template>
            </el-table-column>
            <el-table-column label="MAE" width="100">
              <template #default="{ row }">
                {{ formatMetric(row.metrics?.mae) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="100" fixed="right">
              <template #default="{ row }">
                <el-button size="small" link type="primary" @click="selectModel(row.model_key)">
                  切换
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-tab-pane>

      <!-- 预测详情 Tab -->
      <el-tab-pane label="📈 预测详情" name="forecast">
        <div class="drawer-tab-content">
          <div ref="forecastChartRef" class="drawer-chart" />
          <div v-if="executionStore.predictionResult" class="forecast-table">
            <el-table :data="forecastRows" stripe size="small" style="width: 100%">
              <el-table-column prop="timestamp" label="时间戳" width="140" />
              <el-table-column label="预测值" width="120">
                <template #default="{ row }">
                  <strong>{{ row.value?.toFixed(4) ?? '—' }}</strong>
                </template>
              </el-table-column>
              <el-table-column
                v-if="executionStore.visualResult?.chart?.interval?.length"
                label="置信下界"
                width="120"
              >
                <template #default="{ row }">
                  {{ row.lower?.toFixed(4) ?? '—' }}
                </template>
              </el-table-column>
              <el-table-column
                v-if="executionStore.visualResult?.chart?.interval?.length"
                label="置信上界"
                width="120"
              >
                <template #default="{ row }">
                  {{ row.upper?.toFixed(4) ?? '—' }}
                </template>
              </el-table-column>
            </el-table>
          </div>
          <div v-else class="drawer-empty">
            <p>暂无预测数据</p>
          </div>
        </div>
      </el-tab-pane>

      <!-- 诊断报告 Tab -->
      <el-tab-pane label="🔬 诊断报告" name="diagnostics">
        <div class="drawer-tab-content">
          <div v-if="executionStore.diagnostics" class="diagnostics-grid">
            <div class="sktime-metric-card">
              <div class="sktime-metric-card__label">残差样本量</div>
              <div class="sktime-metric-card__value is-primary">
                {{ executionStore.diagnostics.residual_sample_size }}
              </div>
            </div>
            <div class="sktime-metric-card">
              <div class="sktime-metric-card__label">诊断状态</div>
              <div
                class="sktime-metric-card__value"
                :class="executionStore.diagnostics.status === 'healthy' ? 'is-good' : 'is-warn'"
              >
                {{
                  executionStore.diagnostics.status === 'healthy'
                    ? '健康'
                    : executionStore.diagnostics.status === 'warning'
                      ? '警告'
                      : '数据不足'
                }}
              </div>
            </div>
            <div
              v-if="executionStore.diagnostics.residual_mean !== undefined"
              class="sktime-metric-card"
            >
              <div class="sktime-metric-card__label">残差均值</div>
              <div class="sktime-metric-card__value">
                {{ (executionStore.diagnostics.residual_mean ?? 0).toFixed(6) }}
              </div>
            </div>
          </div>
          <div v-else class="drawer-empty">
            <p>暂无诊断数据</p>
            <small>请先执行分析</small>
          </div>
        </div>
      </el-tab-pane>

      <!-- 导出 Tab -->
      <el-tab-pane label="💾 导出" name="export">
        <div class="drawer-tab-content">
          <div class="export-grid">
            <button
              v-auth="'market-analysis:sktime:export'"
              class="export-btn"
              @click="exportLeaderboard"
            >
              <span class="export-btn__icon">📊</span>
              <strong>排行榜 CSV</strong>
              <small>所有模型的评估指标</small>
            </button>
            <button
              v-auth="'market-analysis:sktime:export'"
              class="export-btn"
              @click="exportForecast"
            >
              <span class="export-btn__icon">📈</span>
              <strong>预测结果</strong>
              <small>时间戳 + 预测值 + 置信区间</small>
            </button>
            <button
              v-auth="'market-analysis:sktime:export'"
              class="export-btn"
              @click="exportDiagnostics"
            >
              <span class="export-btn__icon">🔬</span>
              <strong>诊断报告</strong>
              <small>数据质量与模型诊断</small>
            </button>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>
  </el-drawer>
</template>

<script setup lang="ts">
  import { computed, ref, watch } from 'vue'
  import { Download } from '@element-plus/icons-vue'
  import { ElMessage } from '@/utils/element'
  import { useChart } from '@/hooks'
  import type { EChartsCoreOption } from '@/plugins/echarts'
  import { useMarketSktimeExecutionStore } from '@/store/modules/market-sktime'
  import type { SktimeLeaderboardRow, SktimePredictPoint } from '@/api/market/market-sktime'

  const props = defineProps<{ modelValue: boolean }>()
  const emit = defineEmits<{ 'update:modelValue': [v: boolean] }>()

  const executionStore = useMarketSktimeExecutionStore()
  const activeTab = ref('leaderboard')
  const forecastChartRef = ref<HTMLElement>()
  const { chartRef: forecastChartEl, initChart, updateChart } = useChart()

  const visible = computed({
    get: () => props.modelValue,
    set: (v) => emit('update:modelValue', v)
  })

  const sortKey = computed({
    get: () => executionStore.leaderboardSortKey,
    set: (v) => {
      executionStore.leaderboardSortKey = v
    }
  })

  const sortedLeaderboard = computed<SktimeLeaderboardRow[]>(() => {
    const metricKey = sortKey.value
    return [...(executionStore.leaderboard || [])].sort((a, b) => {
      const aVal = Number(a.metrics?.[metricKey] ?? Infinity)
      const bVal = Number(b.metrics?.[metricKey] ?? Infinity)
      return aVal - bVal
    })
  })

  const forecastRows = computed(() => {
    const forecasts = executionStore.predictionResult?.prediction_points || []
    const interval = executionStore.predictionResult?.confidence_interval || []
    const intervalMap = new Map(
      interval.map((i: { timestamp: string; lower: number; upper: number }) => [i.timestamp, i])
    )
    return forecasts.map((f: { timestamp: string; value?: number | null }) => ({
      ...f,
      lower: intervalMap.get(f.timestamp)?.lower,
      upper: intervalMap.get(f.timestamp)?.upper
    }))
  })

  const formatMetric = (val: number | string | null | undefined) => {
    if (val == null) return '—'
    const n = Number(val)
    if (isNaN(n)) return String(val)
    return n < 1 ? n.toFixed(4) : n.toFixed(2)
  }

  const metricClass = (val: number | string | null | undefined) => {
    if (val == null) return ''
    const n = Number(val)
    if (isNaN(n)) return ''
    if (n < 0.05) return 'is-good'
    if (n < 0.15) return 'is-warn'
    return 'is-bad'
  }

  const selectModel = (key: string) => {
    ElMessage.success(`已切换到 ${key}`)
  }

  const renderForecastChart = () => {
    const target = forecastChartRef.value
    if (!target) return
    const forecasts = executionStore.predictionResult?.prediction_points || []
    const interval = executionStore.predictionResult?.confidence_interval || []
    if (!forecasts.length) return

    const categories = forecasts.map((f: { timestamp: string }) => f.timestamp)
    const values = forecasts.map((f: { value?: number | null }) => f.value ?? null)
    const lowerValues = categories.map(
      (ts: string) =>
        interval.find(
          (i: { timestamp: string; lower: number; upper: number }) => i.timestamp === ts
        )?.lower ?? null
    )
    const upperValues = categories.map(
      (ts: string) =>
        interval.find(
          (i: { timestamp: string; lower: number; upper: number }) => i.timestamp === ts
        )?.upper ?? null
    )

    const option: EChartsCoreOption = {
      tooltip: { trigger: 'axis' },
      legend: { top: 10, data: ['预测值', '置信区间'] },
      grid: { left: 30, right: 30, top: 60, bottom: 24, containLabel: true },
      xAxis: { type: 'category', data: categories },
      yAxis: { type: 'value', scale: true },
      series: [
        {
          name: '预测值',
          type: 'line',
          data: values,
          lineStyle: { width: 3, color: 'var(--art-primary)' },
          itemStyle: { color: 'var(--art-primary)' }
        },
        {
          name: '置信下界',
          type: 'line',
          symbol: 'none',
          data: lowerValues,
          lineStyle: { width: 1.5, color: 'var(--art-gray-600)', opacity: 0.7 },
          areaStyle: { color: 'rgba(124, 138, 165, 0.08)' }
        },
        {
          name: '置信上界',
          type: 'line',
          symbol: 'none',
          data: upperValues,
          lineStyle: { width: 1.5, color: 'var(--art-gray-600)', opacity: 0.7 }
        }
      ]
    }

    if (target.dataset) {
      updateChart(option)
    } else {
      initChart(option)
    }
  }

  watch(
    [activeTab, () => executionStore.predictionResult],
    () => {
      if (activeTab.value === 'forecast') {
        setTimeout(renderForecastChart, 100)
      }
    },
    { deep: true }
  )

  const exportLeaderboard = () => {
    const rows = sortedLeaderboard.value
    if (!rows.length) {
      ElMessage.warning('无数据可导出')
      return
    }
    const header = 'Rank,Model Key,Model Label,MAPE,RMSE,MAE\n'
    const body = rows
      .map(
        (r, i) =>
          `${i + 1},"${r.model_key}","${r.model_label}",${r.metrics?.mape ?? ''},${r.metrics?.rmse ?? ''},${r.metrics?.mae ?? ''}`
      )
      .join('\n')
    downloadCSV('sktime_leaderboard.csv', header + body)
    ElMessage.success('排行榜已导出')
  }

  const exportForecast = () => {
    const rows = forecastRows.value
    if (!rows.length) {
      ElMessage.warning('无预测数据可导出')
      return
    }
    const header = 'timestamp,value,lower,upper\n'
    const body = rows
      .map((r) => `${r.timestamp},${r.value ?? ''},${r.lower ?? ''},${r.upper ?? ''}`)
      .join('\n')
    downloadCSV('sktime_forecast.csv', header + body)
    ElMessage.success('预测结果已导出')
  }

  const exportDiagnostics = () => {
    const d = executionStore.diagnostics
    const guidance = executionStore.scenarioGuidance
    const preprocess = executionStore.preprocessResult
    if (!d) {
      ElMessage.warning('无诊断数据可导出')
      return
    }
    const isStationary = preprocess?.stats?.is_stationary
    const content = `SKTime 诊断报告\n${'='.repeat(40)}\n数据平稳性: ${isStationary ? '是' : '否'}\n季节性检测: ${guidance?.seasonality_detected ? '是' : '否'}\n`
    downloadCSV('sktime_diagnostics.txt', content)
    ElMessage.success('诊断报告已导出')
  }

  const downloadCSV = (filename: string, content: string) => {
    const blob = new Blob([content], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
    URL.revokeObjectURL(url)
  }
</script>

<style scoped lang="scss">
  @use '../Steps/shared' as *;

  :deep(.sktime-results-drawer) {
    .el-drawer__body {
      padding: 0;
      overflow: hidden;
    }
  }

  .sktime-results-drawer__tabs {
    display: flex;
    flex-direction: column;
    height: 100%;

    :deep(.el-tabs__content) {
      flex: 1;
      padding: 0;
      overflow: hidden;
    }

    :deep(.el-tab-pane) {
      height: 100%;
      overflow-y: auto;
    }
  }

  .drawer-tab-content {
    padding: 16px;
  }

  .drawer-tab-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 12px;
  }

  .drawer-chart {
    width: 100%;
    height: 280px;
    margin-bottom: 12px;
    border-radius: var(--radius-lg);
  }

  .drawer-empty {
    padding: 32px;
    color: var(--el-text-color-placeholder);
    text-align: center;

    p {
      margin: 0 0 4px;
    }

    small {
      font-size: 11px;
    }
  }

  .diagnostics-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
    gap: 12px;
  }

  .export-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
    gap: 12px;
  }

  .export-btn {
    display: flex;
    flex-direction: column;
    gap: 6px;
    align-items: center;
    padding: 20px;
    text-align: center;
    cursor: pointer;
    background: var(--el-fill-color-lighter);
    border: 1px solid var(--el-border-color-light);
    border-radius: var(--radius-lg);
    transition: all 0.15s;

    &:hover {
      background: color-mix(in srgb, var(--el-color-primary) 4%, var(--el-fill-color-lighter));
      border-color: var(--el-color-primary);
    }

    &__icon {
      font-size: 24px;
    }

    strong {
      font-size: 13px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    small {
      font-size: 11px;
      color: var(--el-text-color-placeholder);
    }
  }

  .metric-cell {
    font-weight: 600;
    font-variant-numeric: tabular-nums;

    &.is-good {
      color: var(--el-color-success);
    }

    &.is-warn {
      color: var(--el-color-warning);
    }

    &.is-bad {
      color: var(--el-color-danger);
    }
  }
</style>

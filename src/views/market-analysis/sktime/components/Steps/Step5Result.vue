<template>
  <div class="sktime-step-content">
    <!-- 核心指标 -->
    <div class="art-custom-card">
      <div class="sktime-card-header">
        <h3>📊 模型评估指标</h3>
        <el-select v-model="sortKey" size="small" style="width: 110px">
          <el-option label="MAPE" value="mape" />
          <el-option label="RMSE" value="rmse" />
          <el-option label="MAE" value="mae" />
        </el-select>
      </div>

      <div class="step5-metrics-grid">
        <div v-for="row in topRows" :key="row.model_key" class="sktime-metric-card">
          <div class="sktime-metric-card__label">{{ row.model_label }}</div>
          <div class="sktime-metric-card__value" :class="metricClass(row.metrics?.[sortKey])">
            {{ formatMetric(row.metrics?.[sortKey]) }}
          </div>
          <div class="sktime-metric-card__delta">
            <span v-if="bestValue">
              vs 最优:
              <span :class="deltaClass(row.metrics?.[sortKey])">
                {{ deltaLabel(row.metrics?.[sortKey]) }}
              </span>
            </span>
          </div>
        </div>
      </div>
    </div>

    <!-- 预测图表 -->
    <div class="art-custom-card">
      <div class="sktime-card-header">
        <h3>📈 预测图表</h3>
        <div class="chart-controls">
          <el-checkbox v-model="showInterval" size="small">置信区间</el-checkbox>
          <el-switch v-model="smoothLines" size="small" active-text="平滑" inactive-text="折线" />
        </div>
      </div>
      <div ref="chartRef" class="step5-chart" />
    </div>

    <!-- 排行榜 -->
    <div class="art-custom-card">
      <div class="sktime-card-header">
        <h3>🏆 模型排行榜</h3>
        <el-button size="small" @click="drawerVisible = true">完整排行</el-button>
      </div>
      <el-table :data="sortedLeaderboard" size="small" stripe style="width: 100%">
        <el-table-column label="排名" width="56">
          <template #default="{ $index }">
            <span v-if="$index === 0">🥇</span>
            <span v-else-if="$index === 1">🥈</span>
            <span v-else-if="$index === 2">🥉</span>
            <span v-else>#{{ $index + 1 }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="model_label" label="模型" min-width="140" />
        <el-table-column label="MAPE" width="90">
          <template #default="{ row }">
            <span :class="metricClass(row.metrics?.mape)">
              {{ formatMetric(row.metrics?.mape) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="RMSE" width="90">
          <template #default="{ row }">
            {{ formatMetric(row.metrics?.rmse) }}
          </template>
        </el-table-column>
        <el-table-column label="MAE" width="90">
          <template #default="{ row }">
            {{ formatMetric(row.metrics?.mae) }}
          </template>
        </el-table-column>
        <el-table-column label="训练时间" width="80">
          <template #default="{ row }">
            {{ row.train_time_ms ? `${(row.train_time_ms / 1000).toFixed(1)}s` : '—' }}
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 推荐结论 -->
    <div v-if="bestRow" class="art-custom-card recommendation-card">
      <div class="sktime-card-header">
        <h3>💡 分析结论</h3>
      </div>
      <div class="recommendation-content">
        <div class="recommendation-model">
          <span class="recommendation-model__label">推荐模型</span>
          <strong class="recommendation-model__name">{{ bestRow.model_label }}</strong>
          <span class="recommendation-model__score">
            {{ formatMetric(bestRow.metrics?.[sortKey]) }} {{ sortKey.toUpperCase() }}
          </span>
        </div>
        <div v-if="scenarioReason" class="recommendation-reason">
          <p>{{ scenarioReason }}</p>
        </div>
        <div class="recommendation-actions">
          <el-button type="primary" size="small" @click="emit('switch-model', bestRow.model_key)">
            切换为主模型
          </el-button>
          <el-button size="small" plain @click="drawerVisible = true">查看完整对比</el-button>
        </div>
      </div>
    </div>

    <!-- 版本与复盘快捷入口 -->
    <div class="art-custom-card insight-link-card">
      <div class="sktime-card-header">
        <h3>🔗 前往行情叙事层</h3>
        <el-button size="small" type="primary" link @click="goInsight">Market Insight →</el-button>
      </div>
      <div class="insight-link-body">
        <div class="insight-link-compare">
          <div class="insight-link-compare__col">
            <span class="insight-link-compare__label">本模块（Sktime）</span>
            <p>纯数理 · 模型精度排名 · 预测值输出</p>
          </div>
          <div class="insight-link-compare__divider">→</div>
          <div class="insight-link-compare__col insight-link-compare__col--highlight">
            <span class="insight-link-compare__label">Market Insight</span>
            <p>行情叙事 · 版本管理 · 季节解读 · 偏差复盘</p>
          </div>
        </div>
        <p class="insight-link-tip"
          >💡 当前模型的精度排名即为右侧排行榜结果；保存版本、分析进口行情走势请前往 Insight</p
        >
      </div>
    </div>

    <!-- 步骤导航 -->
    <div class="step-nav">
      <el-button @click="emit('prev')">
        <el-icon><ArrowLeft /></el-icon>
        上一步
      </el-button>
      <el-button @click="emit('next')">
        重新开始
        <el-icon><RefreshRight /></el-icon>
      </el-button>
    </div>

    <!-- 完整排行榜抽屉 -->
    <ResultsDrawer v-model="drawerVisible" />
  </div>
</template>

<script setup lang="ts">
  import { computed, onMounted, ref, watch } from 'vue'
  import { useRouter } from 'vue-router'
  import { ArrowLeft, RefreshRight } from '@element-plus/icons-vue'
  import { useChart } from '@/composables'
  import type { EChartsCoreOption } from '@/plugins/echarts'
  import ResultsDrawer from './ResultsDrawer.vue'
  import {
    useMarketSktimeExecutionStore,
    useMarketSktimeDataStore,
    useMarketSktimeModelStore
  } from '@/store/modules/market-sktime'
  import type { SktimeLeaderboardRow } from '@/api/market/market-sktime'

  const emit = defineEmits<{
    prev: []
    next: []
    'switch-model': [key: string]
  }>()

  const router = useRouter()
  const goInsight = () => {
    router.push('/market-analysis/insight')
  }
  const executionStore = useMarketSktimeExecutionStore()
  const dataStore = useMarketSktimeDataStore()
  const _modelStore = useMarketSktimeModelStore()
  const chartRef = ref<HTMLElement>()
  const showInterval = ref(true)
  const smoothLines = ref(true)
  const drawerVisible = ref(false)

  const { chartRef: _chartEl, initChart, updateChart } = useChart()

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

  const topRows = computed(() => sortedLeaderboard.value.slice(0, 4))
  const bestRow = computed<SktimeLeaderboardRow | null>(() => sortedLeaderboard.value[0] ?? null)
  const bestValue = computed(() => bestRow.value?.metrics?.[sortKey.value] ?? null)

  const scenarioReason = computed(() => {
    const reason = executionStore.scenarioGuidance?.recommended_models?.[0]?.reasons?.[0]
    return reason ?? null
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
    // MAPE 类指标，越小越好
    if (sortKey.value === 'mape' || sortKey.value === 'mae' || sortKey.value === 'rmse') {
      if (n < 0.05) return 'is-good'
      if (n < 0.15) return 'is-warn'
      return 'is-bad'
    }
    return ''
  }

  const deltaClass = (val: number | string | null | undefined) => {
    if (val == null || bestValue.value == null) return 'is-neutral'
    const n = Number(val)
    const best = Number(bestValue.value)
    if (Math.abs(n - best) < 0.001) return 'is-neutral'
    return 'is-bad'
  }

  const deltaLabel = (val: number | string | null | undefined) => {
    if (val == null || bestValue.value == null) return '—'
    const n = Number(val)
    const best = Number(bestValue.value)
    const diff = (((n - best) / best) * 100).toFixed(1)
    return `+${diff}%`
  }

  const renderChart = () => {
    const visualChart = executionStore.visualResult?.chart
    const history =
      visualChart?.history ||
      dataStore.rawRows.map((item) => ({
        timestamp: item.timestamp,
        value: item.value
      }))
    const forecast = visualChart?.forecast || []
    const interval = visualChart?.interval || []
    const categories = Array.from(
      new Set([...history.map((item) => item.timestamp), ...forecast.map((item) => item.timestamp)])
    )
    const historyMap = new Map(history.map((item) => [item.timestamp, item.value]))
    const forecastMap = new Map(forecast.map((item) => [item.timestamp, item.value]))
    const intervalMap = new Map(interval.map((item) => [item.timestamp, item]))
    const historyValues = categories.map((ts) => historyMap.get(ts) ?? null)
    const forecastValues = categories.map((ts) => forecastMap.get(ts) ?? null)
    const lowerValues = categories.map((ts) => intervalMap.get(ts)?.lower ?? null)
    const upperValues = categories.map((ts) => intervalMap.get(ts)?.upper ?? null)
    const primaryColor = 'var(--art-primary)'

    const series: NonNullable<EChartsCoreOption['series']> = [
      {
        name: '历史值',
        type: 'line',
        smooth: smoothLines.value,
        connectNulls: false,
        data: historyValues,
        lineStyle: { width: 3, color: primaryColor },
        itemStyle: { color: primaryColor }
      },
      {
        name: '预测值',
        type: 'line',
        smooth: smoothLines.value,
        connectNulls: false,
        data: forecastValues,
        lineStyle: { width: 3, type: 'dashed' as const, color: primaryColor },
        itemStyle: { color: primaryColor }
      },
      ...(showInterval.value
        ? [
            {
              name: '置信下界',
              type: 'line' as const,
              symbol: 'none',
              connectNulls: false,
              data: lowerValues,
              lineStyle: { width: 1.5, color: 'var(--art-gray-600)', opacity: 0.8 },
              itemStyle: { color: 'var(--art-gray-600)' }
            },
            {
              name: '置信上界',
              type: 'line' as const,
              symbol: 'none',
              connectNulls: false,
              data: upperValues,
              lineStyle: { width: 1.5, color: 'var(--art-gray-600)', opacity: 0.8 },
              areaStyle: { color: 'rgba(124, 138, 165, 0.12)' },
              itemStyle: { color: 'var(--art-gray-600)' }
            }
          ]
        : [])
    ]

    const option: EChartsCoreOption = {
      tooltip: { trigger: 'axis' },
      legend: { top: 10, data: ['历史值', '预测值'] },
      grid: { left: 30, right: 30, top: 60, bottom: 24, containLabel: true },
      xAxis: { type: 'category', boundaryGap: false, data: categories },
      yAxis: { type: 'value', scale: true },
      series
    }

    const target = chartRef.value
    if (!target) return
    if (target.dataset) {
      updateChart(option)
    } else {
      initChart(option)
    }
  }

  onMounted(() => {
    renderChart()
  })

  watch(
    [() => executionStore.visualResult, smoothLines, showInterval],
    () => {
      renderChart()
    },
    { deep: true }
  )
</script>

<style scoped lang="scss">
  @use '../Steps/shared' as *;

  .step5-metrics-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
    gap: 12px;
  }

  .chart-controls {
    display: flex;
    gap: 12px;
    align-items: center;
  }

  .step5-chart {
    width: 100%;
    height: 320px;
    overflow: hidden;
    border-radius: var(--radius-lg);
  }

  .recommendation-card {
    background: linear-gradient(
      135deg,
      color-mix(in srgb, var(--el-color-primary) 6%, transparent),
      color-mix(in srgb, var(--el-color-primary) 2%, transparent)
    );
    border-color: color-mix(
      in srgb,
      var(--el-color-primary) 20%,
      var(--el-border-color-light)
    ) !important;
  }

  .recommendation-content {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .recommendation-model {
    display: flex;
    gap: 12px;
    align-items: center;

    &__label {
      font-size: 11px;
      color: var(--el-text-color-placeholder);
      letter-spacing: 0.06em;
    }

    &__name {
      flex: 1;
      font-size: 18px;
      font-weight: 800;
      color: var(--el-text-color-primary);
    }

    &__score {
      font-size: 20px;
      font-weight: 800;
      font-variant-numeric: tabular-nums;
      color: var(--el-color-primary);
    }
  }

  .recommendation-reason {
    padding: 10px 14px;
    font-size: 13px;
    line-height: 1.6;
    color: var(--el-text-color-secondary);
    background: var(--el-fill-color-light);
    border-radius: 8px;

    p {
      margin: 0;
    }
  }

  .recommendation-actions {
    display: flex;
    gap: 8px;
  }

  .step-nav {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .insight-link-card {
    background: linear-gradient(
      135deg,
      color-mix(in srgb, var(--el-color-primary) 4%, transparent),
      color-mix(in srgb, var(--el-color-success) 2%, transparent)
    );
    border-color: color-mix(
      in srgb,
      var(--el-color-primary) 16%,
      var(--el-border-color-light)
    ) !important;
  }

  .insight-link-body {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .insight-link-compare {
    display: flex;
    gap: 12px;
    align-items: stretch;
    padding: 14px;
    background: color-mix(in srgb, var(--el-fill-color-light) 60%, transparent);
    border-radius: var(--radius-lg);

    &__col {
      display: flex;
      flex: 1;
      flex-direction: column;
      gap: 4px;
    }

    &__col--highlight {
      padding: 8px 10px;
      background: color-mix(in srgb, var(--el-color-primary-light-9) 70%, transparent);
      border: 1px solid color-mix(in srgb, var(--el-color-primary) 18%, transparent);
      border-radius: 8px;
    }

    &__label {
      font-size: 11px;
      font-weight: 700;
      color: var(--el-text-color-secondary);
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }

    p {
      margin: 0;
      font-size: 12px;
      line-height: 1.5;
      color: var(--el-text-color-regular);
    }

    &__divider {
      display: flex;
      align-items: center;
      padding: 0 4px;
      font-size: 18px;
      color: var(--el-color-primary);
      opacity: 0.6;
    }
  }

  .insight-link-tip {
    padding: 8px 12px;
    margin: 0;
    font-size: 12px;
    line-height: 1.6;
    color: var(--el-text-color-secondary);
    background: color-mix(in srgb, var(--el-fill-color-lighter) 80%, transparent);
    border-radius: 8px;
  }
</style>

<template>
  <div class="pf-attribution-panel">
    <!-- 顶部选择区 -->
    <div class="pf-attribution-panel__toolbar">
      <div class="pf-attribution-panel__inputs">
        <el-select
          v-model="selectedStrategyId"
          placeholder="选择策略"
          style="width: 200px"
          size="small"
        >
          <el-option
            v-for="s in availableStrategies"
            :key="s.id"
            :label="s.name"
            :value="s.id"
          />
        </el-select>
        <el-select
          v-model="selectedBacktestId"
          placeholder="选择回测任务"
          style="width: 220px"
          size="small"
        >
          <el-option
            v-for="b in availableBacktests"
            :key="b.id"
            :label="`${b.strategyName} · ${b.symbol}`"
            :value="b.id"
          />
        </el-select>
      </div>
      <button
        class="quant-btn-primary"
        :disabled="!selectedStrategyId || !selectedBacktestId || loading"
        @click="handleAnalyze"
      >
        <i class="ri-flask-line"></i>
        <span>分析</span>
      </button>
    </div>

    <!-- 归因结果 -->
    <div v-if="attribution" class="pf-attribution-panel__results">
      <!-- 概览 KPI -->
      <div class="pf-attribution-panel__kpi-row">
        <div class="pf-attribution-kpi glass-card">
          <span class="pf-attribution-kpi__label">超额收益 Alpha</span>
          <span
            class="pf-attribution-kpi__value"
            :class="attribution.alpha >= 0 ? 'up' : 'down'"
          >
            {{ attribution.alpha > 0 ? '+' : '' }}{{ attribution.alpha.toFixed(1) }} bps
          </span>
        </div>
        <div class="pf-attribution-kpi glass-card">
          <span class="pf-attribution-kpi__label">R² 拟合优度</span>
          <span class="pf-attribution-kpi__value">
            {{ (attribution.rSquared * 100).toFixed(1) }}%
          </span>
        </div>
        <div class="pf-attribution-kpi glass-card">
          <span class="pf-attribution-kpi__label">策略名称</span>
          <span class="pf-attribution-kpi__value pf-attribution-kpi__value--name">
            {{ attribution.strategyName }}
          </span>
        </div>
      </div>

      <!-- 归因柱状图 -->
      <div class="pf-attribution-panel__chart-wrap glass-card">
        <h3 class="pf-attribution-panel__chart-title">
          <i class="ri-bar-chart-horizontal-line"></i>
          因子收益贡献 (bps)
        </h3>
        <div ref="attributionChartRef" class="pf-attribution-panel__chart"></div>
      </div>

      <!-- 归因明细表格 -->
      <div class="pf-attribution-panel__table-wrap">
        <el-table
          :data="attribution.factors"
          stripe
          size="small"
          :border="false"
          class="pf-attribution-table"
        >
          <el-table-column prop="factor" label="因子" min-width="140" />
          <el-table-column label="暴露度" min-width="100" align="right">
            <template #default="{ row }">
              {{ row.exposure.toFixed(3) }}
            </template>
          </el-table-column>
          <el-table-column label="收益贡献 (bps)" min-width="130" align="right">
            <template #default="{ row }">
              <span :class="row.contribution >= 0 ? 'up' : 'down'">
                {{ row.contribution > 0 ? '+' : '' }}{{ row.contribution.toFixed(1) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="t 统计量" min-width="100" align="right">
            <template #default="{ row }">
              <span :class="Math.abs(row.tStat) >= 2 ? 'text-g-900 fw-600' : ''">
                {{ row.tStat.toFixed(2) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="显著性" min-width="80" align="center">
            <template #default="{ row }">
              <el-tag
                :type="Math.abs(row.tStat) >= 2 ? 'success' : 'info'"
                size="small"
                effect="plain"
              >
                {{ Math.abs(row.tStat) >= 2 ? '显著' : '不显著' }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>

    <!-- 空状态 -->
    <div v-if="!attribution && !loading" class="pf-attribution-panel__empty">
      <i class="ri-flask-line"></i>
      <p>选择策略和回测任务，点击"分析"按钮进行归因分析</p>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import * as echarts from 'echarts'
  import type { AttributionResult, ComparisonItem } from '../types'

  defineOptions({ name: 'AttributionPanel' })

  const props = defineProps<{
    attribution: AttributionResult | null
    loading: boolean
    availableStrategies: Array<{ id: string; name: string }>
    availableBacktests: ComparisonItem[]
  }>()

  const emit = defineEmits<{
    analyze: [strategyId: string, backtestId: string]
  }>()

  /** 选中的策略 ID */
  const selectedStrategyId = ref<string>('')
  /** 选中的回测 ID */
  const selectedBacktestId = ref<string>('')

  /** ECharts 图表容器 */
  const attributionChartRef = ref<HTMLDivElement | null>(null)
  let attributionChart: echarts.ECharts | null = null
  let resizeObserver: ResizeObserver | null = null

  /** 触发分析 */
  function handleAnalyze(): void {
    if (!selectedStrategyId.value || !selectedBacktestId.value) return
    emit('analyze', selectedStrategyId.value, selectedBacktestId.value)
  }

  /** 初始化归因柱状图 */
  function initAttributionChart(): void {
    if (!attributionChartRef.value || !props.attribution) return

    const container = attributionChartRef.value
    if (container.clientWidth === 0 || container.clientHeight === 0) return

    if (attributionChart) {
      attributionChart.dispose()
    }

    attributionChart = echarts.init(container)

    const factors = props.attribution.factors
    const names = factors.map((f) => f.factor)
    const values = factors.map((f) => f.contribution)
    const tStats = factors.map((f) => f.tStat)

    // 颜色：正贡献红色（涨），负贡献绿色（跌）
    const barColors = values.map((v) =>
      v >= 0 ? 'var(--art-error)' : 'var(--art-success)'
    )

    attributionChart.setOption({
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: 'var(--default-box-color)',
        borderColor: 'var(--art-card-border)',
        textStyle: { color: 'var(--text-primary)', fontSize: 12 },
        formatter: (params: { name: string; value: number; dataIndex: number }[]) => {
          const p = params[0]
          const t = tStats[p.dataIndex]
          const sign = p.value >= 0 ? '+' : ''
          const sig = Math.abs(t) >= 2 ? '★ 显著' : '不显著'
          return `<strong>${p.name}</strong><br/>
            收益贡献: ${sign}${p.value.toFixed(1)} bps<br/>
            t 统计量: ${t.toFixed(2)} (${sig})`
        },
      },
      grid: {
        top: 8,
        right: 24,
        bottom: 8,
        left: 12,
        containLabel: true,
      },
      xAxis: {
        type: 'value',
        axisLabel: {
          color: 'var(--text-muted)',
          fontSize: 11,
          formatter: (val: number) => `${val.toFixed(0)} bps`,
        },
        splitLine: {
          lineStyle: { color: 'var(--art-card-border)', type: 'dashed' },
        },
      },
      yAxis: {
        type: 'category',
        data: names.reverse(),
        axisLabel: {
          color: 'var(--text-primary)',
          fontSize: 12,
          fontWeight: 500,
        },
        axisLine: { show: false },
        axisTick: { show: false },
      },
      series: [
        {
          type: 'bar',
          data: values
            .reverse()
            .map((v, i) => ({
              value: v,
              itemStyle: {
                color: values.reverse()[i] >= 0 ? '#EF4444' : '#22C55E',
                borderRadius: [0, 4, 4, 0],
              },
            }))
            .reverse(),
          barWidth: 20,
          label: {
            show: true,
            position: 'right',
            color: 'var(--text-secondary)',
            fontSize: 11,
            formatter: (params: { value: number }) => {
              const sign = params.value >= 0 ? '+' : ''
              return `${sign}${params.value.toFixed(1)}`
            },
          },
        },
      ],
    })
  }

  /** ResizeObserver */
  function setupResizeObserver(): void {
    if (!attributionChartRef.value) return
    resizeObserver = new ResizeObserver(() => {
      if (attributionChartRef.value) {
        const { clientWidth, clientHeight } = attributionChartRef.value
        if (clientWidth > 0 && clientHeight > 0) {
          if (!attributionChart) {
            initAttributionChart()
          } else {
            attributionChart.resize()
          }
        }
      }
    })
    resizeObserver.observe(attributionChartRef.value)
  }

  watch(
    () => props.attribution,
    () => {
      nextTick(() => {
        initAttributionChart()
      })
    },
    { deep: true }
  )

  onMounted(() => {
    nextTick(() => {
      setupResizeObserver()
      initAttributionChart()
    })
  })

  onBeforeUnmount(() => {
    resizeObserver?.disconnect()
    attributionChart?.dispose()
  })
</script>

<style lang="scss" scoped>
  @use '../../quant-common';

  .pf-attribution-panel {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  /* ── 工具栏 ── */
  .pf-attribution-panel__toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
  }

  .pf-attribution-panel__inputs {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }

  /* ── KPI 概览 ── */
  .pf-attribution-panel__kpi-row {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
  }

  .pf-attribution-kpi {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 16px;
    text-align: center;
  }

  .pf-attribution-kpi__label {
    font-size: 12px;
    font-weight: 500;
    color: var(--text-secondary);
  }

  .pf-attribution-kpi__value {
    font-family: 'Bahnschrift', 'Segoe UI Variable Display', sans-serif;
    font-size: 24px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    color: var(--text-primary);
    line-height: 1.2;
  }

  .pf-attribution-kpi__value--name {
    font-size: 16px;
    font-weight: 600;
  }

  /* ── 图表区域 ── */
  .pf-attribution-panel__chart-wrap {
    padding: 16px;
  }

  .pf-attribution-panel__chart-title {
    display: flex;
    gap: 8px;
    align-items: center;
    margin: 0 0 12px;
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary);

    i {
      color: var(--art-primary);
    }
  }

  .pf-attribution-panel__chart {
    width: 100%;
    height: 260px;
  }

  /* ── 表格 ── */
  .pf-attribution-panel__table-wrap {
    overflow-x: auto;
  }

  .pf-attribution-table {
    font-size: 13px;

    :deep(.el-table__header th) {
      font-size: 11px;
      font-weight: 600;
      color: var(--text-secondary);
      text-transform: uppercase;
      letter-spacing: 0.03em;
      background: transparent;
      border-bottom: 1px solid var(--art-card-border);
    }

    :deep(.el-table__body td) {
      font-family: 'JetBrains Mono', 'Fira Code', monospace;
      font-size: 13px;
      font-variant-numeric: tabular-nums;
      color: var(--text-primary);
      border-bottom: 1px solid var(--art-card-border);
    }

    :deep(.el-table__body tr:hover > td) {
      background: var(--art-hover-color);
    }
  }

  /* ── 空状态 ── */
  .pf-attribution-panel__empty {
    display: flex;
    flex-direction: column;
    gap: 12px;
    align-items: center;
    justify-content: center;
    padding: 48px 20px;
    color: var(--text-muted);
    text-align: center;

    i {
      font-size: 48px;
      color: var(--art-gray-400);
    }

    p {
      margin: 0;
      font-size: 14px;
      line-height: 1.6;
    }
  }
</style>

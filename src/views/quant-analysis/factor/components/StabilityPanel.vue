<template>
  <div class="sp-shell">
    <div class="grid grid-cols-12 gap-4">
      <!-- 左侧：参数配置 -->
      <div class="col-span-12 lg:col-span-3">
        <div class="glass-card p-4 fa-sticky-card">
          <div class="fa-panel-header">
            <h3 class="fa-panel-title">参数配置</h3>
          </div>
          <div class="space-y-4">
            <div class="fa-param-summary">
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">标的</span>
                <span class="fa-param-summary__val">{{ globalState.symbol }}</span>
              </div>
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">因子</span>
                <span class="fa-param-summary__val">{{ globalState.factorName }}</span>
              </div>
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">周期</span>
                <span class="fa-param-summary__val">{{ periodLabel }}</span>
              </div>
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">K线</span>
                <span class="fa-param-summary__val">{{ globalState.count }} 根</span>
              </div>
            </div>

            <div>
              <label class="quant-label">预测天数: {{ spParams.forwardDays }}</label>
              <el-slider
                v-model="spParams.forwardDays"
                :min="1"
                :max="20"
                :step="1"
                :show-tooltip="true"
              />
            </div>

            <div>
              <label class="quant-label">滚动窗口</label>
              <el-checkbox-group v-model="spParams.windows" class="sp-checkbox-group">
                <el-checkbox value="6m" label="6个月" />
                <el-checkbox value="1y" label="1年" />
                <el-checkbox value="2y" label="2年" />
              </el-checkbox-group>
            </div>

            <el-button type="primary" class="w-full" :loading="loading" @click="runAnalysis">
              <i :class="loading ? 'ri-loader-4-line animate-spin' : 'ri-refresh-line'" />
              {{ loading ? '分析中...' : '运行稳定性分析' }}
            </el-button>
          </div>
        </div>
      </div>

      <!-- 右侧：结果区 -->
      <div class="col-span-12 lg:col-span-9">
        <!-- 空状态 -->
        <FactorEmptyState
          v-if="!result && !loading"
          icon="ri-bar-chart-grouped-line"
          title="因子稳定性分析"
          desc="配置参数后，点击「运行稳定性分析」评估因子在不同窗口/市场环境的 IC 表现"
        />

        <template v-if="result">
          <!-- 汇总表 -->
          <div class="glass-card p-4 mb-4">
            <h4 class="sp-section-title"><i class="ri-table-line" /> 滚动窗口 IC 汇总</h4>
            <table class="sp-table">
              <thead>
                <tr>
                  <th>窗口</th>
                  <th>IC 均值</th>
                  <th>ICIR</th>
                  <th>IC 胜率</th>
                  <th>样本数</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(stat, window) in result.rolling_ic.windows" :key="window">
                  <td class="sp-td-window">{{ window }}</td>
                  <td :class="stat.ic_mean != null ? getICClass(stat.ic_mean) : ''">
                    {{ stat.ic_mean != null ? stat.ic_mean.toFixed(4) : '-' }}
                  </td>
                  <td :class="stat.icir != null ? getICIRClass(stat.icir) : ''">
                    {{ stat.icir != null ? stat.icir.toFixed(4) : '-' }}
                  </td>
                  <td>
                    {{ stat.win_rate != null ? `${(stat.win_rate * 100).toFixed(1)}%` : '-' }}
                  </td>
                  <td>{{ stat.n }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- 图表折叠区 -->
          <div class="glass-card p-4">
            <el-collapse v-model="openCollapse">
              <!-- 滚动 IC 时序 -->
              <el-collapse-item name="rolling" title="📈 滚动 IC 时序">
                <div ref="rollingIcRef" class="sp-chart"></div>
              </el-collapse-item>

              <!-- 市场环境分层 -->
              <el-collapse-item name="regime" title="🏔️ 市场环境分层 IC">
                <div ref="regimeRef" class="sp-chart"></div>
              </el-collapse-item>

              <!-- 分组 IC（市值/行业） -->
              <el-collapse-item
                v-if="result.subgroup_ic?.subgroups?.length"
                name="subgroup"
                title="📊 市值/行业分组 IC"
              >
                <div ref="subgroupRef" class="sp-chart"></div>
              </el-collapse-item>

              <!-- 参数敏感性热力图 -->
              <el-collapse-item name="sensitivity" title="🔥 参数敏感性热力图">
                <div ref="sensitivityRef" class="sp-chart"></div>
              </el-collapse-item>
            </el-collapse>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  import { ref, reactive, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { ElMessage } from '@/utils/element'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import { useFactorFormatters } from '../composables/core/useFactorFormatters'
  import { factorApi } from '@/api/quant/factor'
  import FactorEmptyState from './shared/FactorEmptyState.vue'

  const { state: globalState, periodLabel, markStepComplete } = useGlobalParams()
  const { getICClass, getICIRClass } = useFactorFormatters()

  const spParams = reactive({
    forwardDays: 5,
    windows: ['6m', '1y', '2y'] as string[]
  })

  const loading = ref(false)
  const result = ref<Awaited<ReturnType<typeof factorApi.robustnessAnalysis>> | null>(null)
  const openCollapse = ref<string[]>(['rolling'])

  // ── 图表 ref ─────────────────────────────────────────────────────────────────
  const rollingIcRef = ref<HTMLElement>()
  const regimeRef = ref<HTMLElement>()
  const subgroupRef = ref<HTMLElement>()
  const sensitivityRef = ref<HTMLElement>()

  type ChartInst = ReturnType<typeof echarts.init>
  let rollingIcChart: ChartInst | null = null
  let regimeChart: ChartInst | null = null
  let subgroupChart: ChartInst | null = null
  let sensitivityChart: ChartInst | null = null

  function safeInit(el: HTMLElement | undefined, existing: ChartInst | null): ChartInst | null {
    if (!el) return existing
    if (existing) existing.dispose()
    const { clientWidth, clientHeight } = el
    if (clientWidth > 0 && clientHeight > 0) return echarts.init(el)
    return existing
  }

  // ── 图表渲染 ─────────────────────────────────────────────────────────────────

  function renderRollingIcChart() {
    if (!rollingIcRef.value || !result.value) return
    rollingIcChart = safeInit(rollingIcRef.value, rollingIcChart)
    if (!rollingIcChart) return

    const series = result.value.rolling_ic.ic_series
    const data = series.map((v, i) => [i, v]).filter(([, v]) => v != null)

    rollingIcChart.setOption({
      tooltip: {
        trigger: 'axis',
        formatter: (p: Array<{ value: [number, number] }>) =>
          `第 ${p[0]?.value[0] + 1} 根: ${p[0]?.value[1]?.toFixed(4) ?? '-'}`
      },
      grid: { left: '8%', right: '4%', top: '8%', bottom: '12%' },
      xAxis: { type: 'value', name: 'K线序号', nameTextStyle: { fontSize: 11 } },
      yAxis: { type: 'value', name: 'IC', axisLabel: { formatter: (v: number) => v.toFixed(2) } },
      series: [
        {
          type: 'line',
          data,
          lineStyle: { color: getCssVar('--chart-8') || '#6366f1', width: 1.5 },
          symbol: 'none',
          smooth: true,
          areaStyle: { color: 'rgba(99,102,241,0.08)' }
        }
      ]
    })
  }

  function renderRegimeChart() {
    if (!regimeRef.value || !result.value) return
    regimeChart = safeInit(regimeRef.value, regimeChart)
    if (!regimeChart) return

    const regimes = result.value.regime_split.regimes
    const labels = Object.keys(regimes)
    const icMeans = labels.map((k) => regimes[k].ic_mean)
    const icirs = labels.map((k) => regimes[k].icir)
    const winRates = labels.map((k) => regimes[k].win_rate)

    regimeChart.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { data: ['IC 均值', 'ICIR', 'IC 胜率'], top: 0 },
      grid: { left: '10%', right: '4%', top: '14%', bottom: '12%' },
      xAxis: { type: 'category', data: labels },
      yAxis: [
        { type: 'value', name: 'IC / ICIR', axisLabel: { formatter: (v: number) => v.toFixed(2) } },
        {
          type: 'value',
          name: '胜率',
          axisLabel: { formatter: (v: number) => `${(v * 100).toFixed(0)}%` }
        }
      ],
      series: [
        {
          name: 'IC 均值',
          type: 'bar',
          data: icMeans,
          itemStyle: { color: getCssVar('--chart-8') || '#6366f1' },
          barGap: '10%'
        },
        {
          name: 'ICIR',
          type: 'bar',
          data: icirs,
          itemStyle: { color: getCssVar('--art-warning') || '#f59e0b' }
        },
        {
          name: 'IC 胜率',
          type: 'line',
          yAxisIndex: 1,
          data: winRates,
          itemStyle: { color: getCssVar('--art-success') || '#22c55e' },
          symbol: 'circle',
          symbolSize: 8
        }
      ]
    })
  }

  function renderSubgroupChart() {
    if (!subgroupRef.value || !result.value?.subgroup_ic?.subgroups?.length) return
    subgroupChart = safeInit(subgroupRef.value, subgroupChart)
    if (!subgroupChart) return

    const subgroups = result.value.subgroup_ic.subgroups
    const labels = subgroups.map((s) => s.label)
    const icMeans = subgroups.map((s) => s.ic_mean)
    const icirs = subgroups.map((s) => s.icir)

    subgroupChart.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { data: ['IC 均值', 'ICIR'], top: 0 },
      grid: { left: '12%', right: '4%', top: '14%', bottom: '12%' },
      xAxis: { type: 'category', data: labels, axisLabel: { rotate: 30, fontSize: 11 } },
      yAxis: { type: 'value', name: '值', axisLabel: { formatter: (v: number) => v.toFixed(2) } },
      series: [
        {
          name: 'IC 均值',
          type: 'bar',
          data: icMeans,
          itemStyle: { color: getCssVar('--chart-8') || '#6366f1' },
          barGap: '10%'
        },
        {
          name: 'ICIR',
          type: 'bar',
          data: icirs,
          itemStyle: { color: getCssVar('--art-warning') || '#f59e0b' }
        }
      ]
    })
  }

  function renderSensitivityChart() {
    if (!sensitivityRef.value || !result.value) return
    sensitivityChart = safeInit(sensitivityRef.value, sensitivityChart)
    if (!sensitivityChart) return

    const sens = result.value.sensitivity
    // 后端的 heatmap 是 [window_idx][forward_day_idx]，需要转置
    const heatData: [number, number, number][] = []
    for (let i = 0; i < sens.windows.length; i++) {
      for (let j = 0; j < sens.forward_days.length; j++) {
        const v = sens.heatmap[i]?.[j]
        if (v != null) heatData.push([j, i, v])
      }
    }

    sensitivityChart.setOption({
      tooltip: {
        position: 'top',
        formatter: (p: { value: [number, number, number] }) =>
          `窗口 ${sens.windows[p.value[1]]} × 预测期 ${sens.forward_days[p.value[0]]} 天: ICIR = ${p.value[2].toFixed(3)}`
      },
      grid: { left: '16%', right: '12%', top: '8%', bottom: '18%' },
      xAxis: {
        type: 'category',
        data: sens.forward_days,
        name: '预测期（天）',
        nameLocation: 'middle',
        nameGap: 28
      },
      yAxis: {
        type: 'category',
        data: sens.windows,
        name: '滚动窗口',
        nameLocation: 'middle',
        nameGap: 55
      },
      visualMap: {
        min: -1,
        max: 1,
        calculable: true,
        orient: 'horizontal',
        left: 'center',
        bottom: 0,
        inRange: { color: ['#ef4444', '#f5f5f5', '#22c55e'] }
      },
      series: [
        {
          type: 'heatmap',
          data: heatData,
          label: {
            show: true,
            fontSize: 10,
            formatter: (p: { value: [number, number, number] }) => p.value[2].toFixed(2)
          }
        }
      ]
    })
  }

  // 监听折叠面板
  watch(openCollapse, async (opened) => {
    await nextTick()
    if (opened.includes('rolling')) renderRollingIcChart()
    if (opened.includes('regime')) renderRegimeChart()
    if (opened.includes('subgroup')) renderSubgroupChart()
    if (opened.includes('sensitivity')) renderSensitivityChart()
  })

  // ── 运行分析 ─────────────────────────────────────────────────────────────────

  async function runAnalysis() {
    loading.value = true
    result.value = null
    try {
      const res = await factorApi.robustnessAnalysis({
        symbol: globalState.symbol,
        factor_name: globalState.factorName,
        period: globalState.period,
        count: Math.max(globalState.count, 250),
        forward_days: spParams.forwardDays
      })
      result.value = res
      openCollapse.value = ['rolling']
      markStepComplete('stability')
      ElMessage.success('稳定性分析完成')
      await nextTick()
      renderRollingIcChart()
    } catch (err: unknown) {
      ElMessage.error(err instanceof Error ? err.message : '稳定性分析失败')
    } finally {
      loading.value = false
    }
  }

  // ── Resize + Cleanup ─────────────────────────────────────────────────────────

  let resizeObserver: ResizeObserver | null = null

  onMounted(() => {
    resizeObserver = new ResizeObserver(() => {
      rollingIcChart?.resize()
      regimeChart?.resize()
      subgroupChart?.resize()
      sensitivityChart?.resize()
    })
    const shell = document.querySelector('.sp-shell')
    if (shell) resizeObserver.observe(shell)
  })

  onBeforeUnmount(() => {
    resizeObserver?.disconnect()
    rollingIcChart?.dispose()
    regimeChart?.dispose()
    subgroupChart?.dispose()
    sensitivityChart?.dispose()
  })

  defineOptions({ name: 'StabilityPanel' })
</script>

<style lang="scss" scoped>
  @use '../factor-common';

  .sp-shell {
    display: flex;
    flex-direction: column;
  }

  .sp-empty {
    display: flex;
    flex-direction: column;
    gap: 8px;
    align-items: center;
    justify-content: center;
    padding: 80px 0;

    &__icon {
      font-size: 48px;
      color: var(--el-border-color);
    }

    &__title {
      margin: 0;
      font-size: 16px;
      font-weight: 600;
      color: var(--art-gray-600);
    }

    &__desc {
      max-width: 360px;
      margin: 0;
      font-size: 12px;
      color: var(--art-gray-400);
      text-align: center;
    }
  }

  .sp-section-title {
    display: flex;
    gap: 6px;
    align-items: center;
    margin: 0 0 10px;
    font-size: 13px;
    font-weight: 700;
    color: var(--art-gray-800);

    i {
      color: var(--el-color-primary);
    }
  }

  .fa-panel-title {
    margin: 0 0 6px;
    font-size: 13px;
    font-weight: 700;
    color: var(--art-gray-800);
  }

  .quant-label {
    display: block;
    margin-bottom: 4px;
    font-size: 12px;
    font-weight: 600;
    color: var(--art-gray-600);
  }

  .space-y-4 > * + * {
    margin-top: 14px;
  }

  .fa-param-summary {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 12px 14px;
    background: rgb(99 102 241 / 4%);
    border: 1px solid rgb(99 102 241 / 12%);
    border-radius: 12px;
  }

  .fa-param-summary__row {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    font-size: 12px;
    line-height: 1.5;
  }

  .fa-param-summary__label {
    font-weight: 600;
    color: var(--el-text-color-secondary, #64748b);
  }

  .fa-param-summary__val {
    font-family: var(--font-mono);
    font-size: 11px;
    font-weight: 700;
    color: var(--el-text-color-primary, #0f172a);
  }

  /* 左侧参数卡片 sticky 固定 */
  .fa-sticky-card {
    position: sticky;
    top: 80px;
    align-self: start;
  }

  .sp-checkbox-group {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  /* 汇总表 */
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

  /* 图表 */
  .sp-chart {
    width: 100%;
    height: 280px;
  }

  /* IC 数值颜色 */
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

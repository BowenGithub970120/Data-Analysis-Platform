<template>
  <div class="fa-module">
    <div class="glass-card p-4 fa-section-card">
      <div class="fa-section-header">
        <div>
          <h3 class="fa-panel-title"> <i class="ri-calendar-line"></i> 多周期对比 </h3>
          <p class="fa-section-subtitle"
            >并排展示不同 forward_days 下的 IC / ICIR / 胜率，识别因子最佳预测窗口</p
          >
        </div>
        <el-button size="small" type="primary" :loading="loading" @click="runMultiPeriod">
          <i :class="loading ? 'ri-loader-4-line animate-spin' : 'ri-play-line'"></i>
          运行对比
        </el-button>
      </div>

      <!-- 参数配置 -->
      <div class="fa-mp-config">
        <div class="fa-mp-config-row">
          <label class="quant-label">预测天数：</label>
          <el-checkbox-group v-model="selectedPeriods" size="small">
            <el-checkbox-button v-for="p in PERIOD_OPTIONS" :key="p" :value="p"
              >{{ p }}天</el-checkbox-button
            >
          </el-checkbox-group>
        </div>
      </div>

      <!-- 雷达图 + 对比表格 -->
      <div v-if="results.length > 0" class="fa-mp-results">
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <!-- 雷达图 -->
          <div class="glass-card p-4">
            <div class="fa-mp-chart-title">IC 特征雷达图</div>
            <div ref="radarRef" style="width: 100%; height: 380px" />
          </div>

          <!-- IC 对比柱状图 -->
          <div class="glass-card p-4">
            <div class="fa-mp-chart-title">各周期 IC/ICIR 对比</div>
            <div ref="barRef" style="width: 100%; height: 380px" />
          </div>
        </div>

        <!-- 对比表格 -->
        <div class="glass-card p-4 mt-4">
          <div class="fa-mp-chart-title">多周期 IC 统计对比</div>
          <el-table :data="results" stripe size="small" style="margin-top: 8px">
            <el-table-column prop="forwardDays" label="预测天数" width="100" />
            <el-table-column prop="icMean" label="IC 均值" width="120">
              <template #default="{ row }">
                <span
                  :style="{
                    color: row.icMean > 0 ? 'var(--art-error)' : 'var(--art-success)',
                    fontWeight: 700
                  }"
                >
                  {{ row.icMean.toFixed(4) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="icir" label="ICIR" width="120">
              <template #default="{ row }">
                <span
                  :style="{
                    color: Math.abs(row.icir) > 0.5 ? '#3b82f6' : '#94a3b8',
                    fontWeight: 700
                  }"
                >
                  {{ row.icir.toFixed(4) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="icWinRate" label="IC 胜率" width="120">
              <template #default="{ row }"> {{ (row.icWinRate * 100).toFixed(1) }}% </template>
            </el-table-column>
            <el-table-column prop="qualityScore" label="因子评分" width="120">
              <template #default="{ row }">
                <span
                  :style="{
                    color:
                      row.qualityScore >= 75
                        ? '#22c55e'
                        : row.qualityScore >= 55
                          ? '#3b82f6'
                          : row.qualityScore >= 35
                            ? '#eab308'
                            : '#ef4444',
                    fontWeight: 700
                  }"
                >
                  {{ row.qualityScore }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="grade" label="评级" width="80">
              <template #default="{ row }">
                <el-tag
                  :type="
                    row.grade === 'A'
                      ? 'success'
                      : row.grade === 'B'
                        ? 'primary'
                        : row.grade === 'C'
                          ? 'warning'
                          : 'danger'
                  "
                  size="small"
                >
                  {{ row.grade }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="推荐度" min-width="120">
              <template #default="{ row }">
                <el-progress
                  :percentage="row.qualityScore"
                  :color="
                    row.qualityScore >= 75
                      ? '#22c55e'
                      : row.qualityScore >= 55
                        ? '#3b82f6'
                        : row.qualityScore >= 35
                          ? '#eab308'
                          : '#ef4444'
                  "
                  :stroke-width="8"
                  :show-text="false"
                />
              </template>
            </el-table-column>
          </el-table>
        </div>

        <!-- 结论 -->
        <div v-if="bestPeriod" class="fa-mp-conclusion glass-card p-4 mt-4">
          <i class="ri-lightbulb-line" style="color: var(--el-color-warning)"></i>
          <span>
            最佳预测窗口：<b>{{ bestPeriod.forwardDays }} 天</b> （IC={{
              bestPeriod.icMean.toFixed(4)
            }}，ICIR={{ bestPeriod.icir.toFixed(4) }}，评分={{ bestPeriod.qualityScore }}）
          </span>
        </div>
      </div>

      <div v-else-if="!loading" class="fa-chart-empty">
        <i class="ri-calendar-line"></i>
        <span>选择预测天数并运行对比</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  import { ref, computed, nextTick } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { ElMessage } from '@/utils/element'
  import { factorApi } from '@/api/quant/factor'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import { useQuantDataSource } from '@/composables/useQuantDataSource'
  import {
    computeFactorQualityScore,
    getGradeFromScore
  } from '../composables/core/useFactorFormatters'

  const { state: globalState } = useGlobalParams()
  const { activeDataSource } = useQuantDataSource()

  const PERIOD_OPTIONS = [1, 3, 5, 10, 20]
  const selectedPeriods = ref<number[]>([1, 5, 10, 20])
  const loading = ref(false)

  interface PeriodResult {
    forwardDays: number
    icMean: number
    icir: number
    icWinRate: number
    qualityScore: number
    grade: string
  }

  const results = ref<PeriodResult[]>([])
  const radarRef = ref<HTMLElement>()
  const barRef = ref<HTMLElement>()

  const bestPeriod = computed(() => {
    if (results.value.length === 0) return null
    return results.value.reduce(
      (best, r) => (r.qualityScore > best.qualityScore ? r : best),
      results.value[0]
    )
  })

  async function runMultiPeriod() {
    if (selectedPeriods.value.length < 2) {
      ElMessage.warning('至少选择 2 个预测天数')
      return
    }

    loading.value = true
    results.value = []

    try {
      const promises = selectedPeriods.value.map(async (fwd) => {
        const result = await factorApi.analyzeSingle({
          symbol: globalState.symbol,
          factor_name: globalState.factorName,
          period: globalState.period,
          count: globalState.count,
          forward_days: fwd,
          quantiles: 5,
          periods: [1, 5, 10],
          source: activeDataSource.value,
          n_peers: 20
        })

        // 从 tear_sheet 提取 IC 统计
        const ts = result.tear_sheet
        let icMean = 0
        let icir = 0
        let icWinRate = 0

        if (ts?.ic_analysis?.ic_summary) {
          const firstPeriod = Object.keys(ts.ic_analysis.ic_summary)[0]
          const summary = firstPeriod ? ts.ic_analysis.ic_summary[firstPeriod] : null
          if (summary) {
            icMean = summary.mean || 0
            icir = summary.ir || 0
            icWinRate = summary.positive_rate || 0
          }
        }

        const score = (result as unknown as Record<string, unknown>).quality_score as
          | number
          | undefined
        const grade = (result as unknown as Record<string, unknown>).quality_grade as
          | string
          | undefined

        return {
          forwardDays: fwd,
          icMean,
          icir,
          icWinRate,
          qualityScore:
            typeof score === 'number'
              ? score
              : computeFactorQualityScore({ icMean, icir, icWinRate, turnover: 0.5 }),
          grade: grade ?? getGradeFromScore(typeof score === 'number' ? score : 0)
        } as PeriodResult
      })

      results.value = await Promise.all(promises)
      await nextTick()
      renderCharts()
    } catch (e) {
      ElMessage.error(e instanceof Error ? e.message : '多周期对比失败')
    } finally {
      loading.value = false
    }
  }

  function renderCharts() {
    renderRadar()
    renderBar()
  }

  function renderRadar() {
    if (!radarRef.value || results.value.length === 0) return
    const chart = echarts.init(radarRef.value)

    // 归一化指标到 [0, 100]
    const normalize = (v: number, max: number) => Math.min(100, Math.max(0, (v / max) * 100))

    chart.setOption({
      tooltip: {},
      legend: {
        data: results.value.map((r) => `${r.forwardDays}天`),
        bottom: 0
      },
      radar: {
        indicator: [
          { name: 'IC 均值', max: 100 },
          { name: 'ICIR', max: 100 },
          { name: 'IC 胜率', max: 100 },
          { name: '因子评分', max: 100 }
        ],
        center: ['50%', '45%'],
        radius: '65%'
      },
      series: [
        {
          type: 'radar',
          data: results.value.map((r, _i) => ({
            name: `${r.forwardDays}天`,
            value: [
              normalize(Math.abs(r.icMean), 0.15),
              normalize(Math.abs(r.icir), 2),
              normalize(r.icWinRate, 1),
              r.qualityScore
            ],
            areaStyle: { opacity: 0.15 },
            lineStyle: { width: 2 }
          }))
        }
      ],
      color: ['#6366f1', '#8b5cf6', '#ec4899', '#f59e0b', '#22c55e']
    })
  }

  function renderBar() {
    if (!barRef.value || results.value.length === 0) return
    const chart = echarts.init(barRef.value)

    const labels = results.value.map((r) => `${r.forwardDays}天`)

    chart.setOption({
      tooltip: { trigger: 'axis' },
      legend: { data: ['IC 均值', 'ICIR', '因子评分'], bottom: 0 },
      grid: { left: '10%', right: '8%', top: '12%', bottom: '18%' },
      xAxis: { type: 'category', data: labels },
      yAxis: [
        { type: 'value', name: 'IC / ICIR', axisLabel: { formatter: (v: number) => v.toFixed(2) } },
        { type: 'value', name: '评分', axisLabel: { formatter: (v: number) => v.toFixed(0) } }
      ],
      series: [
        {
          name: 'IC 均值',
          type: 'bar',
          data: results.value.map((r) => r.icMean),
          itemStyle: { color: getCssVar('--chart-8') || '#6366f1' }
        },
        {
          name: 'ICIR',
          type: 'bar',
          data: results.value.map((r) => r.icir),
          itemStyle: { color: getCssVar('--chart-4') || '#8b5cf6' }
        },
        {
          name: '因子评分',
          type: 'line',
          yAxisIndex: 1,
          data: results.value.map((r) => r.qualityScore),
          lineStyle: { color: getCssVar('--art-warning') || '#f59e0b', width: 2 },
          symbol: 'circle',
          symbolSize: 8
        }
      ]
    })
  }

  defineOptions({ name: 'MultiPeriodComparePanel' })
</script>

<style lang="scss" scoped>
  @use '../factor-common';
  @use '../../quant-common' as *;

  .fa-mp-config {
    margin: 12px 0;
  }

  .fa-mp-config-row {
    display: flex;
    gap: 10px;
    align-items: center;
  }

  .fa-mp-results {
    margin-top: 16px;
  }

  .fa-mp-chart-title {
    margin-bottom: 4px;
    font-size: 13px;
    font-weight: 700;
    color: var(--qa-text);
  }

  .fa-mp-conclusion {
    display: flex;
    gap: 8px;
    align-items: center;
    font-size: 13px;
    color: var(--qa-text);

    b {
      color: var(--el-color-primary);
    }
  }
</style>

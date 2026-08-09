<template>
  <div class="fa-module">
    <div class="glass-card p-4 fa-section-card">
      <div class="fa-section-header">
        <div>
          <h3 class="fa-panel-title"> <i class="ri-scales-3-line"></i> Barra 风格因子基准 </h3>
          <p class="fa-section-subtitle"
            >将自定义因子与 Barra 风格因子（Momentum / Value / Size / Volatility /
            Liquidity）对比，评估风格暴露</p
          >
        </div>
      </div>

      <!-- 当前因子 vs Barra 因子对比 -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <!-- 对比表格 -->
        <div class="glass-card p-4">
          <div class="fa-barra-chart-title">风格因子基准对比</div>
          <el-table :data="barraComparison" stripe size="small" style="margin-top: 8px">
            <el-table-column prop="name" label="风格因子" width="120" />
            <el-table-column prop="icMean" label="IC 均值" width="100">
              <template #default="{ row }">
                <span
                  :style="{
                    color: row.icMean > 0 ? 'var(--art-error)' : 'var(--art-success)',
                    fontWeight: 700
                  }"
                >
                  {{ row.icMean !== null ? row.icMean.toFixed(4) : '--' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="icir" label="ICIR" width="100">
              <template #default="{ row }">
                {{ row.icir !== null ? row.icir.toFixed(4) : '--' }}
              </template>
            </el-table-column>
            <el-table-column prop="grade" label="评级" width="80">
              <template #default="{ row }">
                <el-tag
                  v-if="row.grade"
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
                <span v-else>--</span>
              </template>
            </el-table-column>
            <el-table-column label="对比" min-width="120">
              <template #default="{ row }">
                <span
                  v-if="row.comparison"
                  :style="{
                    color:
                      row.comparison === '优于'
                        ? 'var(--art-error)'
                        : row.comparison === '持平'
                          ? 'var(--art-gray-600)'
                          : 'var(--art-success)',
                    fontWeight: 700
                  }"
                >
                  {{ row.comparison }}
                </span>
                <span v-else>--</span>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <!-- 雷达图 -->
        <div class="glass-card p-4">
          <div class="fa-barra-chart-title">IC 特征对比雷达图</div>
          <div ref="radarRef" style="width: 100%; height: 380px" />
        </div>
      </div>

      <!-- Barra 风格说明 -->
      <div class="fa-barra-legend glass-card p-4 mt-4">
        <div class="fa-barra-chart-title">Barra 风格因子说明</div>
        <div class="fa-barra-legend-grid">
          <div v-for="style in BARRA_STYLES" :key="style.key" class="fa-barra-legend-item">
            <div class="fa-barra-legend-name">
              <i :class="style.icon"></i>
              {{ style.name }}
            </div>
            <div class="fa-barra-legend-desc">{{ style.description }}</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, watch, onMounted, nextTick } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { factorApi } from '@/api/quant/factor'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import { useQuantDataSource } from '@/composables/useQuantDataSource'
  import { useSingleFactor } from '../composables/analysis/useSingleFactor'
  import {
    computeFactorQualityScore,
    getGradeFromScore
  } from '../composables/core/useFactorFormatters'

  const { state: globalState } = useGlobalParams()
  const { activeDataSource } = useQuantDataSource()
  const { qualityScore: currentScore, icStats: currentIC, params: singleParams } = useSingleFactor()

  const radarRef = ref<HTMLElement>()

  const BARRA_STYLES = [
    {
      key: 'momentum',
      name: '动量因子 (Momentum)',
      icon: 'ri-speed-up-line',
      barraName: 'alpha042',
      description: '过去 N 期收益率趋势，捕捉趋势延续效应'
    },
    {
      key: 'value',
      name: '价值因子 (Value)',
      icon: 'ri-money-dollar-circle-line',
      barraName: 'alpha012',
      description: '估值比率（EP/BP/SP），衡量价格是否合理'
    },
    {
      key: 'size',
      name: '市值因子 (Size)',
      icon: 'ri-building-2-line',
      barraName: 'alpha018',
      description: '总市值/流通市值，大盘 vs 小盘风格'
    },
    {
      key: 'volatility',
      name: '波动率因子 (Volatility)',
      icon: 'ri-pulse-line',
      barraName: 'alpha007',
      description: '历史收益波动率，低波 vs 高波效应'
    },
    {
      key: 'liquidity',
      name: '流动性因子 (Liquidity)',
      icon: 'ri-water-flash-line',
      barraName: 'alpha006',
      description: '成交量/换手率，衡量交易活跃度'
    }
  ]

  interface BarraCompareRow {
    name: string
    key: string
    icMean: number | null
    icir: number | null
    grade: string | null
    comparison: string | null
  }

  const barraComparison = ref<BarraCompareRow[]>([])
  const barraICData = ref<Record<string, { icMean: number; icir: number }>>({})

  /** 对比当前因子与 Barra 风格因子 */
  async function compareWithBarra() {
    // 当前因子指标
    const currentICMean = parseFloat(currentIC.icMean) || 0
    const currentICIR = parseFloat(currentIC.icir) || 0

    // 先加入当前因子到对比
    const rows: BarraCompareRow[] = [
      {
        name: `当前: ${singleParams.factorName}`,
        key: 'current',
        icMean: currentICMean,
        icir: currentICIR,
        grade: currentScore.value !== null ? getGradeFromScore(currentScore.value) : null,
        comparison: null
      }
    ]

    const barraResults: Record<string, { icMean: number; icir: number }> = {
      current: { icMean: currentICMean, icir: currentICIR }
    }

    // 逐个运行 Barra 风格因子
    for (const style of BARRA_STYLES) {
      try {
        const result = await factorApi.analyzeSingle({
          symbol: globalState.symbol,
          factor_name: style.barraName,
          period: globalState.period,
          count: globalState.count,
          forward_days: 5,
          quantiles: 5,
          periods: [1, 5, 10],
          source: activeDataSource.value,
          n_peers: 20
        })

        const ts = result.tear_sheet
        let icMean = 0
        let icir = 0

        if (ts?.ic_analysis?.ic_summary) {
          const firstPeriod = Object.keys(ts.ic_analysis.ic_summary)[0]
          const summary = firstPeriod ? ts.ic_analysis.ic_summary[firstPeriod] : null
          if (summary) {
            icMean = summary.mean || 0
            icir = summary.ir || 0
          }
        }

        barraResults[style.key] = { icMean, icir }

        // 对比判定
        let comparison: string | null = null
        if (currentICMean !== 0) {
          const icRatio = Math.abs(icMean) / Math.abs(currentICMean)
          if (icRatio < 0.5) comparison = '优于'
          else if (icRatio < 1.2) comparison = '持平'
          else comparison = '不及'
        }

        const backendScore = (result as unknown as Record<string, unknown>).quality_score as
          | number
          | undefined
        const backendGrade = (result as unknown as Record<string, unknown>).quality_grade as
          | string
          | undefined
        const score =
          typeof backendScore === 'number'
            ? backendScore
            : computeFactorQualityScore({ icMean, icir, icWinRate: 0.5, turnover: 0.5 })

        rows.push({
          name: style.name,
          key: style.key,
          icMean,
          icir,
          grade: backendGrade ?? getGradeFromScore(score),
          comparison
        })
      } catch (error: unknown) {
        console.error('[BarraBenchmarkPanel->score] error:', error)
        rows.push({
          name: style.name,
          key: style.key,
          icMean: null,
          icir: null,
          grade: null,
          comparison: null
        })
      }
    }

    barraComparison.value = rows
    barraICData.value = barraResults

    await nextTick()
    renderRadar()
  }

  function renderRadar() {
    if (!radarRef.value || Object.keys(barraICData.value).length < 2) return
    const chart = echarts.init(radarRef.value)

    const normalize = (v: number, max: number) =>
      Math.min(100, Math.max(0, (Math.abs(v) / max) * 100))

    const data = Object.entries(barraICData.value).map(([key, val]) => {
      const label =
        key === 'current'
          ? singleParams.factorName
          : BARRA_STYLES.find((s) => s.key === key)?.name.split(' ')[0] || key
      return {
        name: label,
        value: [normalize(val.icMean, 0.15), normalize(val.icir, 2)],
        areaStyle: { opacity: 0.1 },
        lineStyle: { width: 2 }
      }
    })

    chart.setOption({
      tooltip: {},
      legend: { data: data.map((d) => d.name), bottom: 0 },
      radar: {
        indicator: [
          { name: 'IC 均值', max: 100 },
          { name: 'ICIR', max: 100 }
        ],
        center: ['50%', '45%'],
        radius: '65%'
      },
      series: [{ type: 'radar', data }],
      color: [
        'var(--chart-8)',
        'var(--art-success)',
        'var(--art-warning)',
        'var(--chart-4)',
        'var(--chart-7)',
        'var(--art-primary)'
      ]
    })
  }

  // 当有分析数据时自动触发对比
  watch(
    () => currentScore.value,
    (newVal) => {
      if (newVal !== null) {
        compareWithBarra()
      }
    }
  )

  onMounted(() => {
    if (currentScore.value !== null) {
      compareWithBarra()
    }
  })

  defineOptions({ name: 'BarraBenchmarkPanel' })
</script>

<style lang="scss" scoped>
  @use '../factor-common';
  @use '../../quant-common' as *;

  .fa-barra-chart-title {
    margin-bottom: 4px;
    font-size: 13px;
    font-weight: 700;
    color: var(--qa-text);
  }

  .fa-barra-legend {
    margin-top: 16px;
  }

  .fa-barra-legend-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 12px;
    margin-top: 8px;
  }

  .fa-barra-legend-item {
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 8px 12px;
    background: rgb(99 102 241 / 2%);
    border: 1px solid rgb(148 163 184 / 15%);
    border-radius: 8px;
  }

  .fa-barra-legend-name {
    display: flex;
    gap: 6px;
    align-items: center;
    font-size: 12px;
    font-weight: 700;
    color: var(--qa-text);

    i {
      color: var(--el-color-primary);
    }
  }

  .fa-barra-legend-desc {
    font-size: 11px;
    line-height: 1.5;
    color: var(--qa-text-sub);
  }
</style>

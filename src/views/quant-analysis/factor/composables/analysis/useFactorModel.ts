// ── composables/useFactorModel.ts ───────────────────────────────────────────
// 因子模型（PCA/EFA）状态管理（Phase 0 骨架，Phase 1 完善）
// 负责调用后端 /api/v1/factor/suitability、/loadings、/score 端点
// =============================================================================

import { getCssVar } from '@/utils/ui/colors'
import { ref, computed, shallowRef, nextTick } from 'vue'
import { ElMessage } from '@/utils/element'
import { factorApi } from '@/api/quant/factor'
import { echarts } from '@/plugins/echarts'

// ── 类型定义 ─────────────────────────────────────────────────────────────────

export interface FactorModelParams {
  symbols: string[]
  factorName: string
  period: string
  count: number
  extractMethod: 'pca' | 'efa'
  rotation: 'varimax' | 'promax' | 'none'
  scoreMethod: 'variance_weighted' | 'equal' | 'ic_weighted'
}

export interface ScoreRankItem {
  rank: number
  symbol: string
  score: number
  components?: number[]
}

export interface FactorModelResult {
  suitability: {
    bartlett_p: number | null
    kmo: number | null
    n_assets: number
    n_observations: number
    suitable: boolean
  }
  n_components: number
  explained_variance: number[]
  cumulative_variance: number
  loadings: number[][]
  score_rank: ScoreRankItem[]
  method: string
}

// ── 状态 ─────────────────────────────────────────────────────────────────────

const _loading = ref(false)
const _result = shallowRef<FactorModelResult | null>(null)

// 图表 DOM refs
const loadingsHeatmapRef = ref<HTMLDivElement | null>(null)
const scoreRankRef = ref<HTMLDivElement | null>(null)
const clusterRef = ref<HTMLDivElement | null>(null)
const attributionRef = ref<HTMLDivElement | null>(null)

// ECharts 实例缓存（避免重复 init）
let _loadingsChart: ReturnType<typeof echarts.init> | null = null
let _scoreRankChart: ReturnType<typeof echarts.init> | null = null
let _clusterChart: ReturnType<typeof echarts.init> | null = null
let _attributionChart: ReturnType<typeof echarts.init> | null = null

/** 安全初始化 ECharts 实例 */
function _safeInit(el: HTMLElement, existing: ReturnType<typeof echarts.init> | null) {
  if (!el) return null
  if (existing && !existing.isDisposed()) {
    existing.resize()
    return existing
  }
  return echarts.init(el)
}

// ── 计算属性 ─────────────────────────────────────────────────────────────────

const scoreRankData = computed<ScoreRankItem[]>(() => _result.value?.score_rank ?? [])

const bartlettP = computed(() => {
  const p = _result.value?.suitability?.bartlett_p
  return p != null ? p.toExponential(2) : '-'
})

const bartlettPClass = computed(() => {
  const p = _result.value?.suitability?.bartlett_p
  if (p == null) return ''
  return p < 0.05 ? 'text-green-600' : 'text-red-500'
})

const kmoValue = computed(() => {
  const k = _result.value?.suitability?.kmo
  return k != null ? k.toFixed(3) : '-'
})

const kmoClass = computed(() => {
  const k = _result.value?.suitability?.kmo
  if (k == null) return ''
  if (k >= 0.8) return 'text-green-600'
  if (k >= 0.6) return 'text-yellow-600'
  return 'text-red-500'
})

const cumulativeVariance = computed(() => {
  const cv = _result.value?.cumulative_variance
  return cv != null ? `${(cv * 100).toFixed(1)}%` : '-'
})

// ── 主方法：运行因子模型 ─────────────────────────────────────────────────────

async function runFactorModel(params: FactorModelParams): Promise<void> {
  if (params.symbols.length < 2) {
    ElMessage.warning('因子模型至少需要 2 个标的')
    return
  }

  _loading.value = true
  _result.value = null

  try {
    // 调用后端 /suitability + /loadings + /score（Phase 0 串行调用，Phase 1 可并行化）
    const suitabilityRes = await factorApi.checkSuitability({
      symbols: params.symbols,
      factor_name: params.factorName,
      period: params.period,
      count: params.count
    })

    if (!suitabilityRes) {
      throw new Error('适合性检验接口返回空数据')
    }

    const loadingsRes = await factorApi.getLoadings({
      symbols: params.symbols,
      factor_name: params.factorName,
      period: params.period,
      count: params.count,
      extract_method: params.extractMethod,
      rotation: params.rotation
    })

    if (!loadingsRes) {
      throw new Error('载荷矩阵接口返回空数据')
    }

    const scoreRes = await factorApi.calcScore({
      symbols: params.symbols,
      factor_name: params.factorName,
      period: params.period,
      count: params.count,
      score_method: params.scoreMethod,
      loadings: loadingsRes.loadings,
      explained_variance: loadingsRes.explained_variance
    })

    _result.value = {
      suitability: suitabilityRes,
      n_components: loadingsRes.n_components,
      explained_variance: loadingsRes.explained_variance,
      cumulative_variance: loadingsRes.cumulative_variance,
      loadings: loadingsRes.loadings,
      score_rank: scoreRes?.score_rank ?? [],
      method: params.extractMethod
    }

    // 渲染图表（Phase 1 完善）
    await _renderCharts()
    ElMessage.success(`因子模型完成：提取 ${_result.value!.n_components} 个公因子`)
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : '因子模型分析失败'
    ElMessage.error(msg)
  } finally {
    _loading.value = false
  }
}

// ── 图表渲染（Phase 1 实现） ─────────────────────────────────────────────────

async function _renderCharts(): Promise<void> {
  await nextTick()
  if (!_result.value) return

  _renderLoadingsHeatmap()
  _renderScoreRankBar()
  // 聚类和归因在 FactorModelPanel 中调用 /clustering、/attribution 后渲染
}

/** 载荷热力图：X轴=因子编号，Y轴=标的，颜色=载荷值 */
function _renderLoadingsHeatmap() {
  const el = loadingsHeatmapRef.value
  if (!el || !_result.value) return
  _loadingsChart = _safeInit(el, _loadingsChart)
  if (!_loadingsChart) return

  const loadings = _result.value.loadings
  const nComp = _result.value.n_components

  // Y 轴标的：score_rank 中的 symbol 列表
  const symbols = _result.value.score_rank.map((r) => r.symbol)
  const compLabels = Array.from({ length: nComp }, (_, i) => `F${i + 1}`)

  // 构建 heatmap data: [xIdx, yIdx, value]
  const heatData: [number, number, number][] = []
  for (let y = 0; y < loadings.length; y++) {
    for (let x = 0; x < loadings[y].length; x++) {
      heatData.push([x, y, loadings[y][x]])
    }
  }

  _loadingsChart.setOption(
    {
      tooltip: {
        position: 'top',
        formatter: (p: { value: [number, number, number] }) => {
          const [x, y, v] = p.value
          return `${symbols[y]} × ${compLabels[x]}<br/>载荷: ${v.toFixed(3)}`
        }
      },
      grid: { left: '22%', right: '10%', top: '6%', bottom: '14%' },
      xAxis: {
        type: 'category',
        data: compLabels,
        name: '公因子',
        nameLocation: 'middle',
        nameGap: 24,
        splitArea: { show: true }
      },
      yAxis: {
        type: 'category',
        data: symbols,
        name: '',
        axisLabel: { fontSize: 10, width: 80, overflow: 'truncate' }
      },
      visualMap: {
        min: -1,
        max: 1,
        calculable: true,
        orient: 'horizontal',
        left: 'center',
        bottom: 0,
        inRange: { color: ['#3b82f6', '#f8fafc', '#ef4444'] }
      },
      series: [
        {
          type: 'heatmap',
          data: heatData,
          label: {
            show: heatData.length <= 60,
            fontSize: 9,
            formatter: (p: { value: [number, number, number] }) => p.value[2].toFixed(2)
          },
          emphasis: { itemStyle: { shadowBlur: 6, shadowColor: 'rgba(0,0,0,0.3)' } }
        }
      ]
    },
    true
  )
}

/** 评分排名水平条形图 */
function _renderScoreRankBar() {
  const el = scoreRankRef.value
  if (!el || !_result.value) return
  _scoreRankChart = _safeInit(el, _scoreRankChart)
  if (!_scoreRankChart) return

  const data = _result.value.score_rank.slice(0, 20) // 最多显示 Top 20
  const symbols = data.map((r) => r.symbol).reverse()
  const scores = data.map((r) => r.score).reverse()

  _scoreRankChart.setOption(
    {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        formatter: (p: Array<{ name: string; value: number }>) =>
          `${p[0].name}: ${p[0].value.toFixed(4)}`
      },
      grid: { left: '28%', right: '8%', top: '4%', bottom: '8%' },
      xAxis: {
        type: 'value',
        name: '综合得分',
        axisLabel: { formatter: (v: number) => v.toFixed(2) }
      },
      yAxis: { type: 'category', data: symbols, axisLabel: { fontSize: 10 } },
      series: [
        {
          type: 'bar',
          data: scores.map((v) => ({
            value: v,
            itemStyle: { color: v >= 0 ? '#22c55e' : '#ef4444' }
          })),
          barMaxWidth: 18,
          label: {
            show: true,
            position: 'right',
            fontSize: 9,
            formatter: (p: { value: number }) => p.value.toFixed(3)
          }
        }
      ]
    },
    true
  )
}

/** 聚类树状图（由 FactorModelPanel 调用，传入 clustering API 结果） */
function renderClusterChart(clusterData: { labels: string[]; linkage: number[][] }) {
  const el = clusterRef.value
  if (!el) return
  _clusterChart = _safeInit(el, _clusterChart)
  if (!_clusterChart) return

  // 将 scipy 层次聚类 linkage 矩阵转为 ECharts 树图
  const n = clusterData.labels.length
  const nodes: Record<number, { name: string; children?: unknown[] }> = {}
  for (let i = 0; i < n; i++) {
    nodes[i] = { name: clusterData.labels[i] }
  }

  for (const row of clusterData.linkage) {
    const [left, right, _dist, _nodeCount] = row
    const newIdx = Object.keys(nodes).length
    nodes[newIdx] = {
      name: `C${newIdx - n + 1}`,
      children: [nodes[left], nodes[right]]
    }
  }

  const rootIdx = Object.keys(nodes).length - 1
  _clusterChart.setOption(
    {
      tooltip: { trigger: 'item', formatter: (p: { name: string }) => p.name },
      series: [
        {
          type: 'tree',
          data: [nodes[rootIdx]],
          top: '5%',
          left: '12%',
          bottom: '5%',
          right: '12%',
          symbolSize: 7,
          orient: 'LR',
          label: { position: 'left', verticalAlign: 'middle', align: 'right', fontSize: 10 },
          leaves: { label: { position: 'right', align: 'left' } },
          animationDurationUpdate: 750
        }
      ]
    },
    true
  )
}

/** 归因图（由 FactorModelPanel 调用，传入 attribution API 结果） */
function renderAttributionChart(attrData: { factor_names: string[]; contributions: number[] }) {
  const el = attributionRef.value
  if (!el) return
  _attributionChart = _safeInit(el, _attributionChart)
  if (!_attributionChart) return

  const total = attrData.contributions.reduce((a, b) => a + Math.abs(b), 0) || 1
  const pieData = attrData.factor_names.map((name, i) => ({
    name,
    value: Math.abs(attrData.contributions[i]),
    percent: ((Math.abs(attrData.contributions[i]) / total) * 100).toFixed(1)
  }))

  _attributionChart.setOption(
    {
      tooltip: {
        formatter: (p: { name: string; value: number; percent: string }) =>
          `${p.name}<br/>贡献: ${p.value.toFixed(4)} (${p.percent}%)`
      },
      legend: { orient: 'vertical', right: '2%', top: 'center', textStyle: { fontSize: 11 } },
      series: [
        {
          type: 'pie',
          radius: ['35%', '65%'],
          center: ['40%', '50%'],
          avoidLabelOverlap: true,
          itemStyle: {
            borderRadius: 6,
            borderColor: getCssVar('--art-gray-900') || '#fff',
            borderWidth: 2
          },
          label: { show: true, formatter: '{b}: {d}%', fontSize: 11 },
          data: pieData
        }
      ]
    },
    true
  )
}

/** 释放所有 ECharts 实例 */
function disposeAllCharts() {
  _loadingsChart?.dispose()
  _scoreRankChart?.dispose()
  _clusterChart?.dispose()
  _attributionChart?.dispose()
  _loadingsChart = null
  _scoreRankChart = null
  _clusterChart = null
  _attributionChart = null
}

/** resize 所有图表 */
function resizeAllCharts() {
  _loadingsChart?.resize()
  _scoreRankChart?.resize()
  _clusterChart?.resize()
  _attributionChart?.resize()
}

// ── 导出 ─────────────────────────────────────────────────────────────────────

function exportScores(): void {
  const data = scoreRankData.value
  if (!data.length) {
    ElMessage.warning('暂无评分数据可导出')
    return
  }
  const csv = [
    '排名,标的,综合得分',
    ...data.map((r) => `${r.rank},${r.symbol},${r.score.toFixed(6)}`)
  ].join('\n')

  const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `factor_score_rank_${Date.now()}.csv`
  a.click()
  URL.revokeObjectURL(url)
}

// ── Composable 入口 ─────────────────────────────────────────────────────────

export function useFactorModel() {
  return {
    loading: _loading,
    result: _result,
    scoreRankData,
    bartlettP,
    bartlettPClass,
    kmoValue,
    kmoClass,
    cumulativeVariance,
    loadingsHeatmapRef,
    scoreRankRef,
    clusterRef,
    attributionRef,
    runFactorModel,
    exportScores,
    renderClusterChart,
    renderAttributionChart,
    disposeAllCharts,
    resizeAllCharts
  }
}

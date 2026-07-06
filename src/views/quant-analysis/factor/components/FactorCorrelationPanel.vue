<template>
  <div class="fa-module">
    <div class="glass-card p-4 fa-section-card">
      <div class="fa-section-header">
        <div>
          <h3 class="fa-panel-title"> <i class="ri-git-merge-line"></i> 因子相关性热力图 </h3>
          <p class="fa-section-subtitle">多因子间 Spearman/Pearson 相关性矩阵，识别冗余因子</p>
        </div>
        <div class="fa-corr-actions">
          <el-select v-model="method" size="small" style="width: 130px">
            <el-option label="Spearman" value="spearman" />
            <el-option label="Pearson" value="pearson" />
          </el-select>
          <el-button
            size="small"
            type="primary"
            :loading="correlationLoading"
            @click="runLocalCorrelation"
          >
            <i :class="correlationLoading ? 'ri-loader-4-line animate-spin' : 'ri-play-line'"></i>
            计算相关性
          </el-button>
        </div>
      </div>

      <!-- 因子选择 -->
      <div class="fa-corr-factor-select">
        <label class="quant-label">选择因子（2~10个）：</label>
        <el-select
          v-model="selectedFactors"
          multiple
          filterable
          placeholder="选择因子..."
          size="small"
          class="fa-corr-factor-multi"
        >
          <el-option v-for="f in factorList" :key="f.value" :label="f.label" :value="f.value" />
        </el-select>
      </div>

      <!-- 热力图 -->
      <div v-if="correlationData" class="fa-corr-chart-wrap">
        <div ref="heatmapRef" style="width: 100%; height: 480px" />
      </div>

      <!-- 结果摘要 -->
      <div v-if="correlationData" class="fa-corr-summary">
        <div class="fa-corr-summary-title">高度相关因子对（|ρ| > 0.7）</div>
        <el-table
          v-if="localHighCorrPairs.length > 0"
          :data="localHighCorrPairs"
          stripe
          size="small"
        >
          <el-table-column prop="factorA" label="因子 A" />
          <el-table-column prop="factorB" label="因子 B" />
          <el-table-column prop="correlation" label="相关系数">
            <template #default="{ row }">
              <span
                :class="row.correlation > 0 ? 'text-red-500' : 'text-blue-500'"
                style="font-weight: 700"
              >
                {{ row.correlation.toFixed(4) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="redundancy" label="冗余判定">
            <template #default="{ row }">
              <el-tag :type="Math.abs(row.correlation) > 0.85 ? 'danger' : 'warning'" size="small">
                {{ Math.abs(row.correlation) > 0.85 ? '高度冗余' : '中度相关' }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
        <div v-else class="fa-corr-no-redundancy">
          <i class="ri-checkbox-circle-line" style="color: var(--art-success)"></i>
          未发现高度冗余因子对
        </div>
      </div>

      <div v-else-if="!correlationLoading" class="fa-chart-empty">
        <i class="ri-git-merge-line"></i>
        <span>选择因子并点击"计算相关性"</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, watch, nextTick } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { ElMessage } from '@/utils/element'
  import { useFactorState } from '../composables/core/useFactorState'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import { useMultiFactor } from '../composables/analysis/useMultiFactor'
  import type { CorrelationResult } from '@/api/quant/factor'

  const { factorList } = useFactorState()
  const { state: globalState } = useGlobalParams()
  // #14 修复：复用 useMultiFactor 的共享相关性状态和操作
  const {
    correlationResult,
    correlationLoading,
    correlationAvailableFactors,
    correlationSelectedFactorIds,
    runCorrelation,
    toggleCorrelationFactor,
    highCorrelationPairs
  } = useMultiFactor()

  const method = ref<'spearman' | 'pearson'>('spearman')
  const heatmapRef = ref<HTMLElement>()

  // 本地面板用简化选因子模式（直接用 factorList 多选）
  const selectedFactors = ref<string[]>([])

  // 相关性结果本地引用（用于渲染热力图）
  const correlationData = ref<CorrelationResult | null>(null)

  interface HighCorrPair {
    factorA: string
    factorB: string
    correlation: number
    redundancy: string
  }

  // 将 useMultiFactor 的高相关对转换为面板格式
  const localHighCorrPairs = ref<HighCorrPair[]>([])

  async function runLocalCorrelation() {
    if (selectedFactors.value.length < 2) {
      ElMessage.warning('至少选择 2 个因子')
      return
    }
    if (selectedFactors.value.length > 10) {
      ElMessage.warning('最多选择 10 个因子')
      return
    }

    // 使用 useMultiFactor 的共享相关性分析
    correlationSelectedFactorIds.value = []
    for (const factorName of selectedFactors.value) {
      // 在 factorLibrary 中查找对应因子
      const libFactor = correlationAvailableFactors.value.find((f) => f.name === factorName)
      if (libFactor) {
        toggleCorrelationFactor(libFactor.id)
      }
    }

    // 如果 factorLibrary 中没有对应的因子，走面板自有路径
    if (correlationSelectedFactorIds.value.length < 2) {
      // 降级：直接调用 API（兼容无 factorLibrary 条目的内置因子）
      const { factorApi } = await import('@/api/quant/factor')
      const factors = selectedFactors.value.map((name) => ({
        name,
        factors: [],
        sourceType: 'builtin' as const
      }))

      try {
        const result = await factorApi.getCorrelation({
          factors,
          method: method.value
        })
        correlationData.value = result
        extractHighCorrPairs(result)
        await nextTick()
        renderHeatmap()
      } catch (e) {
        ElMessage.error(e instanceof Error ? e.message : '相关性计算失败')
      }
      return
    }

    await runCorrelation()

    // 同步结果到本地
    if (correlationResult.value) {
      correlationData.value = correlationResult.value
      extractHighCorrPairs(correlationResult.value)
      await nextTick()
      renderHeatmap()
    }
  }

  /** 从相关性矩阵提取高相关因子对 */
  function extractHighCorrPairs(result: CorrelationResult) {
    const pairs: HighCorrPair[] = []
    const n = result.factors.length
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        const corr = result.correlation_matrix[i]?.[j]
        if (corr !== undefined && Math.abs(corr) > 0.7) {
          pairs.push({
            factorA: result.factors[i],
            factorB: result.factors[j],
            correlation: corr,
            redundancy: Math.abs(corr) > 0.85 ? '高度冗余' : '中度相关'
          })
        }
      }
    }
    pairs.sort((a, b) => Math.abs(b.correlation) - Math.abs(a.correlation))
    localHighCorrPairs.value = pairs
  }

  function renderHeatmap() {
    if (!heatmapRef.value || !correlationData.value) return

    const data = correlationData.value
    const chart = echarts.init(heatmapRef.value)

    const n = data.factors.length
    const seriesData: [number, number, number][] = []
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < n; j++) {
        seriesData.push([i, j, data.correlation_matrix[i]?.[j] ?? 0])
      }
    }

    chart.setOption({
      tooltip: {
        formatter: (p: { data: number[] }) => {
          const [i, j, v] = p.data
          return `${data.factors[i]} × ${data.factors[j]}<br/>ρ = ${v.toFixed(4)}`
        }
      },
      grid: { left: '15%', right: '12%', top: '8%', bottom: '15%' },
      xAxis: {
        type: 'category',
        data: data.factors,
        axisLabel: { rotate: 30, fontSize: 11 }
      },
      yAxis: {
        type: 'category',
        data: data.factors,
        axisLabel: { fontSize: 11 }
      },
      visualMap: {
        min: -1,
        max: 1,
        calculable: true,
        orient: 'vertical',
        right: 0,
        top: 'center',
        inRange: {
          color: [
            '#313695',
            '#4575b4',
            '#74add1',
            '#abd9e9',
            '#fee090',
            '#fdae61',
            '#f46d43',
            '#d73027',
            '#a50026'
          ]
        }
      },
      series: [
        {
          type: 'heatmap',
          data: seriesData,
          label: {
            show: n <= 6,
            fontSize: 10,
            formatter: (p: { data: number[] }) => p.data[2].toFixed(2)
          },
          emphasis: {
            itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0,0,0,0.3)' }
          }
        }
      ]
    })
  }

  // 监听窗口变化
  watch(heatmapRef, () => {
    if (heatmapRef.value && correlationData.value) {
      renderHeatmap()
    }
  })

  defineOptions({ name: 'FactorCorrelationPanel' })
</script>

<style lang="scss" scoped>
  @use '../factor-common';
  @use '../../quant-common' as *;

  .fa-corr-actions {
    display: flex;
    gap: 8px;
  }

  .fa-corr-factor-select {
    display: flex;
    gap: 10px;
    align-items: center;
    margin: 12px 0;
  }

  .fa-corr-factor-multi {
    flex: 1;
    max-width: 500px;
  }

  .fa-corr-chart-wrap {
    margin: 16px 0;
    overflow: hidden;
    border: 1px solid rgb(148 163 184 / 15%);
    border-radius: 12px;
  }

  .fa-corr-summary {
    margin-top: 16px;
  }

  .fa-corr-summary-title {
    margin-bottom: 8px;
    font-size: 13px;
    font-weight: 700;
    color: var(--qa-text);
  }

  .fa-corr-no-redundancy {
    display: flex;
    gap: 6px;
    align-items: center;
    padding: 12px;
    font-size: 13px;
    color: var(--qa-text-sub);
  }
</style>

<template>
  <div class="factor-correlation glass-card">
    <div class="correlation-header">
      <div class="correlation-title">
        <i class="ri-team-line"></i>
        <div>
          <span>因子相关性分析</span>
          <p>支持 IC 阈值筛选、热点高亮、Tooltip 深度解释与组合建议。</p>
        </div>
      </div>
      <div class="correlation-actions">
        <el-slider v-model="icThreshold" :min="0" :max="0.08" :step="0.005" class="corr-slider" />
        <span class="threshold-label">IC 阈值 ≥ {{ icThreshold.toFixed(3) }}</span>
        <el-button size="small" @click="handleCalculate">刷新矩阵</el-button>
      </div>
    </div>

    <div class="factor-selector">
      <div class="selector-meta">
        <div class="selector-label">选择因子（至少2个）</div>
        <div class="selector-summary"
          >已选 {{ selectedFactorIds.length }} 个 · 高相关对
          {{ highCorrelationPairs.length }} 组</div
        >
      </div>
      <div class="factor-chips">
        <button
          v-for="factor in filteredFactors"
          :key="factor.id"
          type="button"
          class="factor-chip"
          :class="{
            'is-active': selectedFactorIds.includes(factor.id),
            'is-highlight': highlightedFactorIds.includes(factor.id)
          }"
          @mouseenter="highlightedFactorIds = [factor.id]"
          @mouseleave="highlightedFactorIds = []"
          @click="handleToggleFactor(factor.id)"
        >
          <span>{{ factor.name }}</span>
          <small>IC {{ factor.icMean.toFixed(3) }}</small>
        </button>
      </div>
    </div>

    <div v-if="correlationMatrix.length > 0" class="correlation-content">
      <div ref="matrixRef" class="correlation-matrix"></div>

      <div class="correlation-sidecar">
        <div class="glass-subcard correlation-sidecar__block">
          <div class="sidecar-title">高相关预警</div>
          <div v-if="highCorrelationPairs.length" class="warning-list">
            <button
              v-for="pair in highCorrelationPairs"
              :key="pair.key"
              type="button"
              class="warning-item"
              @mouseenter="highlightPair(pair)"
              @mouseleave="clearHighlight"
            >
              <span class="pair-names">{{ pair.factor1 }} ↔ {{ pair.factor2 }}</span>
              <span class="pair-value" :class="pair.correlation > 0 ? 'positive' : 'negative'">
                {{ formatCorrelation(pair.correlation) }}
              </span>
            </button>
          </div>
          <div v-else class="empty-hint">当前阈值下未发现明显共振因子，可考虑组合使用。</div>
        </div>

        <div class="glass-subcard correlation-sidecar__block">
          <div class="sidecar-title">组合建议</div>
          <div v-if="suggestedGroups.length" class="suggestion-groups">
            <div v-for="(group, index) in suggestedGroups" :key="index" class="suggestion-group">
              <span class="group-label">组合 {{ index + 1 }}</span>
              <div class="group-tags">
                <el-tag v-for="factorId in group" :key="factorId" size="small" type="success">
                  {{ getFactorName(factorId) }}
                </el-tag>
              </div>
            </div>
          </div>
          <div v-else class="empty-hint">至少选择 3 个低相关因子后生成组合建议。</div>
        </div>
      </div>
    </div>

    <QuantEmptyState
      v-else
      type="custom"
      icon="ri-team-line"
      title="暂无相关性数据"
      description="从因子库选择至少2个因子，计算它们之间的相关性"
    />
  </div>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { echarts } from '@/plugins/echarts'
  import QuantEmptyState from './QuantEmptyState.vue'
  import { factorApi, type FactorItem } from '@/api/quant/factor'
  import { useQuantFactorStore } from '@/store/modules/quant-factor'
  import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'

  const emit = defineEmits<{
    calculate: [factorIds: string[]]
  }>()

  const factorStore = useQuantFactorStore()
  const dsStore = useQuantDataSourceStore()
  const matrixRef = ref<HTMLElement>()
  const selectedFactorIds = ref<string[]>([])
  const correlationMatrix = ref<number[][]>([])
  const icThreshold = ref(0.02)
  const highlightedFactorIds = ref<string[]>([])
  let matrixChart: echarts.ECharts | null = null

  interface CorrelationPair {
    key: string
    factor1: string
    factor2: string
    factor1Id: string
    factor2Id: string
    correlation: number
  }

  const factorSeriesCache = computed<Record<string, FactorItem[]>>(() => {
    const cache: Record<string, FactorItem[]> = {}
    availableFactors.value.forEach((factor) => {
      const timestamps = Array.isArray(factor.timestamps) ? factor.timestamps : []
      const series = Array.isArray(factor.icSeries) ? factor.icSeries : []
      const sourceSeries =
        timestamps.length === series.length && timestamps.length > 1 ? series : []

      if (sourceSeries.length) {
        cache[factor.id] = timestamps
          .map((date, index) => ({
            date,
            asset: factor.symbol || factor.name,
            factor: Number(sourceSeries[index])
          }))
          .filter((item) => item.date && Number.isFinite(item.factor))
      }
    })
    return cache
  })

  const availableFactors = computed(() =>
    factorStore.factorLibrary.filter((factor) => factor.assetType === dsStore.activeAsset)
  )

  const filteredFactors = computed(() =>
    availableFactors.value.filter(
      (factor) => Math.abs(Number(factor.icMean || 0)) >= icThreshold.value
    )
  )

  const highCorrelationPairs = computed<CorrelationPair[]>(() => {
    const pairs: CorrelationPair[] = []
    for (let i = 0; i < correlationMatrix.value.length; i++) {
      for (let j = i + 1; j < correlationMatrix.value.length; j++) {
        const corr = correlationMatrix.value[i][j]
        if (Math.abs(corr) < 0.65) continue
        const factor1Id = selectedFactorIds.value[i]
        const factor2Id = selectedFactorIds.value[j]
        pairs.push({
          key: `${factor1Id}-${factor2Id}`,
          factor1Id,
          factor2Id,
          factor1: getFactorName(factor1Id),
          factor2: getFactorName(factor2Id),
          correlation: corr
        })
      }
    }
    return pairs.sort((a, b) => Math.abs(b.correlation) - Math.abs(a.correlation))
  })

  const suggestedGroups = computed(() => {
    if (selectedFactorIds.value.length < 3 || correlationMatrix.value.length < 3)
      return [] as string[][]
    const groups: string[][] = []
    const visited = new Set<string>()

    selectedFactorIds.value.forEach((factorId, index) => {
      if (visited.has(factorId)) return
      const group = [factorId]
      visited.add(factorId)

      selectedFactorIds.value.forEach((otherId, otherIndex) => {
        if (otherIndex === index || visited.has(otherId)) return
        const maxGroupCorr = Math.max(
          ...group.map((memberId) => {
            const memberIndex = selectedFactorIds.value.indexOf(memberId)
            return Math.abs(correlationMatrix.value[memberIndex]?.[otherIndex] ?? 1)
          })
        )
        if (maxGroupCorr < 0.45) {
          group.push(otherId)
          visited.add(otherId)
        }
      })

      if (group.length > 1) groups.push(group)
    })

    return groups
  })

  const getFactorName = (id: string) =>
    availableFactors.value.find((item) => item.id === id)?.name || id

  const formatCorrelation = (value: number) => `${value >= 0 ? '+' : ''}${value.toFixed(3)}`

  const handleToggleFactor = (id: string) => {
    const index = selectedFactorIds.value.indexOf(id)
    if (index === -1) {
      if (selectedFactorIds.value.length >= 8) {
        ElMessage.warning('最多选择 8 个因子进行矩阵分析')
        return
      }
      selectedFactorIds.value.push(id)
    } else {
      selectedFactorIds.value.splice(index, 1)
    }
  }

  const handleCalculate = async () => {
    if (selectedFactorIds.value.length < 2) {
      ElMessage.warning('请至少选择 2 个因子')
      return
    }

    emit('calculate', selectedFactorIds.value)

    const payload = selectedFactorIds.value
      .map((id) => {
        const factor = availableFactors.value.find((item) => item.id === id)
        const factors = factorSeriesCache.value[id] || []
        if (!factor || factors.length < 2) return null
        return {
          name: id,
          factorName: factor.name,
          symbol: factor.symbol,
          sourceType: 'library' as const,
          factors
        }
      })
      .filter((item): item is NonNullable<typeof item> => item !== null)

    if (payload.length < 2) {
      ElMessage.warning('所选因子缺少可用于相关性计算的时间序列，请先保存完整因子样本')
      return
    }

    try {
      const result = await factorApi.getCorrelation({
        factors: payload,
        method: 'spearman'
      })
      correlationMatrix.value = result.correlation_matrix || []
      if (!correlationMatrix.value.length) {
        ElMessage.warning('未返回有效相关性矩阵')
        return
      }
      updateMatrixChart()
      ElMessage.success(`相关性矩阵已刷新（样本 ${result.sample_size} 条）`)
    } catch (error: unknown) {
      ElMessage.error(error instanceof Error ? error.message : '相关性分析失败')
      correlationMatrix.value = []
    }
  }

  const buildHeatmapData = () => {
    const data: [number, number, number][] = []
    correlationMatrix.value.forEach((row, rowIndex) => {
      row.forEach((value, colIndex) => data.push([colIndex, rowIndex, value]))
    })
    return data
  }

  watch(
    availableFactors,
    (factors) => {
      const validIds = new Set(factors.map((factor) => factor.id))
      selectedFactorIds.value = selectedFactorIds.value.filter((id) => validIds.has(id))
      if (selectedFactorIds.value.length < 2) {
        correlationMatrix.value = []
      }
      if (selectedFactorIds.value.length === 0 && factors.length >= 2) {
        selectedFactorIds.value = factors
          .slice(0, Math.min(4, factors.length))
          .map((factor) => factor.id)
      }
    },
    { immediate: true }
  )

  const updateMatrixChart = () => {
    if (!matrixRef.value || correlationMatrix.value.length === 0) return
    if (!matrixChart) matrixChart = echarts.init(matrixRef.value)

    const labels = selectedFactorIds.value.map(getFactorName)
    matrixChart.setOption({
      backgroundColor: 'transparent',
      tooltip: {
        formatter: (params: Record<string, unknown>) => {
          const [x, y, value] = params.value as [number, number, number]
          return [
            `<strong>${labels[y]}</strong> × <strong>${labels[x]}</strong>`,
            `相关性：${formatCorrelation(value)}`,
            value > 0.7
              ? '提示：可能存在冗余暴露'
              : value < -0.5
                ? '提示：适合对冲搭配'
                : '提示：相关性中性'
          ].join('<br/>')
        }
      },
      grid: { top: 24, right: 16, bottom: 56, left: 120 },
      xAxis: {
        type: 'category',
        data: labels,
        position: 'top',
        axisLabel: { color: '#94a3b8', rotate: 28 }
      },
      yAxis: {
        type: 'category',
        data: labels,
        axisLabel: { color: '#94a3b8' }
      },
      visualMap: {
        min: -1,
        max: 1,
        orient: 'horizontal',
        left: 'center',
        bottom: 0,
        text: ['强正相关', '强负相关'],
        textStyle: { color: '#94a3b8' },
        inRange: {
          color: ['#2563eb', '#1f2937', '#f59e0b', '#ef4444']
        }
      },
      series: [
        {
          type: 'heatmap',
          data: buildHeatmapData(),
          label: {
            show: true,
            formatter: (params: Record<string, unknown>) =>
              Number((params.value as [number, number, number])[2]).toFixed(2),
            color: '#e2e8f0'
          },
          emphasis: {
            itemStyle: {
              borderColor: getCssVar('--art-gray-900') || '#fff',
              borderWidth: 1
            }
          }
        }
      ]
    })
  }

  const highlightPair = (pair: CorrelationPair) => {
    highlightedFactorIds.value = [pair.factor1Id, pair.factor2Id]
    const labels = selectedFactorIds.value.map(getFactorName)
    const xIndex = selectedFactorIds.value.indexOf(pair.factor2Id)
    const yIndex = selectedFactorIds.value.indexOf(pair.factor1Id)

    if (xIndex >= 0 && yIndex >= 0) {
      matrixChart?.dispatchAction({
        type: 'showTip',
        seriesIndex: 0,
        dataIndex: yIndex * labels.length + xIndex
      })
    }
  }

  const clearHighlight = () => {
    highlightedFactorIds.value = []
    matrixChart?.dispatchAction({ type: 'hideTip' })
  }

  const handleResize = () => matrixChart?.resize()

  watch(
    () => dsStore.activeAsset,
    () => {
      highlightedFactorIds.value = []
      correlationMatrix.value = []
    }
  )

  watch(
    () => [selectedFactorIds.value.join(','), correlationMatrix.value.length],
    () => {
      if (correlationMatrix.value.length) {
        updateMatrixChart()
      }
    }
  )

  watch(icThreshold, () => {
    selectedFactorIds.value = selectedFactorIds.value.filter((id) =>
      filteredFactors.value.some((item) => item.id === id)
    )
    highlightedFactorIds.value = []
    correlationMatrix.value = []
  })

  watch(
    () => factorStore.factorLibrary.length,
    () => {
      if (!selectedFactorIds.value.length && filteredFactors.value.length >= 2) {
        selectedFactorIds.value = filteredFactors.value
          .slice(0, Math.min(4, filteredFactors.value.length))
          .map((item) => item.id)
      }
    }
  )

  onMounted(() => {
    if (filteredFactors.value.length >= 2) {
      selectedFactorIds.value = filteredFactors.value
        .slice(0, Math.min(4, filteredFactors.value.length))
        .map((item) => item.id)
      handleCalculate()
    }
    window.addEventListener('resize', handleResize)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize)
    matrixChart?.dispose()
  })
</script>

<style scoped lang="scss">
  .factor-correlation {
    display: flex;
    flex-direction: column;
    gap: 18px;
    padding: 18px;
  }

  .correlation-header {
    flex-wrap: wrap;
    align-items: flex-start;
  }

  .correlation-actions {
    flex-wrap: wrap;
    justify-content: flex-end;
  }

  .corr-slider {
    width: 160px;
  }

  @media (max-width: ($breakpoint-sm - 1px)) {
    .corr-slider {
      width: 100%;
    }
  }

  .correlation-header,
  .correlation-actions,
  .selector-meta,
  .warning-item,
  .correlation-title {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
  }

  .correlation-title {
    align-items: flex-start;
    justify-content: flex-start;

    i {
      font-size: 22px;
      color: #60a5fa;
    }

    p {
      margin: 4px 0 0;
      font-size: 12px;
      color: var(--art-gray-600);
    }
  }

  .threshold-label,
  .selector-summary,
  .empty-hint {
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .correlation-content {
    display: grid;
    grid-template-columns: minmax(0, 1.4fr) minmax(280px, 0.8fr);
    gap: 16px;
    align-items: stretch;
  }

  .correlation-matrix {
    min-height: 420px;
    padding: 14px;
    background:
      radial-gradient(circle at top, rgb(59 130 246 / 6%), transparent 48%),
      linear-gradient(160deg, rgb(248 250 252 / 96%), rgb(241 245 249 / 92%));
    border: 1px solid rgb(148 163 184 / 14%);
    border-radius: var(--radius-xl);
    box-shadow: inset 0 1px 0 rgb(255 255 255 / 4%);

    html.dark & {
      background:
        radial-gradient(circle at top, rgb(96 165 250 / 14%), transparent 48%),
        linear-gradient(160deg, rgb(15 23 42 / 90%), rgb(15 23 42 / 72%));
      border-color: rgb(148 163 184 / 10%);
    }
  }

  .correlation-sidecar {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .factor-selector,
  .correlation-sidecar__block {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .correlation-sidecar__block {
    min-height: 0;
    padding: 16px;
    background: rgb(248 250 252 / 60%);
    border: 1px solid rgb(148 163 184 / 12%);

    html.dark & {
      background: linear-gradient(180deg, rgb(15 23 42 / 24%), rgb(15 23 42 / 14%));
      border-color: rgb(148 163 184 / 12%);
    }
  }

  .factor-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }

  .factor-chip {
    display: flex;
    flex-direction: column;
    gap: 4px;
    align-items: flex-start;
    min-width: 148px;
    padding: 10px 12px;
    color: var(--art-gray-700);
    background: rgb(248 250 252 / 80%);
    border: 1px solid rgb(148 163 184 / 16%);
    border-radius: var(--radius-lg);
    transition:
      transform 0.2s ease,
      border-color 0.2s ease,
      box-shadow 0.2s ease,
      background 0.2s ease;

    html.dark & {
      color: var(--art-gray-300);
      background: rgb(15 23 42 / 8%);
      border-color: rgb(255 255 255 / 10%);
    }
  }

  .factor-chip:hover {
    border-color: rgb(96 165 250 / 34%);
    box-shadow: var(--shadow-lg);
    transform: translateY(-1px);
  }

  .factor-chip.is-active {
    background: rgb(59 130 246 / 16%);
    border-color: rgb(59 130 246 / 40%);
  }

  .factor-chip.is-highlight {
    box-shadow: 0 0 0 1px var(--art-warning);
  }

  .factor-chip small {
    color: var(--art-gray-600);
  }

  .glass-subcard {
    padding: 14px;
    background: rgb(15 23 42 / 8%);
    backdrop-filter: blur(12px);
    border: 1px solid rgb(255 255 255 / 8%);
    border-radius: 16px;
  }

  .sidecar-title {
    font-size: 13px;
    font-weight: 700;
    color: var(--art-gray-900);
  }

  .warning-list,
  .suggestion-groups,
  .group-tags {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .warning-item {
    width: 100%;
    padding: 10px 12px;
    color: var(--art-gray-800);
    background: rgb(255 255 255 / 3%);
    border: 1px solid rgb(255 255 255 / 6%);
    border-radius: 12px;
    transition:
      transform 0.2s ease,
      border-color 0.2s ease,
      background 0.2s ease;
  }

  .warning-item:hover {
    background: rgb(245 158 11 / 8%);
    border-color: rgb(245 158 11 / 28%);
    transform: translateY(-1px);
  }

  .pair-value.positive {
    color: var(--art-error);
  }

  .pair-value.negative {
    color: var(--art-success);
  }

  .suggestion-group {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .group-label {
    font-size: 12px;
    color: var(--art-gray-700);
  }

  .fa-alpha-switches {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .fa-alpha-switch-item {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    padding: 10px 12px;
    font-size: 12px;
    color: var(--art-gray-700);
    background: rgb(15 23 42 / 6%);
    border: 1px solid rgb(148 163 184 / 14%);
    border-radius: 12px;
  }

  @media (width <= 980px) {
    .correlation-content {
      grid-template-columns: 1fr;
    }
  }
</style>

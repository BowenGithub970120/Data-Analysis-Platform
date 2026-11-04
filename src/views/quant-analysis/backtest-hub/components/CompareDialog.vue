<script setup lang="ts">
  import { ref, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
  import type { BacktestResult } from '@/types/quant-analysis'
  import { formatPercent } from '@/utils/format'
  import { Colors } from '@/config/design-tokens'

  // ECharts 柱状图回调参数（动态边界，避免使用 any）
  type ChartBarParams = { value: number }

  const props = defineProps<{
    modelValue: boolean
    results: BacktestResult[]
  }>()

  const emit = defineEmits<{
    (e: 'update:modelValue', value: boolean): void
    (e: 'export'): void
  }>()

  const chartRef = ref<HTMLElement>()
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  let chartInstance: any = null

  const handleResize = () => {
    chartInstance?.resize()
  }

  const renderChart = async () => {
    if (!chartRef.value || props.results.length === 0) return

    if (!chartInstance) {
      const echarts = await import('echarts')
      chartInstance = echarts.init(chartRef.value)
    }

    const xData = props.results.map((r, i) => r.stockCode || `标的${i + 1}`)
    const returnData = props.results.map((r) => r.totalReturn * 100)
    const drawdownData = props.results.map((r) => r.maxDrawdown * 100)

    chartInstance.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { data: ['收益率(%)', '最大回撤(%)'], bottom: 0 },
      grid: { left: '3%', right: '4%', bottom: '15%', top: '10%', containLabel: true },
      xAxis: { type: 'category', data: xData, axisLabel: { rotate: 30 } },
      yAxis: [
        { type: 'value', name: '收益率', axisLabel: { formatter: '{value}%' } },
        { type: 'value', name: '回撤', axisLabel: { formatter: '{value}%' } }
      ],
      series: [
        {
          name: '收益率(%)',
          type: 'bar',
          data: returnData,
          itemStyle: {
            // A 股约定：红涨绿跌（图表色板 5=红 / 2=绿）
            color: (params: ChartBarParams) =>
              params.value >= 0 ? Colors.chart[5] : Colors.chart[2]
          }
        },
        {
          name: '最大回撤(%)',
          type: 'bar',
          yAxisIndex: 1,
          data: drawdownData.map((v) => Math.abs(v)),
          itemStyle: { color: Colors.chart[3] }
        }
      ]
    })
  }

  onMounted(() => {
    window.addEventListener('resize', handleResize)
    if (props.modelValue) {
      nextTick(() => renderChart())
    }
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize)
    chartInstance?.dispose()
  })

  watch(
    () => props.modelValue,
    (val) => {
      if (val) nextTick(() => renderChart())
    }
  )

  watch(
    () => props.results,
    () => nextTick(() => renderChart()),
    { deep: true }
  )
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    title="回测结果对比"
    width="min(900px, calc(100vw - 32px))"
    :close-on-click-modal="false"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="results.length > 0" class="compare-container">
      <div class="compare-header">
        <div class="compare-stat">
          <span class="stat-label">对比数量</span>
          <span class="stat-value">{{ results.length }} 个标的</span>
        </div>
        <div class="compare-stat">
          <span class="stat-label">最高收益</span>
          <span class="stat-value up">{{
            formatPercent(Math.max(...results.map((r) => r.totalReturn)))
          }}</span>
        </div>
        <div class="compare-stat">
          <span class="stat-label">最低回撤</span>
          <span class="stat-value">{{
            formatPercent(Math.min(...results.map((r) => r.maxDrawdown)))
          }}</span>
        </div>
        <div class="compare-stat">
          <span class="stat-label">最优夏普</span>
          <span class="stat-value">{{
            Math.max(...results.map((r) => r.sharpeRatio)).toFixed(2)
          }}</span>
        </div>
      </div>

      <div ref="chartRef" class="compare-chart"></div>

      <el-table :data="results" size="small" stripe>
        <el-table-column prop="stockCode" label="标的" width="110" />
        <el-table-column prop="strategyName" label="策略" width="150" />
        <el-table-column prop="totalReturn" label="总收益率" sortable>
          <template #default="{ row }">
            <span :class="row.totalReturn >= 0 ? 'up' : 'down'">{{
              formatPercent(row.totalReturn)
            }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="annualReturn" label="年化">
          <template #default="{ row }">
            <span :class="row.annualReturn >= 0 ? 'up' : 'down'">{{
              formatPercent(row.annualReturn)
            }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="maxDrawdown" label="最大回撤">
          <template #default="{ row }">
            <span class="down">{{ formatPercent(row.maxDrawdown) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="sharpeRatio" label="夏普比率" sortable />
        <el-table-column prop="winRate" label="胜率">
          <template #default="{ row }"> {{ (row.winRate * 100).toFixed(0) }}% </template>
        </el-table-column>
      </el-table>
    </div>
    <template #footer>
      <el-button @click="emit('update:modelValue', false)">关闭</el-button>
      <el-button type="primary" @click="emit('export')">
        <i class="ri-download-line"></i> 导出对比报告
      </el-button>
    </template>
  </el-dialog>
</template>

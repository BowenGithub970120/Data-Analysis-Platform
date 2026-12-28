<template>
  <el-drawer
    :model-value="visible"
    title="实验详情"
    size="480px"
    @update:model-value="(v) => $emit('update:visible', v)"
  >
    <template v-if="detailData">
      <el-descriptions :column="1" border size="small">
        <el-descriptions-item label="实验名称">{{ detailData.name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="策略">{{
          detailData.strategy_name || detailData.strategy_id || '-'
        }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusTagType(detailData.status) as any" size="small">
            {{ statusLabel(detailData.status) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="运行时长">{{
          formatDuration(detailData.started_at ?? '', detailData.completed_at ?? '')
        }}</el-descriptions-item>
        <el-descriptions-item label="创建时间">{{
          formatTime(detailData.created_at)
        }}</el-descriptions-item>
      </el-descriptions>
      <el-divider />
      <h4 style="margin-bottom: 8px; font-size: 14px">参数配置</h4>
      <el-input
        type="textarea"
        :model-value="formatJson(detailData.parameterSpace || detailData.parameters)"
        :rows="4"
        readonly
      />
      <el-divider />
      <h4 style="margin-bottom: 8px; font-size: 14px">收益曲线</h4>
      <div
        v-if="hasEquityCurve(detailData)"
        ref="equityChartRef"
        class="exp-detail-equity-chart"
      ></div>
      <div v-else class="exp-detail-chart-placeholder">
        <i class="ri-line-chart-line"></i>
        <p>实验完成后将显示收益曲线</p>
      </div>
      <template v-if="hasScoreMetrics(detailData)">
        <el-divider />
        <h4 style="margin-bottom: 8px; font-size: 14px">评分指标</h4>
        <div ref="scoreRadarRef" class="exp-detail-score-radar"></div>
      </template>
    </template>
  </el-drawer>
</template>

<script setup lang="ts">
  import { ref, watch, nextTick, onBeforeUnmount } from 'vue'
  import { echarts, type LineSeriesOption } from '@/plugins/echarts'
  import { primaryColor, withAlpha } from '@/utils/ui/runtime-theme'
  import type { Experiment, EquityCurvePoint } from '../types'

  const props = defineProps<{
    visible: boolean
    detailData: Experiment | null
    statusTagType: (status: string) => string
    statusLabel: (status: string) => string
    formatDuration: (start: string, end: string) => string
    formatTime: (time: string) => string
    formatJson: (data: unknown) => string
    hasEquityCurve: (data: Experiment) => boolean
    hasScoreMetrics: (data: Experiment) => boolean
  }>()

  defineEmits<{
    'update:visible': [val: boolean]
  }>()

  // ── 图表渲染（内部管理） ──
  const equityChartRef = ref<HTMLElement | null>(null)
  const scoreRadarRef = ref<HTMLElement | null>(null)
  let equityChartInstance: ReturnType<typeof echarts.init> | null = null
  let scoreRadarInstance: ReturnType<typeof echarts.init> | null = null

  function renderEquityCurve(curve: EquityCurvePoint[]) {
    nextTick(() => {
      if (!equityChartRef.value) return
      if (equityChartInstance) {
        equityChartInstance.dispose()
        equityChartInstance = null
      }
      equityChartInstance = echarts.init(equityChartRef.value)

      const dates = curve.map((p) => p.date)
      const equities = curve.map((p) => p.equity)
      const benchmarks = curve.map((p) => p.benchmark)

      const series: LineSeriesOption[] = [
        {
          name: '策略收益',
          type: 'line',
          data: equities,
          smooth: true,
          lineStyle: { width: 2 },
          itemStyle: { color: primaryColor() },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: withAlpha(primaryColor(), 0.25) },
              { offset: 1, color: withAlpha(primaryColor(), 0.02) }
            ])
          }
        }
      ]

      if (benchmarks.some((v) => v != null)) {
        series.push({
          name: '基准',
          type: 'line' as const,
          data: benchmarks,
          smooth: true,
          lineStyle: { width: 1.5, type: 'dashed' as const },
          itemStyle: { color: '#E6A23C' }
        })
      }

      equityChartInstance.setOption({
        tooltip: { trigger: 'axis' },
        legend: {
          data: benchmarks.some((v) => v != null) ? ['策略收益', '基准'] : ['策略收益'],
          bottom: 0,
          textStyle: { fontSize: 11 }
        },
        grid: { left: 50, right: 16, top: 16, bottom: 36 },
        xAxis: {
          type: 'category',
          data: dates,
          axisLabel: {
            fontSize: 10,
            formatter: (val: string) => (val.length > 10 ? val.slice(5, 10) : val)
          },
          boundaryGap: false
        },
        yAxis: {
          type: 'value',
          axisLabel: { fontSize: 10 },
          splitLine: { lineStyle: { type: 'dashed' } }
        },
        series
      })
    })
  }

  function normalizeMetric(key: string, value: number): number {
    switch (key) {
      case 'total_return':
        return Math.max(0, Math.min(100, (value + 1) * 50))
      case 'sharpe_ratio':
        return Math.max(0, Math.min(100, (value + 2) * 25))
      case 'max_drawdown':
        return Math.max(0, Math.min(100, (1 - Math.abs(value)) * 100))
      case 'score':
        return Math.max(0, Math.min(100, value))
      default:
        return Math.max(0, Math.min(100, value))
    }
  }

  function renderScoreRadar(data: Experiment) {
    nextTick(() => {
      if (!scoreRadarRef.value) return
      if (scoreRadarInstance) {
        scoreRadarInstance.dispose()
        scoreRadarInstance = null
      }
      scoreRadarInstance = echarts.init(scoreRadarRef.value)

      const results = data.results!
      const indicators = [
        { name: '总收益', max: 100 },
        { name: '夏普比率', max: 100 },
        { name: '回撤控制', max: 100 },
        { name: '综合评分', max: 100 }
      ]

      const seriesData = results.slice(0, 5).map((r) => ({
        value: [
          normalizeMetric('total_return', r.total_return),
          normalizeMetric('sharpe_ratio', r.sharpe_ratio),
          normalizeMetric('max_drawdown', r.max_drawdown),
          normalizeMetric('score', r.score)
        ],
        name: r.strategy_name || r.strategy_id.slice(0, 8)
      }))

      scoreRadarInstance.setOption({
        tooltip: { trigger: 'item' },
        legend: { data: seriesData.map((s) => s.name), bottom: 0, textStyle: { fontSize: 11 } },
        radar: {
          indicator: indicators,
          radius: '60%',
          splitNumber: 4,
          axisName: { fontSize: 11, color: 'var(--quant-text-muted, #64748b)' },
          splitArea: {
            areaStyle: { color: [withAlpha(primaryColor(), 0.02), withAlpha(primaryColor(), 0.05)] }
          }
        },
        series: [
          {
            type: 'radar',
            data: seriesData,
            lineStyle: { width: 1.5 },
            areaStyle: { opacity: 0.15 }
          }
        ]
      })
    })
  }

  // 当 detailData 变化且 Drawer 打开时渲染图表
  watch(
    () => [props.detailData, props.visible] as const,
    ([data, visible]) => {
      if (visible && data) {
        if (props.hasEquityCurve(data)) renderEquityCurve(data.equity_curve!)
        if (props.hasScoreMetrics(data)) renderScoreRadar(data)
      }
    }
  )

  // Drawer 关闭时清理
  watch(
    () => props.visible,
    (visible) => {
      if (!visible) {
        if (equityChartInstance) {
          equityChartInstance.dispose()
          equityChartInstance = null
        }
        if (scoreRadarInstance) {
          scoreRadarInstance.dispose()
          scoreRadarInstance = null
        }
      }
    }
  )

  onBeforeUnmount(() => {
    if (equityChartInstance) {
      equityChartInstance.dispose()
      equityChartInstance = null
    }
    if (scoreRadarInstance) {
      scoreRadarInstance.dispose()
      scoreRadarInstance = null
    }
  })
</script>

<style lang="scss" scoped>
  @use '../../quant-common' as *;

  .exp-detail-equity-chart {
    width: 100%;
    height: 260px;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: 8px;
  }

  .exp-detail-chart-placeholder {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    height: 120px;
    color: var(--quant-text-muted, var(--art-gray-700));
    border: 1px dashed var(--quant-border-soft);
    border-radius: 8px;

    i {
      margin-bottom: 6px;
      font-size: 28px;
      opacity: 0.3;
    }

    p {
      font-size: 12px;
    }
  }

  .exp-detail-score-radar {
    width: 100%;
    height: 280px;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: 8px;
  }
</style>

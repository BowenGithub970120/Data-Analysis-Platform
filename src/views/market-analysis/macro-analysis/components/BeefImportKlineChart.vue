<template>
  <div class="beef-kline-chart">
    <!-- 标题栏 -->
    <div class="kline-header">
      <span class="kline-title">牛肉各部位价格走势（多指标综合）</span>
    </div>

    <!-- 筛选区 -->
    <div class="kline-filters" style="flex-wrap: wrap; gap: 12px">
      <div class="kline-filter-item">
        <span class="kline-filter-label">数据来源</span>
        <ElSelect
          :model-value="kline.dataSources.value"
          placeholder="全部"
          size="small"
          multiple
          collapse-tags
          collapse-tags-tooltip
          clearable
          style="width: 160px"
          @update:model-value="kline.setDataSources($event)"
        >
          <ElOption v-for="s in kline.allDataSources.value" :key="s" :label="s" :value="s" />
        </ElSelect>
      </div>

      <div class="kline-filter-item">
        <span class="kline-filter-label">供货类型</span>
        <ElSelect
          :model-value="kline.supplyTypes.value"
          placeholder="全部"
          size="small"
          multiple
          collapse-tags
          collapse-tags-tooltip
          clearable
          style="width: 160px"
          @update:model-value="kline.setSupplyTypes($event)"
        >
          <ElOption v-for="s in kline.allSupplyTypes.value" :key="s" :label="s" :value="s" />
        </ElSelect>
      </div>

      <div class="kline-filter-item">
        <span class="kline-filter-label">产地</span>
        <ElSelect
          :model-value="kline.origins.value"
          placeholder="全部"
          size="small"
          multiple
          collapse-tags
          collapse-tags-tooltip
          clearable
          style="width: 160px"
          @update:model-value="kline.setOrigins($event)"
        >
          <ElOption v-for="o in kline.availableOrigins.value" :key="o" :label="o" :value="o" />
        </ElSelect>
      </div>

      <div class="kline-filter-item">
        <span class="kline-filter-label">部位</span>
        <ElSelect
          :model-value="kline.parts.value"
          placeholder="全部"
          size="small"
          multiple
          collapse-tags
          collapse-tags-tooltip
          clearable
          style="width: 160px"
          @update:model-value="kline.setParts($event)"
        >
          <ElOption v-for="p in kline.availableParts.value" :key="p" :label="p" :value="p" />
        </ElSelect>
      </div>

      <div class="kline-filter-item">
        <span class="kline-filter-label">厂号</span>
        <ElSelect
          :model-value="kline.factoryCodes.value"
          placeholder="全部"
          size="small"
          multiple
          collapse-tags
          collapse-tags-tooltip
          clearable
          style="width: 160px"
          @update:model-value="kline.setFactoryCodes($event)"
        >
          <ElOption v-for="f in kline.allFactoryCodes.value" :key="f" :label="f" :value="f" />
        </ElSelect>
      </div>

      <div class="kline-filter-item">
        <span class="kline-filter-label">粒度</span>
        <ElRadioGroup
          :model-value="kline.granularity.value"
          size="small"
          @update:model-value="kline.setGranularity($event as 'day' | 'week' | 'month')"
        >
          <ElRadioButton value="day">日</ElRadioButton>
          <ElRadioButton value="week">周</ElRadioButton>
          <ElRadioButton value="month">月</ElRadioButton>
        </ElRadioGroup>
      </div>
    </div>

    <!-- 指标选择器 -->
    <IndicatorSelector
      :config="indicatorHook.config"
      @update:config="onConfigUpdated"
      @open-insight="insightDialogVisible = true"
    />

    <!-- 图表区域 -->
    <div v-show="viewMode === 'chart'" class="kline-stage">
      <!-- 左上角切换按钮 -->
      <button
        class="ctc-toggle"
        :title="viewMode === 'chart' ? '切换为表格' : '切换为图表'"
        @click="viewMode = viewMode === 'chart' ? 'table' : 'chart'"
      >
        <!-- 表格图标 -->
        <svg
          v-if="viewMode === 'chart'"
          viewBox="0 0 24 24"
          width="16"
          height="16"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
        >
          <rect x="3" y="3" width="18" height="18" rx="2" />
          <line x1="3" y1="9" x2="21" y2="9" />
          <line x1="3" y1="15" x2="21" y2="15" />
          <line x1="9" y1="3" x2="9" y2="21" />
        </svg>
        <!-- 折线图图标 -->
        <svg
          v-else
          viewBox="0 0 24 24"
          width="16"
          height="16"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
        >
          <polyline points="3 17 9 11 13 15 21 5" />
          <polyline points="17 5 21 5 21 9" />
        </svg>
      </button>

      <div v-if="kline.loading.value" class="kline-stage__center">
        <ElSkeleton :rows="6" animated style="width: 100%" />
      </div>
      <div v-else-if="!kline.isFilterReady.value" class="kline-stage__center">
        <span class="kline-stage__hint">请选择供货类型、产地和部位后再查看图表</span>
      </div>
      <div v-else-if="!kline.klineData.value.length" class="kline-stage__center">
        <span class="kline-stage__hint">暂无匹配数据，请调整筛选条件</span>
      </div>
      <div v-else class="kline-stage__chart-container">
        <div ref="chartRef" class="kline-stage__chart" />
        <!-- 放大按钮 -->
        <button class="lazy-chart__expand" title="放大查看" @click="openExpandModal">
          <svg
            viewBox="0 0 24 24"
            width="16"
            height="16"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
          >
            <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
          </svg>
        </button>
      </div>
    </div>

    <!-- 表格区域 -->
    <div v-show="viewMode === 'table'" class="kline-table-wrap">
      <!-- 左上角切换按钮 -->
      <button
        class="ctc-toggle"
        :title="viewMode === 'chart' ? '切换为表格' : '切换为图表'"
        @click="viewMode = viewMode === 'chart' ? 'table' : 'chart'"
      >
        <!-- 表格图标 -->
        <svg
          v-if="viewMode === 'chart'"
          viewBox="0 0 24 24"
          width="16"
          height="16"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
        >
          <rect x="3" y="3" width="18" height="18" rx="2" />
          <line x1="3" y1="9" x2="21" y2="9" />
          <line x1="3" y1="15" x2="21" y2="15" />
          <line x1="9" y1="3" x2="9" y2="21" />
        </svg>
        <!-- 折线图图标 -->
        <svg
          v-else
          viewBox="0 0 24 24"
          width="16"
          height="16"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
        >
          <polyline points="3 17 9 11 13 15 21 5" />
          <polyline points="17 5 21 5 21 9" />
        </svg>
      </button>
      <ElTable
        v-if="kline.klineData.value.length"
        :data="kline.klineData.value"
        stripe
        border
        size="small"
        max-height="500"
      >
        <ElTableColumn prop="date" label="日期" width="110" fixed />
        <ElTableColumn prop="high" label="最高价" width="100" align="right" :formatter="fmtNum" />
        <ElTableColumn prop="low" label="最低价" width="100" align="right" :formatter="fmtNum" />
        <ElTableColumn prop="median" label="中位数" width="100" align="right" :formatter="fmtNum" />
        <ElTableColumn
          prop="average"
          label="平均数"
          width="100"
          align="right"
          :formatter="fmtNum"
        />
      </ElTable>
      <div v-else class="kline-stage__center">
        <span class="kline-stage__hint">暂无匹配数据，请调整筛选条件</span>
      </div>
    </div>

    <!-- 指标解读弹窗 -->
    <IndicatorInsightDialog
      :visible="insightDialogVisible"
      :insights="indicatorHook.insights.value"
      :summary="indicatorHook.summary.value"
      @update:visible="insightDialogVisible = $event"
    />

    <!-- 放大弹窗 -->
    <ElDialog
      v-model="expandVisible"
      title="牛肉各部位价格走势（多指标综合）"
      width="85%"
      top="4vh"
      :close-on-click-modal="true"
      destroy-on-close
      @opened="onModalOpened"
    >
      <div ref="modalChartRef" class="lazy-chart__modal-body" />
      <template #footer>
        <div class="lazy-chart__modal-footer">
          <ElButton size="small" @click="exportImage(true)">
            <i class="ri:image-line" style="margin-right: 4px" />下载图片
          </ElButton>
          <ElButton v-if="kline.klineData.value.length" size="small" @click="exportCsv">
            <i class="ri:file-excel-2-line" style="margin-right: 4px" />下载数据(CSV)
          </ElButton>
          <ElButton type="primary" size="small" @click="expandVisible = false">关闭</ElButton>
        </div>
      </template>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck
  import { ref, watch, onMounted, onBeforeUnmount, nextTick, computed } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { useBeefImportKline, type KlineItem } from '../composables/useBeefImportKline'
  import { useKlineIndicators, type IndicatorConfig } from '../composables/useKlineIndicators'
  import { ElMessage } from '@/utils/element'
  import dayjs from 'dayjs'
  import IndicatorSelector from './IndicatorSelector.vue'
  import IndicatorInsightDialog from './IndicatorInsightDialog.vue'

  const kline = useBeefImportKline()
  const klineData = computed(() => kline.klineData.value)
  const indicatorHook = useKlineIndicators(() => klineData.value)

  // ---- ECharts ----
  const chartRef = ref<HTMLDivElement | null>(null)
  const viewMode = ref<'chart' | 'table'>('chart')
  let chartInstance: echarts.ECharts | null = null
  const insightDialogVisible = ref(false)

  // ---- 放大弹窗 ----
  const expandVisible = ref(false)
  const modalChartRef = ref<HTMLDivElement | null>(null)
  let modalChartInstance: echarts.ECharts | null = null

  function openExpandModal() {
    expandVisible.value = true
  }

  function onModalOpened() {
    if (!modalChartRef.value || modalChartInstance) return
    modalChartInstance = echarts.init(modalChartRef.value)
    const opt = buildOption(klineData.value)
    if (opt) modalChartInstance.setOption(opt)
  }

  function closeModalChart() {
    if (modalChartInstance) {
      modalChartInstance.dispose()
      modalChartInstance = null
    }
  }

  watch(expandVisible, (val) => {
    if (!val) {
      closeModalChart()
    }
  })

  function fmtNum(_row: unknown, _col: unknown, val: number) {
    return val?.toFixed(2) ?? ''
  }

  /** 图表容器高度（随副图数量变化） */
  const chartStageHeight = computed(() => 460 + indicatorHook.subChartCount.value * 110 + 'px')

  /** 统一 build option */
  function buildOption(items: KlineItem[]): Record<string, unknown> {
    if (!items.length) return null

    const dates = items.map((d) => d.date)
    const lows = items.map((d) => d.low)
    const highs = items.map((d) => d.high)
    const ranges = items.map((d) => d.high - d.low)
    const medians = items.map((d, i) => [i, d.median])
    const averages = items.map((d, i) => [i, d.average])

    // ============ grid 布局（顺序累加，杜绝重叠） ============
    // 布局示意（subCount = 2）：
    //   0% ─── chartTop ───────────────────
    //                      主图
    //   ─── mainEnd ───────────────────────
    //              gapH
    //   ─── sub0 top ──────────────────────
    //                      副图0
    //   ─── sub0 end ──────────────────────
    //              gapH
    //   ─── sub1 top ──────────────────────
    //                      副图1
    //   ─── sub1 end ──────────────────────
    //        reservedBottom = legend + dataZoom
    // 100% ─────────────────────────────────
    const subCount = indicatorHook.subChartCount.value
    const grids: { top: string; bottom: string }[] = []

    const dataZoomH = 5 // %
    const legendH = 9 // %
    const reservedBottom = dataZoomH + legendH // 14%
    const subH = 10 // %
    const gapH = 7 // %   副图之间的间距
    const mainGapH = 6 // %   主图与第一个副图之间的间距
    const chartTop = 2 // %

    // 可用于图表的总高度
    const chartAreaH = 100 - chartTop - reservedBottom

    // 主图高度 = 剩余空间扣除所有副图 + 主图与副图间距 + 副图之间的间距
    const mainH =
      subCount > 0 ? chartAreaH - subCount * subH - (subCount - 1) * gapH - mainGapH : chartAreaH

    // 主图
    grids.push({
      top: `${chartTop}%`,
      bottom: `${100 - chartTop - mainH}%`
    })

    // 副图：从主图下方依次向下排列（主图与第一个副图使用 mainGapH）
    let cursor = chartTop + mainH + mainGapH
    for (let i = 0; i < subCount; i++) {
      grids.push({
        top: `${cursor}%`,
        bottom: `${100 - cursor - subH}%`
      })
      cursor += subH + gapH
    }

    // xAxis / yAxis：主图一套 + 每个副图一套
    const xAxes: unknown[] = []
    const yAxes: unknown[] = []
    // 副图指标列表（启用的）
    const subActive: ('rsi' | 'macd' | 'kdj' | 'atr')[] = []
    if (indicatorHook.config.rsi.enabled) subActive.push('rsi')
    if (indicatorHook.config.macd.enabled) subActive.push('macd')
    if (indicatorHook.config.kdj.enabled) subActive.push('kdj')
    if (indicatorHook.config.atr.enabled) subActive.push('atr')

    // 主图 xAxis + yAxis
    xAxes.push({
      type: 'category',
      data: dates,
      boundaryGap: true,
      gridIndex: 0,
      axisLabel: {
        formatter: (val: string) => (val.length > 7 ? val.substring(5) : val),
        fontSize: 10
      },
      axisLine: { lineStyle: { color: '#dcdfe6' } },
      splitLine: { show: false }
    })
    yAxes.push({
      type: 'value',
      name: '元/公斤',
      scale: true,
      gridIndex: 0,
      axisLabel: { fontSize: 10 },
      splitArea: { show: true, areaStyle: { color: ['rgba(0,0,0,0.02)', 'rgba(0,0,0,0)'] } }
    })

    // 副图 xAxis/yAxis
    for (let i = 0; i < subActive.length; i++) {
      const gi = i + 1 // gridIndex
      const nameMap: Record<string, string> = { rsi: 'RSI', macd: 'MACD', kdj: 'KDJ', atr: 'ATR' }
      // 副图 xAxis 隐藏标签，只显示轴线
      xAxes.push({
        type: 'category',
        data: dates,
        boundaryGap: true,
        gridIndex: gi,
        axisLabel: {
          show: i === subActive.length - 1,
          formatter: (v: string) => (v.length > 7 ? v.substring(5) : v),
          fontSize: 10
        },
        axisLine: { lineStyle: { color: '#dcdfe6' } },
        splitLine: { show: false }
      })
      const yAxisCfg: Record<string, unknown> = {
        type: 'value',
        name: nameMap[subActive[i]],
        nameTextStyle: { fontSize: 10 },
        nameGap: 3,
        gridIndex: gi,
        scale: true,
        axisLabel: { fontSize: 10 }
      }
      // RSI 加 30/70 参考线
      if (subActive[i] === 'rsi') {
        yAxisCfg.min = 0
        yAxisCfg.max = 100
        yAxisCfg.splitLine = { show: true }
      }
      yAxes.push(yAxisCfg)
    }

    // dataZoom：底部一个滑动条，一个 inside；联动所有 gridIndex 的 x
    const dataZoom: Record<string, unknown>[] = [
      {
        type: 'slider',
        xAxisIndex: xAxes.map((_, i) => i),
        start: 0,
        end: 100,
        bottom: 12,
        height: 14
      },
      { type: 'inside', xAxisIndex: xAxes.map((_, i) => i), start: 0, end: 100 }
    ]

    // ============ series ============
    const series: unknown[] = []

    // 主图：low 柱（透明）+ range 柱（蓝）+ median/average 散点 + MA/EMA/布林线
    series.push(
      {
        name: '最低价',
        type: 'bar',
        stack: 'price',
        data: lows,
        itemStyle: { color: 'transparent' },
        xAxisIndex: 0,
        yAxisIndex: 0,
        silent: true,
        tooltip: { show: false }
      },
      {
        name: '价格区间',
        type: 'bar',
        stack: 'price',
        data: ranges,
        itemStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(59,130,246,0.85)' },
            { offset: 1, color: 'rgba(59,130,246,0.3)' }
          ]),
          borderColor: '#3b82f6',
          borderWidth: 0.5
        }
      },
      {
        name: '中位数',
        type: 'scatter',
        data: medians,
        symbol: 'diamond',
        symbolSize: 8,
        itemStyle: { color: '#f59e0b' },
        z: 5
      },
      {
        name: '平均数',
        type: 'scatter',
        data: averages,
        symbol: 'circle',
        symbolSize: 7,
        itemStyle: { color: '#8b5cf6' },
        z: 5
      }
    )

    // 主图叠加双均线（MA）
    if (indicatorHook.indicators.value.ma && indicatorHook.config.ma.enabled) {
      const maShort = indicatorHook.indicators.value.ma.short
      const maLong = indicatorHook.indicators.value.ma.long
      const visibleShort: (number | null)[] = maShort.ma.map((v) =>
        v === 0 || isNaN(v) ? null : v
      )
      const visibleLong: (number | null)[] = maLong.ma.map((v) => (v === 0 || isNaN(v) ? null : v))
      series.push({
        name: maShort.name,
        type: 'line',
        data: visibleShort,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.2, color: '#ff8c00' },
        xAxisIndex: 0,
        yAxisIndex: 0
      })
      series.push({
        name: maLong.name,
        type: 'line',
        data: visibleLong,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color: '#ff6b6b' },
        xAxisIndex: 0,
        yAxisIndex: 0
      })
    }

    // 主图叠加 EMA
    if (indicatorHook.indicators.value.ema && indicatorHook.config.ema.enabled) {
      const ema = indicatorHook.indicators.value.ema.ema
      const visible: (number | null)[] = ema.map((v) => (v === 0 || isNaN(v) ? null : v))
      series.push({
        name: `EMA${indicatorHook.config.ema.period}`,
        type: 'line',
        data: visible,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color: '#1abc9c' },
        xAxisIndex: 0,
        yAxisIndex: 0
      })
    }

    // 主图叠加布林带（三条线：上轨 / 中轨 / 下轨）
    if (indicatorHook.indicators.value.boll && indicatorHook.config.boll.enabled) {
      const boll = indicatorHook.indicators.value.boll
      const visibleMid: (number | null)[] = boll.mid.map((v) => (v === 0 ? null : v))
      const visibleUp: (number | null)[] = boll.upper.map((v) => (v === 0 ? null : v))
      const visibleLow: (number | null)[] = boll.lower.map((v) => (v === 0 ? null : v))
      // 中轨
      series.push({
        name: 'BOLL 中轨',
        type: 'line',
        data: visibleMid,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.2, color: '#2c3e50' }
      })
      // 上轨
      series.push({
        name: 'BOLL 上轨',
        type: 'line',
        data: visibleUp,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1, color: '#e67e22', type: 'dashed' }
      })
      // 下轨
      series.push({
        name: 'BOLL 下轨',
        type: 'line',
        data: visibleLow,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1, color: '#e67e22', type: 'dashed' }
      })
    }

    // 副图 series
    for (let idx = 0; idx < subActive.length; idx++) {
      const gi = idx + 1 // gridIndex（主图是 0）
      const key = subActive[idx]
      if (key === 'rsi' && indicatorHook.indicators.value.rsi) {
        const rsi = indicatorHook.indicators.value.rsi.rsi
        const visible: (number | null)[] = rsi.map((v) => (v === 0 || isNaN(v) ? null : v))
        series.push({
          name: `RSI${indicatorHook.config.rsi.period}`,
          type: 'line',
          data: visible,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 1.5, color: '#9b59b6' },
          xAxisIndex: gi,
          yAxisIndex: gi,
          markLine: {
            symbol: 'none',
            lineStyle: { color: '#e74c3c', width: 0.5, type: 'dashed' },
            data: [
              { yAxis: 70, label: { formatter: '70 超买', color: '#e74c3c' } },
              { yAxis: 30, label: { formatter: '30 超卖', color: '#27ae60' } }
            ]
          }
        })
      } else if (key === 'macd' && indicatorHook.indicators.value.macd) {
        const m = indicatorHook.indicators.value.macd
        const dif: (number | null)[] = m.dif.map((v) => (v === 0 || isNaN(v) ? null : v))
        const dea: (number | null)[] = m.dea.map((v) => (v === 0 || isNaN(v) ? null : v))
        const macd: (number | null)[] = m.macd.map((v) => (v === 0 || isNaN(v) ? null : v))
        // 柱状图
        series.push({
          name: 'MACD 柱',
          type: 'bar',
          data: macd,
          xAxisIndex: gi,
          yAxisIndex: gi,
          itemStyle: {
            color: (p: Record<string, unknown>) =>
              (p.value as number) >= 0 ? '#e74c3c' : '#27ae60'
          }
        })
        series.push({
          name: 'DIF',
          type: 'line',
          data: dif,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 1.2, color: '#34495e' },
          xAxisIndex: gi,
          yAxisIndex: gi
        })
        series.push({
          name: 'DEA',
          type: 'line',
          data: dea,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 1.2, color: '#f39c12' },
          xAxisIndex: gi,
          yAxisIndex: gi
        })
      } else if (key === 'kdj' && indicatorHook.indicators.value.kdj) {
        const k = indicatorHook.indicators.value.kdj
        const kLine: (number | null)[] = k.k.map((v) => (v === 0 || isNaN(v) ? null : v))
        const dLine: (number | null)[] = k.d.map((v) => (v === 0 || isNaN(v) ? null : v))
        const jLine: (number | null)[] = k.j.map((v) => (v === 0 || isNaN(v) ? null : v))
        series.push({
          name: 'K',
          type: 'line',
          data: kLine,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 1.2, color: '#e74c3c' },
          xAxisIndex: gi,
          yAxisIndex: gi
        })
        series.push({
          name: 'D',
          type: 'line',
          data: dLine,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 1.2, color: '#3498db' },
          xAxisIndex: gi,
          yAxisIndex: gi
        })
        series.push({
          name: 'J',
          type: 'line',
          data: jLine,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 1.2, color: '#9b59b6' },
          xAxisIndex: gi,
          yAxisIndex: gi
        })
      } else if (key === 'atr' && indicatorHook.indicators.value.atr) {
        const atr = indicatorHook.indicators.value.atr.atr
        const visible: (number | null)[] = atr.map((v) => (v === 0 || isNaN(v) ? null : v))
        series.push({
          name: `ATR${indicatorHook.config.atr.period}`,
          type: 'line',
          data: visible,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 1.5, color: '#8e44ad' },
          xAxisIndex: gi,
          yAxisIndex: gi,
          areaStyle: { color: 'rgba(142,68,173,0.1)' }
        })
      }
    }

    return {
      title: { text: '', left: 'center' },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        formatter: (params: Array<Record<string, unknown>>) => {
          if (!params || !params.length) return ''
          const idx = params[0].dataIndex
          if (idx === undefined || idx === null) return ''
          const item = items[idx]
          if (!item) return ''
          const lines: string[] = [`<strong>${item.date}</strong>`]
          lines.push(`最高价: <span style="color:#3b82f6">${item.high.toFixed(2)}</span>`)
          lines.push(`最低价: <span style="color:#3b82f6">${item.low.toFixed(2)}</span>`)
          lines.push(`中位数: <span style="color:#f59e0b">${item.median.toFixed(2)}</span>`)
          lines.push(`平均数: <span style="color:#8b5cf6">${item.average.toFixed(2)}</span>`)
          // 各指标值
          if (indicatorHook.config.ma.enabled && indicatorHook.indicators.value.ma) {
            const mas = indicatorHook.indicators.value.ma
            const vs = mas.short.ma[idx]
            const vl = mas.long.ma[idx]
            if (vs !== 0 && !isNaN(vs)) lines.push(`${mas.short.name}: ${vs.toFixed(2)}`)
            if (vl !== 0 && !isNaN(vl)) lines.push(`${mas.long.name}: ${vl.toFixed(2)}`)
          }
          if (indicatorHook.config.ema.enabled && indicatorHook.indicators.value.ema) {
            const v = indicatorHook.indicators.value.ema.ema[idx]
            if (v !== 0 && !isNaN(v))
              lines.push(`EMA${indicatorHook.config.ema.period}: ${v.toFixed(2)}`)
          }
          if (indicatorHook.config.boll.enabled && indicatorHook.indicators.value.boll) {
            const b = indicatorHook.indicators.value.boll
            if (b.mid[idx] !== 0) lines.push(`布林中: ${b.mid[idx].toFixed(2)}`)
            if (b.upper[idx] !== 0) lines.push(`布林上: ${b.upper[idx].toFixed(2)}`)
            if (b.lower[idx] !== 0) lines.push(`布林下: ${b.lower[idx].toFixed(2)}`)
          }
          if (indicatorHook.config.rsi.enabled && indicatorHook.indicators.value.rsi) {
            const v = indicatorHook.indicators.value.rsi.rsi[idx]
            if (v !== 0 && !isNaN(v))
              lines.push(`RSI: <span style="color:#9b59b6">${v.toFixed(2)}</span>`)
          }
          if (indicatorHook.config.macd.enabled && indicatorHook.indicators.value.macd) {
            const m = indicatorHook.indicators.value.macd
            lines.push(`MACD: DIF=${m.dif[idx].toFixed(2)}, DEA=${m.dea[idx].toFixed(2)}`)
          }
          if (indicatorHook.config.kdj.enabled && indicatorHook.indicators.value.kdj) {
            const k = indicatorHook.indicators.value.kdj
            lines.push(
              `KDJ: K=${k.k[idx].toFixed(2)}, D=${k.d[idx].toFixed(2)}, J=${k.j[idx].toFixed(2)}`
            )
          }
          if (indicatorHook.config.atr.enabled && indicatorHook.indicators.value.atr) {
            const v = indicatorHook.indicators.value.atr.atr[idx]
            if (v !== 0 && !isNaN(v)) lines.push(`ATR: ${v.toFixed(2)}`)
          }
          return lines.join('<br/>')
        }
      },
      grid: grids.map((g) => ({ ...g, left: '3%', right: '4%', containLabel: true })),
      xAxis: xAxes,
      yAxis: yAxes,
      dataZoom,
      legend: {
        data: series.map((s) => s.name),
        bottom: 44,
        type: 'scroll',
        itemGap: 6,
        itemWidth: 14,
        itemHeight: 10,
        textStyle: { fontSize: 10 }
      },
      series
    }
  }

  function initChart() {
    if (!chartRef.value) return
    disposeChart()
    chartInstance = echarts.init(chartRef.value)
    const opt = buildOption(klineData.value)
    if (opt) chartInstance.setOption(opt)
  }

  function disposeChart() {
    if (chartInstance) {
      chartInstance.dispose()
      chartInstance = null
    }
  }

  function resetView() {
    if (!chartInstance) return
    chartInstance.dispatchAction({ type: 'dataZoom', start: 0, end: 100 })
  }

  function exportImage(fromModal = false) {
    const targetInstance = fromModal ? modalChartInstance : chartInstance
    if (!targetInstance) {
      ElMessage.warning('图表尚未初始化')
      return
    }
    const url = targetInstance.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#fff' })
    const link = document.createElement('a')
    link.href = url
    link.download = `牛肉价格走势_${dayjs().format('YYYYMMDD_HHmmss')}.png`
    link.click()
  }

  function exportCsv() {
    const data = kline.klineData.value
    if (!data || !data.length) return
    try {
      const header = '日期,最高价,最低价,中位数,平均数'
      const body = data
        .map((r) => `${r.date},${r.high},${r.low},${r.median},${r.average}`)
        .join('\n')
      const blob = new Blob(['\uFEFF' + header + '\n' + body], {
        type: 'text/csv;charset=utf-8'
      })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `牛肉价格走势数据_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      console.error('Export CSV failed:', e)
    }
  }

  async function getDataURL(): Promise<string | null> {
    if (!chartInstance) return null
    return chartInstance.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#fff' })
  }

  defineExpose({ getDataURL })

  function onConfigUpdated(newCfg: IndicatorConfig) {
    // 直接覆盖内部 reactive config 使参数生效
    Object.assign(indicatorHook.config, newCfg)
  }

  // ---- 监听 ----
  // klineData 或指标配置变化都需要重建 option
  watch(
    () => [kline.klineData.value, indicatorHook.indicators.value] as const,
    () => {
      if (chartRef.value) {
        if (!chartInstance) {
          initChart()
        } else {
          // 副图数量变化时需要重新 resize + 重建
          chartInstance.dispose()
          chartInstance = echarts.init(chartRef.value)
          const opt = buildOption(kline.klineData.value)
          if (opt) chartInstance.setOption(opt)
        }
      }

      if (expandVisible.value && modalChartRef.value) {
        if (!modalChartInstance) {
          modalChartInstance = echarts.init(modalChartRef.value)
        } else {
          modalChartInstance.dispose()
          modalChartInstance = echarts.init(modalChartRef.value)
        }
        const opt = buildOption(kline.klineData.value)
        if (opt) modalChartInstance.setOption(opt)
      }
    },
    { deep: true }
  )

  watch(
    () => kline.isFilterReady.value,
    (ready) => {
      if (!ready) {
        disposeChart()
        return
      }
      nextTick(() => initChart())
    }
  )

  watch(
    () => kline.loading.value,
    (val) => {
      if (!val && kline.isFilterReady.value) {
        nextTick(() => initChart())
      }
    }
  )

  onMounted(() => {
    if (!kline.loading.value && kline.isFilterReady.value) {
      nextTick(() => initChart())
    }
  })

  onBeforeUnmount(() => disposeChart())
</script>

<style scoped lang="scss">
  .beef-kline-chart {
    padding: 16px;
    background: var(--el-bg-color, #fff);
    border: 1px solid var(--el-border-color-lighter, #ebeef5);
    border-radius: 14px;

    .kline-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 12px;

      .kline-title {
        font-size: 15px;
        font-weight: 600;
        color: var(--el-text-color-primary, #303133);
      }

      .kline-header-right {
        display: flex;
        gap: 8px;
      }
    }

    .kline-filters {
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      align-items: center;
      padding: 10px 12px;
      margin-bottom: 12px;
      background: var(--el-fill-color-light, #f5f7fa);
      border-radius: 8px;

      .kline-filter-item {
        display: flex;
        gap: 8px;
        align-items: center;

        .kline-filter-label {
          font-size: 13px;
          color: var(--el-text-color-regular, #606266);
          white-space: nowrap;
        }
      }

      @media (width <= 1024px) {
        flex-direction: column;
        align-items: flex-start;
      }
    }

    .kline-stage {
      position: relative;
      width: 100%;
      min-height: 460px;

      &__center {
        display: flex;
        align-items: center;
        justify-content: center;
        min-height: 460px;
      }

      &__hint {
        font-size: 14px;
        color: var(--el-text-color-placeholder, #c0c4cc);
      }

      &__chart-container {
        position: relative;
        width: 100%;
      }

      &__chart {
        width: 100%;
        height: v-bind('chartStageHeight');
      }
    }

    .kline-table-wrap {
      position: relative;
      min-height: 200px;
    }

    .ctc-toggle {
      position: absolute;
      top: 6px;
      left: 6px;
      z-index: 10;
      display: flex;
      align-items: center;
      justify-content: center;
      width: 28px;
      height: 28px;
      padding: 0;
      color: #606266;
      cursor: pointer;
      background: rgb(255 255 255 / 90%);
      border: 1px solid #dcdfe6;
      border-radius: 6px;
      opacity: 0.5;
      transition: opacity 0.2s;

      svg {
        display: block;
      }

      &:hover {
        opacity: 1;
      }
    }

    .kline-stage:hover .ctc-toggle,
    .kline-table-wrap:hover .ctc-toggle {
      opacity: 0.85;
    }

    .lazy-chart__expand {
      position: absolute;
      top: 6px;
      right: 6px;
      z-index: 10;
      display: flex;
      align-items: center;
      justify-content: center;
      width: 28px;
      height: 28px;
      padding: 0;
      color: #909399;
      cursor: pointer;
      background: #fff;
      border: 1px solid #dcdfe6;
      border-radius: 4px;
      opacity: 0;
      transition:
        opacity 0.2s,
        color 0.2s,
        border-color 0.2s;

      &:hover {
        color: #1890ff;
        border-color: #1890ff;
      }
    }

    .kline-stage__chart-container:hover .lazy-chart__expand {
      opacity: 1;
    }

    .lazy-chart__modal-body {
      width: 100%;
      height: 70vh;
      min-height: 400px;
    }

    .lazy-chart__modal-footer {
      display: flex;
      gap: 8px;
      align-items: center;
      justify-content: flex-end;
    }
  }
</style>

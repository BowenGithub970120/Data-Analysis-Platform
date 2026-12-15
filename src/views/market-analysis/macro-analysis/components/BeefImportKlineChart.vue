<template>
  <div class="beef-kline-chart">
    <!-- 标题栏 -->
    <div class="kline-header">
      <span class="kline-title">牛肉各部位价格走势</span>
    </div>

    <!-- 筛选区 -->
    <div class="kline-filters" style="flex-wrap: wrap; gap: 12px">
      <!-- 数据来源已固定为牧集数据/必孚数据，隐藏筛选项 -->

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
          filterable
          style="width: 160px"
          @update:model-value="kline.setOrigins($event)"
        >
          <ElOption v-for="o in kline.availableOrigins.value" :key="o" :label="o" :value="o" />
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
          filterable
          style="width: 160px"
          @update:model-value="kline.setFactoryCodes($event)"
        >
          <ElOption v-for="f in kline.availableFactoryCodes.value" :key="f" :label="f" :value="f" />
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
          filterable
          style="width: 160px"
          @update:model-value="kline.setParts($event)"
        >
          <ElOption v-for="p in kline.availableParts.value" :key="p" :label="p" :value="p" />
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
        <span class="kline-stage__hint">请选择数据来源、产地和部位后再查看图表</span>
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
      width="85%"
      top="4vh"
      :close-on-click-modal="true"
      destroy-on-close
      @opened="onModalOpened"
    >
      <template #header>
        <div class="expand-dialog-header">牛肉各部位价格走势</div>
      </template>
      <div ref="modalChartRef" class="lazy-chart__modal-body" />
      <template #footer>
        <div class="lazy-chart__modal-footer">
          <ElButton
            v-auth="'market-analysis:macro-analysis'"
            size="small"
            @click="exportImage(true)"
          >
            <i class="ri:image-line" style="margin-right: 4px" />下载图片
          </ElButton>
          <ElButton
            v-if="kline.klineData.value.length"
            v-auth="'market-analysis:macro-analysis'"
            size="small"
            @click="exportCsv"
          >
            <i class="ri:file-excel-2-line" style="margin-right: 4px" />下载数据(CSV)
          </ElButton>
          <ElButton type="primary" size="small" @click="expandVisible = false">关闭</ElButton>
        </div>
      </template>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  import { ref, watch, onMounted, onBeforeUnmount, nextTick, computed } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { useBeefImportKline, type KlineItem } from '../composables/useBeefImportKline'
  import { useKlineIndicators, type IndicatorConfig } from '../composables/useKlineIndicators'
  import { buildKlineOption, type KlineChartOption } from '../composables/klineChartOptions'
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
  let chartInstance: ReturnType<typeof echarts.init> | null = null
  const insightDialogVisible = ref(false)
  /** 放大弹窗统一文字基准字号（嵌入图保持 10px 不变） */
  const MODAL_FONT_SIZE = 14

  // ---- 放大弹窗 ----
  const expandVisible = ref(false)
  const modalChartRef = ref<HTMLDivElement | null>(null)
  let modalChartInstance: ReturnType<typeof echarts.init> | null = null

  // ---- 尺寸同步（ResizeObserver 兜底） ----
  // ECharts 实例尺寸在 init 时固定；容器尺寸变化（页面 resize / 侧栏折叠 / 副图数量增减导致高度变化）
  // 时需调用 resize() 让 canvas 与容器保持一致，避免绘制内容溢出容器。resize 会重算内部百分比 grid，无需重建。
  let chartResizeObserver: ResizeObserver | null = null
  let modalResizeObserver: ResizeObserver | null = null

  function bindChartResizeObserver(el: HTMLElement | null | undefined) {
    if (chartResizeObserver) {
      chartResizeObserver.disconnect()
      chartResizeObserver = null
    }
    if (!el) return
    chartResizeObserver = new ResizeObserver(() => {
      // 容器被隐藏（v-show 切表格等）时尺寸为 0，跳过以避免 ECharts 0 尺寸告警
      if (chartInstance && el.clientWidth > 0 && el.clientHeight > 0) {
        chartInstance.resize()
      }
    })
    chartResizeObserver.observe(el)
  }

  function bindModalResizeObserver(el: HTMLElement | null | undefined) {
    if (modalResizeObserver) {
      modalResizeObserver.disconnect()
      modalResizeObserver = null
    }
    if (!el) return
    modalResizeObserver = new ResizeObserver(() => {
      if (modalChartInstance && el.clientWidth > 0 && el.clientHeight > 0) {
        modalChartInstance.resize()
      }
    })
    modalResizeObserver.observe(el)
  }

  function disposeResizeObservers() {
    if (chartResizeObserver) {
      chartResizeObserver.disconnect()
      chartResizeObserver = null
    }
    if (modalResizeObserver) {
      modalResizeObserver.disconnect()
      modalResizeObserver = null
    }
  }

  function openExpandModal() {
    expandVisible.value = true
  }

  function onModalOpened() {
    if (!modalChartRef.value || modalChartInstance) return
    modalChartInstance = echarts.init(modalChartRef.value)
    const opt = buildOption(klineData.value, true)
    if (opt) modalChartInstance.setOption(opt)
    bindModalResizeObserver(modalChartRef.value)
  }

  function closeModalChart() {
    if (modalChartInstance) {
      modalChartInstance.dispose()
      modalChartInstance = null
    }
    if (modalResizeObserver) {
      modalResizeObserver.disconnect()
      modalResizeObserver = null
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

  /** 统一 build option：核心结构（grid/xAxis/yAxis/series 轴映射）来自纯函数 buildKlineOption，
   * 这里仅补充 tooltip 渲染细节（字符串拼接）。 */
  function buildOption(items: KlineItem[], expanded = false): KlineChartOption | null {
    const opt = buildKlineOption(
      items,
      indicatorHook.config,
      expanded ? { fontSize: MODAL_FONT_SIZE, gridSide: '6%' } : undefined
    )
    if (!opt) return null
    opt.tooltip = {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (params: Array<{ dataIndex?: number }>) => {
        if (!params || !params.length) return ''
        const idx = params[0].dataIndex
        if (idx === undefined || idx === null) return ''
        const item = items[idx]
        if (!item) return ''
        const lines: string[] = [`<strong>${item.date}</strong>`]
        lines.push(
          `最高价: <span style="color:var(--el-color-primary)">${item.high.toFixed(2)}</span>`
        )
        lines.push(
          `最低价: <span style="color:var(--el-color-primary)">${item.low.toFixed(2)}</span>`
        )
        lines.push(
          `中位数: <span style="color:var(--el-color-warning)">${item.median.toFixed(2)}</span>`
        )
        lines.push(`平均数: <span style="color:#8b5cf6">${item.average.toFixed(2)}</span>`)
        const hlRatio = item.low > 0 ? (item.high / item.low).toFixed(4) : '—'
        lines.push(`高低价比: <span style="color:#e11d48">${hlRatio}</span>`)
        const haRatio = item.median > 0 ? (item.high / item.median).toFixed(4) : '—'
        lines.push(`高价/中位数: <span style="color:#0ea5e9">${haRatio}</span>`)
        const laRatio = item.low > 0 ? (item.median / item.low).toFixed(4) : '—'
        lines.push(`中位数/低价: <span style="color:#10b981">${laRatio}</span>`)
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
    }
    if (expanded) {
      opt.tooltip = { ...opt.tooltip, textStyle: { fontSize: MODAL_FONT_SIZE } }
    }
    return opt
  }

  function initChart() {
    if (!chartRef.value) return
    disposeChart()
    chartInstance = echarts.init(chartRef.value)
    const opt = buildOption(klineData.value)
    if (opt) chartInstance.setOption(opt)
    bindChartResizeObserver(chartRef.value)
  }

  function disposeChart() {
    if (chartInstance) {
      chartInstance.dispose()
      chartInstance = null
    }
  }

  function exportImage(fromModal = false) {
    const targetInstance = fromModal ? modalChartInstance : chartInstance
    if (!targetInstance) {
      ElMessage.warning('图表尚未初始化')
      return
    }
    const url = targetInstance.getDataURL({
      type: 'png',
      pixelRatio: 2,
      backgroundColor: getCssVar('--default-box-color') || '#fff'
    })
    const link = document.createElement('a')
    link.href = url
    link.download = `牛肉价格走势_${dayjs().format('YYYYMMDD_HHmmss')}.png`
    link.click()
  }

  function exportCsv() {
    const data = kline.klineData.value
    if (!data || !data.length) return
    try {
      const header = '日期,最高价,最低价,中位数,平均数,高低价比,高价/中位数,中位数/低价'
      const body = data
        .map(
          (r) =>
            `${r.date},${r.high},${r.low},${r.median},${r.average},${r.low > 0 ? (r.high / r.low).toFixed(4) : ''},${r.median > 0 ? (r.high / r.median).toFixed(4) : ''},${r.low > 0 ? (r.median / r.low).toFixed(4) : ''}`
        )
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
    return chartInstance.getDataURL({
      type: 'png',
      pixelRatio: 2,
      backgroundColor: getCssVar('--default-box-color') || '#fff'
    })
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
      // flush: 'post' —— 等 Vue 完成 DOM 更新（副图增减使 .kline-stage__chart 高度变化生效）后再重建，
      // 保证 echarts.init 读取到的是新容器尺寸，避免 canvas 按旧高度创建导致绘制内容溢出容器。
      if (chartRef.value) {
        initChart()
      }

      if (expandVisible.value && modalChartRef.value) {
        if (!modalChartInstance) {
          modalChartInstance = echarts.init(modalChartRef.value)
        } else {
          modalChartInstance.dispose()
          modalChartInstance = echarts.init(modalChartRef.value)
        }
        const opt = buildOption(kline.klineData.value, true)
        if (opt) modalChartInstance.setOption(opt)
        bindModalResizeObserver(modalChartRef.value)
      }
    },
    { deep: true, flush: 'post' }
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

  onBeforeUnmount(() => {
    disposeChart()
    closeModalChart()
    disposeResizeObservers()
  })
</script>

<style scoped lang="scss">
  // 弹窗 teleport 到 body，标题样式必须放在顶层才能命中 slot 节点
  .expand-dialog-header {
    width: 100%;
    font-size: 22px;
    font-weight: 600;
    line-height: 1.4;
    color: var(--el-text-color-primary, #303133);
    text-align: center;
  }

  .beef-kline-chart {
    padding: 16px;
    background: var(--el-bg-color, #fff);
    border: 1px solid var(--el-border-color-lighter, #ebeef5);
    border-radius: var(--radius-lg);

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
      color: var(--el-text-color-regular);
      cursor: pointer;
      background: var(--el-bg-color-overlay);
      border: 1px solid var(--el-border-color);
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
      color: var(--text-muted);
      cursor: pointer;
      background: var(--default-box-color);
      border: 1px solid var(--default-border);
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

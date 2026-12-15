<template>
  <div class="uptick-chart">
    <!-- 标题栏 -->
    <div class="chart-header">
      <span class="chart-title">进口牛肉每日涨跌统计{{ part ? ' - ' + part : '' }}</span>
    </div>

    <!-- 筛选区 -->
    <div class="chart-filters" style="flex-wrap: wrap; gap: 12px">
      <!-- 数据来源已固定为牧集数据/必孚数据，隐藏筛选项 -->

      <div class="filter-item">
        <span class="filter-label">供货类型</span>
        <ElSelect
          v-model="supplyTypes"
          placeholder="全部"
          size="small"
          multiple
          collapse-tags
          collapse-tags-tooltip
          clearable
          filterable
          style="width: 140px"
        >
          <ElOption v-for="s in availableSupplyTypes" :key="s" :label="s || '未标注'" :value="s" />
        </ElSelect>
      </div>

      <div class="filter-item">
        <span class="filter-label">饲养方式</span>
        <ElSelect
          v-model="feedingModes"
          placeholder="全部"
          size="small"
          multiple
          collapse-tags
          collapse-tags-tooltip
          clearable
          filterable
          style="width: 140px"
        >
          <ElOption v-for="f in availableFeedingModes" :key="f" :label="f || '未标注'" :value="f" />
        </ElSelect>
      </div>

      <div class="filter-item">
        <span class="filter-label">产地</span>
        <ElSelect
          v-model="origins"
          placeholder="请选择产地"
          size="small"
          filterable
          clearable
          style="width: 160px"
        >
          <ElOption v-for="o in availableOrigins" :key="o" :label="o" :value="o" />
        </ElSelect>
      </div>

      <div class="filter-item">
        <span class="filter-label">部位</span>
        <ElSelect
          v-model="part"
          placeholder="请选择部位"
          size="small"
          filterable
          style="width: 160px"
        >
          <ElOption v-for="p in availableParts" :key="p" :label="p" :value="p" />
        </ElSelect>
      </div>
    </div>

    <!-- 图表区域 -->
    <div v-show="viewMode === 'chart'" class="chart-stage">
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

      <div v-if="loading" class="chart-stage__center">
        <ElSkeleton :rows="6" animated style="width: 100%" />
      </div>
      <div v-else-if="!isFilterReady" class="chart-stage__center">
        <span class="chart-stage__hint">请选择部位后再查看图表</span>
      </div>
      <div v-else-if="!chartSource.dates.length" class="chart-stage__center">
        <span class="chart-stage__hint">暂无匹配数据，请调整筛选条件</span>
      </div>
      <div v-else class="chart-stage__chart-container">
        <div ref="chartRef" class="chart-stage__chart" />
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

    <!-- 表格区域（每日汇总表） -->
    <div v-show="viewMode === 'table'" class="table-wrap">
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
        v-if="dailySummaries.length"
        :data="dailySummaries"
        stripe
        border
        size="small"
        max-height="500"
      >
        <ElTableColumn prop="date" label="日期" width="110" fixed />
        <ElTableColumn prop="upCount" label="涨" width="70" align="right" />
        <ElTableColumn prop="downCount" label="跌" width="70" align="right" />
        <ElTableColumn prop="flatCount" label="平" width="70" align="right" />
        <ElTableColumn prop="totalCount" label="合计" width="70" align="right" />
        <ElTableColumn label="上涨比例" width="100" align="right">
          <template #default="{ row }">{{ (row.upRatio * 100).toFixed(1) }}%</template>
        </ElTableColumn>
        <ElTableColumn prop="maxUpFactory" label="最大涨厂号" width="120" align="right">
          <template #default="{ row }">{{ row.maxUpFactory || '-' }}</template>
        </ElTableColumn>
        <ElTableColumn label="最大涨额" width="100" align="right">
          <template #default="{ row }">{{
            row.maxUpFactory ? row.maxUpAmount.toFixed(2) : '-'
          }}</template>
        </ElTableColumn>
        <ElTableColumn label="最大涨幅%" width="100" align="right">
          <template #default="{ row }">{{
            row.maxUpFactory ? row.maxUpPct.toFixed(2) + '%' : '-'
          }}</template>
        </ElTableColumn>
        <ElTableColumn prop="maxDownFactory" label="最大跌厂号" width="120" align="right">
          <template #default="{ row }">{{ row.maxDownFactory || '-' }}</template>
        </ElTableColumn>
        <ElTableColumn label="最大跌额" width="100" align="right">
          <template #default="{ row }">{{
            row.maxDownFactory ? row.maxDownAmount.toFixed(2) : '-'
          }}</template>
        </ElTableColumn>
        <ElTableColumn label="最大跌幅%" width="100" align="right">
          <template #default="{ row }">{{
            row.maxDownFactory ? row.maxDownPct.toFixed(2) + '%' : '-'
          }}</template>
        </ElTableColumn>
      </ElTable>
      <div v-else class="chart-stage__center">
        <span class="chart-stage__hint">暂无匹配数据，请调整筛选条件</span>
      </div>
    </div>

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
        <div class="expand-dialog-header">进口牛肉每日涨跌统计{{ part ? ` - ${part}` : '' }}</div>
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
            v-if="dailySummaries.length"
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

  import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { useUptickAnalysis } from '../composables/useUptickAnalysis'
  import { useUptickAnalysisChartOptions } from '../composables/useUptickAnalysisChartOptions'
  import { ElMessage } from '@/utils/element'
  import dayjs from 'dayjs'

  defineOptions({ name: 'UptickAnalysisChart' })

  const {
    loading,
    isFilterReady,
    availableOrigins,
    availableSupplyTypes,
    availableFeedingModes,
    availableParts,
    origins,
    supplyTypes,
    feedingModes,
    part,
    dailySummaries,
    chartSource
  } = useUptickAnalysis()

  const { chartOption } = useUptickAnalysisChartOptions(
    chartSource,
    computed(() => '进口牛肉每日涨跌统计' + (part.value ? ' - ' + part.value : ''))
  )

  // ---- ECharts ----
  const chartRef = ref<HTMLDivElement | null>(null)
  const viewMode = ref<'chart' | 'table'>('chart')
  let chartInstance: echarts.ECharts | null = null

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
    if (chartOption.value) modalChartInstance.setOption(chartOption.value)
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

  function initChart() {
    if (!chartRef.value) return
    disposeChart()
    chartInstance = echarts.init(chartRef.value)
    if (chartOption.value) chartInstance.setOption(chartOption.value)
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
    link.download = `进口牛肉每日涨跌统计_${dayjs().format('YYYYMMDD_HHmmss')}.png`
    link.click()
  }

  function exportCsv() {
    const data = dailySummaries.value
    if (!data || !data.length) return
    try {
      const header =
        '日期,涨,跌,平,合计,上涨比例(%),最大涨厂号,最大涨额(元/公斤),最大涨幅(%),最大跌厂号,最大跌额(元/公斤),最大跌幅(%)'
      const body = data
        .map((r) => {
          const row = [
            r.date,
            r.upCount,
            r.downCount,
            r.flatCount,
            r.totalCount,
            (r.upRatio * 100).toFixed(2),
            r.maxUpFactory,
            r.maxUpFactory ? r.maxUpAmount.toFixed(2) : '',
            r.maxUpFactory ? r.maxUpPct.toFixed(2) : '',
            r.maxDownFactory,
            r.maxDownFactory ? r.maxDownAmount.toFixed(2) : '',
            r.maxDownFactory ? r.maxDownPct.toFixed(2) : ''
          ]
          return row.join(',')
        })
        .join('\n')
      const blob = new Blob(['\uFEFF' + header + '\n' + body], {
        type: 'text/csv;charset=utf-8'
      })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `进口牛肉每日涨跌统计_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      console.error('Export CSV failed:', e)
    }
  }

  // ---- 监听 ----
  watch(
    chartOption,
    (opt) => {
      if (chartRef.value) {
        if (!chartInstance) {
          initChart()
        } else {
          chartInstance.setOption(opt, true) // true 表示不合并，完全替换
        }
      }

      if (expandVisible.value && modalChartRef.value) {
        if (!modalChartInstance) {
          modalChartInstance = echarts.init(modalChartRef.value)
        }
        modalChartInstance.setOption(opt, true)
      }
    },
    { deep: true }
  )

  watch(
    () => isFilterReady.value,
    (ready) => {
      if (!ready) {
        disposeChart()
        return
      }
      nextTick(() => initChart())
    }
  )

  watch(
    () => loading.value,
    (val) => {
      if (!val && isFilterReady.value) {
        nextTick(() => initChart())
      }
    }
  )

  onMounted(() => {
    if (!loading.value && isFilterReady.value) {
      nextTick(() => initChart())
    }
  })

  onBeforeUnmount(() => disposeChart())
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

  .uptick-chart {
    padding: 16px;
    background: var(--el-bg-color, #fff);
    border: 1px solid var(--el-border-color-lighter, #ebeef5);
    border-radius: var(--radius-lg);

    .chart-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 12px;

      .chart-title {
        font-size: 15px;
        font-weight: 600;
        color: var(--el-text-color-primary, #303133);
      }
    }

    .chart-filters {
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      align-items: center;
      padding: 10px 12px;
      margin-bottom: 12px;
      background: var(--el-fill-color-light, #f5f7fa);
      border-radius: 8px;

      .filter-item {
        display: flex;
        gap: 8px;
        align-items: center;

        .filter-label {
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

    .chart-stage {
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
        height: 460px;
      }
    }

    .table-wrap {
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

    .chart-stage:hover .ctc-toggle,
    .table-wrap:hover .ctc-toggle {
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

    .chart-stage__chart-container:hover .lazy-chart__expand {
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
      justify-content: flex-end;
    }
  }
</style>

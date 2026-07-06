<template>
  <div
    v-loading="loading"
    class="inventory-scale-page page-content"
    element-loading-text="加载中..."
    :element-loading-svg="loadingSvg"
    element-loading-svg-view-box="0 0 40 40"
    element-loading-lock
  >
    <div class="page-inner">
      <!-- 顶部：日期选择器、刷新按钮 -->
      <ElRow class="top-bar" :gutter="18">
        <ElCol :xs="24">
          <ElSpace>
            <ElDatePicker
              v-model="dateRange"
              type="daterange"
              range-separator="至"
              start-placeholder="开始日期"
              end-placeholder="结束日期"
              format="YYYY-MM-DD"
              value-format="YYYY-MM-DD"
              size="default"
              class="date-range-picker"
            />
            <ElButton type="primary" size="default" @click="handleRefresh">刷新</ElButton>
          </ElSpace>
        </ElCol>
      </ElRow>

      <!-- 四个指标卡片 -->
      <ElRow class="card-row" :gutter="20">
        <ElCol v-for="item in scaleData.cards" :key="item.title" :xs="24" :sm="12" :lg="6">
          <div class="metric-card art-card">
            <div class="metric-header">
              <div class="metric-info">
                <div class="metric-title">{{ item.title }}</div>
                <div class="metric-time">{{ item.time }}</div>
              </div>
              <div class="metric-icon">
                <ArtSvgIcon icon="ri:line-chart-line" class="text-2xl" />
              </div>
            </div>
            <div class="metric-value-wrapper">
              <ArtCountTo class="metric-value" :target="parseFloat(item.value)" :duration="1500" />
              <span class="metric-unit">{{ item.unit }}</span>
            </div>
            <div class="mini-chart-wrap">
              <ArtLineChart
                :data="item.miniChartData"
                :x-axis-data="miniChartXAxis"
                :height="'60px'"
                :show-axis-line="false"
                :show-axis-label="false"
                :show-split-line="false"
                :show-tooltip="true"
                :show-area-color="true"
                :smooth="true"
              />
            </div>
            <div class="metric-footer">
              <div class="metric-change">
                <span class="label">环比</span>
                <ElIcon :class="qoqClass(item.qoq)">
                  <CaretTop v-if="parseFloat(item.qoq) >= 0" />
                  <CaretBottom v-else />
                </ElIcon>
                <span :class="['value', qoqClass(item.qoq)]">{{ item.qoq }}%</span>
              </div>
              <div class="metric-change">
                <span class="label">同比</span>
                <ElIcon :class="yoyClass(item.yoy)">
                  <CaretTop v-if="parseFloat(item.yoy) >= 0" />
                  <CaretBottom v-else />
                </ElIcon>
                <span :class="['value', yoyClass(item.yoy)]">{{ item.yoy }}%</span>
              </div>
            </div>
          </div>
        </ElCol>
      </ElRow>

      <!-- 仪表盘 + 库存趋势双轴图 -->
      <ElRow :gutter="20" class="chart-row">
        <ElCol :xs="24" :lg="6">
          <ElCard shadow="hover" class="gauge-card art-card">
            <template #header>
              <div class="card-title">
                <ArtSvgIcon icon="ri:dashboard-line" class="mr-2 text-theme" />
                存货资金占用
              </div>
            </template>
            <div class="gauge-wrap">
              <div ref="gaugeChartRef" class="gauge-chart" />
              <div class="gauge-text-wrap">
                <span class="gauge-label">占用资金</span>
                <div class="gauge-value">{{ scaleData.gaugeText }}</div>
              </div>
              <div class="gauge-warning">
                <ArtSvgIcon icon="ri:error-warning-line" class="mr-1" />
                警戒线: 80%
              </div>
            </div>
          </ElCard>
        </ElCol>
        <ElCol :xs="24" :lg="18">
          <ElCard shadow="hover" class="art-card">
            <template #header>
              <div class="card-title">
                <ArtSvgIcon icon="ri:line-chart-line" class="mr-2 text-theme" />
                库存趋势
              </div>
            </template>
            <div ref="dualAxisChartRef" class="dual-axis-chart" />
          </ElCard>
        </ElCol>
      </ElRow>

      <!-- 出入库趋势 -->
      <ElRow>
        <ElCol :xs="24">
          <ElCard shadow="hover" class="art-card">
            <template #header>
              <div class="card-header-row">
                <div class="card-title">
                  <ArtSvgIcon icon="ri:arrow-left-right-line" class="mr-2 text-theme" />
                  出入库趋势
                </div>
                <ElRadioGroup v-model="dataType" size="default" @change="loadData">
                  <ElRadioButton value="weight">数量</ElRadioButton>
                  <ElRadioButton value="amount">金额</ElRadioButton>
                </ElRadioGroup>
              </div>
            </template>
            <div ref="inOutChartRef" class="in-out-chart" />
          </ElCard>
        </ElCol>
      </ElRow>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ElMessage } from '@/utils/element'
  import { fourDotsSpinnerSvg } from '@/assets/svg/loading'
  import { CaretTop, CaretBottom } from '@element-plus/icons-vue'
  import { echarts, type EChartsCoreOption } from '@/plugins/echarts'
  import dayjs from 'dayjs'
  import { fetchInventoryScaleData } from '@/api/business/inventory'
  import { useInventoryChart } from '@/hooks'

  defineOptions({ name: 'InventoryScale' })

  const loadingSvg = fourDotsSpinnerSvg

  const {
    getPrimaryColor,
    getGridConfig,
    getDataZoomConfig,
    getTooltipConfig,
    getGaugeConfig,
    getLineSeriesConfig,
    getColorArray
  } = useInventoryChart()

  const dateRange = ref<[string, string] | null>(null)
  const dataType = ref<'weight' | 'amount'>('weight')
  const loading = ref(false)
  const scaleData = ref<Api.Inventory.ScaleData>({
    cards: [],
    dualAxesData: [[], []],
    gaugePercent: 0,
    gaugeText: '¥ 0',
    inOutTrendData: []
  })

  const miniChartXAxis = computed(() => Array.from({ length: 20 }, (_, i) => `${i + 1}`))

  function qoqClass(qoq: string) {
    return parseFloat(qoq) >= 0 ? 'text-success' : 'text-danger'
  }
  function yoyClass(yoy: string) {
    return parseFloat(yoy) >= 0 ? 'text-success' : 'text-danger'
  }

  function initDateRange() {
    // 自动设置为一年前到今天
    const end = dayjs().format('YYYY-MM-DD')
    const start = dayjs().subtract(1, 'year').format('YYYY-MM-DD')
    dateRange.value = [start, end]
  }

  async function loadData() {
    if (!dateRange.value || dateRange.value.length !== 2) return
    loading.value = true
    try {
      const res = await fetchInventoryScaleData({
        dateRange: dateRange.value,
        dataType: dataType.value
      })
      scaleData.value = res
      await nextTick()
      renderGauge()
      renderDualAxis()
      renderInOutChart()
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : String(e)
      const hint =
        msg.includes('fetch') || msg.includes('Failed')
          ? '请先启动后端: 在项目根目录执行 python -m uvicorn backend.main:app --reload --port 8000'
          : msg
      ElMessage.error(hint)
    } finally {
      loading.value = false
    }
  }

  function handleRefresh() {
    loadData()
  }

  const gaugeChartRef = ref<HTMLElement>()
  const dualAxisChartRef = ref<HTMLElement>()
  const inOutChartRef = ref<HTMLElement>()
  let gaugeChart: ReturnType<typeof echarts.init> | null = null
  let dualAxisChart: ReturnType<typeof echarts.init> | null = null
  let inOutChart: ReturnType<typeof echarts.init> | null = null

  function renderGauge() {
    if (!gaugeChartRef.value) return
    if (gaugeChart && gaugeChart.isDisposed()) gaugeChart = null
    if (!gaugeChart) gaugeChart = echarts.init(gaugeChartRef.value)
    const percent = Math.min(scaleData.value.gaugePercent, 1)
    const option = getGaugeConfig(percent, 1)
    gaugeChart.setOption(option)
  }

  function renderDualAxis() {
    if (!dualAxisChartRef.value) return
    if (dualAxisChart && dualAxisChart.isDisposed()) dualAxisChart = null
    if (!dualAxisChart) dualAxisChart = echarts.init(dualAxisChartRef.value)
    const [leftData, rightData] = scaleData.value.dualAxesData
    const dates = leftData.map((d) => d.date)
    const qtyData = leftData.map((d) => d['库存数量(吨)'] ?? 0)
    const amountData = rightData.map((d) => d.库存金额 ?? 0)
    const colors = getColorArray()

    const option: EChartsCoreOption = {
      tooltip: getTooltipConfig(),
      legend: { data: ['库存数量(吨)', '库存金额'], top: 0 },
      grid: getGridConfig({ bottom: 80 }),
      dataZoom: getDataZoomConfig(0),
      xAxis: { type: 'category', data: dates, axisLabel: { rotate: 30 } },
      yAxis: [
        { type: 'value', name: '库存数量(吨)', position: 'left' },
        { type: 'value', name: '库存金额', position: 'right' }
      ],
      series: [
        getLineSeriesConfig({
          name: '库存数量(吨)',
          data: qtyData,
          color: colors[0],
          smooth: true
        }),
        {
          ...getLineSeriesConfig({
            name: '库存金额',
            data: amountData,
            color: colors[1],
            smooth: true
          }),
          yAxisIndex: 1
        }
      ]
    }
    dualAxisChart.setOption(option)
  }

  function renderInOutChart() {
    if (!inOutChartRef.value) return
    if (inOutChart && inOutChart.isDisposed()) inOutChart = null
    if (!inOutChart) inOutChart = echarts.init(inOutChartRef.value)
    const list = scaleData.value.inOutTrendData
    const dates = [...new Set(list.map((d) => d.日期))].sort()
    const inbound = dates.map(
      (d) => list.find((x) => x.日期 === d && x.type === '入库')?.value ?? 0
    )
    const outbound = dates.map(
      (d) => list.find((x) => x.日期 === d && x.type === '出库')?.value ?? 0
    )
    const colors = getColorArray()

    const option: EChartsCoreOption = {
      tooltip: getTooltipConfig(),
      legend: { data: ['入库', '出库'], top: 0 },
      grid: getGridConfig({ bottom: 80 }),
      dataZoom: getDataZoomConfig(0),
      xAxis: { type: 'category', data: dates, axisLabel: { rotate: 30 } },
      yAxis: { type: 'value' },
      series: [
        getLineSeriesConfig({
          name: '入库',
          data: inbound,
          color: colors[0],
          smooth: true
        }),
        getLineSeriesConfig({
          name: '出库',
          data: outbound,
          color: colors[1],
          smooth: true
        })
      ]
    }
    inOutChart.setOption(option)
  }

  onMounted(() => {
    initDateRange()
    loadData()
  })

  onBeforeUnmount(() => {
    gaugeChart?.dispose()
    dualAxisChart?.dispose()
    inOutChart?.dispose()
    gaugeChart = null
    dualAxisChart = null
    inOutChart = null
  })

  watch(
    () => dateRange.value,
    () => loadData(),
    { deep: true }
  )
</script>

<style scoped lang="scss">
  .inventory-scale-page {
    min-height: 100%;
    padding: 20px;
    background-color: var(--el-bg-color-page);
  }

  .date-range-picker {
    width: min(250px, 100%);
  }

  .page-inner {
    max-width: 100%;
  }

  .top-bar {
    margin-bottom: 20px;
  }

  .card-row {
    margin-bottom: 20px;
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .inventory-scale-page {
      padding: 12px;
    }

    .date-range-picker {
      width: 100%;
    }

    .top-bar :deep(.el-space) {
      flex-wrap: wrap;
      width: 100%;
    }

    .top-bar :deep(.el-space__item) {
      width: 100%;
    }

    .top-bar :deep(.el-button) {
      width: 100%;
    }
  }

  // 指标卡片样式 - 参考工作台风格
  .metric-card {
    position: relative;
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 200px;
    padding: 20px;
    transition: all 0.3s ease;

    &:hover {
      box-shadow: 0 8px 24px rgb(0 0 0 / 12%);
      transform: translateY(-4px);
    }

    .metric-header {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      margin-bottom: 12px;

      .metric-info {
        flex: 1;

        .metric-title {
          font-size: 14px;
          font-weight: 500;
          color: var(--el-text-color-secondary);
        }

        .metric-time {
          margin-top: 4px;
          font-size: 12px;
          color: var(--el-text-color-placeholder);
        }
      }

      .metric-icon {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 48px;
        height: 48px;
        color: var(--el-color-primary);
        background: linear-gradient(
          135deg,
          var(--el-color-primary-light-9) 0%,
          var(--el-color-primary-light-8) 100%
        );
        border-radius: 12px;
      }
    }

    .metric-value-wrapper {
      display: flex;
      align-items: baseline;
      margin-bottom: 8px;

      .metric-value {
        font-size: 32px;
        font-weight: 700;
        line-height: 1;
        color: var(--el-text-color-primary);
      }

      .metric-unit {
        margin-left: 6px;
        font-size: 14px;
        color: var(--el-text-color-secondary);
      }
    }

    .mini-chart-wrap {
      height: 60px;
      margin: 12px -20px;
    }

    .metric-footer {
      display: flex;
      gap: 20px;
      padding-top: 12px;
      margin-top: auto;
      border-top: 1px solid var(--el-border-color-lighter);

      .metric-change {
        display: flex;
        gap: 4px;
        align-items: center;
        font-size: 13px;

        .label {
          color: var(--el-text-color-secondary);
        }

        .value {
          font-weight: 600;
        }
      }
    }
  }

  .text-success {
    color: var(--art-success);
  }

  .text-danger {
    color: var(--art-error);
  }

  .chart-row {
    margin-bottom: 20px;

    // 为所有图表卡片添加统一的悬停效果
    .el-card {
      transition: all 0.3s ease;

      &:hover {
        box-shadow: 0 8px 24px rgb(0 0 0 / 12%);
        transform: translateY(-2px);
      }
    }
  }

  // 仪表盘卡片
  .gauge-card {
    transition: all 0.3s ease;

    &:hover {
      box-shadow: 0 8px 24px rgb(0 0 0 / 12%);
      transform: translateY(-2px);
    }

    .gauge-wrap {
      position: relative;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      min-height: 350px;
    }

    .gauge-chart {
      width: 100%;
      height: 200px;
    }

    .gauge-text-wrap {
      margin-top: 16px;
      text-align: center;

      .gauge-label {
        display: block;
        margin-bottom: 8px;
        font-size: 14px;
        color: var(--el-text-color-secondary);
      }

      .gauge-value {
        display: block;
        font-size: 28px;
        font-weight: 700;
        color: var(--el-color-primary);
      }
    }

    .gauge-warning {
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 10px 20px;
      margin-top: 20px;
      font-size: 13px;
      color: var(--el-text-color-secondary);
      background: var(--el-fill-color-light);
      border-radius: 8px;
    }
  }

  .dual-axis-chart {
    width: 100%;
    height: 350px;
  }

  .in-out-chart {
    width: 100%;
    height: 350px;
  }

  .card-header-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    width: 100%;
  }

  .card-title {
    display: flex;
    align-items: center;
    font-size: 16px;
    font-weight: 600;
    color: var(--el-text-color-primary);
  }
</style>

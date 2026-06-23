<template>
  <div
    v-loading="loading"
    class="inventory-location-page art-full-height"
    element-loading-text="加载中..."
    :element-loading-svg="loadingSvg"
    element-loading-svg-view-box="0 0 40 40"
    element-loading-lock
  >
    <div class="page-inner">
      <!-- 顶部：日期、刷新、数量/金额 -->
      <ElRow class="top-bar" :gutter="18" align="middle">
        <ElCol :xs="24" :lg="14">
          <ElSpace wrap>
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
            <ElButton type="primary" size="default" @click="loadData">刷新</ElButton>
          </ElSpace>
        </ElCol>
        <ElCol :xs="24" :lg="10" class="top-bar-actions">
          <ElRadioGroup v-model="dataType" size="default" @change="loadData">
            <ElRadioButton value="weight">数量</ElRadioButton>
            <ElRadioButton value="amount">金额</ElRadioButton>
          </ElRadioGroup>
        </ElCol>
      </ElRow>

      <!-- 库存区位占比 -->
      <ElRow>
        <ElCol :span="24">
          <ElCard shadow="hover" class="chart-card art-card">
            <template #header>
              <ElRow align="middle" :gutter="16">
                <ElCol>
                  <ElSelect
                    v-model="filterCol"
                    size="default"
                    class="chart-filter-select"
                    @change="loadData"
                  >
                    <ElOption label="地区" value="region" />
                    <ElOption label="港口" value="port" />
                    <ElOption label="仓库" value="warehouse" />
                    <ElOption label="产地" value="origin" />
                    <ElOption label="厂号" value="factory_no" />
                    <ElOption label="品类" value="category" />
                    <ElOption label="业务类型" value="type_of_Business" />
                  </ElSelect>
                </ElCol>
              </ElRow>
            </template>
            <div class="card-title">
              <ArtSvgIcon icon="ri:map-pin-line" class="mr-2 text-theme" />
              库存区位占比
            </div>
            <p class="card-desc">数量口径 - 按时间倒序展示</p>
            <div ref="locationChartRef" class="location-chart" />
          </ElCard>
        </ElCol>
      </ElRow>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ElMessage } from '@/utils/element'
  import { fourDotsSpinnerSvg } from '@/assets/svg/loading'
  import { echarts, type EChartsCoreOption } from '@/plugins/echarts'
  import dayjs from 'dayjs'
  import { fetchInventoryLocationData } from '@/api/business/inventory'
  import { useInventoryChart } from '@/hooks'

  defineOptions({ name: 'InventoryLocation' })

  const loadingSvg = fourDotsSpinnerSvg

  const {
    getGridConfig,
    getVerticalDataZoomConfig,
    getTooltipConfig,
    getBarSeriesConfig,
    getColorArray
  } = useInventoryChart()

  const dateRange = ref<[string, string] | null>(null)
  const dataType = ref<'weight' | 'amount'>('weight')
  const filterCol = ref('port')
  const loading = ref(false)
  const locationData = ref<Api.Inventory.LocationData>({ chartData: [] })

  function initDateRange() {
    // 使用过去的日期范围：从180天前到今天
    const end = dayjs().format('YYYY-MM-DD')
    const start = dayjs().subtract(180, 'day').format('YYYY-MM-DD')
    dateRange.value = [start, end]
  }

  async function loadData() {
    if (!dateRange.value || dateRange.value.length !== 2) return
    loading.value = true
    try {
      const res = await fetchInventoryLocationData({
        dateRange: dateRange.value,
        dataType: dataType.value,
        filterCol: filterCol.value
      })
      locationData.value = res
      await nextTick()
      renderChart()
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

  const locationChartRef = ref<HTMLElement>()
  let locationChart: ReturnType<typeof echarts.init> | null = null

  function renderChart() {
    if (!locationChartRef.value) return
    if (locationChart && locationChart.isDisposed()) locationChart = null
    if (!locationChart) locationChart = echarts.init(locationChartRef.value)
    const list = locationData.value.chartData
    // 时间倒序：最新日期在前（y 轴从上到下）
    const dates = [...new Set(list.map((d) => d.date))].sort().reverse()
    const types = [...new Set(list.map((d) => d.type))]

    // 使用统一的颜色数组
    const colors = getColorArray()

    const option: EChartsCoreOption = {
      tooltip: getTooltipConfig(),
      legend: { data: types, top: 0 },
      grid: getGridConfig({ left: 120, bottom: 90 }),
      dataZoom: getVerticalDataZoomConfig(0),
      xAxis: { type: 'value' },
      yAxis: { type: 'category', data: dates, inverse: true },
      series: types.map((type, i) =>
        getBarSeriesConfig({
          name: type,
          data: dates.map((date) => list.find((d) => d.date === date && d.type === type)?.x ?? 0),
          color: colors[i % colors.length],
          stack: 'total'
        })
      )
    }
    locationChart.setOption(option)
  }

  onMounted(() => {
    initDateRange()
    loadData()
  })

  onBeforeUnmount(() => {
    locationChart?.dispose()
    locationChart = null
  })
</script>

<style scoped lang="scss">
  .inventory-location-page {
    background-color: var(--el-bg-color-page);
    min-height: 100%;
  }

  .top-bar {
    margin-bottom: 20px;
  }

  .top-bar-actions {
    display: flex;
    justify-content: flex-end;
  }

  .date-range-picker {
    width: min(100%, 250px);
  }

  .chart-filter-select {
    width: min(100%, 120px);
  }

  @media only screen and (width <= 992px) {
    .top-bar-actions {
      justify-content: flex-start;
    }
  }

  @media only screen and (width <= 768px) {
    .date-range-picker,
    .chart-filter-select {
      width: 100%;
    }
  }

  // 图表卡片样式
  .chart-card {
    transition: all 0.3s ease;

    &:hover {
      transform: translateY(-2px);
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
    }
  }

  .card-title {
    font-weight: 600;
    font-size: 16px;
    margin-bottom: 8px;
    display: flex;
    align-items: center;
    color: var(--el-text-color-primary);
  }

  .card-desc {
    font-size: 13px;
    color: var(--el-text-color-secondary);
    margin-bottom: 16px;
    padding-left: 28px;
  }

  .location-chart {
    width: 100%;
    height: 450px;
  }
</style>

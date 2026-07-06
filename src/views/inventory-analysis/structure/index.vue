<template>
  <div
    v-loading="loading"
    class="inventory-structure-page page-content"
    element-loading-text="加载中..."
    :element-loading-svg="loadingSvg"
    element-loading-svg-view-box="0 0 40 40"
    element-loading-lock
  >
    <div class="page-inner">
      <!-- 顶部：日期、刷新、数量/金额 -->
      <ElRow class="top-bar" :gutter="18">
        <ElCol :xs="24" :md="12">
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
            <ElButton type="primary" size="default" @click="loadData">刷新</ElButton>
          </ElSpace>
        </ElCol>
        <ElCol :xs="24" :md="12" class="top-bar-actions">
          <ElRadioGroup v-model="dataType" size="default" @change="loadData">
            <ElRadioButton value="weight">数量</ElRadioButton>
            <ElRadioButton value="amount">金额</ElRadioButton>
          </ElRadioGroup>
        </ElCol>
      </ElRow>

      <!-- 库存类别占比 + 库存数量TOP10 -->
      <ElRow :gutter="20" class="chart-row">
        <ElCol :xs="24" :lg="12">
          <ElCard shadow="hover" class="chart-card art-card">
            <template #header>
              <ElRow align="middle" :gutter="16">
                <ElCol :xs="24" :sm="10">
                  <ElSelect
                    v-model="pieFilter"
                    size="default"
                    class="compact-select"
                    @change="loadData"
                  >
                    <ElOption label="品类" value="品类" />
                    <ElOption label="产地" value="产地" />
                    <ElOption label="厂号" value="厂号" />
                    <ElOption label="仓库" value="仓库" />
                    <ElOption label="港口" value="港口" />
                    <ElOption label="品名" value="品名" />
                  </ElSelect>
                </ElCol>
                <ElCol :xs="24" :sm="14" class="header-controls">
                  <ElRadioGroup v-model="selectedSeries" size="small" @change="loadData">
                    <ElRadioButton v-for="s in structureData.seriesOptions" :key="s" :value="s">{{
                      s
                    }}</ElRadioButton>
                  </ElRadioGroup>
                </ElCol>
              </ElRow>
            </template>
            <div class="card-title-inner">
              <ArtSvgIcon icon="ri:pie-chart-line" class="mr-2 text-theme" />
              库存类别占比
            </div>
            <ArtRingChart
              :data="pieChartData"
              :height="'320px'"
              :show-legend="true"
              legend-position="right"
            />
          </ElCard>
        </ElCol>
        <ElCol :xs="24" :lg="12">
          <ElCard shadow="hover" class="chart-card art-card">
            <template #header>
              <ElRow justify="end" align="middle">
                <ElSelect
                  v-model="columnFilter"
                  size="default"
                  class="compact-select"
                  @change="loadData"
                >
                  <ElOption label="品类" value="品类" />
                  <ElOption label="产地" value="产地" />
                  <ElOption label="厂号" value="厂号" />
                  <ElOption label="仓库" value="仓库" />
                  <ElOption label="港口" value="港口" />
                  <ElOption label="品名" value="品名" />
                  <ElOption label="客户" value="客户" />
                </ElSelect>
              </ElRow>
            </template>
            <div class="card-title-inner">
              <ArtSvgIcon icon="ri:bar-chart-line" class="mr-2 text-theme" />
              库存数量TOP10
            </div>
            <ArtBarChart
              :data="columnChartValues"
              :x-axis-data="columnChartLabels"
              height="320px"
              :show-axis-line="false"
            />
          </ElCard>
        </ElCol>
      </ElRow>

      <!-- 存货周转天数：总计 -->
      <ElRow class="chart-row">
        <ElCol :xs="24">
          <ElCard shadow="hover" class="art-card">
            <template #header>
              <div class="card-title-inner">
                <ArtSvgIcon icon="ri:refresh-line" class="mr-2 text-theme" />
                存货周转天数：总计
              </div>
            </template>
            <ElRow :gutter="20">
              <ElCol :xs="24" :md="6">
                <div class="turnover-card">
                  <div class="turnover-label">库存周转天数</div>
                  <div class="turnover-value">{{ structureData.turnoverDaysValue }}</div>
                  <div class="turnover-unit">天</div>
                  <ElDivider style="margin: 16px 0; border-color: rgb(255 255 255 / 30%)" />
                  <div class="turnover-ref">行业平均: 52天</div>
                  <div class="turnover-ref">目标: 40天</div>
                  <div class="turnover-ref">去年同期: 48天</div>
                </div>
              </ElCol>
              <ElCol :xs="24" :md="18">
                <div ref="turnoverTotalChartRef" class="area-chart" />
              </ElCol>
            </ElRow>
          </ElCard>
        </ElCol>
      </ElRow>

      <!-- 存货周转天数：细分 -->
      <ElRow class="chart-row">
        <ElCol :xs="24">
          <ElCard shadow="hover" class="art-card">
            <template #header>
              <ElRow align="middle" :gutter="16">
                <ElCol :span="6">
                  <ElSelect
                    v-model="turnoverFilter"
                    size="default"
                    class="compact-select"
                    @change="loadData"
                  >
                    <ElOption label="品类" value="品类" />
                    <ElOption label="业务类型" value="业务类型" />
                    <ElOption label="客户" value="客户" />
                    <ElOption label="区域" value="区域" />
                    <ElOption label="业务经理" value="业务经理" />
                  </ElSelect>
                </ElCol>
              </ElRow>
            </template>
            <div class="card-title-inner">
              <ArtSvgIcon icon="ri:line-chart-line" class="mr-2 text-theme" />
              存货周转天数：细分
            </div>
            <div ref="turnoverDetailChartRef" class="area-chart" />
          </ElCard>
        </ElCol>
      </ElRow>

      <!-- 加权平均库龄 -->
      <ElRow class="chart-row">
        <ElCol :xs="24">
          <ElCard shadow="hover" class="art-card">
            <template #header>
              <ElRow align="middle" :gutter="16">
                <ElCol :span="6">
                  <ElSelect
                    v-model="ageTrendFilter"
                    size="default"
                    style="width: 140px"
                    @change="loadData"
                  >
                    <ElOption label="业务类型" value="业务类型" />
                    <ElOption label="品类" value="品类" />
                  </ElSelect>
                </ElCol>
              </ElRow>
            </template>
            <div class="card-title-inner">
              <ArtSvgIcon icon="ri:time-line" class="mr-2 text-theme" />
              加权平均库龄
            </div>
            <p class="card-desc">加权参数：按吨数加权</p>
            <ElTabs v-model="weightedAgeTab" type="border-card" @tab-change="renderWeightedAge">
              <ElTabPane
                v-for="tab in structureData.weightedAgeTabs"
                :key="tab.key"
                :label="tab.label"
                :name="tab.key"
              />
            </ElTabs>
            <div ref="weightedAgeSingleRef" class="area-chart tab-chart" />
          </ElCard>
        </ElCol>
      </ElRow>

      <!-- 滞销/呆滞存货比率 -->
      <ElRow class="chart-row">
        <ElCol :xs="24">
          <ElCard shadow="hover" class="art-card">
            <template #header>
              <div class="card-title-inner">
                <ArtSvgIcon icon="ri:alert-line" class="mr-2 text-theme" />
                滞销/呆滞存货比率
              </div>
            </template>
            <p class="card-desc">时间范围：近10天</p>
            <div ref="slowMovingChartRef" class="area-chart slow-chart" />
          </ElCard>
        </ElCol>
      </ElRow>
    </div>
  </div>
</template>

<script setup lang="ts">
  import ArtLineChart from '@/components/core/charts/art-line-chart/index.vue'
  import ArtBarChart from '@/components/core/charts/art-bar-chart/index.vue'
  import ArtRingChart from '@/components/core/charts/art-ring-chart/index.vue'
  import { ElMessage } from '@/utils/element'
  import { fourDotsSpinnerSvg } from '@/assets/svg/loading'
  import dayjs from 'dayjs'
  import { fetchInventoryStructureData } from '@/api/business/inventory'
  import { echarts, type EChartsCoreOption } from '@/plugins/echarts'
  import { useInventoryChart } from '@/hooks'

  defineOptions({ name: 'InventoryStructure' })

  const loadingSvg = fourDotsSpinnerSvg

  const {
    getGridConfig,
    getDataZoomConfig,
    getVerticalDataZoomConfig,
    getTooltipConfig,
    getLineSeriesConfig,
    getBarSeriesConfig,
    getColorArray
  } = useInventoryChart()

  type TurnoverPoint = Api.Inventory.StructureData['turnoverTotalData'][number]

  type WeightedAgePoint = Api.Inventory.StructureData['weightedAgeTabs'][number]['data'][number]

  type SlowMovingPoint = Api.Inventory.StructureData['slowMovingData'][number]

  type StructureDataModel = Api.Inventory.StructureData

  const dateRange = ref<[string, string] | null>(null)
  const dataType = ref<'weight' | 'amount'>('weight')
  const pieFilter = ref('品类')
  const columnFilter = ref('客户')
  const selectedSeries = ref('全部')
  const turnoverFilter = ref('品类')
  const ageTrendFilter = ref('业务类型')
  const weightedAgeTab = ref('全部')
  const loading = ref(false)
  const structureData = ref<StructureDataModel>({
    pieData: [],
    pieColorField: 'category',
    columnData: [],
    columnXField: 'customer',
    turnoverTotalData: [],
    turnoverDaysValue: '0',
    turnoverDetailData: [],
    turnoverDetailSeriesField: 'category',
    weightedAgeTabs: [],
    slowMovingData: [],
    seriesOptions: ['全部']
  })

  const pieChartData = computed(() =>
    structureData.value.pieData.map((item) => ({
      name: String(item[structureData.value.pieColorField] ?? item.port ?? item.category ?? ''),
      value: item.actual_net_inventory
    }))
  )
  const columnChartLabels = computed(() =>
    structureData.value.columnData.map((r) => String(r[structureData.value.columnXField] ?? ''))
  )
  const columnChartValues = computed(() =>
    structureData.value.columnData.map((r) => r.inventory_quantity)
  )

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
      const res = await fetchInventoryStructureData({
        dateRange: dateRange.value,
        dataType: dataType.value,
        pieFilter: pieFilter.value,
        columnFilter: columnFilter.value,
        selectedSeries: selectedSeries.value,
        turnoverFilter: turnoverFilter.value,
        ageTrendFilter: ageTrendFilter.value
      })
      structureData.value = res
      weightedAgeTab.value = res.weightedAgeTabs[0]?.key ?? '全部'
      await nextTick()
      renderTurnoverTotal()
      renderTurnoverDetail()
      renderWeightedAge()
      renderSlowMoving()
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

  const turnoverTotalChartRef = ref<HTMLElement>()
  const turnoverDetailChartRef = ref<HTMLElement>()
  const weightedAgeSingleRef = ref<HTMLElement>()
  const slowMovingChartRef = ref<HTMLElement>()
  let turnoverTotalChart: ReturnType<typeof echarts.init> | null = null
  let turnoverDetailChart: ReturnType<typeof echarts.init> | null = null
  let weightedAgeChart: ReturnType<typeof echarts.init> | null = null
  let slowMovingChart: ReturnType<typeof echarts.init> | null = null

  function renderTurnoverTotal() {
    if (!turnoverTotalChartRef.value) return
    if (turnoverTotalChart && turnoverTotalChart.isDisposed()) turnoverTotalChart = null
    if (!turnoverTotalChart) turnoverTotalChart = echarts.init(turnoverTotalChartRef.value)
    const list = structureData.value.turnoverTotalData

    const option: EChartsCoreOption = {
      tooltip: getTooltipConfig(),
      grid: getGridConfig({ bottom: 80 }),
      dataZoom: getDataZoomConfig(0),
      xAxis: { type: 'category', data: list.map((d) => d.operation_date) },
      yAxis: { type: 'value', name: '周转天数' },
      series: [
        getLineSeriesConfig({
          data: list.map((d) => d['库存周转天数_平均库存']),
          smooth: true,
          showArea: true
        })
      ]
    }
    turnoverTotalChart.setOption(option)
  }

  function renderTurnoverDetail() {
    if (!turnoverDetailChartRef.value) return
    if (turnoverDetailChart && turnoverDetailChart.isDisposed()) turnoverDetailChart = null
    if (!turnoverDetailChart) turnoverDetailChart = echarts.init(turnoverDetailChartRef.value)
    const list = structureData.value.turnoverDetailData
    const field = structureData.value.turnoverDetailSeriesField
    const categories = [
      ...new Set(list.map((d) => (d as Record<string, unknown>)[field]).filter(Boolean))
    ] as string[]
    const dates = [...new Set(list.map((d) => d.operation_date))].sort()
    const colors = getColorArray()

    const option: EChartsCoreOption = {
      tooltip: getTooltipConfig(),
      legend: { data: categories, top: 0 },
      grid: getGridConfig({ top: 40, bottom: 80 }),
      dataZoom: getDataZoomConfig(0),
      xAxis: { type: 'category', data: dates },
      yAxis: { type: 'value' },
      series: categories.map((cat, i) =>
        getLineSeriesConfig({
          name: cat,
          data: dates.map(
            (date) =>
              list.find(
                (d) => d.operation_date === date && (d as Record<string, unknown>)[field] === cat
              )?.['库存周转天数_平均库存'] ?? 0
          ),
          color: colors[i % colors.length],
          smooth: true,
          showArea: true
        })
      )
    }
    turnoverDetailChart.setOption(option)
  }

  function renderWeightedAge() {
    const tab = structureData.value.weightedAgeTabs.find((t) => t.key === weightedAgeTab.value)
    if (!weightedAgeSingleRef.value || !tab) return
    if (weightedAgeChart && weightedAgeChart.isDisposed()) weightedAgeChart = null
    if (!weightedAgeChart) weightedAgeChart = echarts.init(weightedAgeSingleRef.value)
    const dates = tab.data.map((d) => d.operation_date)

    const option: EChartsCoreOption = {
      tooltip: getTooltipConfig(),
      grid: getGridConfig({ bottom: 80 }),
      dataZoom: getDataZoomConfig(0),
      xAxis: { type: 'category', data: dates },
      yAxis: { type: 'value', name: '加权平均库龄' },
      series: [
        getLineSeriesConfig({
          data: tab.data.map((d) => d['加权平均库龄']),
          smooth: true,
          showArea: true
        })
      ]
    }
    weightedAgeChart.setOption(option)
  }

  function renderSlowMoving() {
    if (!slowMovingChartRef.value) return
    if (slowMovingChart && slowMovingChart.isDisposed()) slowMovingChart = null
    if (!slowMovingChart) slowMovingChart = echarts.init(slowMovingChartRef.value)
    const list = structureData.value.slowMovingData
    // 时间倒序：最新日期在前（y 轴从上到下）
    const dates = [...new Set(list.map((d) => d.operation_date))].sort().reverse()
    const ageRanges = [...new Set(list.map((d) => d.age_range))]
    const colors = getColorArray()

    const option: EChartsCoreOption = {
      tooltip: getTooltipConfig(),
      legend: { data: ageRanges, top: 0 },
      grid: getGridConfig({ left: 120, top: 40, bottom: 90 }),
      dataZoom: getVerticalDataZoomConfig(0),
      xAxis: { type: 'value' },
      yAxis: { type: 'category', data: dates, inverse: true },
      series: ageRanges.map((age, i) =>
        getBarSeriesConfig({
          name: age,
          data: dates.map(
            (date) => list.find((d) => d.operation_date === date && d.age_range === age)?.value ?? 0
          ),
          color: colors[i % colors.length],
          stack: 'total'
        })
      )
    }
    slowMovingChart.setOption(option)
  }

  watch(weightedAgeTab, () => renderWeightedAge())

  onMounted(() => {
    initDateRange()
    loadData()
  })

  onBeforeUnmount(() => {
    turnoverTotalChart?.dispose()
    turnoverDetailChart?.dispose()
    weightedAgeChart?.dispose()
    slowMovingChart?.dispose()
    turnoverTotalChart = null
    turnoverDetailChart = null
    weightedAgeChart = null
    slowMovingChart = null
  })
</script>

<style scoped lang="scss">
  .inventory-structure-page {
    min-height: 100%;
    padding: 20px;
    background-color: var(--el-bg-color-page);
  }

  .date-range-picker {
    width: min(250px, 100%);
  }

  .compact-select {
    width: min(140px, 100%);
  }

  .top-bar {
    margin-bottom: 20px;
  }

  .chart-row {
    margin-bottom: 20px;
  }

  .top-bar-actions,
  .header-controls {
    display: flex;
    justify-content: flex-end;
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .inventory-structure-page {
      padding: 12px;
    }

    .date-range-picker,
    .compact-select {
      width: 100%;
    }

    .top-bar :deep(.el-space) {
      flex-wrap: wrap;
      width: 100%;
    }

    .top-bar :deep(.el-space__item) {
      width: 100%;
    }

    .top-bar :deep(.el-button),
    .top-bar-actions :deep(.el-radio-group),
    .header-controls :deep(.el-radio-group) {
      width: 100%;
    }

    .top-bar-actions,
    .header-controls {
      justify-content: flex-start;
    }
  }

  // 图表卡片样式
  .chart-card {
    transition: all 0.3s ease;

    &:hover {
      box-shadow: 0 8px 24px rgb(0 0 0 / 12%);
      transform: translateY(-2px);
    }

    .card-title-inner {
      display: flex;
      align-items: center;
      margin-bottom: 16px;
      font-size: 16px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }
  }

  .card-desc {
    margin-bottom: 16px;
    font-size: 13px;
    color: var(--el-text-color-secondary);
  }

  // 周转天数卡片
  .turnover-card {
    display: flex;
    flex-direction: column;
    height: 350px;
    padding: 24px;
    color: var(--text-inverse);
    background: linear-gradient(
      135deg,
      var(--el-color-primary-light-3) 0%,
      var(--el-color-primary) 100%
    );
    border-radius: var(--custom-radius, 12px);
    box-shadow: 0 4px 16px rgb(0 0 0 / 10%);

    .turnover-label {
      font-size: 15px;
      font-weight: 500;
      opacity: 0.95;
    }

    .turnover-value {
      margin: 12px 0;
      font-size: 48px;
      font-weight: 700;
      text-shadow: 0 2px 8px rgb(0 0 0 / 10%);
    }

    .turnover-unit {
      font-size: 16px;
      color: rgb(255 255 255 / 90%);
    }

    .turnover-ref {
      display: flex;
      align-items: center;
      padding: 6px 0;
      font-size: 14px;
      color: rgb(255 255 255 / 95%);

      &::before {
        margin-right: 8px;
        font-size: 18px;
        content: '•';
      }
    }
  }

  .area-chart {
    width: 100%;
    height: 350px;
  }

  .tab-chart {
    height: 300px;
    margin-top: 12px;
  }

  .slow-chart {
    height: 450px;
  }
</style>

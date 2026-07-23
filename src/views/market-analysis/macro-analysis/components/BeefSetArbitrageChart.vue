<template>
  <div class="fd-chart-container">
    <!-- 标题栏 -->
    <div class="chart-header">
      <span class="chart-title">件套套利图 - {{ activeSetName }}</span>
    </div>

    <!-- 顶部件套规格选择 (类似进口数据分析tab) -->
    <div class="caliber-dimension-bar">
      <span class="caliber-dimension-label">件套规格：</span>
      <ElRadioGroup v-model="arbitrage.activeSetId.value" size="small">
        <ElRadioButton
          v-for="config in arbitrage.setConfigs.value"
          :key="config.id"
          :value="config.id"
        >
          {{ config.name }}
        </ElRadioButton>
      </ElRadioGroup>
    </div>

    <!-- 浮动面板 (参照期货折现货模型) -->
    <div class="chart-floating-panel">
      <div class="panel-left">
        <span class="panel-stat panel-stat--latest">
          <i class="panel-dot" />最新价差(合成-成品):
          <strong :class="arbitrage.latestSpread.value >= 0 ? 'text-green' : 'text-red'">
            {{ arbitrage.latestSpread.value > 0 ? '+' : ''
            }}{{ arbitrage.latestSpread.value.toFixed(2) }} 元/公斤
          </strong>
        </span>
        <span class="panel-stat">
          历史分位数:
          <strong class="text-blue"> {{ arbitrage.spreadQuantile.value.toFixed(1) }}% </strong>
        </span>
        <span class="panel-stat">
          平均价差:
          <strong :class="arbitrage.avgSpread.value >= 0 ? 'text-green' : 'text-red'">
            {{ arbitrage.avgSpread.value > 0 ? '+' : ''
            }}{{ arbitrage.avgSpread.value.toFixed(2) }} 元/公斤
          </strong>
        </span>
        <span class="panel-stat">
          平均价差率:
          <strong :class="arbitrage.avgSpreadRate.value >= 0 ? 'text-green' : 'text-red'">
            {{ arbitrage.avgSpreadRate.value > 0 ? '+' : ''
            }}{{ arbitrage.avgSpreadRate.value.toFixed(2) }}%
          </strong>
        </span>
      </div>
      <ElButton
        class="panel-config-btn"
        size="small"
        type="primary"
        @click="configDialogVisible = true"
      >
        <i class="ri:settings-3-line" style="margin-right: 4px" />参数配置
      </ElButton>
    </div>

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

      <div v-if="arbitrage.loading.value" class="kline-stage__center">
        <ElSkeleton :rows="6" animated style="width: 100%" />
      </div>
      <div v-else-if="!arbitrage.chartData.value.length" class="kline-stage__center">
        <span class="kline-stage__hint">暂无匹配数据，请调整筛选条件</span>
      </div>
      <div v-else class="kline-stage__chart-container">
        <div ref="chartRef" class="fd-chart" style="height: 450px" />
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
        v-if="tableData.length"
        :data="tableData"
        size="small"
        border
        stripe
        max-height="500"
      >
        <ElTableColumn prop="date" label="日期" width="120" fixed="left" />
        <ElTableColumn prop="setPrice" label="件套成品价格" min-width="120">
          <template #default="{ row }">
            {{ row.setPrice !== null ? row.setPrice.toFixed(2) : '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="synthPrice" label="散件合成价格" min-width="120">
          <template #default="{ row }">
            {{ row.synthPrice !== null ? row.synthPrice.toFixed(2) : '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="spread" label="价差(合成-成品)" min-width="120">
          <template #default="{ row }">
            <span :class="row.spread >= 0 ? 'text-green' : 'text-red'">
              {{ row.spread !== null ? (row.spread > 0 ? '+' : '') + row.spread.toFixed(2) : '-' }}
            </span>
          </template>
        </ElTableColumn>
      </ElTable>
      <div v-else class="kline-stage__center">
        <span class="kline-stage__hint">暂无匹配数据，请调整筛选条件</span>
      </div>
    </div>

    <!-- 放大弹窗 -->
    <ElDialog
      v-model="showModal"
      :title="`件套套利图 - ${activeSetName}`"
      width="85%"
      top="4vh"
      :close-on-click-modal="true"
      destroy-on-close
    >
      <div ref="modalContainerRef" class="lazy-chart__modal-body" style="height: 60vh" />
      <template #footer>
        <div class="lazy-chart__modal-footer">
          <ElButton
            v-auth="'market-analysis:macro-analysis'"
            size="small"
            @click="downloadModalImage"
          >
            <i class="ri:image-line" style="margin-right: 4px" />下载图片
          </ElButton>
          <ElButton
            v-auth="'market-analysis:macro-analysis'"
            size="small"
            @click="downloadModalCSV"
          >
            <i class="ri:file-excel-2-line" style="margin-right: 4px" />下载数据(CSV)
          </ElButton>
          <ElButton type="primary" size="small" @click="showModal = false">关闭</ElButton>
        </div>
      </template>
    </ElDialog>

    <!-- 配置弹窗 -->
    <ElDialog v-model="configDialogVisible" title="参数配置" width="700px" destroy-on-close>
      <div class="arbitrage-config-dialog">
        <div class="config-section">
          <div class="config-section-title">共用筛选 (数据源/产地)</div>
          <div class="kline-filters">
            <div class="kline-filter-item">
              <span class="kline-filter-label">数据来源</span>
              <ElSelect
                v-model="arbitrage.dataSources.value"
                placeholder="全部"
                size="small"
                multiple
                collapse-tags
                collapse-tags-tooltip
                clearable
                style="width: 160px"
              >
                <ElOption
                  v-for="s in arbitrage.allDataSources.value"
                  :key="s"
                  :label="s"
                  :value="s"
                />
              </ElSelect>
            </div>
            <div class="kline-filter-item">
              <span class="kline-filter-label">产地</span>
              <ElSelect
                v-model="arbitrage.origins.value"
                placeholder="全部"
                size="small"
                multiple
                collapse-tags
                collapse-tags-tooltip
                clearable
                style="width: 160px"
              >
                <ElOption
                  v-for="o in arbitrage.availableOrigins.value"
                  :key="o"
                  :label="o"
                  :value="o"
                />
              </ElSelect>
            </div>
          </div>
        </div>

        <div class="config-section">
          <div class="config-section-title">件套单独筛选 (依据共用筛选结果)</div>
          <div class="kline-filters">
            <div class="kline-filter-item">
              <span class="kline-filter-label">厂号</span>
              <ElSelect
                v-model="arbitrage.setFactoryCodes.value"
                placeholder="全部"
                size="small"
                multiple
                collapse-tags
                collapse-tags-tooltip
                clearable
                style="width: 160px"
              >
                <ElOption
                  v-for="f in arbitrage.availableSetFactoryCodes.value"
                  :key="f"
                  :label="f"
                  :value="f"
                />
              </ElSelect>
            </div>
            <div class="kline-filter-item">
              <span class="kline-filter-label">部位</span>
              <ElSelect
                v-model="arbitrage.setParts.value"
                placeholder="全部"
                size="small"
                multiple
                collapse-tags
                collapse-tags-tooltip
                clearable
                style="width: 160px"
              >
                <ElOption
                  v-for="p in arbitrage.availableSetParts.value"
                  :key="p"
                  :label="p"
                  :value="p"
                />
              </ElSelect>
            </div>
          </div>
        </div>

        <div class="config-section">
          <div
            class="config-section-title"
            style="display: flex; align-items: center; justify-content: space-between"
          >
            <span>件套部位与权重配置</span>
            <ElButton type="primary" link size="small" @click="addSetType">
              <i class="ri:add-line" /> 添加件套类型
            </ElButton>
          </div>
          <ElTabs v-model="editingSetId" closable @tab-remove="removeSetType">
            <ElTabPane
              v-for="config in editingConfigs"
              :key="config.id"
              :label="config.name"
              :name="config.id"
            >
              <div class="config-pane-content">
                <div style="display: flex; gap: 16px; align-items: center; margin-bottom: 16px">
                  <ElInput
                    v-model="config.name"
                    size="small"
                    placeholder="件套名称"
                    style="width: 200px"
                  >
                    <template #prepend>名称</template>
                  </ElInput>
                  <ElSelect
                    v-model="config.matchKeywords"
                    multiple
                    filterable
                    allow-create
                    default-first-option
                    size="small"
                    placeholder="输入匹配关键词并回车"
                    style="flex: 1"
                  >
                    <template #prefix>匹配关键词</template>
                  </ElSelect>
                </div>

                <div class="config-header">
                  <span>部位构成 (权重合计: {{ getWeightSum(config.id) }}%)</span>
                  <ElButton type="primary" link size="small" @click="addPart(config.id)">
                    <i class="ri:add-line" /> 添加部位
                  </ElButton>
                </div>

                <ElTable :data="config.parts" size="small" border>
                  <ElTableColumn label="部位名称">
                    <template #default="{ row }">
                      <ElSelect
                        v-model="row.part"
                        size="small"
                        placeholder="选择或输入部位"
                        filterable
                        allow-create
                        default-first-option
                        style="width: 100%"
                      >
                        <ElOption
                          v-for="p in arbitrage.availableSetParts.value"
                          :key="p"
                          :label="p"
                          :value="p"
                        />
                      </ElSelect>
                    </template>
                  </ElTableColumn>
                  <ElTableColumn label="厂号">
                    <template #default="{ row }">
                      <ElSelect
                        v-model="row.factoryCodes"
                        size="small"
                        multiple
                        collapse-tags
                        collapse-tags-tooltip
                        placeholder="全部"
                        style="width: 100%"
                      >
                        <ElOption
                          v-for="f in getAvailableFactoryCodesForPart(row.part)"
                          :key="f"
                          :label="f"
                          :value="f"
                        />
                      </ElSelect>
                    </template>
                  </ElTableColumn>
                  <ElTableColumn label="权重占比 (%)" width="150">
                    <template #default="{ row }">
                      <ElInputNumber
                        v-model="row.weight"
                        :min="0"
                        :max="100"
                        :step="1"
                        size="small"
                        style="width: 100%"
                      />
                    </template>
                  </ElTableColumn>
                  <ElTableColumn label="操作" width="80" align="center">
                    <template #default="{ $index }">
                      <ElButton
                        type="danger"
                        link
                        size="small"
                        @click="removePart(config.id, $index)"
                      >
                        删除
                      </ElButton>
                    </template>
                  </ElTableColumn>
                </ElTable>

                <div v-if="getWeightSum(config.id) !== 100" class="config-warning">
                  <i class="ri:error-warning-line" /> 权重合计必须为 100%
                </div>
              </div>
            </ElTabPane>
          </ElTabs>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <ElButton @click="configDialogVisible = false">取消</ElButton>
          <ElButton type="primary" @click="saveConfig">保存配置</ElButton>
        </span>
      </template>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  import { ref, watch, onMounted, onBeforeUnmount, computed, nextTick } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { useBeefSetArbitrage, type SetConfig } from '../composables/useBeefSetArbitrage'
  import { normalizePartName } from '../composables/usePartNameMap'
  import { ElMessage, ElMessageBox, type TabPaneName } from '@/utils/element'

  const arbitrage = useBeefSetArbitrage()
  const chartData = computed(() => arbitrage.chartData.value)

  const activeSetName = computed(() => {
    const config = arbitrage.setConfigs.value.find((c) => c.id === arbitrage.activeSetId.value)
    return config ? config.name : ''
  })

  const viewMode = ref<'chart' | 'table'>('chart')
  const tableData = computed(() => {
    // 倒序排列，最新的在前面
    return [...chartData.value].reverse()
  })

  // ---- ECharts ----
  const chartRef = ref<HTMLDivElement | null>(null)
  let chartInstance: echarts.ECharts | null = null

  function initChart() {
    if (!chartRef.value) return
    if (!chartInstance) {
      chartInstance = echarts.init(chartRef.value)
    }
    updateChart()
  }

  function getChartOption() {
    const dates = chartData.value.map((d) => d.date)
    const setPrices = chartData.value.map((d) => d.setPrice)
    const synthPrices = chartData.value.map((d) => d.synthPrice)
    const spreads = chartData.value.map((d) => d.spread)

    return {
      title: {
        text: `件套套利图 - ${activeSetName.value}`,
        left: 'center',
        top: 0,
        textStyle: { fontSize: 16, fontWeight: 'normal', color: '#333' }
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: function (params: any) {
          if (!params || !params.length) return ''
          const dataIndex = params[0].dataIndex
          const dataItem = chartData.value[dataIndex]
          let html = `<div style="margin-bottom:4px;font-weight:bold;">${params[0].axisValue}</div>`

          params.forEach((p: any) => {
            let val = p.value !== null && p.value !== undefined ? Number(p.value).toFixed(2) : '-'
            let suffix = ''
            if (p.seriesName === '件套成品价格' && dataItem.isSetFilled) {
              suffix = ' <span style="color:#e6a23c;font-size:12px">(前向填充)</span>'
            }
            if (p.seriesName === '散件合成价格' && dataItem.isSynthFilled) {
              suffix = ' <span style="color:#e6a23c;font-size:12px">(前向填充)</span>'
            }
            html += `<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;">
              <span>${p.marker} ${p.seriesName}:</span>
              <span><b>${val}</b>${suffix}</span>
            </div>`
          })
          return html
        }
      },
      legend: {
        data: ['件套成品价格', '散件合成价格', '价差(合成-成品)'],
        top: 30,
        left: 'center'
      },
      grid: {
        top: 80,
        left: '3%',
        right: '4%',
        bottom: '15%',
        containLabel: true
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 10, height: 20 },
        { type: 'inside', start: 0, end: 100 }
      ],
      xAxis: {
        type: 'category',
        boundaryGap: true,
        data: dates,
        axisLine: { lineStyle: { color: '#dcdfe6' } }
      },
      yAxis: [
        {
          type: 'value',
          name: '价格(元/公斤)',
          scale: true,
          splitLine: { lineStyle: { type: 'dashed', color: '#ebeef5' } }
        },
        {
          type: 'value',
          name: '价差',
          splitLine: { show: false },
          axisLabel: { formatter: '{value}' }
        }
      ],
      series: [
        {
          name: '价差(合成-成品)',
          type: 'bar',
          yAxisIndex: 1,
          data: spreads,
          barMaxWidth: 20,
          itemStyle: {
            color: (params: any) => (params.value >= 0 ? '#67c23a' : '#f56c6c'),
            opacity: 0.6
          }
        },
        {
          name: '件套成品价格',
          type: 'line',
          data: setPrices,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#3b82f6' },
          itemStyle: { color: '#3b82f6' },
          connectNulls: true
        },
        {
          name: '散件合成价格',
          type: 'line',
          data: synthPrices,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#f59e0b' },
          itemStyle: { color: '#f59e0b' },
          connectNulls: true
        }
      ]
    }
  }

  function updateChart() {
    if (!chartInstance || !chartData.value.length) return
    const option = getChartOption()
    chartInstance.setOption(option, true)
  }

  watch(
    chartData,
    () => {
      if (chartData.value.length > 0) {
        setTimeout(initChart, 100)
      }
    },
    { deep: true }
  )

  const handleResize = () => {
    chartInstance?.resize()
    modalChart?.resize()
  }

  onMounted(() => {
    window.addEventListener('resize', handleResize, { passive: true })
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize)
    if (chartInstance) {
      chartInstance.dispose()
      chartInstance = null
    }
    if (modalChart) {
      modalChart.dispose()
      modalChart = null
    }
  })

  // ---- 放大弹窗 ----
  const showModal = ref(false)
  const modalContainerRef = ref<HTMLDivElement | null>(null)
  let modalChart: echarts.ECharts | null = null

  function openExpandModal() {
    showModal.value = true
    nextTick(() => {
      if (modalContainerRef.value) {
        if (!modalChart) {
          modalChart = echarts.init(modalContainerRef.value)
        }
        const option = getChartOption()
        modalChart.setOption(option, true)
        modalChart.resize()
      }
    })
  }

  function downloadModalImage() {
    if (!modalChart) return
    const url = modalChart.getDataURL({
      type: 'png',
      pixelRatio: 2,
      backgroundColor: '#fff'
    })
    const a = document.createElement('a')
    a.href = url
    a.download = `件套套利图_${activeSetName.value}.png`
    a.click()
  }

  function downloadModalCSV() {
    if (!tableData.value.length) return
    let csv = '日期,件套成品价格,散件合成价格,价差(合成-成品)\n'
    tableData.value.forEach((row) => {
      const setPrice = row.setPrice !== null ? row.setPrice : ''
      const synthPrice = row.synthPrice !== null ? row.synthPrice : ''
      const spread = row.spread !== null ? row.spread : ''
      csv += `${row.date},${setPrice},${synthPrice},${spread}\n`
    })
    const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `件套套利图_${activeSetName.value}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  // ---- 配置弹窗 ----
  const configDialogVisible = ref(false)
  const editingConfigs = ref<SetConfig[]>([])
  const editingSetId = ref('8')

  watch(
    configDialogVisible,
    (val) => {
      if (val) {
        // 深拷贝当前配置用于编辑
        // 避免直接 stringify 响应式对象导致循环引用
        const rawConfigs = arbitrage.setConfigs.value.map((config) => ({
          id: config.id,
          name: config.name,
          matchKeywords: [...config.matchKeywords],
          parts: config.parts.map((p) => ({
            // 展示时归一化，避免历史数据里的原始名
            part: normalizePartName(p.part),
            factoryCodes: [...p.factoryCodes],
            weight: p.weight
          }))
        }))
        editingConfigs.value = rawConfigs
        editingSetId.value = arbitrage.activeSetId.value
      }
    },
    { immediate: true }
  )

  function getAvailableFactoryCodesForPart(part: string) {
    const set = new Set<string>()
    // 使用仅"数据来源+产地"筛选后的记录（不含部位/厂号筛选，避免循环）
    const records = arbitrage.recordsByDataSourceAndOrigin.value || []
    for (const r of records) {
      if (!part || r.part === part) {
        if (r.factoryCode) set.add(r.factoryCode)
      }
    }
    return Array.from(set).sort()
  }

  function getWeightSum(setId: string) {
    const config = editingConfigs.value.find((c) => c.id === setId)
    if (!config) return 0
    const sum = config.parts.reduce((acc, p) => acc + (p.weight || 0), 0)
    return Number(sum.toFixed(2))
  }

  function addPart(setId: string) {
    const config = editingConfigs.value.find((c) => c.id === setId)
    if (config) {
      config.parts.push({ part: '', factoryCodes: [], weight: 0 })
    }
  }

  function removePart(setId: string, index: number) {
    const config = editingConfigs.value.find((c) => c.id === setId)
    if (config) {
      config.parts.splice(index, 1)
    }
  }

  function addSetType() {
    const newId = Date.now().toString()
    editingConfigs.value.push({
      id: newId,
      name: '新建套',
      matchKeywords: [],
      parts: []
    })
    editingSetId.value = newId
  }

  async function removeSetType(targetName: TabPaneName) {
    if (editingConfigs.value.length <= 1) {
      ElMessage.warning('至少保留一个件套类型')
      return
    }

    const config = editingConfigs.value.find((c) => c.id === targetName)
    const name = config ? config.name : '该件套'

    try {
      await ElMessageBox.confirm(`确定要删除【${name}】吗？删除后不可恢复。`, '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })

      const index = editingConfigs.value.findIndex((c) => c.id === targetName)
      if (index !== -1) {
        editingConfigs.value.splice(index, 1)
        if (editingSetId.value === targetName) {
          editingSetId.value = editingConfigs.value[0].id
        }
      }
    } catch (e) {
      // 取消删除
    }
  }

  function saveConfig() {
    // 校验权重
    for (const config of editingConfigs.value) {
      if (getWeightSum(config.id) !== 100) {
        ElMessage.error(`【${config.name}】的权重合计必须为 100%`)
        editingSetId.value = config.id
        return
      }
      // 校验部位名称是否为空
      if (config.parts.some((p) => !p.part.trim())) {
        ElMessage.error(`【${config.name}】存在空的部位名称`)
        editingSetId.value = config.id
        return
      }
    }

    // 避免直接 stringify 响应式对象导致循环引用
    const rawConfigs = editingConfigs.value.map((config) => ({
      id: config.id,
      name: config.name,
      matchKeywords: [...config.matchKeywords],
      parts: config.parts.map((p) => ({
        // 持久化前归一化，保证 localStorage 中的 part 始终是标准名
        part: normalizePartName(p.part),
        factoryCodes: [...p.factoryCodes],
        weight: p.weight
      }))
    }))

    arbitrage.setConfigs.value = rawConfigs

    // 如果当前选中的件套被删除了，重置为第一个
    if (!rawConfigs.find((c) => c.id === arbitrage.activeSetId.value)) {
      arbitrage.activeSetId.value = rawConfigs[0].id
    }

    // 持久化保存配置
    localStorage.setItem('beefSetArbitrageConfigs', JSON.stringify(rawConfigs))

    configDialogVisible.value = false
    ElMessage.success('配置已保存')
  }
</script>

<style scoped lang="scss">
  .fd-chart-container {
    position: relative;
    min-height: 480px;
    padding: 16px;
    background: var(--default-box-color);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 8px;
  }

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

  .caliber-dimension-bar {
    display: flex;
    gap: 10px;
    align-items: center;
    padding: 6px 0;
    margin-bottom: 16px;

    .caliber-dimension-label {
      font-size: 14px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }
  }

  .chart-floating-panel {
    position: absolute;
    top: 16px;
    right: 16px;
    z-index: 10;
    display: flex;
    gap: 10px;
    align-items: center;
    padding: 6px 12px;
    font-size: 13px;
    color: #606266;
    background: rgb(255 255 255 / 95%);
    border: 1px solid #e4e7ed;
    border-radius: 6px;
    box-shadow: var(--shadow-sm);

    .panel-stat {
      margin-right: 12px;

      .text-green {
        color: var(--art-success);
      }

      .text-red {
        color: var(--art-error);
      }
    }

    .text-blue {
      color: #409eff;
    }

    .panel-stat--latest {
      .panel-dot {
        display: inline-block;
        width: 7px;
        height: 7px;
        margin-right: 4px;
        background: #8b5cf6;
        border-radius: 50%;
      }
    }
  }

  .kline-stage {
    position: relative;
    min-height: 450px;

    &__center {
      display: flex;
      align-items: center;
      justify-content: center;
      height: 450px;
    }

    &__hint {
      font-size: 14px;
      color: var(--el-text-color-secondary);
    }

    &__chart-container {
      position: relative;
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
    justify-content: flex-end;
  }

  .arbitrage-config-dialog {
    .config-section {
      margin-bottom: 24px;

      &-title {
        padding-left: 8px;
        margin-bottom: 12px;
        font-size: 14px;
        font-weight: 600;
        color: var(--el-text-color-primary);
        border-left: 3px solid var(--el-color-primary);
      }
    }

    .kline-filters {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
    }

    .kline-filter-item {
      display: flex;
      gap: 8px;
      align-items: center;

      .kline-filter-label {
        font-size: 13px;
        color: var(--el-text-color-regular);
      }
    }

    .config-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 12px;
      font-weight: 500;
    }

    .config-warning {
      display: flex;
      gap: 4px;
      align-items: center;
      margin-top: 12px;
      font-size: 13px;
      color: var(--el-color-danger);
    }

    :deep(.el-tabs__item .is-icon-close) {
      visibility: hidden;
      opacity: 0;
      transition: all 0.2s;
    }

    :deep(.el-tabs__item:hover .is-icon-close),
    :deep(.el-tabs__item.is-active .is-icon-close) {
      visibility: visible;
      opacity: 1;
    }
  }
</style>

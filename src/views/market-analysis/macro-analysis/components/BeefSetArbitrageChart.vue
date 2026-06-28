<template>
  <ChartTableCard class="fd-chart-container" :data="chartData" :columns="tableColumns">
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
    <div class="kline-stage">
      <div v-if="arbitrage.loading.value" class="kline-stage__center">
        <ElSkeleton :rows="6" animated style="width: 100%" />
      </div>
      <div v-else-if="!arbitrage.chartData.value.length" class="kline-stage__center">
        <span class="kline-stage__hint">暂无匹配数据，请调整筛选条件</span>
      </div>
      <div v-else class="kline-stage__chart-container">
        <div ref="chartRef" class="fd-chart" style="height: 450px" />
      </div>
    </div>

    <!-- 配置弹窗 -->
    <ElDialog v-model="configDialogVisible" title="参数配置" width="700px" destroy-on-close>
      <div class="arbitrage-config-dialog">
        <div class="config-section">
          <div class="config-section-title">共用筛选 (数据源/供货类型/产地)</div>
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
              <span class="kline-filter-label">供货类型</span>
              <ElSelect
                v-model="arbitrage.supplyTypes.value"
                placeholder="全部"
                size="small"
                multiple
                collapse-tags
                collapse-tags-tooltip
                clearable
                style="width: 160px"
              >
                <ElOption
                  v-for="s in arbitrage.allSupplyTypes.value"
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
                <ElOption v-for="o in arbitrage.allOrigins.value" :key="o" :label="o" :value="o" />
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
          <div class="config-section-title">件套部位与权重配置</div>
          <ElTabs v-model="editingSetId">
            <ElTabPane
              v-for="config in editingConfigs"
              :key="config.id"
              :label="config.name"
              :name="config.id"
            >
              <div class="config-pane-content">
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
                          v-for="p in arbitrage.allParts.value"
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
  </ChartTableCard>
</template>

<script setup lang="ts">
  import { ref, watch, onMounted, onBeforeUnmount, computed } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { useBeefSetArbitrage, type SetConfig } from '../composables/useBeefSetArbitrage'
  import { ElMessage } from '@/utils/element'
  import ChartTableCard from './ChartTableCard.vue'

  const arbitrage = useBeefSetArbitrage()
  const chartData = computed(() => arbitrage.chartData.value)

  const activeConfigName = computed(() => {
    const config = arbitrage.setConfigs.value.find((c) => c.id === arbitrage.activeSetId.value)
    return config ? config.name : '件套'
  })

  // ---- 表格列配置 ----
  const tableColumns = computed(() => [
    { prop: 'date', label: '日期', minWidth: 120 },
    { prop: 'setPrice', label: `${activeConfigName.value}成品价格(元/公斤)`, minWidth: 150 },
    { prop: 'synthPrice', label: '散件合成价格(元/公斤)', minWidth: 150 },
    { prop: 'spread', label: '价差(合成-成品)', minWidth: 150 }
  ])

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

  function updateChart() {
    if (!chartInstance || !chartData.value.length) return

    const dates = chartData.value.map((d) => d.date)
    const setPrices = chartData.value.map((d) => d.setPrice)
    const synthPrices = chartData.value.map((d) => d.synthPrice)
    const spreads = chartData.value.map((d) => d.spread)

    const option = {
      title: {
        text: `${activeConfigName.value}套利模型对比`,
        left: 'center',
        top: 0,
        textStyle: {
          fontSize: 16,
          fontWeight: 'normal'
        }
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
            if (p.seriesName === `${activeConfigName.value}成品价格` && dataItem.isSetFilled) {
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
        data: [`${activeConfigName.value}成品价格`, '散件合成价格', '价差(合成-成品)'],
        top: 30,
        left: 20
      },
      toolbox: {
        feature: {
          dataView: { show: true, readOnly: false, title: '数据视图' },
          saveAsImage: { show: true, title: '保存为图片' }
        },
        right: 20
      },
      grid: {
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
          name: `${activeConfigName.value}成品价格`,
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
  })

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
            part: p.part,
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
    // 确保 sharedFilteredRecords.value 是可迭代的
    const records = arbitrage.sharedFilteredRecords.value || []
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
        part: p.part,
        factoryCodes: [...p.factoryCodes],
        weight: p.weight
      }))
    }))

    arbitrage.setConfigs.value = rawConfigs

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
    background: #fff;
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 8px;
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
    box-shadow: 0 2px 8px rgb(0 0 0 / 8%);

    .panel-stat {
      margin-right: 12px;

      .text-green {
        color: #67c23a;
      }

      .text-red {
        color: #f56c6c;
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
  }
</style>

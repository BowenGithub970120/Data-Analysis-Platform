<template>
  <div class="beef-import-tab">
    <!-- 顶部操作栏（移到最上方） -->
    <div class="beef-import-toolbar">
      <span class="beef-import-toolbar-title">牛肉进口数据分析</span>
      <ElDropdown trigger="click" @command="handleExport">
        <ElButton type="primary" size="small" :disabled="!charts.exportReady.value">
          <i class="ri:download-line" style="margin-right: 4px" />导出<ElIcon class="el-icon--right"
            ><ArrowDown
          /></ElIcon>
        </ElButton>
        <template #dropdown>
          <ElDropdownMenu>
            <ElDropdownItem command="image"
              ><i class="ri:image-line" style="margin-right: 6px" />导出图片</ElDropdownItem
            >
            <ElDropdownItem command="pdf"
              ><i class="ri:file-pdf-2-line" style="margin-right: 6px" />导出PDF</ElDropdownItem
            >
          </ElDropdownMenu>
        </template>
      </ElDropdown>
    </div>

    <!-- 期货折价现货模型 -->
    <div v-loading="fdStore.loading" class="fd-section">
      <FuturesDiscountChart ref="fdChartRef" />
      <SettingsPanel
        :visible="fdStore.settingsPanelVisible"
        @update:visible="(val: boolean) => (fdStore.settingsPanelVisible = val)"
      />
    </div>

    <!-- 加载状态 -->
    <div v-if="charts.loading.value && !charts.exportReady.value" class="beef-import-loading-area">
      <ElSkeleton :rows="4" animated />
      <ElSkeleton :rows="4" animated style="margin-top: 20px" />
    </div>

    <!-- 错误状态 -->
    <ElAlert
      v-if="charts.error.value"
      :title="'数据加载失败: ' + charts.error.value"
      type="error"
      show-icon
      :closable="false"
      class="beef-import-error"
    />

    <!-- 图表区域：两两一行 -->
    <div v-if="charts.exportReady.value" class="chart-grid">
      <!-- 商务部：分到港数量走势 -->
      <div class="chart-card">
        <div class="caliber-dimension-bar">
          <span class="caliber-dimension-label">口径：</span>
          <ElRadioGroup
            :model-value="charts.arrivalCaliber.value"
            size="small"
            @update:model-value="charts.arrivalCaliber.value = $event"
          >
            <ElRadioButton v-for="c in charts.ARRIVAL_CALIBERS" :key="c" :value="c">
              {{ charts.CALIBER_LABELS[c] || c }}
            </ElRadioButton>
          </ElRadioGroup>
        </div>
        <ChartTableCard
          :ref="setChartRef"
          :key="'arrival-' + charts.arrivalCaliber.value"
          :option="charts.mofcomArrivalOption.value"
          :height="380"
        />
      </div>

      <!-- 商务部：装船数量走势 -->
      <div class="chart-card">
        <div class="caliber-dimension-bar">
          <span class="caliber-dimension-label">口径：</span>
          <ElRadioGroup
            :model-value="charts.shipmentCaliber.value"
            size="small"
            @update:model-value="charts.shipmentCaliber.value = $event"
          >
            <ElRadioButton v-for="c in charts.SHIPMENT_CALIBERS" :key="c" :value="c">
              {{ charts.CALIBER_LABELS[c] || c }}
            </ElRadioButton>
          </ElRadioGroup>
        </div>
        <ChartTableCard
          :ref="setChartRef"
          :key="'shipment-' + charts.shipmentCaliber.value"
          :option="charts.mofcomShipmentOption.value"
          :height="380"
        />
      </div>

      <!-- 商务部：到港数量多口径对比 -->
      <div class="chart-card">
        <div class="caliber-dimension-bar">
          <span class="caliber-dimension-label">地区：</span>
          <ElSelect
            :model-value="charts.multiArrivalRegion.value"
            size="small"
            style="width: 160px"
            @update:model-value="charts.multiArrivalRegion.value = $event"
          >
            <ElOption
              v-for="r in charts.arrivalMultiRegions.value"
              :key="r"
              :label="r"
              :value="r"
            />
          </ElSelect>
        </div>
        <ChartTableCard
          :ref="setChartRef"
          :key="'arrival-multi-' + charts.multiArrivalRegion.value"
          :option="charts.mofcomArrivalMultiOption.value"
          :height="380"
        />
      </div>

      <!-- 商务部：装船数量多口径对比 -->
      <div class="chart-card">
        <div class="caliber-dimension-bar">
          <span class="caliber-dimension-label">地区：</span>
          <ElSelect
            :model-value="charts.multiShipmentRegion.value"
            size="small"
            style="width: 160px"
            @update:model-value="charts.multiShipmentRegion.value = $event"
          >
            <ElOption
              v-for="r in charts.shipmentMultiRegions.value"
              :key="r"
              :label="r"
              :value="r"
            />
          </ElSelect>
        </div>
        <ChartTableCard
          :ref="setChartRef"
          :key="'shipment-multi-' + charts.multiShipmentRegion.value"
          :option="charts.mofcomShipmentMultiOption.value"
          :height="380"
        />
      </div>

      <!-- 汇易网双轴图 -->
      <div class="chart-card chart-card--wide">
        <div class="huiyi-dimension-bar">
          <span class="huiyi-dimension-label">地区范围：</span>
          <ElRadioGroup
            :model-value="charts.huiyiDimension.value"
            size="small"
            @update:model-value="charts.switchHuiyiDimension($event as 'province' | 'country')"
          >
            <ElRadioButton value="province">按省份</ElRadioButton>
            <ElRadioButton value="country">按产地</ElRadioButton>
          </ElRadioGroup>
          <span class="huiyi-dimension-sep" />
          <span class="huiyi-dimension-label">明细模式：</span>
          <ElRadioGroup
            :model-value="charts.huiyiShowAll.value ? 'all' : 'top'"
            size="small"
            @update:model-value="charts.huiyiShowAll.value = $event === 'all'"
          >
            <ElRadioButton value="top">Top {{ charts.huiyiTopN.value }} + 其他</ElRadioButton>
            <ElRadioButton value="all">完整明细</ElRadioButton>
          </ElRadioGroup>
        </div>
        <ChartTableCard
          :ref="setChartRef"
          :key="charts.huiyiDimension.value + '-' + (charts.huiyiShowAll.value ? 'all' : 'top')"
          :option="charts.huiyiDualAxisOption.value"
          :expandable-key="charts.huiyiShowAll.value ? '' : '其他'"
          :breakdown-provider="
            charts.huiyiShowAll.value ? undefined : charts.getHuiyiOtherBreakdown
          "
          :height="380"
        />
      </div>

      <!-- 海关总署 4 段区块：第一级 tab 互斥切换 -->
      <div class="chart-card chart-card--wide customs-block">
        <div class="customs-tabs-bar">
          <ElRadioGroup
            :model-value="customsTab"
            size="small"
            @update:model-value="customsTab = $event"
          >
            <ElRadioButton value="total">全品类总量指标（8位HS编码）</ElRadioButton>
            <ElRadioButton value="tradeMode">分贸易方式进口数量（8位HS编码）</ElRadioButton>
            <ElRadioButton value="category"
              >牛及细分牛肉大类月度进口金额（4/6位HS编码）</ElRadioButton
            >
            <ElRadioButton value="province">分省份进口明细</ElRadioButton>
          </ElRadioGroup>
        </div>

        <!-- ① 全品类总量指标：单选 metric（series = 5 个 8 位产品） -->
        <div v-if="customsTab === 'total'" class="customs-single">
          <div class="customs-filter-bar customs-filter-bar--inline">
            <span class="filter-label">指标：</span>
            <ElRadioGroup
              :model-value="charts.customsTotalMetric.value"
              size="small"
              @update:model-value="charts.customsTotalMetric.value = $event"
            >
              <ElRadioButton v-for="m in charts.CUSTOMS_TOTAL_METRICS" :key="m" :value="m">
                {{ m }}
              </ElRadioButton>
            </ElRadioGroup>
            <span class="filter-meta">（其他叶节点：5 个 8 位 HS 产品 作为系列名）</span>
          </div>
          <ChartTableCard
            :ref="setChartRef"
            :key="'customs-total-' + charts.customsTotalMetric.value"
            :option="charts.customsTotalOption.value"
            :height="420"
          />
        </div>

        <!-- 2) 分贸易方式：单选 product（series = 5 个 trade_mode） -->
        <div v-else-if="customsTab === 'tradeMode'" class="customs-single">
          <div class="customs-filter-bar customs-filter-bar--inline">
            <span class="filter-label">8 位 HS 产品：</span>
            <ElRadioGroup
              :model-value="charts.customsTradeModeProduct.value"
              size="small"
              @update:model-value="charts.customsTradeModeProduct.value = $event"
            >
              <ElRadioButton value="合计">合计</ElRadioButton>
              <ElRadioButton v-for="p in hs8Products" :key="p" :value="p">
                {{ p.split('（')[0] }}
              </ElRadioButton>
            </ElRadioGroup>
          </div>
          <ChartTableCard
            :ref="setChartRef"
            :key="'customs-trade-mode-' + charts.customsTradeModeProduct.value"
            :option="charts.customsTradeModeOption.value"
            :height="420"
          />
        </div>

        <!-- 3) 牛及细分牛肉大类：无筛选（series = 4 个 4/6 位大类） -->
        <div v-else-if="customsTab === 'category'" class="customs-single">
          <div class="customs-filter-bar customs-filter-bar--static">
            <span class="filter-meta">
              指标固定为「进口金额」｜无筛选条件｜其他叶节点：4 个 4/6 位 HS 大类 作为系列名
            </span>
          </div>
          <ChartTableCard
            :ref="setChartRef"
            :key="'customs-category'"
            :option="charts.customsCategoryOption.value"
            :height="420"
          />
        </div>

        <!-- 4) 分省份：product 2 选 1 + metric 单选（series = 17 省份） -->
        <div v-else-if="customsTab === 'province'" class="customs-single">
          <div class="customs-filter-bar customs-filter-bar--double">
            <div class="filter-group">
              <span class="filter-label">8 位 HS 产品：</span>
              <ElRadioGroup
                :model-value="charts.customsProvinceProduct.value"
                size="small"
                @update:model-value="charts.customsProvinceProduct.value = $event"
              >
                <ElRadioButton value="合计">合计</ElRadioButton>
                <ElRadioButton
                  v-for="o in charts.PROVINCE_PRODUCT_OPTIONS"
                  :key="o.value"
                  :value="o.value"
                >
                  {{ o.label }}
                </ElRadioButton>
              </ElRadioGroup>
            </div>
            <div class="filter-group">
              <span class="filter-label">指标：</span>
              <ElRadioGroup
                :model-value="charts.customsProvinceMetric.value"
                size="small"
                @update:model-value="charts.customsProvinceMetric.value = $event"
              >
                <ElRadioButton v-for="m in provinceAllowedMetrics" :key="m" :value="m">
                  {{ m }}
                </ElRadioButton>
              </ElRadioGroup>
            </div>
          </div>
          <div class="filter-meta-tip"> （其他叶节点：17 个省份 作为系列名） </div>
          <ChartTableCard
            :ref="setChartRef"
            :key="
              'customs-province-' +
              charts.customsProvinceProduct.value +
              '-' +
              charts.customsProvinceMetric.value
            "
            :option="charts.customsProvinceOption.value"
            :height="420"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck
  defineOptions({ name: 'BeefImportTab' })

  import { ref, nextTick, onMounted, watch } from 'vue'
  import { useFuturesDiscountStore } from '@/store/modules/futures-discount/main'
  import {
    useBeefImportCharts,
    CUSTOMS_HS8_PRODUCTS,
    CUSTOMS_HS46_CATEGORIES,
    CUSTOMS_TRADE_MODES,
    CUSTOMS_PROVINCES
  } from '../composables/useBeefImportCharts'
  import { useFuturesDiscount } from '../futures-discount/composables/useFuturesDiscount'
  import ChartTableCard from './ChartTableCard.vue'
  import FuturesDiscountChart from '../futures-discount/components/FuturesDiscountChart.vue'
  import SettingsPanel from '../futures-discount/components/SettingsPanel.vue'
  import { ElMessage } from '@/utils/element'
  import { ArrowDown } from '@element-plus/icons-vue'
  import dayjs from 'dayjs'
  import html2canvas from 'html2canvas'

  const fdStore = useFuturesDiscountStore()
  const charts = useBeefImportCharts()
  const { handleCalculate } = useFuturesDiscount()

  /** 海关总署 4 段互斥 tab：全品类总量 / 分贸易方式 / 大类进口金额 / 分省份 */
  const customsTab = ref<'total' | 'tradeMode' | 'category' | 'province'>('total')

  // 暴露 4 组海关总署筛选可选项给模板（composable 内部也引用了同名常量，这里再暴露一次方便模板多选）
  const hs8Products = CUSTOMS_HS8_PRODUCTS
  const hs46Categories = CUSTOMS_HS46_CATEGORIES
  const tradeModes = CUSTOMS_TRADE_MODES
  const provinces = CUSTOMS_PROVINCES

  // 监听 4 组 customs 筛选 ref 变化，自动重拉 customs 数据
  watch(
    [
      charts.customsTotalMetric,
      charts.customsTradeModeProduct,
      charts.customsCategoryProducts,
      charts.customsProvinceProduct,
      charts.customsProvinceMetric
    ],
    () => {
      charts.refetchCustoms()
    }
  )

  // 当前选中的分省份产品对应的可允许 metric 列表
  const provinceAllowedMetrics = computed(() => {
    if (charts.customsProvinceProduct.value === '合计') return ['进口数量', '进口金额']
    const option = charts.PROVINCE_PRODUCT_OPTIONS.find(
      (o) => o.value === charts.customsProvinceProduct.value
    )
    return option?.metrics || []
  })

  // 页面加载时：若 store 已有持久化的完整筛选条件，自动触发计算
  onMounted(() => {
    if (fdStore.futuresOrigin && fdStore.futuresPart && fdStore.spotOrigin && fdStore.spotPart) {
      handleCalculate()
    }
  })

  // ---- 导出命令 ----

  function handleExport(command: string) {
    if (command === 'image') return exportAllChartsImage()
    if (command === 'pdf') return exportAllChartsPdf()
  }

  // ---- 导出 ----

  const exportingImage = ref(false)
  const exportingPdf = ref(false)
  // 修正：Vue 3.5+ 不再自动把同名 ref 多元素聚合为数组，改用函数式 ref 显式收集
  const chartRefs = ref<(InstanceType<typeof ChartTableCard> | null)[]>([])
  const fdChartRef = ref<{ getDataURL: () => Promise<string | null> } | null>(null)

  /**
   * 函数式 ref：每个 ChartTableCard 挂载时 push 进 chartRefs，卸载时清除
   * 必须在 mount/unmount 时配对调用，避免多次渲染导致重复 push
   */
  function setChartRef(el: InstanceType<typeof ChartTableCard> | null) {
    if (el) {
      if (!chartRefs.value.includes(el)) chartRefs.value.push(el)
    } else {
      // Vue 在卸载时传 null，无法定位具体是哪个 — 直接过滤掉 null 即可
      chartRefs.value = chartRefs.value.filter(Boolean)
    }
  }

  // ==================== html2canvas 整页截取 ====================

  async function captureTabAsCanvas(containerEl: HTMLElement): Promise<HTMLCanvasElement | null> {
    const ignored = containerEl.querySelectorAll('[data-export-ignore]')
    ignored.forEach((el) => ((el as HTMLElement).style.display = 'none'))

    try {
      const canvas = await html2canvas(containerEl, {
        scale: 2,
        useCORS: true,
        backgroundColor: '#ffffff',
        logging: false
      })
      return canvas
    } finally {
      ignored.forEach((el) => ((el as HTMLElement).style.display = ''))
    }
  }

  async function exportAllChartsImage() {
    exportingImage.value = true
    try {
      const el = document.querySelector('.beef-import-tab') as HTMLElement
      if (!el) {
        ElMessage.warning('未找到导出区域')
        return
      }
      const canvas = await captureTabAsCanvas(el)
      if (!canvas) {
        ElMessage.warning('暂无图表数据可导出')
        return
      }
      const link = document.createElement('a')
      link.download = `牛肉进口数据分析_${dayjs().format('YYYYMMDD_HHmmss')}.png`
      link.href = canvas.toDataURL('image/png')
      link.click()
      ElMessage.success('图片导出成功')
    } catch (e: unknown) {
      ElMessage.error(`图片导出失败: ${(e as Error)?.message || ''}`)
    } finally {
      exportingImage.value = false
    }
  }

  async function exportAllChartsPdf() {
    exportingPdf.value = true
    try {
      const el = document.querySelector('.beef-import-tab') as HTMLElement
      if (!el) {
        ElMessage.warning('未找到导出区域')
        return
      }
      const canvas = await captureTabAsCanvas(el)
      if (!canvas) {
        ElMessage.warning('暂无图表数据可导出')
        return
      }

      const { jsPDF } = await import('jspdf')
      const imgData = canvas.toDataURL('image/jpeg', 0.92)

      // A4 横向
      const pdfWidth = 297
      const pdfHeight = 210
      const margin = 5
      const imgRatio = canvas.height / canvas.width
      const usableWidth = pdfWidth - margin * 2
      const imgHeightInPdf = usableWidth * imgRatio

      const doc = new jsPDF('landscape', 'mm', 'a4')
      let remainingHeight = imgHeightInPdf
      let srcY = 0
      let page = 0

      while (remainingHeight > 0) {
        if (page > 0) doc.addPage()
        const pageContentHeight = pdfHeight - margin * 2
        const sliceHeight = Math.min(remainingHeight, pageContentHeight)
        const srcH = (sliceHeight / imgHeightInPdf) * canvas.height

        // 创建切片canvas
        const sliceCanvas = document.createElement('canvas')
        sliceCanvas.width = canvas.width
        sliceCanvas.height = Math.ceil(srcH)
        const ctx = sliceCanvas.getContext('2d')!
        ctx.drawImage(canvas, 0, srcY, canvas.width, srcH, 0, 0, canvas.width, srcH)

        doc.addImage(
          sliceCanvas.toDataURL('image/jpeg', 0.92),
          'JPEG',
          margin,
          margin,
          usableWidth,
          sliceHeight
        )
        srcY += srcH
        remainingHeight -= sliceHeight
        page++
      }

      doc.save(`牛肉进口数据分析_${dayjs().format('YYYYMMDD_HHmmss')}.pdf`)
      ElMessage.success('PDF导出成功')
    } catch (e: unknown) {
      ElMessage.error(`PDF导出失败: ${(e as Error)?.message || ''}`)
    } finally {
      exportingPdf.value = false
    }
  }
</script>

<style scoped lang="scss">
  .beef-import-tab {
    padding: 0;

    .fd-section {
      margin-bottom: 16px;
    }

    .beef-import-toolbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 12px 16px;
      margin-bottom: 16px;
      background: var(--el-bg-color, #fff);
      border: 1px solid var(--el-border-color-lighter, var(--art-gray-300));
      border-radius: 10px;

      &-title {
        font-size: 16px;
        font-weight: 600;
        color: var(--el-text-color-primary, var(--art-gray-900));
      }
    }

    .beef-import-loading-area {
      padding: 24px;
      margin-bottom: 16px;
      background: var(--el-bg-color, #fff);
      border: 1px solid var(--el-border-color-lighter, var(--art-gray-300));
      border-radius: 14px;
    }

    .beef-import-error {
      margin-bottom: 16px;
    }

    // 两列网格布局
    .chart-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;

      @media (width <= 1024px) {
        grid-template-columns: 1fr;
      }
    }

    .chart-card {
      padding: 16px;
      background: var(--el-bg-color, #fff);
      border: 1px solid var(--el-border-color-lighter, var(--art-gray-300));
      border-radius: 14px;

      // 汇易网双轴图 / 多口径对比图占整行
      &--wide {
        grid-column: 1 / -1;
      }
    }

    // 口径选择器（复用汇易网维度选择器样式）
    .caliber-dimension-bar {
      display: flex;
      gap: 10px;
      align-items: center;
      padding: 6px 0;
      margin-bottom: 8px;

      .caliber-dimension-label {
        font-size: 13px;
        font-weight: 500;
        color: var(--el-text-color-regular, var(--art-gray-700));
      }
    }

    .huiyi-dimension-bar {
      display: flex;
      gap: 10px;
      align-items: center;
      flex-wrap: wrap;
      padding: 6px 0;
      margin-bottom: 8px;

      .huiyi-dimension-label {
        font-size: 13px;
        font-weight: 500;
        color: var(--el-text-color-regular, var(--art-gray-700));
      }

      .huiyi-dimension-sep {
        display: inline-block;
        width: 1px;
        height: 18px;
        margin: 0 4px;
        background: var(--el-border-color-lighter, var(--art-gray-300));
      }
    }

    // 海关总署 4 段互斥 tab 区块
    .customs-block {
      .customs-tabs-bar {
        display: flex;
        gap: 12px;
        align-items: center;
        flex-wrap: wrap;
        padding: 6px 0 12px;

        .customs-tabs-title {
          font-size: 14px;
          font-weight: 600;
          color: var(--el-text-color-primary, var(--art-gray-900));
        }
      }

      .customs-subgrid-wrap {
        .customs-subgrid {
          margin-top: 8px;
        }
      }

      .customs-filter-bar {
        display: flex;
        gap: 10px;
        align-items: center;
        flex-wrap: wrap;
        padding: 8px 12px;
        background: var(--el-bg-color-page, #fafbfc);
        border: 1px solid var(--el-border-color-lighter, var(--art-gray-300));
        border-radius: 6px;

        .filter-label {
          font-size: 13px;
          font-weight: 500;
          color: var(--el-text-color-regular, var(--art-gray-700));
          white-space: nowrap;
        }

        .filter-label--sep {
          margin-left: 8px;
        }
      }

      .customs-filter-bar--inline {
        margin-bottom: 10px;
      }

      .customs-filter-bar--static {
        justify-content: center;

        .filter-meta {
          font-size: 13px;
          color: var(--el-text-color-regular, var(--art-gray-700));
        }
      }

      .filter-meta {
        margin-left: 8px;
        font-size: 12px;
        font-style: italic;
        color: var(--el-text-color-secondary, var(--art-gray-600));
      }

      .filter-meta-tip {
        margin: 6px 0 4px;
        font-size: 12px;
        font-style: italic;
        color: var(--el-text-color-secondary, var(--art-gray-600));
        text-align: center;
      }

      .customs-filter-bar--double {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 12px;

        .filter-group {
          display: flex;
          align-items: center;
          gap: 8px;
        }

        @media (width <= 1024px) {
          grid-template-columns: 1fr;
        }
      }

      .customs-subgrid {
        display: grid;
        grid-template-columns: 1fr 1fr 1fr;
        gap: 12px;

        @media (width <= 1280px) {
          grid-template-columns: 1fr 1fr;
        }

        @media (width <= 768px) {
          grid-template-columns: 1fr;
        }

        .subgrid-card {
          padding: 8px;
          background: var(--el-bg-color-page, #fafbfc);
          border: 1px solid var(--el-border-color-lighter, var(--art-gray-300));
          border-radius: 8px;

          .subgrid-card-title {
            margin-bottom: 4px;
            font-size: 13px;
            font-weight: 600;
            color: var(--el-text-color-regular, var(--art-gray-700));
          }
        }
      }

      .customs-single {
        padding: 8px 0;
      }
    }
  }
</style>

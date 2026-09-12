/**
 * useBalanceSheetModal
 * =====================
 * Composable: 供需平衡表 Sparkline 点击 → Modal 大图逻辑。
 *
 * 从 BalanceSheetSection 中提取 ECharts Modal 相关状态与方法：
 *   - modalVisible / modalTitle / modalData 状态
 *   - openSparklineModal / initModalChart / closeModal 方法
 *   - chartInstance 管理（init / dispose）
 */
import { ref, type Ref } from 'vue'
import type { PricePoint } from '@/types/cattle-global'
import { echarts } from '@/plugins/echarts'
import {
  buildBalanceSheetModalOption,
  downloadBalanceSheetModalPNG,
  downloadBalanceSheetModalCSV
} from '@/views/market-analysis/cattle-global/composables/balance-sheet-modal-chart'

export function useBalanceSheetModal(title: () => string, years: Ref<number[]>) {
  // ── 状态 ──

  const modalVisible = ref(false)
  const modalTitle = ref('')
  const modalUnit = ref('千吨')
  const modalData = ref<PricePoint[]>([])
  const chartRef = ref<HTMLDivElement | null>(null)
  let chartInstance: echarts.ECharts | null = null

  // ── 方法 ──

  /**
   * 打开 Sparkline Modal：构建 PricePoint[] 格式数据
   * @param label  指标名（如「产量」）
   * @param data   数值数组（全部年份）
   * @param isPercent 是否百分比指标
   */
  function openSparklineModal(label: string, data: number[], isPercent: boolean) {
    if (data.length === 0) return

    modalTitle.value = `${title()} ${label}`
    modalUnit.value = isPercent ? '%' : '千吨'

    modalData.value = data.map((v, i) => ({
      date: String(years.value[i] ?? ''),
      value: v
    }))

    modalVisible.value = true
  }

  /**
   * 初始化 Modal 中的 ECharts 实例
   * 由 el-dialog 的 @opened 事件触发（确保 DOM 已渲染）
   */
  function initModalChart() {
    if (!chartRef.value) return

    if (chartInstance) {
      chartInstance.dispose()
    }

    chartInstance = echarts.init(chartRef.value)
    const option = buildBalanceSheetModalOption(modalData.value, modalTitle.value, modalUnit.value)
    chartInstance.setOption(option)
  }

  /**
   * 导出 Modal 当前图表为 PNG（四件套：导出 PNG）
   */
  function downloadModalImage() {
    downloadBalanceSheetModalPNG(chartInstance, modalTitle.value)
  }

  /**
   * 导出 Modal 数据为 CSV（四件套：导出 CSV）
   */
  function downloadModalCSV() {
    downloadBalanceSheetModalCSV(modalData.value, modalTitle.value)
  }

  /**
   * 关闭 Modal 并销毁 ECharts 实例
   */
  function closeModal() {
    modalVisible.value = false
    if (chartInstance) {
      chartInstance.dispose()
      chartInstance = null
    }
  }

  return {
    // 状态
    modalVisible,
    modalTitle,
    modalUnit,
    modalData,
    chartRef,
    // 方法
    openSparklineModal,
    initModalChart,
    closeModal,
    downloadModalImage,
    downloadModalCSV
  }
}

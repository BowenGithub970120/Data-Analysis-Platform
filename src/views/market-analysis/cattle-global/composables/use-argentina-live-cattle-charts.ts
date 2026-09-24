/**
 * useArgentinaLiveCattleCharts — 阿根廷活牛图表 option 计算
 *
 * 从 ArgentinaLiveCattleSection.vue 提取所有 7 张图表的 ECharts option 计算逻辑。
 *
 * 实现按图表族拆分到 ./argentina-charts/* 子模块，本文件只做聚合：
 * - series-selection   ：系列勾选 / 视图模式状态
 * - ipcva-price-charts ：IPCVA / MAGyP 价格类图表
 * - mag-flow-charts    ：MAG 流量与结构类图表
 * - mag-ruca-charts    ：MAG RUCA 各品类日均价（大类 / 明细）
 * - mag-price-charts   ：MAG 逐笔、租赁、细分价格图表
 */
import { computed } from 'vue'
import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
import { GANCHO_LABELS, PIE_LABELS } from '@/utils/cattle-global/argentina-labels'
import { useArgentinaChartControls } from './argentina-charts/series-selection'
import { useArgentinaPriceCharts } from './argentina-charts/ipcva-price-charts'
import { useArgentinaMagFlowCharts } from './argentina-charts/mag-flow-charts'
import { useArgentinaMagRucaCharts } from './argentina-charts/mag-ruca-charts'
import { useArgentinaMagPriceCharts } from './argentina-charts/mag-price-charts'

export function useArgentinaLiveCattleCharts(data: () => ArgentinaDashboardData) {
  const controls = useArgentinaChartControls(data)

  const priceCharts = useArgentinaPriceCharts(data, controls)
  const magFlowCharts = useArgentinaMagFlowCharts(data, controls)
  const magRucaCharts = useArgentinaMagRucaCharts(data, controls)
  const magPriceCharts = useArgentinaMagPriceCharts(data)

  const {
    c1Option,
    b8bCattlePriceOption,
    cattlePriceOption,
    c3Title,
    c3Option,
    c2Option,
    b8aIgmagOption,
    c5Option,
    c6Option
  } = priceCharts
  const { mag1aOption, mag1bOption, magCategoriaOption, magMovimientosOption, magProvinciaOption } =
    magFlowCharts

  // ── 图表数量 ──
  const chartCount = computed(() => {
    let n = 0
    if (c1Option.value) n++
    if (b8bCattlePriceOption.value) n++
    if (cattlePriceOption.value) n++
    if (magPriceCharts.resumenPreciosOption.value) n++
    if (c3Option.value) n++
    if (c2Option.value) n++
    if (b8aIgmagOption.value) n++
    if (c5Option.value) n++
    if (c6Option.value) n++
    if (mag1aOption.value) n++
    if (mag1bOption.value) n++
    if (magCategoriaOption.value) n++
    if (magMovimientosOption.value) n++
    if (magProvinciaOption.value) n++
    if (magFlowCharts.magConsignatarioOption.value) n++
    if (magRucaCharts.magRucaOption.value) n++
    if (magPriceCharts.magAnaliticoPriceOption.value) n++
    if (magPriceCharts.magAnaliticoVolumeOption.value) n++
    if (magPriceCharts.magArrendamientosOption.value) n++
    if (magPriceCharts.magNovillitos401Option.value) n++
    return n
  })

  return {
    c2SelectedSeries: controls.c2SelectedSeries,
    c2AvailableSeries: controls.c2AvailableSeries,
    c2ViewMode: controls.c2ViewMode,
    c3Tab: controls.c3Tab,
    c3ViewMode: controls.c3ViewMode,
    c3SelectedSeries: controls.c3SelectedSeries,
    c3AvailableSeries: controls.c3AvailableSeries,
    consignatarioMode: controls.consignatarioMode,
    c1Option,
    b8bCattlePriceOption,
    cattlePriceOption,
    resumenPreciosOption: magPriceCharts.resumenPreciosOption,
    c3Title,
    c3Option,
    c2Option,
    b8aIgmagOption,
    c5Option,
    c6Option,
    mag1aOption,
    mag1bOption,
    magCategoriaOption,
    magMovimientosOption,
    magProvinciaOption,
    magConsignatarioOption: magFlowCharts.magConsignatarioOption,
    rucaViewMode: controls.rucaViewMode,
    magRucaOption: magRucaCharts.magRucaOption,
    magAnaliticoPriceOption: magPriceCharts.magAnaliticoPriceOption,
    magAnaliticoVolumeOption: magPriceCharts.magAnaliticoVolumeOption,
    magArrendamientosOption: magPriceCharts.magArrendamientosOption,
    magNovillitos401Option: magPriceCharts.magNovillitos401Option,
    chartCount,
    PIE_LABELS,
    GANCHO_LABELS
  }
}

/**
 * usePeriodZoom — 数据周期 → x 轴 dataZoom 窗口共享 composable
 *
 * 读取 cattle-global 全局"数据周期"控件（Pinia store）的
 * displayDateStart / displayDateEnd，返回计算属性 periodRange，
 * 供图表组件直接用于 createDataZoom(dates, periodRange.value)。
 *
 * 语义：数据全量显示，dataZoom 默认窗口 = 周期范围（用户可拖动查看窗口外数据）。
 * store 日期通常有默认值；任一为空时返回 null（createDataZoom 回退最近 10 年）。
 */
import { computed } from 'vue'
import type { ComputedRef } from 'vue'
import { useCattleGlobalStore } from '@/store/modules/cattle-global'
import type { PeriodRange } from '@/utils/cattle-global/echarts/common'

export interface UsePeriodZoomReturn {
  /** 当前数据周期范围；store 日期任一为空时为 null */
  periodRange: ComputedRef<PeriodRange | null>
}

export function usePeriodZoom(): UsePeriodZoomReturn {
  const cattleStore = useCattleGlobalStore()

  const periodRange = computed<PeriodRange | null>(() => {
    if (cattleStore.displayDateStart && cattleStore.displayDateEnd) {
      return { start: cattleStore.displayDateStart, end: cattleStore.displayDateEnd }
    }
    return null
  })

  return { periodRange }
}

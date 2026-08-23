<!--
  NassInventorySection — NASS 牛只存栏综合图表

  数据源：usaExtended.nassCattleInventory (NassCattleInventoryPoint[])
  展示：美国牛只存栏总量趋势 + 主要畜牧州存栏对比
-->
<template>
  <div class="nass-inventory-section-content" style="display: contents">
    <!-- 加载态 -->
    <div v-if="loading" class="section-loading">
      <el-skeleton :rows="4" animated />
    </div>

    <!-- 错误态 -->
    <div v-else-if="error" class="section-error">
      <span class="error-text">数据加载失败: {{ error }}</span>
    </div>

    <!-- 空态 -->
    <div v-else-if="!hasData" class="section-empty">
      <span class="empty-text">暂无 NASS 牛只存栏数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <!-- 图1: 美国牛只存栏总量趋势 -->
      <ChartTableCard
        title="美国牛只存栏总量"
        :meta="{
          frequency: '年度',
          source: 'USDA NASS',
          unit: '百万头',
          updateFrequency: '1月 & 7月（USDA NASS 存栏报告）'
        }"
        :option="inventoryTotalOption"
        height="380px"
        :hide-interpretation="true"
      />

      <!-- 图2: 主要畜牧州存栏对比 -->
      <ChartTableCard
        v-if="hasStateData"
        title="主要畜牧州存栏对比"
        :meta="{
          frequency: '年度',
          source: 'USDA NASS',
          unit: '百万头',
          updateFrequency: '1月 & 7月（USDA NASS 存栏报告）'
        }"
        :option="stateComparisonOption"
        height="420px"
        :hide-interpretation="true"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { NassCattleInventoryPoint } from '@/types/cattle-global'
  import { formatTooltipDate } from '@/utils/cattle-global/date-format'
  import { PALETTE, ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'

  /** 美国州名全大写 → 中文映射 */
  const NASS_STATE_CN: Record<string, string> = {
    TEXAS: '德克萨斯州',
    NEBRASKA: '内布拉斯加州',
    KANSAS: '堪萨斯州',
    CALIFORNIA: '加利福尼亚州',
    OKLAHOMA: '俄克拉何马州',
    MISSOURI: '密苏里州',
    IOWA: '艾奥瓦州',
    'SOUTH DAKOTA': '南达科他州',
    WISCONSIN: '威斯康星州',
    COLORADO: '科罗拉多州',
    MONTANA: '蒙大拿州',
    MINNESOTA: '明尼苏达州',
    IDAHO: '爱达荷州',
    KENTUCKY: '肯塔基州',
    FLORIDA: '佛罗里达州',
    'NORTH DAKOTA': '北达科他州',
    TENNESSEE: '田纳西州',
    'NEW MEXICO': '新墨西哥州',
    ARKANSAS: '阿肯色州',
    WYOMING: '怀俄明州',
    OREGON: '俄勒冈州',
    WASHINGTON: '华盛顿州',
    VIRGINIA: '弗吉尼亚州',
    ALABAMA: '亚拉巴马州',
    MISSISSIPPI: '密西西比州',
    GEORGIA: '佐治亚州',
    LOUISIANA: '路易斯安那州',
    MICHIGAN: '密歇根州',
    OHIO: '俄亥俄州',
    PENNSYLVANIA: '宾夕法尼亚州',
    INDIANA: '印第安纳州',
    ILLINOIS: '伊利诺伊州',
    'NEW YORK': '纽约州',
    ARIZONA: '亚利桑那州',
    UTAH: '犹他州',
    NEVADA: '内华达州',
    'NORTH CAROLINA': '北卡罗来纳州',
    'SOUTH CAROLINA': '南卡罗来纳州',
    'WEST VIRGINIA': '西弗吉尼亚州',
    MARYLAND: '马里兰州',
    'NEW JERSEY': '新泽西州',
    MASSACHUSETTS: '马萨诸塞州',
    CONNECTICUT: '康涅狄格州',
    VERMONT: '佛蒙特州',
    'NEW HAMPSHIRE': '新罕布什尔州',
    MAINE: '缅因州',
    ALASKA: '阿拉斯加州',
    HAWAII: '夏威夷州',
    DELAWARE: '特拉华州',
    'RHODE ISLAND': '罗得岛州',
    'DISTRICT OF COLUMBIA': '哥伦比亚特区',
    'OTHER STATES': '其他州'
  }

  function translateNassState(state: string): string {
    return NASS_STATE_CN[state.toUpperCase()] || state
  }

  defineOptions({ name: 'NassInventorySection' })

  const props = defineProps<{
    data?: NassCattleInventoryPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  /** 年度存栏总量数据（INVENTORY + Annual） */
  const annualInventoryData = computed(() => {
    const raw = props.data ?? []
    return raw.filter((p) => p.statisticcat_desc === 'INVENTORY' && p.period_type === 'Annual')
  })

  const hasData = computed(() => annualInventoryData.value.length > 0)

  /** 是否有可用于州对比的数据 */
  const hasStateData = computed(() => {
    const states = new Set(annualInventoryData.value.map((p) => p.state_name))
    return states.size >= 2
  })

  /**
   * 按年份聚合所有州的存栏量（求和）
   * 返回按年份排序的 { year, total } 数组
   */
  const yearlyTotals = computed(() => {
    const items = annualInventoryData.value
    const byYear = new Map<number, number>()
    for (const item of items) {
      byYear.set(item.year, (byYear.get(item.year) || 0) + item.value)
    }
    const years = Array.from(byYear.keys()).sort((a, b) => a - b)
    return years.map((year) => ({
      year,
      total: byYear.get(year)!
    }))
  })

  /**
   * 获取 TOP 州（按最新一年存栏量排序）
   * 返回 { state, yearlyData: { year, value }[] }
   */
  const topStates = computed(() => {
    const items = annualInventoryData.value

    // 按州 + 年份聚合
    const byState = new Map<string, Map<number, number>>()
    for (const item of items) {
      if (!byState.has(item.state_name)) {
        byState.set(item.state_name, new Map())
      }
      const stateMap = byState.get(item.state_name)!
      stateMap.set(item.year, (stateMap.get(item.year) || 0) + item.value)
    }

    // 获取所有州的最新一年存栏量，用于排序
    const maxYear = Math.max(...items.map((p) => p.year))
    const statesWithLatest = Array.from(byState.entries()).map(([state, yearMap]) => ({
      state,
      latestValue: yearMap.get(maxYear) ?? 0,
      yearMap
    }))

    // 按最新一年存栏量降序，取 TOP 10
    const top10 = statesWithLatest.sort((a, b) => b.latestValue - a.latestValue).slice(0, 10)

    // 获取全量年份序列
    const allYears = Array.from(new Set(items.map((p) => p.year))).sort((a, b) => a - b)

    return top10.map(({ state, yearMap }) => ({
      state,
      yearlyData: allYears.map((year) => ({
        year,
        value: yearMap.get(year) ?? 0
      }))
    }))
  })

  // ═══════════════════════════════════════════════════════════════
  // 图表1：美国牛只存栏总量趋势（折线图）
  // ═══════════════════════════════════════════════════════════════
  const inventoryTotalOption = computed<EChartsCoreOption>(() => {
    const totals = yearlyTotals.value
    if (totals.length === 0) return {} as EChartsCoreOption

    const years = totals.map((t) => String(t.year))
    const values = totals.map((t) => t.total / 1e6) // 转为百万头

    const isMultiYear = years.length > 24

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          return `<div style="font-weight:bold;margin-bottom:4px">${formatTooltipDate(String(p.axisValue ?? ''), years)}</div>
                  <div>${p.marker} 存栏量: <strong>${p.value?.toFixed(2)} 百万头</strong></div>`
        }
      },
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: years
      },
      yAxis: {
        type: 'value',
        name: '百万头',
        nameTextStyle: { fontSize: 11, color: '#888' },
        axisLabel: {
          formatter: (val: number) => val.toFixed(1)
        }
      },
      ...(isMultiYear ? { dataZoom: createDataZoom(years) } : {}),
      series: [
        {
          name: '存栏总量',
          type: 'line',
          data: values,
          smooth: true,
          symbol: 'circle',
          symbolSize: 6,
          lineStyle: { width: 2, color: PALETTE[0] },
          itemStyle: { color: PALETTE[0] },
          areaStyle: { color: PALETTE[0] + '1a' },
          markLine: {
            silent: true,
            data: [{ type: 'average', name: '均值' }],
            lineStyle: { color: PALETTE[7], type: 'dashed' }
          }
        }
      ]
    } as EChartsCoreOption
  })

  // ═══════════════════════════════════════════════════════════════
  // 图表2：主要畜牧州存栏对比（多线折线图）
  // ═══════════════════════════════════════════════════════════════
  const stateComparisonOption = computed<EChartsCoreOption>(() => {
    const states = topStates.value
    if (states.length === 0) return {} as EChartsCoreOption

    // 收集所有年份（所有州的年份并集）
    const allYearsSet = new Set<number>()
    for (const s of states) {
      for (const d of s.yearlyData) {
        allYearsSet.add(d.year)
      }
    }
    const allYears = Array.from(allYearsSet).sort((a, b) => a - b)
    const yearLabels = allYears.map(String)

    const isMultiYear = allYears.length > 24

    const series = states.map((s, idx) => {
      const yearMap = new Map(s.yearlyData.map((d) => [d.year, d.value]))
      const data = allYears.map((year) => {
        const v = yearMap.get(year) ?? 0
        return v / 1e6
      })
      return {
        name: translateNassState(s.state),
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'circle',
        symbolSize: 4,
        lineStyle: { width: 2, color: PALETTE[idx % PALETTE.length] },
        itemStyle: { color: PALETTE[idx % PALETTE.length] },
        emphasis: { focus: 'series' as const }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          // 按值降序排列
          const sorted = [...items].sort((a, b) => (b.value ?? 0) - (a.value ?? 0))
          let html = `<div style="font-weight:bold;margin-bottom:4px">${formatTooltipDate(String(sorted[0].axisValue ?? ''), yearLabels)}</div>`
          for (const p of sorted) {
            html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${(p.value ?? 0).toFixed(2)}百万</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: yearLabels
      },
      yAxis: {
        type: 'value',
        name: '百万头',
        nameTextStyle: { fontSize: 11, color: '#888' },
        axisLabel: {
          formatter: (val: number) => val.toFixed(1)
        }
      },
      ...(isMultiYear ? { dataZoom: createDataZoom(yearLabels) } : {}),
      series
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .nass-inventory-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .section-loading,
  .section-error,
  .section-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    padding: 24px;
  }

  .error-text {
    font-size: 14px;
    color: var(--el-color-danger, #f56c6c);
  }

  .empty-text {
    font-size: 14px;
    color: var(--text-muted, #999);
  }
</style>

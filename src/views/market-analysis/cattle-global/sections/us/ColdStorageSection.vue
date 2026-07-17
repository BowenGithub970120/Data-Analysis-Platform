<!--
  ColdStorageSection — USDA NASS 冷库库存 Section (T03 P1)

  展示冻肉库存月度柱状图，按商品类型（BEEF/PORK/TURKEYS/CHICKENS）分组。

  数据源：后端 /api/v1/cattle-global/cold-storage/
  不再自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div class="cold-storage-section-content" style="display: contents">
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
      <span class="empty-text">暂无冷库库存数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <ChartTableCard
        title="冻肉库存月度数据（按商品）"
        :meta="{ frequency: '月度', source: 'USDA NASS Quick Stats', unit: '磅 (LB)' }"
        :option="chartOption || {}"
        height="400px"
        :hide-interpretation="true"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { ColdStoragePoint } from '@/types/cattle-global'

  defineOptions({ name: 'ColdStorageSection' })

  const props = defineProps<{
    data?: ColdStoragePoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const hasData = computed(() => {
    return props.data && props.data.length > 0
  })

  /** 将 commodity_desc 英文映射为中文 */
  const COMMODITY_CN: Record<string, string> = {
    BEEF: '牛肉',
    PORK: '猪肉',
    TURKEYS: '火鸡',
    CHICKENS: '鸡肉',
    'TOTAL RED MEAT': '红肉总计',
    'TOTAL POULTRY': '禽肉总计',
    'TOTAL FROZEN': '冻肉总计',
    VEAL: '小牛肉',
    LAMB: '羊肉',
    DUCKS: '鸭肉'
  }

  function translateCommodity(comm: string): string {
    return COMMODITY_CN[comm] || comm
  }

  /** 磅数值中文格式化 */
  function formatLbs(v: number): string {
    if (v >= 1e9) return `${(v / 1e9).toFixed(1)}B磅`
    if (v >= 1e6) return `${(v / 1e6).toFixed(1)}M磅`
    if (v >= 1e3) return `${(v / 1e3).toFixed(1)}K磅`
    return `${v}磅`
  }

  const MONTH_MAP: Record<string, string> = {
    JAN: '01',
    FEB: '02',
    MAR: '03',
    APR: '04',
    MAY: '05',
    JUN: '06',
    JUL: '07',
    AUG: '08',
    SEP: '09',
    OCT: '10',
    NOV: '11',
    DEC: '12'
  }

  /** 按 commodity_desc 分组并构建 ECharts 多柱状图 */
  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 按 commodity_desc 分组：commodity → date → value
    const groups = new Map<string, Map<string, number>>()
    for (const point of props.data) {
      const comm = point.commodity_desc || 'Unknown'
      if (!groups.has(comm)) {
        groups.set(comm, new Map())
      }
      const periodDesc = point.period_desc || ''
      const month = MONTH_MAP[periodDesc.toUpperCase().slice(0, 3)] || '01'
      const dateStr = `${point.year}-${month}`
      groups.get(comm)!.set(dateStr, point.value)
    }

    // 收集所有唯一日期（排序）
    const allDates = Array.from(
      new Set(
        props.data.map((p) => {
          const month = MONTH_MAP[(p.period_desc || '').toUpperCase().slice(0, 3)] || '01'
          return `${p.year}-${month}`
        })
      )
    ).sort()

    const commodities = Array.from(groups.keys()).sort()
    const colors = [
      '#5470c6',
      '#91cc75',
      '#fac858',
      '#ee6666',
      '#73c0de',
      '#3ba272',
      '#fc8452',
      '#9a60b4',
      '#ea7ccc',
      '#c1232b'
    ]

    const series = commodities.map((comm, idx) => {
      const dateMap = groups.get(comm)!
      const data = allDates.map((d) => dateMap.get(d) ?? null)
      return {
        name: translateCommodity(comm),
        type: 'bar' as const,
        data,
        barMaxWidth: 20,
        itemStyle: {
          color: colors[idx % colors.length],
          borderRadius: [2, 2, 0, 0]
        }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        axisPointer: { type: 'shadow' },
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          // YYYY-MM → YYYY年MM月
          const raw = items[0].axisValue || ''
          const mm = raw.match(/^(\d{4})-(\d{2})$/)
          const dateLabel = mm ? `${mm[1]}年${mm[2]}月` : raw
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            const marker = p.marker || ''
            const name = p.seriesName || ''
            const val = p.value != null ? p.value : ''
            const displayVal = typeof val === 'number' ? formatLbs(val) : val
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${displayVal}</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 34,
        type: 'plain',
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: { left: 48, right: 24, top: 48, bottom: 68 },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          rotate: allDates.length > 30 ? 45 : 0
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '磅 (LB)',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          formatter: (val: number) => {
            if (val >= 1e9) return (val / 1e9).toFixed(1) + 'B'
            if (val >= 1e6) return (val / 1e6).toFixed(1) + 'M'
            if (val >= 1e3) return (val / 1e3).toFixed(1) + 'K'
            return val.toString()
          }
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 4, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .cold-storage-section-content {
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

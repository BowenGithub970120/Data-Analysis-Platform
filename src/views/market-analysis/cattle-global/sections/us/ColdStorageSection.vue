<!--
  ColdStorageSection — USDA NASS 冷库库存 Section (T03 P1)

  展示冻肉库存月度柱状图，按商品类型（BEEF/PORK/TURKEYS/CHICKENS）分组。

  数据源：后端 /api/v1/cattle-global/cold-storage/
-->
<template>
  <ChainSection
    chain="cold-storage"
    title="冷库库存"
    :count="hasData ? 1 : 0"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="cold-storage-section-content">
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
          :option="chartOption"
          height="400px"
        />
      </template>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { ColdStoragePoint } from '@/types/cattle-global'
  import { makeTooltipFormatter } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'ColdStorageSection' })

  const props = defineProps<{
    data?: ColdStoragePoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  const hasData = computed(() => {
    return props.data && props.data.length > 0
  })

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
      const monthMap: Record<string, string> = {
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
      const month = monthMap[periodDesc.toUpperCase().slice(0, 3)] || '01'
      const dateStr = `${point.year}-${month}`
      groups.get(comm)!.set(dateStr, point.value)
    }

    // 收集所有唯一日期（排序）
    const allDates = Array.from(
      new Set(
        props.data.map((p) => {
          const monthMap: Record<string, string> = {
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
          const month = monthMap[(p.period_desc || '').toUpperCase().slice(0, 3)] || '01'
          return `${p.year}-${month}`
        })
      )
    ).sort()

    const commodities = Array.from(groups.keys()).sort()
    const colors = ['#3b82f6', '#ef4444', '#f59e0b', '#10b981']

    const series = commodities.map((comm, idx) => {
      const dateMap = groups.get(comm)!
      const data = allDates.map((d) => dateMap.get(d) ?? null)
      return {
        name: comm,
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
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        axisPointer: { type: 'shadow' },
        formatter: makeTooltipFormatter(allDates)
      },
      legend: {
        data: commodities,
        top: 0,
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 12 },
        type: 'scroll'
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: '3%',
        top: 40,
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 11,
          rotate: allDates.length > 30 ? 45 : 0
        },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: 'LB',
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 11,
          formatter: (val: number) => {
            if (val >= 1e9) return (val / 1e9).toFixed(1) + 'B'
            if (val >= 1e6) return (val / 1e6).toFixed(1) + 'M'
            if (val >= 1e3) return (val / 1e3).toFixed(1) + 'K'
            return val.toString()
          }
        },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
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

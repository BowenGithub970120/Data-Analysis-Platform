<!--
  FaoSection — FAO 供需平衡 Section (T05)

  展示各国 FAO 牛肉存栏/产量对比分组柱状图。
  每个国家一组柱子：production_tonnes（产量）+ domestic_supply_tonnes（国内供给）。

  数据源：后端 /api/v1/cattle-global/fao/supply-demand
-->
<template>
  <ChainSection
    chain="fao-supply"
    title="供需平衡"
    :count="hasData ? 1 : 0"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="fao-section-content">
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
        <span class="empty-text">暂无 FAO 供需平衡数据</span>
      </div>

      <!-- 数据态 -->
      <template v-else>
        <ChartTableCard
          title="各国存栏/产量对比"
          :meta="{
            frequency: '年度',
            source: 'FAO',
            unit: '吨 / kg',
            updateFrequency: '每年3月（FAOSTAT 年鉴）'
          }"
          :option="chartOption || {}"
          height="420px"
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
  import type { FaoSupplyDemandPoint } from '@/types/cattle-global'

  defineOptions({ name: 'FaoSection' })

  const props = defineProps<{
    data?: FaoSupplyDemandPoint[] | null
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

  /** 构建分组柱状图：各国 production + domestic_supply 对比 */
  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 取最新年份数据，按 country 聚合
    const latestYear = Math.max(...props.data.map((p) => p.year))
    const yearData = props.data.filter((p) => p.year === latestYear)

    // 按 country 排序
    const countries = Array.from(new Set(yearData.map((p) => p.country))).sort()

    // 对每个 country，取第一条记录（按最新年份已过滤）
    const countryMap = new Map<string, FaoSupplyDemandPoint>()
    for (const point of yearData) {
      if (!countryMap.has(point.country)) {
        countryMap.set(point.country, point)
      }
    }

    const productionData = countries.map((c) => {
      const p = countryMap.get(c)
      return p ? Math.round(p.production_tonnes) : 0
    })

    const supplyData = countries.map((c) => {
      const p = countryMap.get(c)
      return p ? Math.round(p.domestic_supply_tonnes) : 0
    })

    const exportData = countries.map((c) => {
      const p = countryMap.get(c)
      return p ? Math.round(p.exports_tonnes) : 0
    })

    const importData = countries.map((c) => {
      const p = countryMap.get(c)
      return p ? Math.round(p.imports_tonnes) : 0
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        axisPointer: {
          type: 'shadow'
        }
      },
      legend: {
        data: ['产量(吨)', '国内供给(吨)', '出口(吨)', '进口(吨)'],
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
        data: countries,
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 11,
          rotate: countries.length > 8 ? 45 : 0
        },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: '吨',
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 11,
          formatter: (val: number) => {
            if (val >= 1e6) return (val / 1e6).toFixed(1) + '百万'
            if (val >= 1e3) return (val / 1e3).toFixed(1) + '千'
            return String(val)
          }
        },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series: [
        {
          name: '产量(吨)',
          type: 'bar',
          data: productionData,
          itemStyle: { color: '#3b82f6' },
          barMaxWidth: 40,
          emphasis: {
            itemStyle: { color: '#2563eb' }
          }
        },
        {
          name: '国内供给(吨)',
          type: 'bar',
          data: supplyData,
          itemStyle: { color: '#10b981' },
          barMaxWidth: 40,
          emphasis: {
            itemStyle: { color: '#059669' }
          }
        },
        {
          name: '出口(吨)',
          type: 'bar',
          data: exportData,
          itemStyle: { color: '#f59e0b' },
          barMaxWidth: 40,
          emphasis: {
            itemStyle: { color: '#d97706' }
          }
        },
        {
          name: '进口(吨)',
          type: 'bar',
          data: importData,
          itemStyle: { color: '#8b5cf6' },
          barMaxWidth: 40,
          emphasis: {
            itemStyle: { color: '#7c3aed' }
          }
        }
      ]
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .fao-section-content {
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

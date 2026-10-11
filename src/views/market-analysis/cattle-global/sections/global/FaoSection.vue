<!--
  FaoSection — FAO 牛肉价格 Section (T05)

  仅展示各国 FAO 牛肉生产者价格（USD/吨）分组柱状图。
  数据源 fao_prices 仅含价格；后端 fao_router.py 将 Producer Price (USD/tonne)
  填充进 production_tonnes 字段，global-aggregator 归一化为 price_usd_per_tonne。
  本组件只读取 price_usd_per_tonne（真实价格），不渲染任何"产量/存栏"代理字段。

  数据源：后端 /api/v1/cattle-global/fao/supply-demand
-->
<template>
  <ChainSection
    chain="fao-supply"
    title="FAO 牛肉价格"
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
        <span class="empty-text">暂无 FAO 牛肉价格数据</span>
      </div>

      <!-- 数据态 -->
      <template v-else>
        <ChartTableCard
          title="各国牛肉生产者价格（USD/吨）"
          :meta="{
            frequency: '年度',
            source: 'FAO',
            unit: 'USD/吨',
            updateFrequency: '每年3月（FAOSTAT 年鉴）',
            note: 'FAOSTAT 牛肉生产者价格（fao_prices），仅价格序列'
          }"
          :option="chartOption || {}"
          height="420px"
        />
      </template>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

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

  /** 构建分组柱状图：各国牛肉生产者价格（USD/吨，仅真实价格序列） */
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

    // 仅绘制真实价格序列：price_usd_per_tonne 由 global-aggregator 从 production_tonnes
    // （后端以 Producer Price USD/tonne 填充）归一化而来；其余供需字段恒为 0，不绘制。
    const priceData = countries.map((c) => {
      const p = countryMap.get(c)
      return p ? Math.round(p.price_usd_per_tonne ?? p.production_tonnes ?? 0) : 0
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
        name: 'USD/吨',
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
          name: '牛肉生产者价格(USD/吨)',
          type: 'bar',
          data: priceData,
          itemStyle: { color: getCssVar('--art-info') || '#3b82f6' },
          barMaxWidth: 40,
          emphasis: {
            itemStyle: { color: '#2563eb' }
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

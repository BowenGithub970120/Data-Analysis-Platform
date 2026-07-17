<!--
  NassCattleInventorySection — USDA NASS Cattle Inventory 牛只存栏柱状图

  展示全美牛存栏/犊牛产量/母牛存栏/育肥牛存栏年度数据。
  按 short_desc 分组，分组柱状图。
  数据由 usa-extended-aggregator 拉取后传入。

  注意：此组件之后会被拆成 2-3 个子图（NassInventorySubChart），
  这里只先加基础的 loading/error/empty 三态，暂不改 chartOption 逻辑。
-->
<template>
  <ChainSection
    chain="nass"
    title="美国牛只存栏与产量（NASS）"
    :count="hasData ? 1 : 0"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="nass-inventory-section-content">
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
      <ChartTableCard
        v-else
        title="美国牛只存栏与产量（NASS）"
        :meta="{ frequency: '年度/半年度', source: 'USDA NASS Quick Stats', unit: '头 (HEAD)' }"
        :option="chartOption"
        height="400px"
        :hide-interpretation="true"
      />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { NassCattleInventoryPoint } from '@/types/cattle-global'

  defineOptions({ name: 'NassCattleInventorySection' })

  const props = defineProps<{
    data?: NassCattleInventoryPoint[] | null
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

  /** 将 short_desc 英文映射为中文 */
  const SHORT_DESC_CN: Record<string, string> = {
    'CATTLE, COWS, BEEF - INVENTORY': '肉用母牛存栏',
    'CATTLE, CALVES - INVENTORY': '犊牛存栏',
    'CATTLE, ON FEED - INVENTORY': '育肥牛存栏',
    'CATTLE, INCL CALVES - INVENTORY': '全牛存栏（含犊牛）',
    'CATTLE, COWS, MILK - INVENTORY': '乳用母牛存栏',
    'CATTLE - INVENTORY': '牛只存栏',
    'CATTLE, COWS - INVENTORY': '母牛存栏',
    'CATTLE, STEERS - INVENTORY': '阉牛存栏',
    'CATTLE, HEIFERS - INVENTORY': '母犊牛存栏',
    'CATTLE, BULLS - INVENTORY': '公牛存栏'
  }

  function translateShortDesc(desc: string): string {
    if (SHORT_DESC_CN[desc]) return SHORT_DESC_CN[desc]
    // 通用规则：去掉 "CATTLE, " 前缀，替换 " - INVENTORY" 为 "存栏"
    return desc.replace(/^CATTLE,\s*/g, '').replace(/\s*-\s*INVENTORY/g, '存栏')
  }

  /** 数值格式化（中文单位） */
  function formatHeadCount(v: number): string {
    if (v >= 1e6) return `${(v / 1e6).toFixed(1)}M头`
    if (v >= 1e3) return `${(v / 1e3).toFixed(1)}K头`
    return `${v}头`
  }

  const chartOption = computed<EChartsCoreOption>(() => {
    if (!props.data || props.data.length === 0) return {} as EChartsCoreOption

    // 按 short_desc 分组
    const groups = new Map<string, Map<number, number>>()
    const yearsSet = new Set<number>()
    for (const p of props.data) {
      yearsSet.add(p.year)
      if (!groups.has(p.short_desc)) groups.set(p.short_desc, new Map())
      groups.get(p.short_desc)!.set(p.year, p.value)
    }

    const descs = Array.from(groups.keys())
    const years = Array.from(yearsSet).sort()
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

    const series = descs.map((desc, idx) => {
      const yearMap = groups.get(desc)!
      const data = years.map((yr) => yearMap.get(yr) ?? null)
      return {
        name: translateShortDesc(desc),
        type: 'bar' as const,
        data,
        barMaxWidth: 24,
        itemStyle: {
          color: colors[idx % colors.length],
          borderRadius: [4, 4, 0, 0]
        }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          const dateLabel = `${items[0].axisValue}年`
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            const marker = p.marker || ''
            const name = p.seriesName || ''
            const val = p.value != null ? p.value : ''
            const displayVal = typeof val === 'number' ? formatHeadCount(val) : val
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
        data: years.map(String),
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '头',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          formatter: (v: number) => (v >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : String(v))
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

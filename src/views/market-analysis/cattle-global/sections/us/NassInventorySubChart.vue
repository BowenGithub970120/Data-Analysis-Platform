<!--
  NassInventorySubChart — USDA NASS Cattle Inventory 子图表组件

  通用的分组柱状图组件，按 short_desc 过滤数据并渲染。
  用于将原 NassCattleInventorySection 的 38 个指标拆分为 3 个独立子图：

  图1 - 全牛与基础存栏（总量指标）
  图2 - 肉用与乳用母牛细分
  图3 - 按体重/性别/饲养方式细分

  Props:
    - data: NassCattleInventoryPoint[] — 全量 NASS 数据
    - title: string — 子图标题
    - shortDescs: string[] — 需要展示的 short_desc 列表（用于过滤）
    - loading?: boolean — 加载态
    - error?: string | null — 错误信息
  不再自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div class="nass-sub-chart-content" style="display: contents">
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
      <span class="empty-text">暂无 {{ title }} 数据</span>
    </div>

    <!-- 数据态 -->
    <ChartTableCard
      v-else
      :title="title"
      :meta="{ frequency: '年度/半年度', source: 'USDA NASS Quick Stats', unit: '头 (HEAD)' }"
      :option="chartOption"
      height="400px"
      :hide-interpretation="true"
    />
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { NassCattleInventoryPoint } from '@/types/cattle-global'

  defineOptions({ name: 'NassInventorySubChart' })

  const props = defineProps<{
    data?: NassCattleInventoryPoint[] | null
    title: string
    shortDescs: string[]
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  /** 完整的 38 个 short_desc → 中文映射表 */
  const SHORT_DESC_CN: Record<string, string> = {
    // ── 全牛与基础存栏（总量指标）──
    'CATTLE, INCL CALVES - INVENTORY': '全牛存栏（含犊牛）',
    'CATTLE - INVENTORY': '牛只存栏',
    'CATTLE, CALVES - INVENTORY': '犊牛存栏',
    'CATTLE, COWS - INVENTORY': '母牛存栏',
    'CATTLE, ON FEED - INVENTORY': '育肥牛存栏',
    'CATTLE, (EXCL COWS) - INVENTORY': '牛只存栏（不含母牛）',

    // ── 肉用与乳用母牛细分 ──
    'CATTLE, COWS, BEEF - INVENTORY': '肉用母牛存栏',
    'CATTLE, COWS, MILK - INVENTORY': '乳用母牛存栏',
    'CATTLE, COWS, BEEF - OPERATIONS WITH INVENTORY': '肉用母牛养殖场数',
    'CATTLE, COWS, MILK - OPERATIONS WITH INVENTORY': '乳用母牛养殖场数',
    'CATTLE, COWS, BEEF, ORGANIC - INVENTORY': '有机肉用母牛存栏',
    'CATTLE, COWS, MILK, ORGANIC - INVENTORY': '有机乳用母牛存栏',
    'CATTLE, COWS & BULLS, ON FEED - INVENTORY': '育肥母牛与公牛存栏',
    'CATTLE, COWS - OPERATIONS WITH INVENTORY': '母牛养殖场数',

    // ── 按体重/性别/饲养方式细分 ──
    'CATTLE, STEERS, GE 500 LBS - INVENTORY': '阉牛存栏(≥500磅)',
    'CATTLE, BULLS, GE 500 LBS - INVENTORY': '公牛存栏(≥500磅)',
    'CATTLE, HEIFERS, GE 500 LBS - INVENTORY': '母犊牛存栏(≥500磅)',
    'CATTLE, HEIFERS, GE 500 LBS, BEEF REPLACEMENT - INVENTORY': '肉用后备母犊牛',
    'CATTLE, HEIFERS, GE 500 LBS, MILK REPLACEMENT - INVENTORY': '乳用后备母犊牛',
    'CATTLE, HEIFERS, GE 500 LBS, (EXCL REPLACEMENT) - INVENTORY': '母犊牛(不含后备)',
    'CATTLE, HEIFERS, GE 500 LBS, BEEF REPLACEMENT, EXPECTED TO CALVE - INVENTORY':
      '肉用后备预期产犊',
    'CATTLE, HEIFERS, GE 500 LBS, MILK REPLACEMENT, EXPECTED TO CALVE - INVENTORY':
      '乳用后备预期产犊',
    'CATTLE, STEERS & STEER CALVES, ON FEED - INVENTORY': '育肥阉牛存栏',
    'CATTLE, HEIFERS & HEIFER CALVES, ON FEED - INVENTORY': '育肥母犊牛存栏',
    'CATTLE, PRODUCTION CONTRACT, ON FEED - PRODUCTION, MEASURED IN HEAD': '合同育肥产量(头)',
    'CATTLE, PRODUCTION CONTRACT, ON FEED - OPERATIONS WITH PRODUCTION': '合同育肥养殖场数',
    'CATTLE, ON FEED - OPERATIONS WITH INVENTORY': '育肥牛养殖场数',
    'CATTLE, (EXCL COWS) - OPERATIONS WITH INVENTORY': '牛只养殖场数(不含母牛)',
    'CATTLE, INCL CALVES - OPERATIONS WITH INVENTORY': '全牛养殖场数',
    'CATTLE, INCL CALVES - INVENTORY, MEASURED IN PCT BY SIZE GROUP': '全牛存栏(按规模占比)',
    'CATTLE, COWS, BEEF - INVENTORY, MEASURED IN PCT BY SIZE GROUP': '肉用母牛(按规模占比)',
    'CATTLE, COWS, MILK - INVENTORY, MEASURED IN PCT BY SIZE GROUP': '乳用母牛(按规模占比)',
    'CATTLE, INCL CALVES - INVENTORY, MEASURED IN $': '全牛存栏价值($)',
    'CATTLE, INCL CALVES - INVENTORY, MEASURED IN $ / HEAD': '全牛存栏均价($/头)',
    'CATTLE, INCL CALVES - PRODUCTION, MEASURED IN $': '全牛产值($)',
    'CATTLE, INCL CALVES - PRODUCTION, MEASURED IN LB': '全牛产量(磅)',
    'CATTLE, HEIFERS, GE 500 LBS, MILK REPLACEMENT, PRODUCTION CONTRACT - OPERATIONS WITH PRODUCTION':
      '乳用后备合同养殖场数',
    'CATTLE, HEIFERS, GE 500 LBS, MILK REPLACEMENT, PRODUCTION CONTRACT - PRODUCTION, MEASURED IN HEAD':
      '乳用后备合同产量(头)'
  }

  function translateShortDesc(desc: string): string {
    if (SHORT_DESC_CN[desc]) return SHORT_DESC_CN[desc]
    // 通用 fallback：去掉 "CATTLE, " 前缀，替换 " - INVENTORY" 为 "存栏"
    return desc.replace(/^CATTLE,\s*/g, '').replace(/\s*-\s*INVENTORY/g, '存栏')
  }

  /** 数值格式化（中文单位） */
  function formatHeadCount(v: number): string {
    if (v >= 1e6) return `${(v / 1e6).toFixed(1)}M头`
    if (v >= 1e3) return `${(v / 1e3).toFixed(1)}K头`
    return `${v}头`
  }

  const hasData = computed(() => {
    return filteredData.value && filteredData.value.length > 0
  })

  /** 按 shortDescs 过滤后的数据（使用 trim().toLowerCase() 容错匹配） */
  const filteredData = computed(() => {
    if (!props.data || props.data.length === 0) return []
    // 标准化 shortDescs（去空格 + 小写），用于容错匹配
    const normalizedDescs = new Map<string, string>()
    for (const desc of props.shortDescs) {
      normalizedDescs.set(desc.trim().toLowerCase(), desc)
    }
    const matched = props.data.filter((p) => {
      const normalized = (p.short_desc || '').trim().toLowerCase()
      return normalizedDescs.has(normalized)
    })
    // 如果所有匹配行的 value 都是 null/undefined，视为无数据
    if (matched.length > 0 && matched.every((p) => p.value == null)) {
      return []
    }
    return matched
  })

  const chartOption = computed<EChartsCoreOption>(() => {
    if (!filteredData.value || filteredData.value.length === 0) return {} as EChartsCoreOption

    // 按 short_desc 分组
    const groups = new Map<string, Map<number, number>>()
    const yearsSet = new Set<number>()
    for (const p of filteredData.value) {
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
  .nass-sub-chart-content {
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

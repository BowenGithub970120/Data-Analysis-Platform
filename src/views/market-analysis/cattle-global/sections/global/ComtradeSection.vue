<!--
  ComtradeSection — 牛肉贸易流向 Section (T05)

  展示 UN COMTRADE 牛肉贸易流向桑基图：Reporter → Partner 贸易流。
  桑基图节点为 Reporter/Partner 国家，连线粗细反映贸易额（value_usd）。

  数据源：global-aggregator.ts → getTableData('comtrade', 'comtrade_trade_by_partner')
-->
<template>
  <ChainSection
    chain="trade-flow"
    title="牛肉贸易流向"
    :count="hasData ? 1 : 0"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <div class="comtrade-section-content">
      <ChartTableCard
        title="牛肉贸易流向（桑基图）"
        :option="chartOption"
        :loading="loading"
        :error="error"
        height="700px"
        :meta="{ frequency: '年度', source: 'UN COMTRADE', unit: 'USD' }"
        @retry="emit('retry')"
      />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { ComtradeFlowPoint } from '@/types/cattle-global'

  defineOptions({ name: 'ComtradeSection' })

  const props = defineProps<{
    data?: ComtradeFlowPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const emit = defineEmits<{
    (e: 'update:open', value: boolean): void
    (e: 'retry'): void
  }>()

  const hasData = computed(() => {
    return props.data && props.data.length > 0
  })

  /**
   * 构建桑基图：Reporter → Partner 贸易流
   *
   * 桑基图要求 DAG（有向无环图），所以必须：
   * 1. 过滤自环（reporter === partner）
   * 2. 对双向贸易只保留贸易额更大的方向
   */
  const chartOption = computed<EChartsCoreOption>(() => {
    if (!props.data || props.data.length === 0) {
      return {} as EChartsCoreOption
    }

    // ── 第一步：聚合 + 过滤自环 ──
    // 先按 reporter→partner 聚合 value_usd 总和
    const rawMap = new Map<string, number>()
    for (const point of props.data) {
      const reporter = point.reporter.trim()
      const partner = point.partner.trim()
      if (!reporter || !partner) continue
      if (reporter === partner) continue // 过滤自环
      const key = `${reporter}→${partner}`
      rawMap.set(key, (rawMap.get(key) ?? 0) + point.value_usd)
    }

    // ── 第二步：去环 — 对每对双向边只保留更大的方向 ──
    const processed = new Set<string>() // 已处理过的国家对
    const deduped = new Map<string, number>()

    for (const [key, value] of rawMap) {
      const [src, tgt] = key.split('→')
      const reverseKey = `${tgt}→${src}`
      const pairKey = [src, tgt].sort().join('↔')

      if (processed.has(pairKey)) continue

      const reverseVal = rawMap.get(reverseKey) ?? 0
      if (reverseVal > 0) {
        // 双向边：保留值更大的方向
        processed.add(pairKey)
        if (value >= reverseVal) {
          deduped.set(key, value)
        } else {
          deduped.set(reverseKey, reverseVal)
        }
      } else {
        // 单向边：直接保留
        deduped.set(key, value)
      }
    }

    if (deduped.size === 0) return {} as EChartsCoreOption

    // ── 第三步：构建节点和链接 ──
    const reporterSet = new Set<string>()
    const partnerSet = new Set<string>()

    for (const key of deduped.keys()) {
      const [src, tgt] = key.split('→')
      reporterSet.add(src)
      partnerSet.add(tgt)
    }

    // 去重：同时是 reporter 和 partner 的国家只保留一次（reporter 优先）
    const reporters = Array.from(reporterSet).sort()
    const partnersOnly = Array.from(partnerSet)
      .filter((p) => !reporterSet.has(p))
      .sort()
    const nodes = [
      ...reporters.map((name) => ({ name, itemStyle: { color: '#3b82f6' } })),
      ...partnersOnly.map((name) => ({ name, itemStyle: { color: '#10b981' } }))
    ]

    const links = Array.from(deduped.entries()).map(([key, value]) => {
      const [source, target] = key.split('→')
      return { source, target, value: Math.round(value) }
    })

    // ── 第四步：按贸易额降序排列 links（大额连线渲染在底层，视觉更清晰）──
    links.sort((a, b) => b.value - a.value)

    return {
      tooltip: {
        trigger: 'item',
        triggerOn: 'mousemove',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)', fontSize: 12 },
        formatter: (params: any) => {
          if (params.dataType === 'edge') {
            const val = params.data.value?.toLocaleString?.() ?? params.data.value ?? '-'
            return `<b>${params.data.source}</b> → <b>${params.data.target}</b><br/>贸易额: $${val}`
          }
          return `${params.name}`
        }
      },
      series: [
        {
          type: 'sankey',
          layout: 'none',
          emphasis: { focus: 'adjacency' },
          nodeAlign: 'left',
          layoutIterations: 0,
          data: nodes,
          links,
          label: {
            show: true,
            position: 'right',
            color: 'var(--text-primary, #323251)',
            fontSize: 11
          },
          lineStyle: {
            color: 'gradient',
            curveness: 0.5,
            opacity: 0.25
          }
        }
      ]
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .comtrade-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
</style>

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
      <!-- 年份选择器 + 元信息 -->
      <div class="comtrade-section-header">
        <div class="comtrade-section-header__year">
          <span class="comtrade-section-header__label">年度</span>
          <el-select
            v-model="selectedYear"
            size="small"
            style="width: 120px"
            @change="onYearChange"
          >
            <el-option v-for="y in availableYears" :key="y" :label="`${y} 年`" :value="y" />
          </el-select>
        </div>
        <span class="comtrade-section-header__meta">
          {{ filteredCount }} 条贸易流 | 来源: UN COMTRADE | 单位: USD
        </span>
      </div>

      <ChartTableCard
        title="牛肉贸易流向（桑基图）"
        :option="chartOption"
        :loading="loading"
        :error="error"
        height="700px"
        @retry="emit('retry')"
      />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed, ref, watch } from 'vue'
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

  // ── 年份筛选 ──
  const selectedYear = ref<number | null>(null)

  const availableYears = computed<number[]>(() => {
    if (!props.data || props.data.length === 0) return []
    const years = new Set<number>()
    for (const p of props.data) {
      if (p.year) years.add(p.year)
    }
    return Array.from(years).sort((a, b) => b - a) // 最新年份在前
  })

  // 默认选中最新年份
  watch(
    availableYears,
    (years) => {
      if (
        years.length > 0 &&
        (selectedYear.value === null || !years.includes(selectedYear.value))
      ) {
        selectedYear.value = years[0]
      }
    },
    { immediate: true }
  )

  function onYearChange(_year: number) {
    // 年份变更后 chartOption 自动重算
  }

  /** 按选中年份过滤后的数据 */
  const filteredData = computed<ComtradeFlowPoint[]>(() => {
    if (!props.data || props.data.length === 0) return []
    if (selectedYear.value === null) return props.data
    return props.data.filter((p) => p.year === selectedYear.value)
  })

  const filteredCount = computed(() => filteredData.value.length)

  const hasData = computed(() => filteredData.value.length > 0)

  /**
   * 构建桑基图：Reporter → Partner 贸易流
   *
   * 桑基图要求 DAG（有向无环图），处理流程：
   * 1. 过滤脏数据（自环、Partner-XXX编码）
   * 2. 对双向贸易只保留贸易额更大的方向
   * 3. DFS 检测并打破长度 ≥3 的环（移除环中贸易额最小的边）
   * 4. Top N 截断（保留贸易额最大的 35 条边，避免图表过密）
   */
  const chartOption = computed<EChartsCoreOption>(() => {
    if (!filteredData.value || filteredData.value.length === 0) {
      return {} as EChartsCoreOption
    }

    // ── 第一步：聚合 + 过滤脏数据 ──
    // 只过滤自环和 Partner-XXX 编码
    const rawMap = new Map<string, number>()
    for (const point of filteredData.value) {
      const reporter = point.reporter.trim()
      const partner = point.partner.trim()
      if (!reporter || !partner) continue
      if (reporter === partner) continue // 过滤自环

      // 过滤 Partner-XXX 编码（数据质量问题：UN COMTRADE 未映射的国家代码）
      if (reporter.startsWith('Partner-') || partner.startsWith('Partner-')) continue

      const key = `${reporter}→${partner}`
      rawMap.set(key, (rawMap.get(key) ?? 0) + point.value_usd)
    }

    // ── 第二步：去双向边 — 对每对双向边只保留更大的方向 ──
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

    // ── 第三步：DFS 检测并打破长度 ≥3 的环 ──
    // 第二步只能消除 A↔B 双向边，无法处理 A→B→C→A 这种多跳环。
    // 用拓扑排序思想：检测每个环，移除环中贸易额最小的边。
    function breakAllCycles(edges: Map<string, number>): Map<string, number> {
      // 构建邻接表：src → [{tgt, key, value}]
      const adj = new Map<string, { tgt: string; key: string; value: number }[]>()
      const edgeList: { src: string; tgt: string; key: string; value: number }[] = []

      for (const [key, value] of edges) {
        const [src, tgt] = key.split('→')
        const entry = { src, tgt, key, value }
        edgeList.push(entry)
        if (!adj.has(src)) adj.set(src, [])
        adj.get(src)!.push(entry)
      }

      // DFS 找环，收集环中所有边
      const WHITE = 0,
        GRAY = 1,
        BLACK = 2
      const nodeColor = new Map<string, number>()
      const cycles: { edges: { key: string; value: number }[] }[] = []

      function dfsFindCycles(node: string, pathEdges: { key: string; value: number }[]) {
        nodeColor.set(node, GRAY)
        const neighbors = adj.get(node) || []
        for (const edge of neighbors) {
          const tgtColor = nodeColor.get(edge.tgt) ?? WHITE
          if (tgtColor === GRAY) {
            // 找到环：从 pathEdges 中找到从 edge.tgt 开始的边
            const cycleStartIdx = pathEdges.findIndex((e) => e.key.startsWith(edge.tgt + '→'))
            if (cycleStartIdx >= 0) {
              const cycleEdges = pathEdges.slice(cycleStartIdx).concat({
                key: edge.key,
                value: edge.value
              })
              cycles.push({ edges: cycleEdges })
            }
          } else if (tgtColor === WHITE) {
            dfsFindCycles(edge.tgt, [...pathEdges, { key: edge.key, value: edge.value }])
          }
        }
        nodeColor.set(node, BLACK)
      }

      for (const node of adj.keys()) {
        if ((nodeColor.get(node) ?? WHITE) === WHITE) {
          dfsFindCycles(node, [])
        }
      }

      if (cycles.length === 0) return edges

      // 对每个环，移除其中贸易额最小的边
      const result = new Map(edges)
      for (const cycle of cycles) {
        // 按 value 升序排列，移除最小的
        cycle.edges.sort((a, b) => a.value - b.value)
        const toRemove = cycle.edges[0]
        result.delete(toRemove.key)
      }

      return result
    }

    const acyclicEdges = breakAllCycles(deduped)

    if (acyclicEdges.size === 0) return {} as EChartsCoreOption

    // ── 第四步：Top N 截断 — 只保留贸易额最大的 N 条边 ──
    // 236 国家 + 1083 条边太密，只展示核心贸易流（Top 30 覆盖约 55% 总贸易额）
    const MAX_EDGES = 35
    let topEdges = acyclicEdges
    if (acyclicEdges.size > MAX_EDGES) {
      const sorted = Array.from(acyclicEdges.entries()).sort((a, b) => b[1] - a[1])
      topEdges = new Map(sorted.slice(0, MAX_EDGES))
    }

    // ── 第五步：构建节点和链接 ──
    const reporterSet = new Set<string>()
    const partnerSet = new Set<string>()

    for (const key of topEdges.keys()) {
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

    const links = Array.from(topEdges.entries()).map(([key, value]) => {
      const [source, target] = key.split('→')
      return { source, target, value: Math.round(value) }
    })

    // ── 第六步：按贸易额降序排列 links（大额连线渲染在底层，视觉更清晰）──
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

  .comtrade-section-header {
    display: flex;
    gap: 16px;
    align-items: center;
    padding: 0 4px;

    &__year {
      display: flex;
      gap: 8px;
      align-items: center;
    }

    &__label {
      font-size: 13px;
      color: var(--text-secondary, #666);
      white-space: nowrap;
    }

    &__meta {
      font-size: 12px;
      color: var(--text-muted, #999);
    }
  }
</style>

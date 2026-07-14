<!--
  ComtradeSection — 牛肉贸易流向 Section (T05)

  展示 UN COMTRADE 牛肉贸易流向桑基图：Reporter → Partner 贸易流。
  桑基图节点为 Reporter/Partner 国家，连线粗细反映贸易额（value_usd）。

  数据源：后端 /api/v1/cattle-global/comtrade/flows
-->
<template>
  <ChainSection
    chain="trade-flow"
    title="牛肉贸易流向"
    :count="hasData ? 1 : 0"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="comtrade-section-content">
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
        <span class="empty-text">暂无牛肉贸易流向数据</span>
      </div>

      <!-- 数据态 -->
      <template v-else>
        <ChartTableCard
          title="牛肉贸易流向（桑基图）"
          :meta="{ frequency: '年度', source: 'UN COMTRADE', unit: 'USD' }"
          :option="chartOption"
          height="500px"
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
  import type { ComtradeFlowPoint } from '@/types/cattle-global'

  defineOptions({ name: 'ComtradeSection' })

  const props = defineProps<{
    data?: ComtradeFlowPoint[] | null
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

  /** 构建桑基图：Reporter → Partner 贸易流 */
  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 聚合 Reporter → Partner 的贸易额（取 value_usd 总和）
    const flowMap = new Map<string, number>()
    const reporterSet = new Set<string>()
    const partnerSet = new Set<string>()

    for (const point of props.data) {
      const key = `${point.reporter}→${point.partner}`
      flowMap.set(key, (flowMap.get(key) ?? 0) + point.value_usd)
      reporterSet.add(point.reporter)
      partnerSet.add(point.partner)
    }

    // 构建节点列表：Reporter 在前，Partner 在后
    const reporters = Array.from(reporterSet).sort()
    const partners = Array.from(partnerSet).sort()
    const nodes = [
      ...reporters.map((name) => ({ name, itemStyle: { color: '#3b82f6' } })),
      ...partners.map((name) => ({ name, itemStyle: { color: '#10b981' } }))
    ]

    // 构建链接列表
    const links: Array<{ source: string; target: string; value: number }> = []
    for (const [key, value] of flowMap.entries()) {
      const [source, target] = key.split('→')
      links.push({ source, target, value: Math.round(value) })
    }

    return {
      tooltip: {
        trigger: 'item',
        triggerOn: 'mousemove',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        formatter: (params: any) => {
          if (params.dataType === 'edge') {
            return `${params.data.source} → ${params.data.target}<br/>贸易额: $${params.data.value?.toLocaleString() ?? '-'}`
          }
          return `${params.name}`
        }
      },
      series: [
        {
          type: 'sankey',
          layout: 'none',
          emphasis: {
            focus: 'adjacency'
          },
          nodeAlign: 'left',
          layoutIterations: 32,
          data: nodes,
          links: links,
          label: {
            show: true,
            position: 'right',
            color: 'var(--text-primary, #333)',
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
    color: var(--el-color-danger, #f56c6c);
    font-size: 14px;
  }

  .empty-text {
    color: var(--text-muted, #999);
    font-size: 14px;
  }
</style>

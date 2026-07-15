<!--
  USADashboard — 美国专属产业仪表盘（v3 重组 · 五段式产业链）

  使用 BaseDashboard + USA_CHAIN_SECTIONS 配置。
  薄壳：所有渲染由 BaseDashboard 接管，无插槽覆盖。
  5段：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口
-->
<template>
  <div class="usa-dashboard">
    <div class="usa-dashboard__timestamp" v-if="lastUpdated">
      最近更新：{{ lastUpdated }}
    </div>
    <ChainNavBar :sections="USA_CHAIN_SECTIONS" />
    <BaseDashboard
      :data="data"
      :loading="loading"
      :error="error"
      :sections="USA_CHAIN_SECTIONS"
      country-id="usa"
      :skeleton-rows="8"
      empty-title="暂无数据"
      empty-description="美国产业数据暂不可用"
      @retry="$emit('retry')"
    />
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import ChainNavBar from './dashboard/ChainNavBar.vue'
  import { USA_CHAIN_SECTIONS } from './dashboard/chain-sections'

  defineOptions({ name: 'USADashboard' })

  const props = defineProps<{
    data?: any
    loading?: boolean
    error?: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()

  const lastUpdated = computed(() => {
    const sources = props.data?.usaExtended
    if (!sources) return null
    // 从所有扩展数据源中取最新的 fetched_at / inserted_at
    const timestamps: string[] = []
    const collect = (arr: any[] | null | undefined) => {
      if (!arr) return
      for (const item of arr) {
        const ts = item.fetched_at || item.inserted_at
        if (ts) timestamps.push(ts)
      }
    }
    collect(sources.boxedBeefCutout)
    collect(sources.feederCattleMkt)
    collect(sources.coldStorage)
    collect(sources.ersFeedGrains)
    collect(sources.ersLivestockOutlook)
    collect(sources.nassCattleInventory)
    if (sources.marketDepth) {
      collect(sources.marketDepth.hayPrices)
      collect(sources.marketDepth.weeklySlaughter)
      collect(sources.marketDepth.packerMargins)
      collect(sources.marketDepth.feedlotCost)
    }
    if (timestamps.length === 0) return null
    return timestamps.sort().reverse()[0]
  })
</script>

<style scoped lang="scss">
  .usa-dashboard {
    position: relative;
  }
  .usa-dashboard__timestamp {
    text-align: right;
    font-size: 12px;
    color: var(--text-muted, #999);
    padding: 4px 16px 0;
  }
</style>

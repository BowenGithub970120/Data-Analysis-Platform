<!--
  海运运价看板 — 主入口页面

  按始发地（origin_region）分 Section 展示：
  每个 Section 使用 el-collapse 手风琴模式，包含 KPI 卡片 + 趋势折线图 + 涨跌幅排行表。
  数据统一由 useShippingStore 管理，onMounted 时调用 loadDashboard() 并行加载。
-->
<template>
  <div class="shipping-freight-page">
    <!-- 页面头部 -->
    <div class="shipping-page-header">
      <h2 class="shipping-page-title">海运运价看板</h2>
      <span class="shipping-page-meta">
        数据更新：
        {{ store.stats?.latestCrawl ? formatTime(store.stats.latestCrawl) : '暂无' }}
      </span>
    </div>

    <!-- 筛选栏（保持在顶部，航线按始发地分组） -->
    <FilterBar
      :sources="store.availableSources"
      :selected-source="store.selectedSource"
      :selected-route-ids="store.selectedRouteIds"
      :routes="store.routes"
      :routes-by-region="store.routesByRegion"
      @update:selected-source="store.selectedSource = $event"
      @update:selected-route-ids="store.selectedRouteIds = $event"
      @search="handleSearch"
    />

    <!-- 加载态：整页骨架 -->
    <template v-if="store.loading && !regionSections.length">
      <div v-for="i in 3" :key="i" class="shipping-section-skeleton art-card">
        <el-skeleton animated :rows="3" />
      </div>
    </template>

    <!-- 空态 -->
    <div v-else-if="!regionSections.length" class="shipping-empty-page art-card">
      <span class="shipping-empty-page__text">暂无航线数据，请先触发数据采集</span>
    </div>

    <!-- 按始发地分 Section -->
    <el-collapse v-else v-model="activeSections" class="shipping-region-collapse">
      <el-collapse-item v-for="region in regionSections" :key="region.key" :name="region.key">
        <template #title>
          <div class="section-header">
            <span class="section-title">{{ region.label }}</span>
            <el-tag size="small" type="info" effect="plain">
              {{ region.routeCount }} 条航线
            </el-tag>
          </div>
        </template>

        <!-- 该区域的 KPI 卡片 -->
        <KpiCards
          :latest-prices="region.latestPrices"
          :loading="store.loading"
          @select-route="handleRouteSelect"
        />

        <!-- 该区域的趋势图 -->
        <TrendChart :prices="region.prices" :routes="region.routes" :loading="store.loading" />

        <!-- 该区域的排行表 -->
        <RankingTable :ranking="region.ranking" :loading="store.loading" />
      </el-collapse-item>
    </el-collapse>
  </div>
</template>

<script setup lang="ts">
  /**
   * 海运运价看板 — 主入口页面
   *
   * 职责：按始发地（origin_region）分 Section 展示，协调数据加载与交互。
   */
  import { computed, ref, watch, onMounted } from 'vue'
  import dayjs from 'dayjs'
  import { useShippingStore } from '@/store/modules/shipping'
  import type { ShippingRoute, LatestPrice, ShippingPrice } from '@/types/shipping'
  import KpiCards from './components/KpiCards.vue'
  import FilterBar from './components/FilterBar.vue'
  import TrendChart from './components/TrendChart.vue'
  import RankingTable from './components/RankingTable.vue'

  defineOptions({ name: 'ShippingFreightPage' })

  const store = useShippingStore()

  /** 始发地中文标签映射 */
  const REGION_LABELS: Record<string, string> = {
    East_Asia: '东亚（中国出口）',
    North_America_West: '北美西岸',
    North_America_East: '北美东岸',
    South_America_East: '南美东岸',
    Oceania: '大洋洲',
    Global: '全球指数'
  }

  /** 始发地展示顺序（按用户定义的优先级） */
  const REGION_ORDER: string[] = [
    'East_Asia',
    'North_America_West',
    'North_America_East',
    'South_America_East',
    'Oceania',
    'Global'
  ]

  /** Section 数据结构 */
  interface RegionSection {
    key: string
    label: string
    routeCount: number
    routes: ShippingRoute[]
    latestPrices: LatestPrice[]
    prices: ShippingPrice[]
    ranking: LatestPrice[]
  }

  /** 按始发地生成 Section 数据 */
  const regionSections = computed<RegionSection[]>(() => {
    const grouped = store.routesByRegion

    const sections: RegionSection[] = REGION_ORDER.filter((regionKey) => {
      // 只保留有航线的 region
      return grouped[regionKey] && grouped[regionKey].length > 0
    }).map((regionKey) => {
      const routes = grouped[regionKey]
      const routeIds = new Set(routes.map((r: ShippingRoute) => r.id))

      return {
        key: regionKey,
        label: REGION_LABELS[regionKey] || regionKey,
        routeCount: routes.length,
        routes,
        latestPrices: store.latestPrices.filter((p: LatestPrice) => routeIds.has(p.routeId)),
        prices: store.prices.filter((p: ShippingPrice) => routeIds.has(p.routeId)),
        ranking: store.ranking.filter((r: LatestPrice) => routeIds.has(r.routeId))
      }
    })

    // 补充未在 REGION_ORDER 中定义但实际存在的 region（兜底）
    for (const [regionKey, routes] of Object.entries(grouped)) {
      if (!REGION_ORDER.includes(regionKey) && routes.length > 0) {
        const routeIds = new Set(routes.map((r: ShippingRoute) => r.id))
        sections.push({
          key: regionKey,
          label: REGION_LABELS[regionKey] || regionKey,
          routeCount: routes.length,
          routes,
          latestPrices: store.latestPrices.filter((p: LatestPrice) => routeIds.has(p.routeId)),
          prices: store.prices.filter((p: ShippingPrice) => routeIds.has(p.routeId)),
          ranking: store.ranking.filter((r: LatestPrice) => routeIds.has(r.routeId))
        })
      }
    }

    return sections
  })

  /** 当前展开的 Section（手风琴模式，只展开一个） */
  const activeSections = ref<string>('')

  /** 默认展开第一个有数据的 Section */
  watch(
    regionSections,
    (sections) => {
      if (sections.length > 0 && !activeSections.value) {
        activeSections.value = sections[0].key
      }
    },
    { immediate: true }
  )

  onMounted(async () => {
    await store.loadDashboard()
  })

  /** 格式化时间戳为可读格式 */
  function formatTime(ts: string): string {
    const d = dayjs(ts)
    if (!d.isValid()) return ts
    return d.format('YYYY-MM-DD HH:mm')
  }

  /** KPI 卡片点击：切换航线选中状态 */
  function handleRouteSelect(routeId: number): void {
    const idx = store.selectedRouteIds.indexOf(routeId)
    if (idx >= 0) {
      store.selectedRouteIds.splice(idx, 1)
    } else {
      store.selectedRouteIds.push(routeId)
    }
  }

  /** 筛选条件变更后重新查询 */
  function handleSearch(): void {
    store.fetchPrices({
      routeIds: store.selectedRouteIds.length > 0 ? store.selectedRouteIds : undefined,
      source: store.selectedSource || undefined
    })
  }
</script>

<style scoped lang="scss">
  .shipping-freight-page {
    display: flex;
    flex-direction: column;
    gap: 16px;
    min-height: 100vh;
    padding: 16px;
    background: var(--bg-secondary, #f5f7fa);
  }

  .shipping-page-header {
    display: flex;
    gap: 12px;
    align-items: baseline;
  }

  .shipping-page-title {
    margin: 0;
    font-size: 20px;
    font-weight: 700;
    color: var(--text-primary, #303133);
  }

  .shipping-page-meta {
    font-size: 12px;
    color: var(--text-muted, #909399);
  }

  // ── 加载骨架 ──

  .shipping-section-skeleton {
    padding: 20px 24px;
  }

  // ── 空态 ──

  .shipping-empty-page {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    padding: 40px;
  }

  .shipping-empty-page__text {
    font-size: 14px;
    color: var(--text-muted, #909399);
  }

  // ── Section 折叠面板 ──

  .shipping-region-collapse {
    border: none;

    :deep(.el-collapse-item) {
      margin-bottom: 4px;
      overflow: hidden;
      background: var(--default-box-color, #fff);
      border: 1px solid var(--default-border, #ebeef5);
      border-radius: var(--radius-md, 8px);
    }

    :deep(.el-collapse-item__header) {
      height: 44px;
      padding: 0 16px;
      font-size: 14px;
      font-weight: 600;
      color: var(--text-primary, #303133);
      background: var(--default-box-color, #fff);
      border-bottom: 1px solid var(--default-border, #ebeef5);

      &.is-active {
        border-bottom-color: var(--default-border, #ebeef5);
      }
    }

    :deep(.el-collapse-item__wrap) {
      background: var(--bg-secondary, #f5f7fa);
      border: none;
    }

    :deep(.el-collapse-item__content) {
      display: flex;
      flex-direction: column;
      gap: 16px;
      padding: 16px;
    }
  }

  // ── Section 标题栏 ──

  .section-header {
    display: flex;
    flex: 1;
    gap: 12px;
    align-items: center;
  }

  .section-title {
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary, #303133);
  }
</style>

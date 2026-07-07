<template>
  <div class="country-dashboard">
    <!-- 头部：子Tab导航（D5: 简洁按钮组替代 card 型 el-tabs） -->
    <div class="country-dashboard__header">
      <div class="country-dashboard__subnav">
        <button
          v-for="tab in SUB_TABS"
          :key="tab.name"
          class="country-dashboard__subnav-btn"
          :class="{ 'country-dashboard__subnav-btn--active': activeSubTab === tab.name }"
          @click="handleTabChange(tab.name)"
        >
          {{ tab.label }}
        </button>
      </div>
    </div>

    <!-- 加载中骨架屏 -->
    <div v-if="state.loading" class="country-dashboard__loading">
      <el-skeleton :rows="6" animated />
    </div>

    <!-- 加载出错 -->
    <div v-else-if="state.error" class="country-dashboard__error">
      <el-empty :description="state.error">
        <template #default>
          <el-button type="primary" @click="loadData">重新加载</el-button>
        </template>
      </el-empty>
    </div>

    <!-- 数据为空 -->
    <div v-else-if="!state.data" class="country-dashboard__empty">
      <el-empty description="暂无数据" />
    </div>

    <!-- 数据内容 -->
    <template v-else>
      <SubTabContent
        :data="state.data"
        :sub-tab="activeSubTab"
        :loading="false"
        :warnings="state.data?.warnings ?? []"
        :date-start="props.dateStart"
        :date-end="props.dateEnd"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  /**
   * CountryDashboard - 按国家聚合展示的仪表盘
   *
   * 顶部显示国家名称和子Tab导航（概览/价格/生产/贸易），
   * 下方通过 SubTabContent 渲染对应的图表内容。
   * 数据在 onMounted 时通过 aggregateCountryData 加载。
   */
  defineOptions({ name: 'CountryDashboard' })

  import { reactive, ref, computed, onMounted, watch } from 'vue'
  import type { CountryId, SubTabName, CountryAggregatedData, SubTabConfig, DataLoadState } from '@/types/cattle-global'
  import { aggregateCountryData } from '@/utils/cattle-global/country-aggregator'
  import SubTabContent from './charts/SubTabContent.vue'

  // ── Props ──

  const props = defineProps<{
    /** 国家标识 */
    countryId: CountryId
    /** 显示日期范围起始（YYYY-MM-DD），null 表示不限 */
    dateStart?: string | null
    /** 显示日期范围结束（YYYY-MM-DD），null 表示不限 */
    dateEnd?: string | null
  }>()

  // ── 常量 ──

  /** 子Tab配置 */
  const SUB_TABS: SubTabConfig[] = [
    { name: 'overview', label: '概览' },
    { name: 'price', label: '价格' },
    { name: 'production', label: '生产' },
    { name: 'trade', label: '贸易' },
  ]

  /** 国家标签映射 */
  const COUNTRY_LABELS: Record<CountryId, string> = {
    brazil: '巴西',
    argentina: '阿根廷',
    uruguay: '乌拉圭',
    usa: '美国',
    canada: '加拿大',
    australia: '澳大利亚',
    new_zealand: '新西兰',
    europe: '欧盟',
  }

  // ── 响应式状态 ──

  const activeSubTab = ref<SubTabName>('overview')

  const state = reactive<DataLoadState<CountryAggregatedData>>({
    data: null,
    loading: false,
    error: null,
    emptyReason: null,
  })

  // ── 计算属性 ──

  /** 当前国家的中文标签 */
  const countryLabel = computed(() => COUNTRY_LABELS[props.countryId])

  // ── 数据加载 ──

  /** 加载国家聚合数据 */
  async function loadData(): Promise<void> {
    state.loading = true
    state.error = null
    state.emptyReason = null

    try {
      const data = await aggregateCountryData(props.countryId)

      // 检查数据是否为空
      if (!data || isDataEmpty(data)) {
        state.data = null
        state.emptyReason = '暂无数据'
      } else {
        state.data = data
      }
    } catch (err: any) {
      state.error = err?.message || '数据加载失败，请稍后重试'
      state.data = null
    } finally {
      state.loading = false
    }
  }

  /**
   * 判断聚合数据是否为空（所有字段均无数据）
   */
  function isDataEmpty(data: CountryAggregatedData): boolean {
    return (
      data.overview.kpis.length === 0 &&
      data.overview.priceTrend.length === 0 &&
      data.overview.slaughterProduction.length === 0 &&
      data.overview.inventory.length === 0 &&
      data.price.multiLine.length === 0 &&
      data.price.ohlc.length === 0 &&
      data.price.calendarHeatmap.length === 0 &&
      data.production.stacked.length === 0 &&
      data.production.area.length === 0 &&
      data.production.dualLine.length === 0 &&
      data.trade.mixed.length === 0 &&
      data.trade.partners.length === 0 &&
      data.trade.netTrade.length === 0
    )
  }

    /** Tab切换回调 */
    function handleTabChange(tabName: string): void {
      activeSubTab.value = tabName as SubTabName
    }

  // ── 生命周期 ──

  onMounted(() => {
    loadData()
  })

  // 监听 countryId 变化，重新加载数据
  watch(
    () => props.countryId,
    () => {
      state.data = null
      activeSubTab.value = 'overview'
      loadData()
    }
  )
</script>

<style scoped lang="scss">
  .country-dashboard {
    display: flex;
    flex-direction: column;
    gap: 20px;

    @media (max-width: 767.98px) {
      gap: 14px;
    }
  }

  .country-dashboard__header {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .country-dashboard__subnav {
    display: flex;
    gap: 4px;
    flex-wrap: wrap;
  }

  .country-dashboard__subnav-btn {
    padding: 6px 16px;
    border: 1px solid var(--default-border);
    border-radius: var(--radius-sm, 6px);
    background: var(--default-box-color);
    color: var(--text-secondary);
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    transition: all 0.2s ease;
    white-space: nowrap;

    &:hover {
      border-color: var(--art-primary, #5B8DEF);
      color: var(--art-primary, #5B8DEF);
    }

    &--active {
      border-color: var(--art-primary, #5B8DEF);
      color: var(--art-primary, #5B8DEF);
      background: var(--art-primary-10, rgba(91, 141, 239, 0.1));
      font-weight: 600;
    }
  }

  .country-dashboard__loading,
  .country-dashboard__error,
  .country-dashboard__empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 400px;
  }

  .country-dashboard__loading {
    padding: 24px;
  }

  .country-dashboard__error {
    flex-direction: column;
  }
</style>

<template>
  <div class="country-dashboard">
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

    <!-- 数据内容：全段垂直堆叠（与巴阿一致，无子 Tab） -->
    <SubTabContent v-else :data="state.data" :loading="false" />
  </div>
</template>

<script setup lang="ts">
  /**
   * CountryDashboard - 按国家聚合展示的仪表盘（6 国统一入口）
   *
   * 设计（与巴阿一致）：
   *   - **无顶部子 Tab 按钮组**，所有段（上游/中游/下游/出口）由 SubTabContent 垂直堆叠
   *   - 段折叠/展开由 ChainSection 标题栏控制（参考 BrazilDashboard / ArgentinaDashboard）
   *   - 数据在 onMounted 时通过 aggregateCountryData 加载
   */
  defineOptions({ name: 'CountryDashboard' })

  import { reactive, onMounted, watch } from 'vue'
  import type { CountryId, CountryAggregatedData, DataLoadState } from '@/types/cattle-global'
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

  // ── 响应式状态 ──

  const state = reactive<DataLoadState<CountryAggregatedData>>({
    data: null,
    loading: false,
    error: null,
    emptyReason: null
  })

  // ── 数据加载 ──

  /** 加载国家聚合数据 */
  async function loadData(): Promise<void> {
    state.loading = true
    state.error = null
    state.emptyReason = null

    try {
      const data = await aggregateCountryData(props.countryId, props.dateStart, props.dateEnd)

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
      data.price.prices === null &&
      data.production.stacked.length === 0 &&
      data.production.area.length === 0 &&
      data.production.dualLine.length === 0 &&
      data.production.weekly.length === 0 &&
      data.trade.mixed.length === 0 &&
      data.trade.partners.length === 0 &&
      data.trade.netTrade.length === 0 &&
      data.midstream.slaughter === null &&
      data.midstream.inventory === null
    )
  }

  // ── 生命周期 ──

  onMounted(() => {
    loadData()
  })

  // 监听 countryId 或日期范围变化，重新加载数据
  watch(
    () => [props.countryId, props.dateStart, props.dateEnd],
    () => {
      state.data = null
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

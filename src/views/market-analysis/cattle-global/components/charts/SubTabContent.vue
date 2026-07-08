<template>
  <div class="sub-tab-content">
    <!-- D2: 截断/跨源失败告警 -->
    <el-alert
      v-for="(warning, idx) in warnings"
      :key="idx"
      :title="warning"
      type="warning"
      show-icon
      :closable="false"
      class="sub-tab-content__alert"
    />

    <!-- 空状态 -->
    <div v-if="!data && !loading" class="sub-tab-content__empty">
      <ElEmpty description="暂无数据" />
    </div>

    <!-- 加载中 -->
    <div v-else-if="loading" class="sub-tab-content__loading">
      <ElSkeleton :rows="4" animated />
    </div>

    <!-- 数据内容：使用 Transition 实现Tab切换动画 -->
    <Transition v-else-if="data" name="sub-tab-fade" mode="out-in">
      <div :key="subTab" class="sub-tab-content__body">
        <!-- Overview: KPI + 面积折线图 + 双Y轴混合图 -->
        <template v-if="subTab === 'overview'">
          <KpiCards v-if="data.overview.kpis.length" :items="data.overview.kpis" />
          <div class="sub-tab-content__grid">
            <ChartCard
              title="价格趋势"
              :option="buildAreaChart(filteredOverview!.priceTrend, '价格趋势', undefined, data.overview.priceTrendMeta)"
              :loading="false"
              :meta="data.overview.priceTrendMeta"
              height="360px"
            />
            <ChartCard
              title="屠宰量与产量"
              :option="buildDualAxisChart(
                toPricePoints(filteredOverview!.slaughterProduction, 'slaughter'),
                toPricePoints(filteredOverview!.slaughterProduction, 'production'),
                '屠宰量',
                '产量',
                undefined,
                undefined,
                '头',
                '吨',
                data.overview.slaughterProductionMeta
              )"
              :loading="false"
              :meta="data.overview.slaughterProductionMeta"
              height="360px"
            />
          </div>
        </template>

        <!-- Price: 多系列折线 + K线 + 月度热力图 -->
        <template v-else-if="subTab === 'price'">
          <div class="sub-tab-content__grid">
            <ChartCard
              title="分类价格对比"
              :option="buildMultiLineChart(filteredPrice!.multiLine, '分类价格对比', data.price.multiLineMeta)"
              :loading="false"
              :meta="data.price.multiLineMeta"
              height="360px"
            />
            <!-- D8: K线图仅在有数据时展示 -->
            <ChartCard
              v-if="filteredPrice!.ohlc.length > 0"
              title="期货K线"
              :option="buildCandlestickChart(filteredPrice!.ohlc, undefined, data.price.ohlcMeta, data.price.ohlcMeta.unit)"
              :loading="false"
              :meta="data.price.ohlcMeta"
              height="360px"
            />
            <div v-else class="sub-tab-content__no-data-card">
              <ElEmpty description="该国暂无期货K线数据" :image-size="80" />
            </div>
          </div>
          <!-- D7: 月度热力图替代日历热力图 -->
          <ChartCard
            title="价格月度热力图"
            :option="buildMonthlyHeatmap(filteredPrice!.calendarHeatmap, '价格月度热力图', data.price.calendarHeatmapMeta)"
            :loading="false"
            :meta="data.price.calendarHeatmapMeta"
            height="400px"
          />
        </template>

        <!-- Production: 堆叠柱状 + 面积折线 + 双折线对比 -->
        <template v-else-if="subTab === 'production'">
          <ChartCard
            title="分类屠宰量"
            :option="buildStackedBarChart(filteredProduction!.stacked, data.production.stackedMeta)"
            :loading="false"
            :meta="data.production.stackedMeta"
            height="360px"
          />
          <div class="sub-tab-content__grid">
            <ChartCard
              title="存栏趋势"
              :option="buildAreaChart(filteredProduction!.area, '存栏趋势', '#22c55e', data.production.areaMeta)"
              :loading="false"
              :meta="data.production.areaMeta"
              height="360px"
            />
            <ChartCard
              v-if="filteredProduction!.dualLine.length >= 2"
              title="存栏 vs 出栏"
              :option="buildDualLineChart(
                filteredProduction!.dualLine[0],
                filteredProduction!.dualLine[1],
                undefined,
                undefined,
                data.production.dualLineMeta
              )"
              :loading="false"
              :meta="data.production.dualLineMeta"
              height="360px"
            />
            <ChartCard
              v-else
              title="存栏 vs 出栏"
              :option="{}"
              :loading="false"
              error="暂无存栏/出栏对比数据"
              height="360px"
            />
          </div>
        </template>

        <!-- Trade: 正负柱状 + 矩形树图 + 堆叠柱状 -->
        <template v-else-if="subTab === 'trade'">
          <div class="sub-tab-content__grid">
            <ChartCard
              title="净出口额"
              :option="buildDivergingBarChart(filteredTrade!.netTrade, data.trade.netTradeMeta)"
              :loading="false"
              :meta="data.trade.netTradeMeta"
              height="360px"
            />
            <ChartCard
              title="出口目的地分布"
              :option="buildTreemapChart(filteredTrade!.partners, '出口目的地', data.trade.partnersMeta)"
              :loading="false"
              :meta="data.trade.partnersMeta"
              height="360px"
            />
          </div>
          <ChartCard
            title="进出口堆叠"
            :option="buildStackedBarChart(toProductionStack(filteredTrade!.mixed), data.trade.mixedMeta)"
            :loading="false"
            :meta="data.trade.mixedMeta"
            height="360px"
          />
        </template>
      </div>
    </Transition>
  </div>
</template>

<script setup lang="ts">
  /**
   * SubTabContent - 子 Tab 内容容器
   *
   * 根据 subTab 类型（overview/price/production/trade）渲染对应的图表组合。
   * 使用 echarts-builder 中的纯函数构建 ECharts Option，通过 ChartTableCard 渲染。
   *
   * v2.2 优化：
   *   - ChartCard → ChartTableCard（支持图表/表格切换 + 放大弹窗 + 下载）
   *   - 所有图表构造器已内置 dataZoom + tooltip cross
   */
  defineOptions({ name: 'SubTabContent' })

  import { ref, computed } from 'vue'
  import type { CountryAggregatedData, SubTabName, PricePoint, ProductionItem, ProductionStackItem, TradeFlowItem } from '@/types/cattle-global'
  import {
    buildAreaChart,
    buildDualAxisChart,
    buildCandlestickChart,
    buildStackedBarChart,
    buildTreemapChart,
    buildDivergingBarChart,
    buildMonthlyHeatmap,
    buildMultiLineChart,
    buildDualLineChart
  } from '@/utils/cattle-global/echarts-builder'
  // PR-3 (A5): 直接 import _shared/ChartTableCard，跳过 compat 壳
  import ChartCard from '../../../_shared/ChartTableCard.vue'
  import KpiCards from './KpiCards.vue'

  const props = defineProps<{
    /** 国家聚合数据 */
    data: CountryAggregatedData | null
    /** 当前子 Tab */
    subTab: SubTabName
    /** 是否加载中 */
    loading: boolean
    /** D2: 截断/跨源失败告警 */
    warnings?: string[]
    /** 显示日期范围起始（YYYY-MM-DD），null 表示不限 */
    dateStart?: string | null
    /** 显示日期范围结束（YYYY-MM-DD），null 表示不限 */
    dateEnd?: string | null
  }>()

  // ── 日期过滤 ──

  /** 按全局日期范围过滤 PricePoint 数组 */
  function filterByDate<T extends { date: string }>(items: T[]): T[] {
    const start = props.dateStart
    const end = props.dateEnd
    if (!start && !end) return items
    return items.filter((item) => {
      if (start && item.date < start) return false
      if (end && item.date > end) return false
      return true
    })
  }

  /** 过滤后的 Overview 数据 */
  const filteredOverview = computed(() => {
    if (!props.data) return null
    return {
      kpis: props.data.overview.kpis, // KPI 不过滤，始终显示最新
      priceTrend: filterByDate(props.data.overview.priceTrend),
      slaughterProduction: filterByDate(props.data.overview.slaughterProduction),
      inventory: filterByDate(props.data.overview.inventory),
    }
  })

  /** 过滤后的 Price 数据 */
  const filteredPrice = computed(() => {
    if (!props.data) return null
    return {
      multiLine: props.data.price.multiLine.map(s => ({
        ...s,
        data: filterByDate(s.data),
      })),
      ohlc: filterByDate(props.data.price.ohlc),
      calendarHeatmap: filterByDate(props.data.price.calendarHeatmap),
    }
  })

  /** 过滤后的 Production 数据 */
  const filteredProduction = computed(() => {
    if (!props.data) return null
    return {
      stacked: filterByDate(props.data.production.stacked),
      area: filterByDate(props.data.production.area),
      dualLine: props.data.production.dualLine.map(s => ({
        ...s,
        data: filterByDate(s.data),
      })),
    }
  })

  /** 过滤后的 Trade 数据 */
  const filteredTrade = computed(() => {
    if (!props.data) return null
    return {
      mixed: filterByDate(props.data.trade.mixed),
      partners: props.data.trade.partners, // 贸易伙伴不过滤
      netTrade: filterByDate(props.data.trade.netTrade),
    }
  })

  // ── 数据提取辅助函数 ──

  /**
   * 从 ProductionItem 数组中提取指定字段为 PricePoint[]
   */
  function toPricePoints(items: ProductionItem[], field: 'slaughter' | 'production' | 'inventory'): PricePoint[] {
    return items.map(item => ({
      date: item.date,
      value: item[field] ?? 0
    }))
  }

  /**
   * 将 TradeFlowItem[] 转为 ProductionStackItem[]（用于堆叠柱状图）
   * 每个日期的 exportValue/importValue 作为两个分类
   */
  function toProductionStack(items: TradeFlowItem[]): ProductionStackItem[] {
    return items.map(item => ({
      date: item.date,
      categories: {
        '出口额': item.exportValue ?? 0,
        '进口额': item.importValue ?? 0
      }
    }))
  }
</script>

<style scoped lang="scss">
  .sub-tab-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .sub-tab-content__alert {
    margin-bottom: 0;
  }

  .sub-tab-content__no-data-card {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 360px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: var(--radius-lg, 12px);
  }

  .sub-tab-content__body {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .sub-tab-content__grid {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .sub-tab-content__empty,
  .sub-tab-content__loading {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 300px;
  }

  // ── Tab 切换过渡动画 ──

  .sub-tab-fade-enter-active,
  .sub-tab-fade-leave-active {
    transition: opacity 0.2s ease, transform 0.2s ease;
  }

  .sub-tab-fade-enter-from {
    opacity: 0;
    transform: translateY(8px);
  }

  .sub-tab-fade-leave-to {
    opacity: 0;
    transform: translateY(-4px);
  }
</style>

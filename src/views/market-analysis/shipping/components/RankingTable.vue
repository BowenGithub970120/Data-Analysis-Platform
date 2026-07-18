<!--
  RankingTable — 海运运价涨跌幅排行表

  使用 Element Plus el-table，支持排序，涨跌幅列带红涨绿跌颜色标记。
  默认按更新时间倒序排列。
-->
<template>
  <div class="shipping-ranking-table art-card">
    <div class="ranking-table__header">
      <h3 class="ranking-table__title">涨跌幅排行</h3>
      <span v-if="ranking.length" class="ranking-table__count"> 共 {{ ranking.length }} 条 </span>
    </div>

    <!-- 加载态 -->
    <div v-if="loading" class="ranking-table__body">
      <el-skeleton :rows="6" animated />
    </div>

    <!-- 空态 -->
    <div v-else-if="!ranking.length" class="ranking-table__body">
      <EmptyState title="暂无排行数据" description="请先触发数据采集" />
    </div>

    <!-- 表格 -->
    <el-table
      v-else
      :data="sortedRanking"
      stripe
      size="default"
      :default-sort="{ prop: 'priceDate', order: 'descending' }"
      max-height="520"
      class="ranking-table__el"
    >
      <!-- 航线名称 -->
      <el-table-column
        prop="routeName"
        label="航线名称"
        min-width="180"
        show-overflow-tooltip
        sortable="custom"
      >
        <template #default="{ row }">
          <div class="ranking-route">
            <span class="ranking-route__code">{{ row.routeCode }}</span>
            <span class="ranking-route__name">{{ row.routeName }}</span>
          </div>
        </template>
      </el-table-column>

      <!-- 数据源 -->
      <el-table-column prop="source" label="数据源" width="100" align="center" sortable="custom">
        <template #default="{ row }">
          <el-tag size="small" type="info" effect="plain">
            {{ row.source }}
          </el-tag>
        </template>
      </el-table-column>

      <!-- 最新值 -->
      <el-table-column prop="indexValue" label="最新值" width="120" align="right" sortable="custom">
        <template #default="{ row }">
          <span class="ranking-value">
            {{ formatValue(row.indexValue, row.unit) }}
          </span>
        </template>
      </el-table-column>

      <!-- 上期值 -->
      <el-table-column prop="prevValue" label="上期值" width="120" align="right" sortable="custom">
        <template #default="{ row }">
          <span class="ranking-prev">
            {{ row.prevValue != null ? formatValue(row.prevValue, row.unit) : '—' }}
          </span>
        </template>
      </el-table-column>

      <!-- 环比变化率 -->
      <el-table-column
        prop="changePct"
        label="环比变化"
        width="120"
        align="right"
        sortable="custom"
      >
        <template #default="{ row }">
          <span v-if="row.changePct != null" :class="changeClass(row.changePct)">
            <i :class="changeIcon(row.changePct)" class="ranking-change__icon" />
            {{ formatPercent(row.changePct) }}
          </span>
          <span v-else class="ranking-change--flat">—</span>
        </template>
      </el-table-column>

      <!-- 更新时间 -->
      <el-table-column
        prop="priceDate"
        label="更新时间"
        width="130"
        align="center"
        sortable="custom"
      >
        <template #default="{ row }">
          <span class="ranking-date">{{ row.priceDate }}</span>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
  /**
   * RankingTable — 海运运价涨跌幅排行表
   *
   * 展示航线涨跌幅排行，红涨绿跌，默认按更新时间倒序。
   */
  import { computed } from 'vue'
  import EmptyState from '@/views/market-analysis/_shared/EmptyState.vue'
  import type { LatestPrice } from '@/types/shipping'

  defineOptions({ name: 'ShippingRankingTable' })

  const props = defineProps<{
    /** 排行数据 */
    ranking: LatestPrice[]
    /** 加载状态 */
    loading?: boolean
  }>()

  /** 默认按更新时间倒序排列 */
  const sortedRanking = computed(() => {
    return [...props.ranking].sort((a, b) => {
      return b.priceDate.localeCompare(a.priceDate)
    })
  })

  /** 格式化数值 */
  function formatValue(value: number, _unit: string): string {
    if (value == null) return '—'
    if (Math.abs(value) >= 10000) {
      return value.toLocaleString('en-US', { maximumFractionDigits: 0 })
    }
    return value.toLocaleString('en-US', { maximumFractionDigits: 2 })
  }

  /** 格式化百分比 */
  function formatPercent(value: number): string {
    if (value == null) return '—'
    const sign = value > 0 ? '+' : ''
    return `${sign}${(value * 100).toFixed(2)}%`
  }

  /** 涨跌 CSS 类 */
  function changeClass(changePct: number | null): string {
    if (changePct == null) return 'ranking-change--flat'
    if (changePct > 0) return 'ranking-change--up'
    if (changePct < 0) return 'ranking-change--down'
    return 'ranking-change--flat'
  }

  /** 涨跌图标 */
  function changeIcon(changePct: number | null): string {
    if (changePct == null) return ''
    if (changePct > 0) return 'ri:arrow-up-line'
    if (changePct < 0) return 'ri:arrow-down-line'
    return ''
  }
</script>

<style scoped lang="scss">
  .shipping-ranking-table {
    padding: 16px;
  }

  .ranking-table__header {
    display: flex;
    gap: 10px;
    align-items: baseline;
    margin-bottom: 12px;
  }

  .ranking-table__title {
    margin: 0;
    font-size: 15px;
    font-weight: 600;
    color: var(--text-primary, #303133);
  }

  .ranking-table__count {
    font-size: 12px;
    color: var(--text-muted, #909399);
  }

  .ranking-table__body {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    padding: 24px;
  }

  .ranking-table__el {
    width: 100%;
  }

  // 航线列
  .ranking-route {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .ranking-route__code {
    font-size: 12px;
    font-weight: 500;
    color: var(--text-primary, #303133);
  }

  .ranking-route__name {
    overflow: hidden;
    font-size: 11px;
    color: var(--text-muted, #909399);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  // 数值列
  .ranking-value {
    font-size: 13px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--text-primary, #303133);
  }

  .ranking-prev {
    font-size: 12px;
    font-variant-numeric: tabular-nums;
    color: var(--text-muted, #909399);
  }

  // 涨跌幅列
  .ranking-change__icon {
    font-size: 12px;
    vertical-align: -1px;
  }

  .ranking-change--up {
    font-size: 13px;
    font-weight: 500;
    color: var(--art-error, #ef4444);
  }

  .ranking-change--down {
    font-size: 13px;
    font-weight: 500;
    color: var(--art-success, #22c55e);
  }

  .ranking-change--flat {
    font-size: 13px;
    color: var(--text-muted, #909399);
  }

  // 日期列
  .ranking-date {
    font-size: 12px;
    font-variant-numeric: tabular-nums;
    color: var(--text-muted, #909399);
  }
</style>

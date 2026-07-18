<!--
  RankingTable — 海运运价涨跌幅排行表

  展示所有路线按涨跌幅排行的表格，包含：
  排名、路线名称、最新值、前值、涨跌幅（红涨绿跌带箭头）、数据源。
-->
<template>
  <div class="shipping-ranking-table">
    <div v-if="loading" class="shipping-ranking-table__loading">
      <el-skeleton :rows="4" animated />
    </div>
    <div v-else-if="!sortedData.length" class="shipping-ranking-table__empty"> 暂无排行数据 </div>
    <el-table
      v-else
      :data="sortedData"
      stripe
      size="small"
      style="width: 100%"
      :header-cell-style="{
        background: 'var(--bg-secondary, #f5f7fa)',
        color: 'var(--text-secondary, #606266)',
        fontSize: '12px',
        fontWeight: 600
      }"
    >
      <el-table-column prop="rank" label="排名" width="60" align="center">
        <template #default="{ $index }">
          <span class="shipping-ranking-table__rank">{{ $index + 1 }}</span>
        </template>
      </el-table-column>

      <el-table-column prop="routeName" label="路线" min-width="140">
        <template #default="{ row }">
          <div class="shipping-ranking-table__route">
            <span class="shipping-ranking-table__route-name">{{ row.routeName }}</span>
            <el-tag size="small" type="info" effect="plain">{{ row.source }}</el-tag>
          </div>
        </template>
      </el-table-column>

      <el-table-column prop="indexValue" label="最新值" width="100" align="right">
        <template #default="{ row }">
          <span class="shipping-ranking-table__value">
            {{ formatValue(row.indexValue) }}
            <span class="shipping-ranking-table__unit">{{ row.unit }}</span>
          </span>
        </template>
      </el-table-column>

      <el-table-column prop="prevValue" label="前值" width="100" align="right">
        <template #default="{ row }">
          <span class="shipping-ranking-table__prev">
            {{ row.prevValue != null ? formatValue(row.prevValue) : '-' }}
          </span>
        </template>
      </el-table-column>

      <el-table-column prop="changePct" label="涨跌幅" width="110" align="right">
        <template #default="{ row }">
          <span :class="['shipping-ranking-table__change', changeClass(row.changePct)]">
            <i v-if="changeIcon(row.changePct)" :class="changeIcon(row.changePct)" />
            {{ formatChange(row.changePct) }}
          </span>
        </template>
      </el-table-column>

      <el-table-column prop="priceDate" label="日期" width="110" align="center">
        <template #default="{ row }">
          <span class="shipping-ranking-table__date">{{ row.priceDate }}</span>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { LatestPrice } from '@/types/shipping'

  defineOptions({ name: 'ShippingRankingTable' })

  const props = defineProps<{
    ranking: LatestPrice[]
    loading?: boolean
  }>()

  // 按涨跌幅降序排列（null 排最后）
  const sortedData = computed(() => {
    return [...props.ranking].sort((a, b) => {
      const aPct = a.changePct ?? -Infinity
      const bPct = b.changePct ?? -Infinity
      return bPct - aPct
    })
  })

  function formatValue(v: number): string {
    if (v == null || isNaN(Number(v))) return '-'
    const n = Number(v)
    if (n >= 10000) return (n / 1000).toFixed(1) + 'K'
    return n.toLocaleString('en-US', { maximumFractionDigits: 2 })
  }

  function formatChange(pct: number | null): string {
    if (pct == null || isNaN(Number(pct))) return '-'
    return (Number(pct) * 100).toFixed(2) + '%'
  }

  function changeClass(pct: number | null): string {
    if (pct == null || isNaN(Number(pct))) return 'shipping-ranking-table__change--flat'
    return pct > 0
      ? 'shipping-ranking-table__change--up'
      : pct < 0
        ? 'shipping-ranking-table__change--down'
        : 'shipping-ranking-table__change--flat'
  }

  function changeIcon(pct: number | null): string | null {
    if (pct == null || isNaN(Number(pct))) return null
    return pct > 0 ? 'ri-arrow-up-line' : pct < 0 ? 'ri-arrow-down-line' : null
  }
</script>

<style scoped lang="scss">
  .shipping-ranking-table {
    width: 100%;
  }

  .shipping-ranking-table__loading,
  .shipping-ranking-table__empty {
    padding: 16px;
    font-size: 13px;
    color: var(--text-muted, #909399);
    text-align: center;
  }

  .shipping-ranking-table__rank {
    font-weight: 600;
    color: var(--text-secondary, #606266);
  }

  .shipping-ranking-table__route {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .shipping-ranking-table__route-name {
    overflow: hidden;
    font-weight: 500;
    color: var(--text-primary, #303133);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .shipping-ranking-table__value {
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--text-primary, #303133);
  }

  .shipping-ranking-table__unit {
    margin-left: 2px;
    font-size: 11px;
    color: var(--text-muted, #909399);
  }

  .shipping-ranking-table__prev {
    font-variant-numeric: tabular-nums;
    color: var(--text-muted, #909399);
  }

  .shipping-ranking-table__change {
    display: inline-flex;
    gap: 2px;
    align-items: center;
    font-weight: 500;

    &--up {
      color: var(--art-error, #ef4444); // 红涨
    }

    &--down {
      color: var(--art-success, #22c55e); // 绿跌
    }

    &--flat {
      color: var(--text-muted, #909399);
    }
  }

  .shipping-ranking-table__date {
    font-size: 12px;
    color: var(--text-muted, #909399);
  }
</style>

<template>
  <div>
    <!-- 持仓面板 -->
    <div class="pt-positions glass-card">
      <div class="pt-section-header">
        <h3><i class="ri-funds-box-line"></i> 持仓明细</h3>
        <el-button size="small" text @click="$emit('refresh')">
          <i class="ri-refresh-line"></i> 刷新
        </el-button>
      </div>

      <QuantEmptyState
        v-if="!selectedAccountId"
        type="search"
        title="请先选择账户"
        description="选择账户后查看持仓明细"
        icon="ri-funds-box-line"
      />
      <QuantEmptyState v-else-if="loading" type="loading" />
      <QuantEmptyState
        v-else-if="positions.length === 0"
        type="no-data"
        title="暂无持仓"
        description="下单成交后将在此显示持仓"
        icon="ri-funds-box-line"
      />
      <el-table v-else :data="positions" size="small" stripe>
        <el-table-column label="标的" min-width="100">
          <template #default="{ row }">
            <strong>{{ row.symbol }}</strong>
          </template>
        </el-table-column>
        <el-table-column label="持仓量" width="100" align="right">
          <template #default="{ row }">
            {{ row.quantity }}
          </template>
        </el-table-column>
        <el-table-column label="成本价" width="100" align="right">
          <template #default="{ row }">
            {{ row.avg_cost != null ? row.avg_cost.toFixed(2) : '-' }}
          </template>
        </el-table-column>
        <el-table-column label="现价" width="100" align="right">
          <template #default="{ row }">
            {{ row.current_price != null ? row.current_price.toFixed(2) : '-' }}
          </template>
        </el-table-column>
        <el-table-column label="市值" width="120" align="right">
          <template #default="{ row }">
            {{
              row.market_value != null
                ? row.market_value.toLocaleString('zh-CN', { minimumFractionDigits: 2 })
                : '-'
            }}
          </template>
        </el-table-column>
        <el-table-column label="未实现盈亏" width="130" align="right">
          <template #default="{ row }">
            <span class="pt-pnl" :class="row.unrealized_pnl >= 0 ? 'up' : 'down'">
              {{ formatPnl(row.unrealized_pnl) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="收益率" width="100" align="right">
          <template #default="{ row }">
            <span class="pt-pnl" :class="row.unrealized_pnl_pct >= 0 ? 'up' : 'down'">
              {{ formatPct(row.unrealized_pnl_pct) }}
            </span>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup lang="ts">
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import type { PaperPosition } from '../types'

  defineOptions({ name: 'PaperTradePositionPanel' })

  defineProps<{
    selectedAccountId: string
    positions: PaperPosition[]
    loading: boolean
  }>()

  defineEmits<{
    (e: 'refresh'): void
  }>()

  // ── 格式化 ──
  function formatPnl(v: number | null | undefined): string {
    if (v == null) return '-'
    return `${v >= 0 ? '+' : ''}${v.toFixed(2)}`
  }

  function formatPct(v: number | null | undefined): string {
    if (v == null) return '-'
    return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`
  }
</script>

<style lang="scss" scoped>
  @use '../../../../quant-common' as *;

  .pt-positions {
    padding: 16px;
  }

  .pt-section-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 12px;

    h3 {
      display: flex;
      gap: 6px;
      align-items: center;
      font-size: 15px;
      font-weight: 600;
    }
  }

  .pt-pnl {
    font-family: var(--font-mono);
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }

  // 涨跌色（A股：红涨绿跌）
  .up {
    color: var(--art-error);
  }

  .down {
    color: var(--art-success);
  }
</style>

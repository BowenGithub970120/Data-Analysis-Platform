<template>
  <div class="trade-table glass-card">
    <div class="trade-table__head">
      <div>
        <h3 class="panel-title">交易记录</h3>
        <p class="panel-subtitle">支持按方向与盈亏筛选，并导出当前结果。</p>
      </div>
      <div class="trade-table__actions">
        <el-select v-model="sideFilter" size="small" class="trade-select">
          <el-option label="全部方向" value="all" />
          <el-option label="仅买入" value="buy" />
          <el-option label="仅卖出" value="sell" />
        </el-select>
        <el-select v-model="pnlFilter" size="small" class="trade-select">
          <el-option label="全部盈亏" value="all" />
          <el-option label="仅盈利" value="profit" />
          <el-option label="仅亏损" value="loss" />
        </el-select>
        <el-button size="small" :disabled="filteredTrades.length === 0" @click="exportTrades">
          <i class="ri-download-line"></i>
          导出明细
        </el-button>
      </div>
    </div>

    <div v-if="trades.length > 0" class="trade-summary">
      <div class="trade-summary__item">
        <span>总笔数</span>
        <strong>{{ trades.length }}</strong>
      </div>
      <div class="trade-summary__item">
        <span>筛选后</span>
        <strong>{{ filteredTrades.length }}</strong>
      </div>
      <div class="trade-summary__item">
        <span>总盈亏</span>
        <strong :class="summaryPnl >= 0 ? 'pnl-up' : 'pnl-down'"
          >{{ summaryPnl >= 0 ? '+' : '' }}{{ summaryPnl.toFixed(2) }}</strong
        >
      </div>
      <div class="trade-summary__item">
        <span>总佣金</span>
        <strong>{{ summaryCommission.toFixed(2) }}</strong>
      </div>
      <div class="trade-summary__item">
        <span>胜率</span>
        <strong>{{ winRate.toFixed(1) }}%</strong>
      </div>
      <div class="trade-summary__item">
        <span>盈亏因子</span>
        <strong>{{ profitFactor.toFixed(2) }}</strong>
      </div>
      <div class="trade-summary__item">
        <span>平均单笔</span>
        <strong :class="avgPnl >= 0 ? 'pnl-up' : 'pnl-down'"
          >{{ avgPnl >= 0 ? '+' : '' }}{{ avgPnl.toFixed(2) }}</strong
        >
      </div>
      <div class="trade-summary__item">
        <span>平均持仓</span>
        <strong>{{ avgHoldingDays.toFixed(1) }} 天</strong>
      </div>
      <div class="trade-summary__item">
        <span>最大盈利</span>
        <strong class="pnl-up">{{
          maxProfitTrade ? `+${maxProfitTrade.pnl.toFixed(2)}` : '-'
        }}</strong>
      </div>
      <div class="trade-summary__item">
        <span>最大亏损</span>
        <strong class="pnl-down">{{ maxLossTrade ? maxLossTrade.pnl.toFixed(2) : '-' }}</strong>
      </div>
      <div class="trade-summary__item trade-summary__item--accent">
        <span>总成交额</span>
        <strong>¥{{ totalAmount.toLocaleString() }}</strong>
      </div>
      <div class="trade-summary__item trade-summary__item--accent">
        <span>成本占比</span>
        <strong>{{
          summaryPnl !== 0 ? `${(Math.abs(summaryCommission / summaryPnl) * 100).toFixed(1)}%` : '-'
        }}</strong>
      </div>
      <div class="trade-summary__item trade-summary__item--accent">
        <span>买卖结构</span>
        <strong
          >{{ trades.filter((item) => item.side === 'buy').length }} /
          {{ trades.filter((item) => item.side === 'sell').length }}</strong
        >
      </div>
      <div class="trade-summary__item trade-summary__item--accent">
        <span>盈利笔数</span>
        <strong>{{ filteredTrades.filter((item) => item.pnl > 0).length }}</strong>
      </div>
      <div class="trade-summary__item trade-summary__item--accent">
        <span>亏损笔数</span>
        <strong>{{ filteredTrades.filter((item) => item.pnl < 0).length }}</strong>
      </div>
    </div>

    <div v-if="filteredTrades.length > 0" class="table-wrapper">
      <el-table
        :data="paginatedTrades"
        stripe
        width="100%"
        table-layout="auto"
        :header-cell-style="headerCellStyle"
        :cell-style="cellStyle"
        style="width: 100%"
      >
        <el-table-column prop="date" label="日期" min-width="110" fixed />
        <el-table-column prop="side" label="方向" min-width="80">
          <template #default="{ row }">
            <span :class="row.side === 'buy' ? 'side-buy' : 'side-sell'">
              {{ row.side === 'buy' ? '买入' : '卖出' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="price" label="价格" min-width="100">
          <template #default="{ row }"> ¥{{ row.price.toFixed(2) }} </template>
        </el-table-column>
        <el-table-column prop="volume" label="数量" min-width="80">
          <template #default="{ row }">
            {{ row.volume.toLocaleString() }}
          </template>
        </el-table-column>
        <el-table-column prop="amount" label="金额" min-width="120">
          <template #default="{ row }"> ¥{{ row.amount.toLocaleString() }} </template>
        </el-table-column>
        <el-table-column prop="commission" label="佣金" min-width="90">
          <template #default="{ row }"> ¥{{ row.commission.toFixed(2) }} </template>
        </el-table-column>
        <el-table-column prop="pnl" label="盈亏" min-width="100">
          <template #default="{ row }">
            <span v-if="row.pnl !== 0" :class="row.pnl > 0 ? 'pnl-up' : 'pnl-down'">
              {{ row.pnl > 0 ? '+' : '' }}{{ row.pnl.toFixed(2) }}
            </span>
            <span v-else class="text-muted">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="pnl_rate" label="收益率" min-width="90">
          <template #default="{ row }">
            <span v-if="row.pnl_rate !== 0" :class="row.pnl_rate > 0 ? 'pnl-up' : 'pnl-down'">
              {{ row.pnl_rate > 0 ? '+' : '' }}{{ row.pnl_rate.toFixed(2) }}%
            </span>
            <span v-else class="text-muted">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="holding_days" label="持仓天数" min-width="100">
          <template #default="{ row }">
            <span v-if="row.holding_days">{{ row.holding_days }}天</span>
            <span v-else class="text-muted">-</span>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrapper">
        <span class="pagination-info"> 共 {{ filteredTrades.length }} 条记录 </span>
        <el-pagination
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :total="filteredTrades.length"
          layout="prev, pager, next"
          background
        />
      </div>
    </div>

    <div v-else class="empty-state">
      <i class="ri-file-list-3-line"></i>
      <p>暂无符合筛选条件的交易记录</p>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, watch } from 'vue'

  type TradeRow = {
    date: string
    side: 'buy' | 'sell'
    price: number
    volume: number
    amount: number
    commission: number
    pnl: number
    pnl_rate: number
    holding_days?: number
  }

  const props = defineProps<{
    trades: TradeRow[]
  }>()

  const currentPage = ref(1)
  const pageSize = 20
  const sideFilter = ref<'all' | 'buy' | 'sell'>('all')
  const pnlFilter = ref<'all' | 'profit' | 'loss'>('all')

  const filteredTrades = computed(() => {
    return props.trades.filter((trade) => {
      const sideMatch = sideFilter.value === 'all' || trade.side === sideFilter.value
      const pnlMatch =
        pnlFilter.value === 'all' ||
        (pnlFilter.value === 'profit' && trade.pnl > 0) ||
        (pnlFilter.value === 'loss' && trade.pnl < 0)
      return sideMatch && pnlMatch
    })
  })

  const paginatedTrades = computed(() => {
    const start = (currentPage.value - 1) * pageSize
    return filteredTrades.value.slice(start, start + pageSize)
  })

  const summaryPnl = computed(() => filteredTrades.value.reduce((sum, item) => sum + item.pnl, 0))
  const summaryCommission = computed(() =>
    filteredTrades.value.reduce((sum, item) => sum + item.commission, 0)
  )
  const totalAmount = computed(() =>
    filteredTrades.value.reduce((sum, item) => sum + item.amount, 0)
  )
  const grossProfit = computed(() =>
    filteredTrades.value.filter((item) => item.pnl > 0).reduce((sum, item) => sum + item.pnl, 0)
  )
  const grossLoss = computed(() =>
    filteredTrades.value.filter((item) => item.pnl < 0).reduce((sum, item) => sum + item.pnl, 0)
  )
  const avgHoldingDays = computed(() => {
    const list = filteredTrades.value.filter(
      (item) => typeof item.holding_days === 'number' && Number.isFinite(item.holding_days)
    )
    if (!list.length) return 0
    return list.reduce((sum, item) => sum + Number(item.holding_days || 0), 0) / list.length
  })
  const avgPnl = computed(() =>
    filteredTrades.value.length ? summaryPnl.value / filteredTrades.value.length : 0
  )
  const maxProfitTrade = computed(() =>
    filteredTrades.value.reduce<TradeRow | null>(
      (best, item) => (!best || item.pnl > best.pnl ? item : best),
      null
    )
  )
  const maxLossTrade = computed(() =>
    filteredTrades.value.reduce<TradeRow | null>(
      (worst, item) => (!worst || item.pnl < worst.pnl ? item : worst),
      null
    )
  )
  const profitFactor = computed(() => {
    const lossAbs = Math.abs(grossLoss.value)
    if (lossAbs === 0) return grossProfit.value > 0 ? grossProfit.value : 0
    return grossProfit.value / lossAbs
  })
  const winRate = computed(() => {
    if (!filteredTrades.value.length) return 0
    const wins = filteredTrades.value.filter((item) => item.pnl > 0).length
    return (wins / filteredTrades.value.length) * 100
  })

  watch(
    () => [sideFilter.value, pnlFilter.value, props.trades.length],
    () => {
      currentPage.value = 1
    }
  )

  const exportTrades = () => {
    const headers = ['日期', '方向', '价格', '数量', '金额', '佣金', '盈亏', '收益率', '持仓天数']
    const rows = filteredTrades.value.map((item) => [
      item.date,
      item.side === 'buy' ? '买入' : '卖出',
      item.price,
      item.volume,
      item.amount,
      item.commission,
      item.pnl,
      `${item.pnl_rate}%`,
      item.holding_days ?? ''
    ])
    const csv = [headers, ...rows]
      .map((row) => row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(','))
      .join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `trade_details_${Date.now()}.csv`
    link.click()
    URL.revokeObjectURL(url)
  }

  const headerCellStyle = {
    backgroundColor: 'var(--el-table-header-bg-color, transparent)',
    color: 'var(--pt-text-header, #334155)',
    fontSize: '12px',
    fontWeight: '600',
    letterSpacing: '0.4px',
    borderBottom: '1px solid var(--el-table-border-color, rgba(0,0,0,0.08))'
  }

  const cellStyle = {
    color: 'var(--pt-text, #1e293b)',
    fontSize: '13px',
    borderBottom: '1px solid var(--el-table-border-color, rgba(0,0,0,0.06))'
  }
</script>

<style scoped>
  .trade-table {
    padding: 20px;
  }

  .trade-table__head {
    display: flex;
    gap: 16px;
    align-items: flex-start;
    justify-content: space-between;
    margin-bottom: 16px;
  }

  .trade-table__actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .panel-title {
    margin: 0;
    font-size: 16px;
    font-weight: 600;
    color: var(--pt-text, #1e293b);
  }

  .panel-subtitle {
    margin: 6px 0 0;
    font-size: 12px;
    color: var(--pt-text-sub, #475569);
  }

  .trade-summary {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 12px;
    margin-bottom: 16px;
    font-family: 'Segoe UI Variable Text', Aptos, 'Segoe UI', sans-serif;
  }

  .trade-summary__item--accent {
    background: rgb(59 130 246 / 8%);
    border-color: rgb(59 130 246 / 12%);
  }

  .trade-summary__item {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 12px 14px;
    background: var(--el-fill-color-light, rgb(0 0 0 / 3%));
    border: 1px solid var(--el-border-color-lighter, rgb(0 0 0 / 8%));
    border-radius: 12px;
  }

  .trade-summary__item span {
    font-size: 12px;
    font-weight: 600;
    color: var(--pt-text-sub, #475569);
    letter-spacing: 0.02em;
  }

  .trade-summary__item strong {
    font-family: 'Segoe UI Variable Text', Aptos, 'Segoe UI', sans-serif;
    font-size: 18px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    line-height: 1.2;
    color: var(--pt-text, #1e293b);
  }

  .table-wrapper {
    overflow-x: auto;
  }

  :deep(.el-table) {
    --el-table-bg-color: transparent;
    --el-table-tr-bg-color: transparent;
    --el-table-header-bg-color: var(--el-fill-color-lighter, rgb(0 0 0 / 3%));
    --el-table-row-hover-bg-color: var(--el-fill-color-light, rgb(0 0 0 / 4%));
    --el-table-border-color: var(--el-border-color-lighter, rgb(0 0 0 / 8%));

    color: var(--pt-text, #1e293b);
  }

  :deep(.el-table th.el-table__cell) {
    color: var(--pt-text-header, #334155);
    background-color: var(--el-fill-color-lighter, rgb(0 0 0 / 3%));
  }

  :deep(.el-table td.el-table__cell) {
    color: var(--pt-text, #1e293b);
    border-bottom: 1px solid var(--el-border-color-lighter, rgb(0 0 0 / 6%));
  }

  :deep(.el-table--striped .el-table__body tr.el-table__row--striped td.el-table__cell) {
    background: var(--el-fill-color-lighter, rgb(0 0 0 / 2%));
  }

  .side-buy {
    font-weight: 500;
    color: var(--art-error);
  }

  .side-sell {
    font-weight: 500;
    color: var(--art-success);
  }

  .pnl-up {
    font-weight: 500;
    color: var(--art-error);
  }

  .pnl-down {
    font-weight: 500;
    color: var(--art-success);
  }

  .text-muted {
    color: var(--pt-text-muted, #94a3b8);
  }

  .pagination-wrapper {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-top: 16px;
    margin-top: 16px;
    border-top: 1px solid var(--el-border-color-lighter, rgb(0 0 0 / 8%));
  }

  .pagination-info {
    font-size: 13px;
    color: var(--pt-text-muted, #94a3b8);
  }

  :deep(.el-pagination) {
    --el-pagination-bg-color: transparent;
    --el-pagination-text-color: var(--pt-text-sub, #475569);
    --el-pagination-button-disabled-bg-color: transparent;
    --el-pagination-hover-color: #3b82f6;
  }

  :deep(.el-pagination.is-background .el-pager li) {
    color: var(--pt-text-sub, #475569);
    background: var(--el-fill-color-light, rgb(0 0 0 / 5%));
    border: 1px solid var(--el-border-color-lighter, rgb(0 0 0 / 10%));
  }

  :deep(.el-pagination.is-background .el-pager li.is-active) {
    color: var(--text-inverse);
    background: var(--art-primary);
    border-color: var(--art-primary);
  }

  .empty-state {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 40px;
    color: var(--pt-text-muted, #94a3b8);
  }

  .empty-state i {
    margin-bottom: 12px;
    font-size: 48px;
  }

  .empty-state p {
    margin: 0;
    font-size: 14px;
  }

  .trade-select {
    width: 120px;
  }

  @media (width <= 640px) {
    .trade-select {
      width: 100%;
    }
  }
</style>

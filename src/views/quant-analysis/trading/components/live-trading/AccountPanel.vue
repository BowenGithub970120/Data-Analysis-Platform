<template>
  <div>
    <!-- 账户余额卡片 -->
    <div class="lt-account-balance glass-card">
      <div class="lt-section-header">
        <h3><i class="ri-wallet-3-line"></i> 账户资产</h3>
        <el-button size="small" text @click="$emit('refreshAccount')">
          <i class="ri-refresh-line"></i> 刷新
        </el-button>
      </div>
      <QuantEmptyState
        v-if="!selectedGatewayKey"
        type="search"
        title="请先选择网关"
        description='请先在"网关概览"中选择网关'
        icon="ri-router-line"
      />
      <template v-else>
        <el-row :gutter="16" class="lt-balance-cards">
          <el-col :xs="12" :sm="6">
            <div class="lt-balance-item">
              <span class="lt-balance-item__label">总资产</span>
              <strong class="lt-balance-item__value">{{
                formatBalance(accountInfo.total_balance)
              }}</strong>
            </div>
          </el-col>
          <el-col :xs="12" :sm="6">
            <div class="lt-balance-item">
              <span class="lt-balance-item__label">可用资金</span>
              <strong class="lt-balance-item__value is-ok">{{
                formatBalance(accountInfo.available)
              }}</strong>
            </div>
          </el-col>
          <el-col :xs="12" :sm="6">
            <div class="lt-balance-item">
              <span class="lt-balance-item__label">冻结资金</span>
              <strong class="lt-balance-item__value is-warn">{{
                formatBalance(accountInfo.frozen)
              }}</strong>
            </div>
          </el-col>
          <el-col :xs="12" :sm="6">
            <div class="lt-balance-item">
              <span class="lt-balance-item__label">未实现盈亏</span>
              <strong
                class="lt-balance-item__value"
                :class="pnlNumber(accountInfo.unrealized_pnl) >= 0 ? 'up' : 'down'"
              >
                {{ formatQuantPnl(pnlNumber(accountInfo.unrealized_pnl)) }}
              </strong>
            </div>
          </el-col>
        </el-row>
      </template>
    </div>

    <!-- 交易所账户管理 -->
    <div class="lt-account-exchanges glass-card">
      <div class="lt-section-header">
        <h3><i class="ri-bank-line"></i> 交易所账户</h3>
        <span class="text-sm text-gray-500">管理 API Key 凭证</span>
      </div>
      <QuantEmptyState v-if="exchangeLoading" type="loading" />
      <QuantEmptyState
        v-else-if="exchangeAccounts.length === 0"
        type="no-data"
        title="暂无交易所账户"
        icon="ri-bank-line"
        :primary-action="'添加账户'"
        :show-default-action="true"
        @primary-action="$emit('openAccountDialog')"
      />
      <el-table v-else :data="exchangeAccounts" size="small" stripe>
        <el-table-column label="交易所" min-width="100">
          <template #default="{ row }">
            <strong>{{ exchangeLabel(row.exchange_id) }}</strong>
          </template>
        </el-table-column>
        <el-table-column label="标签" min-width="100">
          <template #default="{ row }">{{ row.label || '-' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'connected' ? 'success' : 'info'" size="small">
              {{ row.status === 'connected' ? '已连接' : '未连接' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="测试网" width="80" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.is_testnet" type="warning" size="small">测试</el-tag>
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <el-button size="small" text type="primary" @click="$emit('testConnection', row.id)">
              <i class="ri-wifi-line"></i> 测试
            </el-button>
            <el-popconfirm title="确定删除此账户？" @confirm="$emit('removeAccount', row.id)">
              <template #reference>
                <el-button size="small" text type="danger">
                  <i class="ri-delete-bin-line"></i>
                </el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 持仓列表 -->
    <div class="lt-account-positions glass-card">
      <div class="lt-section-header">
        <h3><i class="ri-stock-line"></i> 持仓</h3>
      </div>
      <QuantEmptyState
        v-if="positions.length === 0"
        type="no-data"
        title="暂无持仓"
        icon="ri-stock-line"
      />
      <el-table v-else :data="positions" size="small" stripe>
        <el-table-column label="交易对" min-width="100">
          <template #default="{ row }"
            ><strong>{{ row.symbol }}</strong></template
          >
        </el-table-column>
        <el-table-column label="方向" width="70">
          <template #default="{ row }">
            <el-tag :type="row.side === 'long' ? 'danger' : 'success'" size="small">
              {{ row.side === 'long' ? '多' : '空' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="数量" width="80" align="right">
          <template #default="{ row }">{{ row.quantity ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="均价" width="100" align="right">
          <template #default="{ row }">{{ row.avg_price ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="未实现盈亏" width="120" align="right">
          <template #default="{ row }">
            <span :class="row.unrealized_pnl >= 0 ? 'up' : 'down'">
              {{ formatQuantPnl(row.unrealized_pnl) }}
            </span>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup lang="ts">
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import { formatQuantPnl } from '../../../quant-common'

  defineProps<{
    selectedGatewayKey: string
    exchangeLoading: boolean
    exchangeAccounts: {
      id: string
      exchange_id: string
      label: string
      status: string
      is_testnet: boolean
    }[]
    positions: Record<string, unknown>[]
    accountInfo: {
      total_balance: unknown
      available: unknown
      frozen: unknown
      unrealized_pnl: unknown
    }
  }>()

  defineEmits<{
    refreshAccount: []
    openAccountDialog: []
    testConnection: [id: string]
    removeAccount: [id: string]
  }>()

  function exchangeLabel(exchange: string) {
    const map: Record<string, string> = {
      binance: 'Binance',
      okx: 'OKX',
      bybit: 'Bybit',
      gate: 'Gate.io'
    }
    return map[exchange] || exchange || '-'
  }

  function formatBalance(value: unknown): string {
    const num = Number(value ?? 0)
    if (!Number.isFinite(num)) return '-'
    return num.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  }

  function pnlNumber(value: unknown): number {
    return Number(value ?? 0)
  }
</script>

<style lang="scss" scoped>
  @use '../../quant-analysis/quant-common' as *;

  .lt-account-balance,
  .lt-account-exchanges,
  .lt-account-positions {
    padding: 16px;
  }

  .lt-section-header {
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

  .lt-balance-cards {
    margin-top: 8px;
  }

  .lt-balance-item {
    padding: 16px;
    text-align: center;

    &__label {
      display: block;
      margin-bottom: 6px;
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }

    &__value {
      font-size: 18px;
      font-weight: 700;

      &.is-ok {
        color: var(--el-color-success, var(--art-success));
      }

      &.is-warn {
        color: var(--el-color-warning, var(--art-warning));
      }
    }
  }
</style>

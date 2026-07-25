<template>
  <div>
    <!-- 下单表单 -->
    <div class="lt-trading-form glass-card">
      <div class="lt-section-header">
        <h3><i class="ri-add-circle-line"></i> 快速下单</h3>
        <el-tag v-if="!selectedGatewayKey" type="warning" size="small">请先选择网关</el-tag>
      </div>
      <el-form :model="orderForm" label-width="80px" size="default" :disabled="!selectedGatewayKey">
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="交易对">
              <el-input v-model="orderForm.symbol" placeholder="如 000001.SZ" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="方向">
              <el-select v-model="orderForm.side" style="width: 100%">
                <el-option label="买入" value="buy" />
                <el-option label="卖出" value="sell" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="价格">
              <el-input-number v-model="orderForm.price" :step="0.01" :min="0" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="数量">
              <el-input-number v-model="orderForm.volume" :step="1" :min="1" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <div class="lt-trading-form__actions">
          <el-button
            type="danger"
            :loading="submittingOrder"
            :disabled="!orderForm.symbol || !selectedGatewayKey"
            @click="$emit('confirmBuy')"
          >
            <i class="ri-arrow-up-line"></i> 买入
          </el-button>
          <el-button
            type="success"
            :loading="submittingOrder"
            :disabled="!orderForm.symbol || !selectedGatewayKey"
            @click="$emit('confirmSell')"
          >
            <i class="ri-arrow-down-line"></i> 卖出
          </el-button>
        </div>
      </el-form>
    </div>

    <!-- 委托订单 -->
    <div class="lt-trading-orders glass-card">
      <div class="lt-section-header">
        <h3><i class="ri-file-list-3-line"></i> 委托订单</h3>
        <el-button size="small" text @click="$emit('refreshOrders')">
          <i class="ri-refresh-line"></i> 刷新
        </el-button>
      </div>
      <QuantEmptyState
        v-if="orders.length === 0"
        type="no-data"
        title="暂无委托订单"
        icon="ri-file-list-3-line"
      />
      <el-table v-else :data="orders" size="small" stripe>
        <el-table-column label="订单ID" min-width="120">
          <template #default="{ row }">{{ (row as Record<string, unknown>).order_id || '-' }}</template>
        </el-table-column>
        <el-table-column label="交易对" min-width="100">
          <template #default="{ row }"><strong>{{ (row as Record<string, unknown>).symbol || '-' }}</strong></template>
        </el-table-column>
        <el-table-column label="方向" width="70">
          <template #default="{ row }">
            <el-tag :type="(row as Record<string, unknown>).side === 'buy' ? 'danger' : 'success'" size="small">
              {{ (row as Record<string, unknown>).side === 'buy' ? '买' : '卖' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="价格" width="100" align="right">
          <template #default="{ row }">{{ (row as Record<string, unknown>).price ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="数量" width="80" align="right">
          <template #default="{ row }">{{ (row as Record<string, unknown>).volume ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="orderStatusType((row as Record<string, unknown>).status as string) as any" size="small">
              {{ orderStatusLabel((row as Record<string, unknown>).status as string) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="(row as Record<string, unknown>).status === 'pending' || (row as Record<string, unknown>).status === 'partial'"
              size="small"
              text
              type="danger"
              @click="$emit('cancelOrder', row as Record<string, unknown>)"
            >
              <i class="ri-close-circle-line"></i> 撤单
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup lang="ts">
// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'

defineProps<{
  selectedGatewayKey: string
  orderForm: { symbol: string; side: string; price: number; volume: number }
  submittingOrder: boolean
  orders: Record<string, unknown>[]
}>()

defineEmits<{
  confirmBuy: []
  confirmSell: []
  refreshOrders: []
  cancelOrder: [row: Record<string, unknown>]
}>()

function orderStatusType(status: string): '' | 'success' | 'warning' | 'danger' | 'info' {
  const map: Record<string, '' | 'success' | 'warning' | 'danger' | 'info'> = {
    filled: 'success', partial: 'warning', pending: 'info', cancelled: 'danger', rejected: 'danger',
  }
  return map[status] || 'info'
}

function orderStatusLabel(status: string) {
  const map: Record<string, string> = {
    filled: '已成', partial: '部成', pending: '待成', cancelled: '已撤', rejected: '废单',
  }
  return map[status] || status || '未知'
}
</script>

<style lang="scss" scoped>
@use '../../quant-analysis/quant-common' as *;

.lt-trading-form,
.lt-trading-orders {
  padding: 16px;
}

.lt-section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  h3 {
    font-size: 15px;
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 6px;
  }
}

.lt-trading-form__actions {
  display: flex;
  gap: 12px;
  margin-top: 12px;
  justify-content: flex-end;
}

@media (max-width: (768px - 1px)) {
  .lt-trading-form__actions {
    flex-direction: column;
  }
}
</style>

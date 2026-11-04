<template>
  <div>
    <!-- 下单面板 -->
    <div class="pt-order-form glass-card">
      <div class="pt-section-header">
        <h3><i class="ri-add-circle-line"></i> 下单</h3>
        <el-tag v-if="!selectedAccountId" type="warning" size="small">请先选择账户</el-tag>
      </div>
      <el-form
        :model="orderForm"
        label-width="80px"
        size="default"
        :disabled="!selectedAccountId"
        @submit.prevent
      >
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="标的代码">
              <el-input v-model="orderForm.symbol" placeholder="如 000001.SZ" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="方向">
              <el-radio-group v-model="orderForm.side">
                <el-radio-button value="buy">
                  <i class="ri-arrow-up-line"></i> 买入
                </el-radio-button>
                <el-radio-button value="sell">
                  <i class="ri-arrow-down-line"></i> 卖出
                </el-radio-button>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="订单类型">
              <el-select v-model="orderForm.order_type" style="width: 100%">
                <el-option label="市价单" value="market" />
                <el-option label="限价单" value="limit" />
                <el-option label="止损单" value="stop" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="数量">
              <el-input-number
                v-model="orderForm.quantity"
                :min="1"
                :step="100"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row v-if="orderForm.order_type !== 'market'" :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item v-if="orderForm.order_type === 'limit'" label="限价">
              <el-input-number
                v-model="orderForm.price"
                :min="0.01"
                :step="0.01"
                :precision="2"
                style="width: 100%"
              />
            </el-form-item>
            <el-form-item v-if="orderForm.order_type === 'stop'" label="止损价">
              <el-input-number
                v-model="orderForm.stop_price"
                :min="0.01"
                :step="0.01"
                :precision="2"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item v-if="orderForm.order_type === 'stop'" label="限价(可选)">
              <el-input-number
                v-model="orderForm.price"
                :min="0.01"
                :step="0.01"
                :precision="2"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>
        <div class="pt-order-form__actions">
          <el-button
            type="danger"
            :loading="submitting"
            :disabled="!canSubmit"
            @click="handleSubmitOrder('buy')"
          >
            <i class="ri-arrow-up-line"></i> 买入
          </el-button>
          <el-button
            type="success"
            :loading="submitting"
            :disabled="!canSubmit"
            @click="handleSubmitOrder('sell')"
          >
            <i class="ri-arrow-down-line"></i> 卖出
          </el-button>
        </div>
      </el-form>
    </div>

    <!-- 历史订单 -->
    <div class="pt-orders glass-card">
      <div class="pt-section-header">
        <h3><i class="ri-file-list-3-line"></i> 委托订单</h3>
        <el-button size="small" text @click="$emit('refreshOrders')">
          <i class="ri-refresh-line"></i> 刷新
        </el-button>
      </div>
      <QuantEmptyState
        v-if="!selectedAccountId"
        type="search"
        title="请先选择账户"
        description="选择账户后查看委托订单"
        icon="ri-file-list-3-line"
      />
      <QuantEmptyState v-else-if="ordersLoading" type="loading" />
      <QuantEmptyState
        v-else-if="orders.length === 0"
        type="no-data"
        title="暂无委托订单"
        icon="ri-file-list-3-line"
      />
      <el-table v-else :data="orders" size="small" stripe>
        <el-table-column label="时间" min-width="140">
          <template #default="{ row }">
            {{ formatTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="标的" min-width="100">
          <template #default="{ row }">
            <strong>{{ row.symbol }}</strong>
          </template>
        </el-table-column>
        <el-table-column label="方向" width="70">
          <template #default="{ row }">
            <el-tag :type="row.side === 'buy' ? 'danger' : 'success'" size="small">
              {{ row.side === 'buy' ? '买' : '卖' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="类型" width="80">
          <template #default="{ row }">
            {{ orderTypeLabel(row.order_type) }}
          </template>
        </el-table-column>
        <el-table-column label="数量" width="80" align="right">
          <template #default="{ row }">
            {{ row.quantity }}
          </template>
        </el-table-column>
        <el-table-column label="价格" width="90" align="right">
          <template #default="{ row }">
            {{ row.price != null ? row.price.toFixed(2) : '-' }}
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="成交数量" width="90" align="right">
          <template #default="{ row }">
            {{ row.filled_quantity }}
          </template>
        </el-table-column>
        <el-table-column label="成交价" width="90" align="right">
          <template #default="{ row }">
            {{ row.filled_price != null ? row.filled_price.toFixed(2) : '-' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="row.status === 'pending'"
              size="small"
              text
              type="danger"
              @click="$emit('cancelOrder', row.id)"
            >
              撤销
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import { formatQuantTime } from '../../../../quant-common'
  import type { PaperOrder, PaperOrderRecord } from '../types'

  defineOptions({ name: 'PaperTradeOrderPanel' })

  const props = defineProps<{
    selectedAccountId: string
    orders: PaperOrderRecord[]
    ordersLoading: boolean
    submitting: boolean
  }>()

  const emit = defineEmits<{
    (e: 'submitOrder', data: PaperOrder): void
    (e: 'cancelOrder', orderId: string): void
    (e: 'refreshOrders'): void
  }>()

  // ── 下单表单 ──
  const orderForm = ref<{
    symbol: string
    side: 'buy' | 'sell'
    order_type: 'market' | 'limit' | 'stop'
    quantity: number
    price?: number
    stop_price?: number
  }>({
    symbol: '',
    side: 'buy',
    order_type: 'market',
    quantity: 100,
    price: undefined,
    stop_price: undefined
  })

  const canSubmit = computed(() => {
    return !!props.selectedAccountId && !!orderForm.value.symbol && orderForm.value.quantity > 0
  })

  function handleSubmitOrder(side: 'buy' | 'sell'): void {
    const data: PaperOrder = {
      account_id: props.selectedAccountId,
      symbol: orderForm.value.symbol,
      side,
      order_type: orderForm.value.order_type,
      quantity: orderForm.value.quantity
    }
    if (orderForm.value.order_type !== 'market') {
      if (orderForm.value.price != null) data.price = orderForm.value.price
      if (orderForm.value.order_type === 'stop' && orderForm.value.stop_price != null) {
        data.stop_price = orderForm.value.stop_price
      }
    }
    emit('submitOrder', data)
    // 重置表单
    orderForm.value.symbol = ''
    orderForm.value.quantity = 100
    orderForm.value.price = undefined
    orderForm.value.stop_price = undefined
  }

  // ── 格式化 ──
  const formatTime = formatQuantTime

  function orderTypeLabel(type: string): string {
    const map: Record<string, string> = {
      market: '市价',
      limit: '限价',
      stop: '止损'
    }
    return map[type] || type
  }

  function statusLabel(status: string): string {
    const map: Record<string, string> = {
      pending: '待成交',
      filled: '已成交',
      cancelled: '已撤销',
      rejected: '已拒绝'
    }
    return map[status] || status
  }

  function statusTagType(status: string): 'warning' | 'success' | 'info' | 'danger' {
    const map: Record<string, 'warning' | 'success' | 'info' | 'danger'> = {
      pending: 'warning',
      filled: 'success',
      cancelled: 'info',
      rejected: 'danger'
    }
    return map[status] || 'info'
  }
</script>

<style lang="scss" scoped>
  @use '../../../../quant-common' as *;

  .pt-order-form {
    padding: 16px;

    &__actions {
      display: flex;
      gap: 10px;
      margin-top: 8px;
    }
  }

  .pt-orders {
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
</style>

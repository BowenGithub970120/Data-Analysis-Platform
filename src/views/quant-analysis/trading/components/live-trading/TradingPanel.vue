<template>
  <div>
    <!-- 下单表单 -->
    <div class="lt-trading-form glass-card">
      <div class="lt-section-header">
        <h3><i class="ri-add-circle-line"></i> 快速下单</h3>
        <el-tag v-if="!selectedGatewayKey" type="warning" size="small">请先选择网关</el-tag>
      </div>
      <!-- eslint-disable vue/no-mutating-props -- 既有双向表单绑定：父组件传入 orderForm 对象由子组件直接编辑，保留行为 -->
      <el-form
        ref="orderFormRef"
        :model="orderForm"
        :rules="orderRules"
        label-width="80px"
        size="default"
        :disabled="!selectedGatewayKey"
      >
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="交易对" prop="symbol">
              <el-input v-model="orderForm.symbol" placeholder="如 000001.SZ" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="方向" prop="side">
              <el-select v-model="orderForm.side" style="width: 100%">
                <el-option label="买入" value="buy" />
                <el-option label="卖出" value="sell" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="价格" prop="price">
              <el-input-number
                v-model="orderForm.price"
                :step="0.01"
                :min="0"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="数量" prop="volume">
              <el-input-number v-model="orderForm.volume" :step="1" :min="1" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <div class="lt-trading-form__actions">
          <el-button
            type="primary"
            :loading="submittingOrder"
            :disabled="!orderForm.symbol || !selectedGatewayKey"
            @click="requestOrder('buy')"
          >
            <i class="ri-arrow-up-line" aria-hidden="true"></i> 买入 BUY
          </el-button>
          <el-button
            class="lt-order-sell"
            :loading="submittingOrder"
            :disabled="!orderForm.symbol || !selectedGatewayKey"
            @click="requestOrder('sell')"
          >
            <i class="ri-arrow-down-line" aria-hidden="true"></i> 卖出 SELL
          </el-button>
        </div>
      </el-form>
      <!-- eslint-enable vue/no-mutating-props -->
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
        description="下单后委托会显示在这里，可在上方「快速下单」创建"
        icon="ri-file-list-3-line"
        primary-action="刷新委托"
        @primary-action="$emit('refreshOrders')"
      />
      <el-table v-else :data="orders" size="small" stripe>
        <el-table-column label="订单ID" min-width="120">
          <template #default="{ row }">{{ row.order_id || '-' }}</template>
        </el-table-column>
        <el-table-column label="交易对" min-width="100">
          <template #default="{ row }"
            ><strong>{{ row.symbol || '-' }}</strong></template
          >
        </el-table-column>
        <el-table-column label="方向" width="70">
          <template #default="{ row }">
            <el-tag type="info" size="small" effect="plain">
              {{ row.side === 'buy' ? '买入' : '卖出' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="价格" width="100" align="right">
          <template #default="{ row }">{{ row.price ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="数量" width="80" align="right">
          <template #default="{ row }">{{ row.volume ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="orderStatusType(row.status)" size="small">
              {{ orderStatusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }">
            <el-popconfirm
              v-if="row.status === 'pending' || row.status === 'partial'"
              title="确认撤销该笔委托？"
              confirm-button-text="确认撤单"
              cancel-button-text="返回"
              confirm-button-type="danger"
              :width="220"
              @confirm="$emit('cancelOrder', row)"
            >
              <template #reference>
                <el-button size="small" text type="danger">
                  <i class="ri-close-circle-line" aria-hidden="true"></i> 撤单
                </el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref } from 'vue'
  import type { FormInstance, FormRules } from 'element-plus'
  import { SYMBOL_RULES, positiveNumber, integerAtLeast } from '@/views/quant-analysis/form-rules'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'

  defineProps<{
    selectedGatewayKey: string
    orderForm: { symbol: string; side: string; price: number; volume: number }
    submittingOrder: boolean
    orders: Record<string, unknown>[]
  }>()

  const emit = defineEmits<{
    confirmBuy: []
    confirmSell: []
    refreshOrders: []
    cancelOrder: [row: Record<string, unknown>]
  }>()

  // ── 字段级校验：价格/数量/交易对不再靠按钮 disabled 粗粒度拦截 ──
  const orderFormRef = ref<FormInstance>()
  const orderRules: FormRules = {
    symbol: SYMBOL_RULES,
    side: [{ required: true, message: '请选择买卖方向', trigger: 'change' }],
    price: positiveNumber('委托价格'),
    volume: integerAtLeast('委托数量')
  }

  async function requestOrder(side: 'buy' | 'sell') {
    const valid = await orderFormRef.value?.validate().catch(() => false)
    if (!valid) return
    if (side === 'buy') emit('confirmBuy')
    else emit('confirmSell')
  }

  function orderStatusType(status: string): 'info' | 'success' | 'warning' | 'danger' {
    const map: Record<string, '' | 'success' | 'warning' | 'danger' | 'info'> = {
      filled: 'success',
      partial: 'warning',
      pending: 'info',
      cancelled: 'danger',
      rejected: 'danger'
    }
    return map[status] || 'info'
  }

  function orderStatusLabel(status: string) {
    const map: Record<string, string> = {
      filled: '已成',
      partial: '部成',
      pending: '待成',
      cancelled: '已撤',
      rejected: '废单'
    }
    return map[status] || status || '未知'
  }
</script>

<style lang="scss" scoped>
  @use '../../../quant-common' as *;

  .lt-trading-form,
  .lt-trading-orders {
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

  .lt-trading-form__actions {
    display: flex;
    gap: var(--qa-space-3);
    justify-content: flex-end;
    margin-top: var(--qa-space-3);
  }

  // 卖出使用中性描边而非「成功绿」，避免与通用 UI 语义冲突
  .lt-order-sell {
    border-color: var(--default-border);
  }

  @media (max-width: (768px - 1px)) {
    .lt-trading-form__actions {
      flex-direction: column;
    }
  }
</style>

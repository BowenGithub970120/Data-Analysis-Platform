<template>
  <el-dialog
    :model-value="modelValue"
    title="确认下单"
    width="400px"
    :close-on-click-modal="false"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="lt-confirm-order">
      <p>请确认以下订单信息：</p>
      <el-descriptions :column="1" border size="small">
        <el-descriptions-item label="交易对">{{ orderForm.symbol }}</el-descriptions-item>
        <el-descriptions-item label="方向">
          <el-tag :type="orderForm.side === 'buy' ? 'danger' : 'success'" size="small">
            {{ orderForm.side === 'buy' ? '买入' : '卖出' }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="价格">{{ orderForm.price }}</el-descriptions-item>
        <el-descriptions-item label="数量">{{ orderForm.volume }}</el-descriptions-item>
      </el-descriptions>
    </div>
    <template #footer>
      <el-button @click="$emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="$emit('confirm')">
        确认下单
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  defineProps<{
    modelValue: boolean
    orderForm: { symbol: string; side: string; price: number; volume: number }
    submitting: boolean
  }>()

  defineEmits<{
    'update:modelValue': [value: boolean]
    confirm: []
  }>()
</script>

<style lang="scss" scoped>
  @use '../../quant-analysis/quant-common' as *;

  .lt-confirm-order {
    p {
      margin-bottom: 12px;
      font-size: 14px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }
  }
</style>

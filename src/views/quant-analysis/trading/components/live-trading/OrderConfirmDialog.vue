<template>
  <el-dialog
    :model-value="modelValue"
    title="确认下单"
    width="min(480px, calc(100vw - 32px))"
    class="quant-order-confirm-dialog"
    :close-on-click-modal="false"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <!-- 真钱强警示：与模拟交易明确区分 -->
    <div v-if="isLive" class="lt-confirm-warning" role="alert">
      <i class="ri-error-warning-line" aria-hidden="true"></i>
      <span>实盘下单 · 将使用真实资金，成交后不可撤销，请仔细核对以下信息。</span>
    </div>

    <div class="lt-confirm-order">
      <el-descriptions :column="1" border size="small">
        <el-descriptions-item label="交易标的">{{ orderForm.symbol || '—' }}</el-descriptions-item>
        <el-descriptions-item label="买卖方向">
          <el-tag type="info" size="small" effect="plain">
            {{ orderForm.side === 'buy' ? '买入 BUY' : '卖出 SELL' }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="委托价格">{{
          formatMoney(orderForm.price)
        }}</el-descriptions-item>
        <el-descriptions-item label="委托数量">{{ orderForm.volume }}</el-descriptions-item>
        <el-descriptions-item label="预估金额">
          <strong class="lt-confirm-amount">{{ formatMoney(estimatedAmount) }}</strong>
        </el-descriptions-item>
        <el-descriptions-item label="手续费">
          <span class="lt-confirm-muted">以网关实际结算为准</span>
        </el-descriptions-item>
        <el-descriptions-item v-if="available !== null" label="可用余额">
          {{ formatMoney(available) }}
        </el-descriptions-item>
        <el-descriptions-item label="交易网关">{{ gatewayLabel || '未选择' }}</el-descriptions-item>
        <el-descriptions-item label="资金账户">{{ accountLabel || '未指定' }}</el-descriptions-item>
      </el-descriptions>

      <p v-if="insufficient" class="lt-confirm-insufficient" role="alert">
        <i class="ri-error-warning-line" aria-hidden="true"></i>
        可用余额低于预估金额，请调整数量或价格后再提交。
      </p>
    </div>

    <template #footer>
      <el-button @click="$emit('update:modelValue', false)">取消</el-button>
      <el-button
        type="primary"
        :loading="submitting"
        :disabled="insufficient || !gatewayLabel"
        @click="$emit('confirm')"
      >
        确认{{ orderForm.side === 'buy' ? '买入' : '卖出' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  import { computed } from 'vue'

  const props = withDefaults(
    defineProps<{
      modelValue: boolean
      orderForm: { symbol: string; side: string; price: number; volume: number }
      submitting: boolean
      /** 是否为真实资金链路 */
      isLive?: boolean
      gatewayLabel?: string
      accountLabel?: string
      /** 可用余额；null 表示网关未返回，不做余额拦截 */
      available?: number | null
    }>(),
    {
      isLive: true,
      gatewayLabel: '',
      accountLabel: '',
      available: null
    }
  )

  defineEmits<{
    'update:modelValue': [value: boolean]
    confirm: []
  }>()

  const estimatedAmount = computed(
    () => (Number(props.orderForm.price) || 0) * (Number(props.orderForm.volume) || 0)
  )

  const insufficient = computed(
    () =>
      props.available !== null &&
      Number.isFinite(props.available) &&
      props.available < estimatedAmount.value
  )

  function formatMoney(v: number | null | undefined): string {
    if (v === null || v === undefined || !Number.isFinite(Number(v))) return '—'
    return `¥${Number(v).toLocaleString('zh-CN', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    })}`
  }
</script>

<style lang="scss" scoped>
  @use '../../../quant-common' as *;

  .lt-confirm-order {
    margin-top: var(--qa-space-3);

    :deep(.el-descriptions__label) {
      width: 96px;
    }
  }

  .lt-confirm-warning {
    display: flex;
    gap: var(--qa-space-2);
    align-items: flex-start;
    padding: var(--qa-space-3);
    font-size: var(--qa-font-sm);
    line-height: 1.6;
    color: var(--art-error);
    background: color-mix(in srgb, var(--art-error) 10%, transparent);
    border: 1px solid color-mix(in srgb, var(--art-error) 32%, transparent);
    border-radius: var(--radius-md);

    i {
      flex-shrink: 0;
      font-size: 16px;
    }
  }

  .lt-confirm-amount {
    font-size: var(--qa-font-lg);
    color: var(--quant-text-main);
  }

  .lt-confirm-muted {
    font-size: var(--qa-font-xs);
    color: var(--quant-text-faint);
  }

  .lt-confirm-insufficient {
    display: flex;
    gap: var(--qa-space-1);
    align-items: center;
    margin: var(--qa-space-3) 0 0;
    font-size: var(--qa-font-sm);
    color: var(--art-error);
  }
</style>

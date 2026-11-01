<template>
  <div class="lt-risk-section glass-card">
    <div class="lt-section-header">
      <h3><i class="ri-shield-check-line"></i> 风控参数</h3>
      <el-tag :type="riskParamsLoaded ? 'success' : 'warning'" size="small">
        {{ riskParamsLoaded ? '已加载' : '未连接网关' }}
      </el-tag>
    </div>

    <el-alert type="warning" :closable="false" show-icon style="margin-bottom: 16px">
      <template #title> 以下风控参数将直接影响实盘交易行为，修改前请确认风险可控 </template>
    </el-alert>

    <div class="lt-risk-grid">
      <!-- 单笔最大金额 -->
      <div class="lt-risk-card">
        <div class="lt-risk-card__header">
          <i class="ri-money-cny-circle-line"></i>
          <span>单笔最大金额</span>
        </div>
        <div class="lt-risk-card__body">
          <el-input-number
            :model-value="riskForm.max_single_order_value"
            :min="1000"
            :max="10000000"
            :step="10000"
            :disabled="!riskParamsLoaded"
            style="width: 100%"
            @update:model-value="
              $emit('update:riskForm', { ...riskForm, max_single_order_value: $event as number })
            "
          />
          <span class="lt-risk-card__unit">元</span>
        </div>
        <p class="lt-risk-card__desc">单笔订单金额超过此值将被拒绝</p>
      </div>

      <!-- 日最大亏损 -->
      <div class="lt-risk-card" :class="{ 'is-breached': riskDailyPnlBreached }">
        <div class="lt-risk-card__header">
          <i class="ri-error-warning-line"></i>
          <span>日最大亏损</span>
        </div>
        <div class="lt-risk-card__body">
          <el-input-number
            :model-value="riskForm.max_daily_loss"
            :min="100"
            :max="1000000"
            :step="1000"
            :disabled="!riskParamsLoaded"
            style="width: 100%"
            @update:model-value="
              $emit('update:riskForm', { ...riskForm, max_daily_loss: $event as number })
            "
          />
          <span class="lt-risk-card__unit">元</span>
        </div>
        <p class="lt-risk-card__desc">
          当日累计亏损达此值后禁止新开仓位
          <span
            v-if="riskDailyPnl !== null"
            class="lt-risk-card__pnl"
            :class="riskDailyPnl >= 0 ? 'is-profit' : 'is-loss'"
          >
            (当前: {{ riskDailyPnl >= 0 ? '+' : '' }}{{ riskDailyPnl.toFixed(2) }})
          </span>
        </p>
      </div>

      <!-- 单只股票最大仓位 -->
      <div class="lt-risk-card">
        <div class="lt-risk-card__header">
          <i class="ri-pie-chart-line"></i>
          <span>单只最大仓位</span>
        </div>
        <div class="lt-risk-card__body">
          <el-slider
            :model-value="riskForm.max_position_pct"
            :min="0.05"
            :max="1"
            :step="0.05"
            :disabled="!riskParamsLoaded"
            :format-tooltip="(v: number) => (v * 100).toFixed(0) + '%'"
            style="flex: 1; padding: 0 8px"
            @update:model-value="
              $emit('update:riskForm', { ...riskForm, max_position_pct: $event as number })
            "
          />
          <span class="lt-risk-card__unit"
            >{{ (riskForm.max_position_pct * 100).toFixed(0) }}%</span
          >
        </div>
        <p class="lt-risk-card__desc">单只股票持仓占比达此值后禁止买入</p>
      </div>

      <!-- 开盘交易限制 -->
      <div class="lt-risk-card">
        <div class="lt-risk-card__header">
          <i class="ri-time-line"></i>
          <span>开盘交易</span>
        </div>
        <div class="lt-risk-card__body">
          <el-switch
            :model-value="riskForm.allow_market_open"
            :disabled="!riskParamsLoaded"
            active-text="允许"
            inactive-text="禁止"
            @update:model-value="
              $emit('update:riskForm', { ...riskForm, allow_market_open: $event as boolean })
            "
          />
        </div>
        <p class="lt-risk-card__desc">控制是否允许在开盘集合竞价阶段下单</p>
      </div>

      <!-- 交易时间检查 -->
      <div class="lt-risk-card">
        <div class="lt-risk-card__header">
          <i class="ri-calendar-check-line"></i>
          <span>交易时间检查</span>
        </div>
        <div class="lt-risk-card__body">
          <el-switch
            :model-value="riskForm.allow_trading_time_check"
            :disabled="!riskParamsLoaded"
            active-text="开启"
            inactive-text="关闭"
            @update:model-value="
              $emit('update:riskForm', { ...riskForm, allow_trading_time_check: $event as boolean })
            "
          />
        </div>
        <p class="lt-risk-card__desc">非交易时间是否允许下单</p>
      </div>

      <!-- 交易时段 -->
      <div class="lt-risk-card lt-risk-card--wide">
        <div class="lt-risk-card__header">
          <i class="ri-timer-line"></i>
          <span>交易时段</span>
        </div>
        <div class="lt-risk-card__body lt-risk-card__body--time">
          <div class="lt-risk-time-item">
            <span class="lt-risk-time-item__label">早盘</span>
            <el-time-picker
              :model-value="riskForm.morning_start"
              format="HH:mm"
              value-format="HH:mm"
              :disabled="!riskParamsLoaded"
              style="width: 120px"
              @update:model-value="
                $emit('update:riskForm', { ...riskForm, morning_start: $event as string })
              "
            />
            <span class="lt-risk-time-item__sep">-</span>
            <el-time-picker
              :model-value="riskForm.morning_end"
              format="HH:mm"
              value-format="HH:mm"
              :disabled="!riskParamsLoaded"
              style="width: 120px"
              @update:model-value="
                $emit('update:riskForm', { ...riskForm, morning_end: $event as string })
              "
            />
          </div>
          <div class="lt-risk-time-item">
            <span class="lt-risk-time-item__label">午盘</span>
            <el-time-picker
              :model-value="riskForm.afternoon_start"
              format="HH:mm"
              value-format="HH:mm"
              :disabled="!riskParamsLoaded"
              style="width: 120px"
              @update:model-value="
                $emit('update:riskForm', { ...riskForm, afternoon_start: $event as string })
              "
            />
            <span class="lt-risk-time-item__sep">-</span>
            <el-time-picker
              :model-value="riskForm.afternoon_end"
              format="HH:mm"
              value-format="HH:mm"
              :disabled="!riskParamsLoaded"
              style="width: 120px"
              @update:model-value="
                $emit('update:riskForm', { ...riskForm, afternoon_end: $event as string })
              "
            />
          </div>
        </div>
      </div>
    </div>

    <div class="lt-risk-actions">
      <el-button type="primary" :disabled="!riskParamsLoaded || riskSaving" @click="$emit('save')">
        <i class="ri-save-line"></i> {{ riskSaving ? '保存中...' : '保存风控参数' }}
      </el-button>
      <el-button :disabled="!riskParamsLoaded" @click="$emit('reset')">
        <i class="ri-refresh-line"></i> 重置
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
  export interface RiskParamsForm {
    max_single_order_value: number
    max_daily_loss: number
    max_position_pct: number
    allow_market_open: boolean
    allow_trading_time_check: boolean
    morning_start: string
    morning_end: string
    afternoon_start: string
    afternoon_end: string
  }

  defineProps<{
    riskForm: RiskParamsForm
    riskParamsLoaded: boolean
    riskSaving: boolean
    riskDailyPnl: number | null
    riskDailyPnlBreached: boolean
  }>()

  defineEmits<{
    'update:riskForm': [form: RiskParamsForm]
    save: []
    reset: []
  }>()
</script>

<style lang="scss" scoped>
  @use '../../quant-analysis/quant-common' as *;

  .lt-risk-section {
    padding: 20px;
  }

  .lt-section-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 16px;

    h3 {
      display: flex;
      gap: 8px;
      align-items: center;
      margin: 0;
      font-size: 16px;
    }
  }

  .lt-risk-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
  }

  .lt-risk-card {
    padding: 16px;
    background: var(--el-bg-color-page, var(--art-gray-200));
    border: 1px solid var(--el-border-color-lighter, var(--art-gray-400));
    border-radius: 8px;
    transition: border-color 0.3s;

    &.is-breached {
      background: var(--el-color-danger-light-9, var(--art-gray-100));
      border-color: var(--el-color-danger, var(--art-error));
    }

    &--wide {
      grid-column: span 2;
    }

    &__header {
      display: flex;
      gap: 6px;
      align-items: center;
      margin-bottom: 12px;
      font-size: 14px;
      font-weight: 600;
      color: var(--el-text-color-primary);

      i {
        font-size: 18px;
        color: var(--el-color-primary);
      }
    }

    &__body {
      display: flex;
      gap: 8px;
      align-items: center;
      margin-bottom: 8px;

      &--time {
        flex-direction: column;
        gap: 12px;
        align-items: stretch;
      }
    }

    &__unit {
      min-width: 40px;
      font-size: 13px;
      color: var(--el-text-color-secondary);
      white-space: nowrap;
    }

    &__desc {
      margin: 0;
      font-size: 12px;
      color: var(--el-text-color-placeholder);
    }

    &__pnl {
      &.is-profit {
        font-weight: 600;
        color: var(--el-color-danger, var(--art-error));
      }

      &.is-loss {
        font-weight: 600;
        color: var(--el-color-success, var(--art-success));
      }
    }
  }

  .lt-risk-time-item {
    display: flex;
    gap: 8px;
    align-items: center;

    &__label {
      min-width: 40px;
      font-size: 13px;
      color: var(--el-text-color-secondary);
    }

    &__sep {
      color: var(--el-text-color-placeholder);
    }
  }

  .lt-risk-actions {
    display: flex;
    gap: 12px;
    justify-content: flex-end;
    margin-top: 20px;
  }

  @media (width <= 768px) {
    .lt-risk-grid {
      grid-template-columns: 1fr;
    }

    .lt-risk-card--wide {
      grid-column: span 1;
    }
  }
</style>

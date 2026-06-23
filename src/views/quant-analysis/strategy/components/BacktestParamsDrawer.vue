<template>
  <el-drawer
    :model-value="modelValue"
    title="统一回测参数"
    direction="rtl"
    size="560px"
    append-to-body
    modal-class="sr-params-drawer-modal"
    custom-class="sr-params-drawer-panel"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="sr-params-drawer">
      <div class="sr-params-drawer__intro">
        <i class="ri-information-line"></i>
        <p>这些参数会同步到「策略回测」的执行配置区，无需重复填写。</p>
      </div>
      <div class="sr-params-drawer__grid">
        <div class="field-block field-block--date">
          <label>开始日期</label>
          <el-date-picker
            v-model="local.startDate"
            type="date"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            size="default"
          />
        </div>
        <div class="field-block field-block--date">
          <label>结束日期</label>
          <el-date-picker
            v-model="local.endDate"
            type="date"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            size="default"
          />
        </div>
        <div class="field-block">
          <label>K线周期</label>
          <el-select v-model="local.period" size="default">
            <el-option label="日线 1d" value="1d" />
            <el-option label="周线 1w" value="1w" />
            <el-option label="1分钟" value="1m" />
            <el-option label="5分钟" value="5m" />
            <el-option label="15分钟" value="15m" />
            <el-option label="30分钟" value="30m" />
            <el-option label="60分钟" value="60m" />
          </el-select>
        </div>
        <div class="field-block">
          <label>初始资金</label>
          <el-input-number
            v-model="local.initialCapital"
            :min="10000"
            :max="100000000"
            :step="10000"
            size="default"
            controls-position="right"
          />
        </div>
        <div class="field-block">
          <label>佣金率</label>
          <el-input-number
            v-model="local.commission"
            :min="0"
            :max="0.01"
            :step="0.0001"
            :precision="4"
            size="default"
            controls-position="right"
          />
        </div>
        <div class="field-block">
          <label>佣金模板</label>
          <el-select v-model="local.commissionTemplate" size="default">
            <el-option label="A股：佣金 + 印花税" value="stock_a_share" />
            <el-option label="期货：按成交额收费" value="futures_value" />
            <el-option label="期货：按手数固定收费" value="futures_fixed" />
            <el-option label="自定义模板" value="custom" />
          </el-select>
        </div>
        <div class="field-block field-block--full">
          <label>滑点模型</label>
          <el-select v-model="local.slippageModel" size="default">
            <el-option label="固定滑点" value="fixed" />
            <el-option label="百分比滑点" value="percent" />
            <el-option label="无滑点" value="none" />
          </el-select>
        </div>
        <div class="field-block">
          <label>滑点值</label>
          <el-input-number
            v-model="local.slippageValue"
            :min="0"
            :max="1"
            :step="0.001"
            :precision="3"
            size="default"
            controls-position="right"
          />
        </div>
      </div>
      <div class="sr-params-drawer__actions">
        <el-button @click="$emit('update:modelValue', false)">取消</el-button>
        <el-button type="primary" @click="$emit('apply', { ...local })">应用到回测参数</el-button>
        <el-button type="success" @click="$emit('apply-and-backtest', { ...local })"
          >应用并进入回测</el-button
        >
      </div>
    </div>
  </el-drawer>
</template>

<script setup lang="ts">
  import { reactive, watch } from 'vue'

  export interface BacktestParamsDraft {
    startDate: string
    endDate: string
    period: string
    initialCapital: number
    commission: number
    commissionTemplate: string
    slippageModel?: string
    slippageValue?: number
  }

  const props = defineProps<{
    modelValue: boolean
    params: BacktestParamsDraft
  }>()

  const emit = defineEmits<{
    'update:modelValue': [value: boolean]
    apply: [params: BacktestParamsDraft]
    'apply-and-backtest': [params: BacktestParamsDraft]
  }>()

  const defaults: BacktestParamsDraft = {
    startDate: '',
    endDate: '',
    period: '1d',
    initialCapital: 100000,
    commission: 0.0003,
    commissionTemplate: 'stock_a_share',
    slippageModel: 'fixed',
    slippageValue: 0.001
  }

  const local = reactive<BacktestParamsDraft>({
    ...defaults,
    ...props.params
  })

  watch(
    () => props.params,
    (p) => Object.assign(local, p),
    { immediate: true }
  )
</script>

<style lang="scss" scoped>
  .sr-params-drawer {
    padding: 20px;

    &__intro {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 12px 14px;
      background: rgba(var(--quant-accent-rgb, 64, 158, 255), 0.06);
      border: 1px solid rgba(var(--quant-accent-rgb, 64, 158, 255), 0.2);
      border-radius: 10px;
      margin-bottom: 20px;

      i {
        font-size: 18px;
        color: var(--quant-accent, var(--el-color-primary, var(--art-primary)));
        flex-shrink: 0;
        margin-top: 2px;
      }

      p {
        margin: 0;
        font-size: 13px;
        color: var(--art-gray-600, var(--art-gray-700));
        line-height: 1.5;
      }
    }

    &__grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 20px 24px;
      margin-bottom: 28px;

      @media (max-width: 600px) {
        grid-template-columns: 1fr;
      }
    }

    &__actions {
      display: flex;
      justify-content: flex-end;
      gap: 10px;
      padding-top: 16px;
      border-top: 1px solid rgba(148, 163, 184, 0.15);
    }
  }

  .field-block {
    display: flex;
    flex-direction: column;
    gap: 6px;

    label {
      font-size: 12px;
      font-weight: 600;
      color: var(--art-gray-500, var(--art-gray-700));
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }

    &--full {
      grid-column: 1 / -1;
    }
  }

  // 暗黑模式
  :global(html.dark) {
    .sr-params-drawer {
      &__intro {
        background: rgba(59, 130, 246, 0.08);
        border-color: rgba(59, 130, 246, 0.2);

        i {
          color: var(--art-primary);
        }

        p {
          color: var(--art-gray-300, var(--art-gray-800));
        }
      }

      &__actions {
        border-color: rgba(148, 163, 184, 0.1);
      }
    }

    .field-block label {
      color: var(--art-gray-400, var(--art-gray-600));
    }
  }
</style>

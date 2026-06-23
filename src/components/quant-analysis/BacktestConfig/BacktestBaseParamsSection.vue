<template>
  <!-- eslint-disable vue/no-mutating-props -->
  <section class="config-section">
    <div class="section-title">基础执行参数</div>
    <div class="form-grid form-grid--quad">
      <div v-if="localDataSource !== 'csv'" class="field-block field-block--span-2">
        <label>{{ assetLabel }}</label>
        <el-select
          :model-value="selectedSymbols"
          multiple
          filterable
          allow-create
          default-first-option
          collapse-tags
          collapse-tags-tooltip
          :multiple-limit="200"
          :placeholder="symbolPlaceholder"
          size="default"
          @update:model-value="(val) => emit('update:selected-symbols', val as string[])"
        >
          <el-option-group label="最近使用">
            <el-option
              v-for="code in recentSymbols"
              :key="`recent-${code}`"
              :label="code"
              :value="code"
            />
          </el-option-group>
          <el-option-group label="示例代码">
            <el-option v-for="code in presetSymbols" :key="code" :label="code" :value="code" />
          </el-option-group>
        </el-select>
      </div>
      <div class="field-block field-block--date">
        <label>开始日期</label>
        <el-date-picker
          v-model="params.start_date"
          type="date"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          size="default"
        />
      </div>
      <div class="field-block field-block--date">
        <label>结束日期</label>
        <el-date-picker
          v-model="params.end_date"
          type="date"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          size="default"
        />
      </div>
      <div class="field-block">
        <label>K线周期</label>
        <el-select v-model="params.period" size="default">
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
        <label>回测基准</label>
        <el-select
          v-model="params.benchmark_symbol"
          clearable
          filterable
          allow-create
          default-first-option
          :placeholder="benchmarkPlaceholder"
          size="default"
        >
          <el-option
            v-for="code in benchmarkPresetSymbols"
            :key="`benchmark-${code}`"
            :label="code"
            :value="code"
          />
        </el-select>
      </div>
      <div class="field-block">
        <label>初始资金</label>
        <el-input-number
          v-model="params.initial_capital"
          :min="10000"
          :max="100000000"
          :step="10000"
          size="default"
          controls-position="right"
        />
      </div>
      <div class="field-block">
        <label>佣金模板</label>
        <el-select v-model="params.commission_template" size="default">
          <el-option label="A股：佣金 + 印花税" value="stock_a_share" />
          <el-option label="期货：按成交额收费" value="futures_value" />
          <el-option label="期货：按手数固定收费" value="futures_fixed" />
          <el-option label="自定义模板" value="custom" />
        </el-select>
      </div>
      <div class="field-block">
        <label>{{
          params.commission_template === 'futures_fixed' ? '每手手续费' : '基础佣金率'
        }}</label>
        <el-input-number
          v-model="params.commission"
          :min="0"
          :max="params.commission_template === 'futures_fixed' ? 1000 : 0.01"
          :step="params.commission_template === 'futures_fixed' ? 1 : 0.0001"
          :precision="params.commission_template === 'futures_fixed' ? 2 : 4"
          size="default"
          controls-position="right"
        />
      </div>
      <div
        v-if="
          params.commission_template === 'stock_a_share' || params.commission_template === 'custom'
        "
        class="field-block"
      >
        <label>印花税</label>
        <el-input-number
          v-model="params.stamp_duty"
          :min="0"
          :max="0.01"
          :step="0.0001"
          :precision="4"
          size="default"
          controls-position="right"
        />
      </div>
      <div
        v-if="
          params.commission_template === 'stock_a_share' || params.commission_template === 'custom'
        "
        class="field-block"
      >
        <label>最低佣金</label>
        <el-input-number
          v-model="params.min_commission"
          :min="0"
          :max="1000"
          :step="1"
          :precision="2"
          size="default"
          controls-position="right"
        />
      </div>
      <div
        v-if="
          params.commission_template === 'futures_value' || params.commission_template === 'custom'
        "
        class="field-block"
      >
        <label>期货收费模式</label>
        <el-select v-model="params.futures_fee_mode" size="default">
          <el-option label="按成交额" value="value" />
          <el-option label="按手数" value="fixed" />
        </el-select>
      </div>
      <div
        v-if="params.commission_template === 'futures_fixed' || params.futures_fee_mode === 'fixed'"
        class="field-block"
      >
        <label>每手手续费</label>
        <el-input-number
          v-model="params.futures_fee_per_lot"
          :min="0"
          :max="10000"
          :step="1"
          :precision="2"
          size="default"
          controls-position="right"
        />
      </div>
      <div class="field-block field-block--action">
        <label>&nbsp;</label>
        <el-button @click="emit('reset')">恢复默认值</el-button>
      </div>
    </div>

    <div v-if="localDataSource !== 'csv'" class="selected-symbols-tip">
      <span>
        已选择 <strong>{{ selectedSymbols.length }}</strong> 个代码
      </span>
      <span v-if="isBatchMode" class="mode-pill mode-pill--batch">批量回测</span>
      <span v-else class="mode-pill">单次回测</span>
      <span v-if="invalidSymbols.length" class="mode-pill mode-pill--warn"
        >{{ invalidSymbols.length }} 个待校验</span
      >
    </div>

    <div v-if="localDataSource !== 'csv' && selectedSymbols.length > 0" class="symbol-chip-list">
      <button
        v-for="symbol in selectedSymbols"
        :key="symbol"
        type="button"
        class="symbol-chip"
        :class="{ 'is-invalid': invalidSymbols.includes(symbol) }"
        @click="emit('remove-symbol', symbol)"
      >
        {{ symbol }}
        <i class="ri-close-line"></i>
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
  import type { BacktestRequest } from '@/api/quant/backtrader'

  defineProps<{
    params: BacktestRequest
    localDataSource: string
    assetLabel: string
    selectedSymbols: string[]
    symbolPlaceholder: string
    recentSymbols: string[]
    presetSymbols: string[]
    benchmarkPlaceholder: string
    benchmarkPresetSymbols: string[]
    isBatchMode: boolean
    invalidSymbols: string[]
  }>()

  const emit = defineEmits<{
    reset: []
    'remove-symbol': [symbol: string]
    'update:selected-symbols': [symbols: string[]]
  }>()
</script>

<style scoped lang="scss">
  .config-section {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .section-title {
    font-size: 13px;
    font-weight: 700;
    color: var(--art-gray-700);
    text-transform: uppercase;
    letter-spacing: 0.08em;
  }

  .form-grid {
    display: grid;
    gap: 12px;
  }

  .form-grid--quad {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }

  .field-block--span-2 {
    grid-column: span 2;
  }

  .field-block {
    display: flex;
    flex-direction: column;
    gap: 8px;

    label {
      font-size: 12px;
      font-weight: 600;
      color: var(--art-gray-700);
    }
  }

  .selected-symbols-tip {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .mode-pill {
    padding: 4px 10px;
    font-weight: 600;
    color: #2563eb;
    background: rgb(59 130 246 / 10%);
    border-radius: 999px;
  }

  .mode-pill--batch {
    color: #059669;
    background: rgb(16 185 129 / 12%);
  }

  .mode-pill--warn {
    color: #b45309;
    background: rgb(245 158 11 / 14%);
  }

  .symbol-chip-list {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .symbol-chip {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    padding: 6px 10px;
    color: var(--art-gray-700);
    cursor: pointer;
    background: rgb(15 23 42 / 6%);
    border: none;
    border-radius: 999px;
  }

  .symbol-chip.is-invalid {
    color: #b91c1c;
    background: rgb(239 68 68 / 12%);
  }

  :deep(.el-date-editor),
  :deep(.el-input-number),
  :deep(.el-select) {
    width: 100%;
  }

  @media (width <= 1280px) {
    .form-grid--quad {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }

  @media (width <= 960px) {
    .form-grid--quad {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .field-block--span-2 {
      grid-column: span 2;
    }
  }

  @media (max-width: ($breakpoint-sm - 1px)) {
    .form-grid--quad {
      grid-template-columns: 1fr;
    }

    .field-block--span-2 {
      grid-column: span 1;
    }
  }
</style>

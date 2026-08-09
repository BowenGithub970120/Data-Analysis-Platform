<template>
  <section class="config-section">
    <div class="section-title">成交与流动性</div>
    <div class="form-grid form-grid--quad responsive-auto-grid">
      <div class="field-block">
        <label>成交时机</label>
        <el-select v-model="localParams.execution_mode" size="default" @change="emitUpdate">
          <el-option label="默认：次日开盘成交" value="default" />
          <el-option label="Cheat-On-Open 当日开盘成交" value="cheat_on_open" />
          <el-option label="Cheat-On-Close 当日收盘成交" value="cheat_on_close" />
        </el-select>
      </div>
      <div class="field-block">
        <label>滑点模式</label>
        <el-select v-model="localParams.slippage_mode" size="default" @change="emitUpdate">
          <el-option label="无滑点" value="none" />
          <el-option label="百分比滑点" value="percent" />
          <el-option label="固定滑点" value="fixed" />
        </el-select>
      </div>
      <div class="field-block">
        <label>滑点值</label>
        <el-input-number
          v-model="localParams.slippage_value"
          :min="0"
          :step="localParams.slippage_mode === 'fixed' ? 0.01 : 0.0001"
          :precision="localParams.slippage_mode === 'fixed' ? 2 : 4"
          size="default"
          controls-position="right"
          @change="emitUpdate"
        />
      </div>
      <div class="field-block">
        <label>流动性限制</label>
        <el-select v-model="localParams.liquidity_limit_mode" size="default" @change="emitUpdate">
          <el-option label="不限制" value="none" />
          <el-option label="固定成交量" value="fixed_size" />
          <el-option label="按 Bar 成交量百分比" value="bar_percent" />
          <el-option label="按价格区间切片成交" value="bar_point_percent" />
        </el-select>
      </div>
      <div v-if="localParams.liquidity_limit_mode !== 'none'" class="field-block">
        <label>流动性参数</label>
        <el-input-number
          v-model="localParams.liquidity_limit_value"
          :min="0"
          :step="localParams.liquidity_limit_mode === 'fixed_size' ? 100 : 1"
          :precision="localParams.liquidity_limit_mode === 'fixed_size' ? 0 : 2"
          size="default"
          controls-position="right"
          @change="emitUpdate"
        />
      </div>
      <div v-if="localParams.liquidity_limit_mode === 'bar_point_percent'" class="field-block">
        <label>最小变动价位</label>
        <el-input-number
          v-model="localParams.liquidity_minmov"
          :min="0.0001"
          :step="0.01"
          :precision="4"
          size="default"
          controls-position="right"
          @change="emitUpdate"
        />
      </div>
    </div>
    <div class="form-grid form-grid--quad responsive-auto-grid compact-switch-grid">
      <div class="field-block field-block--switch">
        <label>滑点作用于开盘价</label>
        <el-switch v-model="localParams.slip_open" @change="emitUpdate" />
      </div>
      <div class="field-block field-block--switch">
        <label>价格区间内撮合</label>
        <el-switch v-model="localParams.slip_match" @change="emitUpdate" />
      </div>
      <div class="field-block field-block--switch">
        <label>允许超价成交</label>
        <el-switch v-model="localParams.slip_out" @change="emitUpdate" />
      </div>
      <div class="field-block field-block--switch">
        <label>限价单也匹配滑点</label>
        <el-switch v-model="localParams.slip_limit" @change="emitUpdate" />
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
  import { reactive, watch } from 'vue'

  const props = defineProps<{
    params: Record<string, unknown>
  }>()

  const emit = defineEmits<{
    (e: 'update:params', value: Record<string, unknown>): void
  }>()

  interface LiquidityParams {
    execution_mode: string
    slippage_mode: string
    slippage_value: number
    liquidity_limit_mode: string
    liquidity_limit_value: number
    liquidity_minmov: number
    slip_open: boolean
    slip_match: boolean
    slip_out: boolean
    slip_limit: boolean
  }

  const localParams = reactive({ ...props.params }) as unknown as LiquidityParams

  watch(
    () => props.params,
    (val) => {
      Object.assign(localParams, val)
    },
    { deep: true }
  )

  function emitUpdate() {
    emit('update:params', { ...localParams })
  }
</script>

<style lang="scss" scoped>
  .form-grid {
    display: grid;
    gap: 12px;
  }

  .form-grid--quad {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }

  .field-block {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .field-block--switch {
    display: flex;
    flex-direction: row;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
    padding: 8px 12px;
    background: rgb(15 23 42 / 3%);
    border: 1px solid rgb(148 163 184 / 14%);
    border-radius: var(--radius-lg);

    label {
      flex: 1 1 0;
      min-width: 0;
      margin: 0;
      font-size: 12px;
      line-height: 1.4;
    }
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
  }

  @media (width <= 640px) {
    .form-grid--quad {
      grid-template-columns: repeat(1, minmax(0, 1fr));
    }
  }
</style>

<template>
  <BacktestConfigInner
    ref="innerRef"
    v-bind="$props"
    @backtest-start="emit('backtest-start', $event)"
    @backtest-complete="emit('backtest-complete', $event)"
    @config-change="emit('config-change', $event)"
  />
</template>

<script setup lang="ts">
  import { ref } from 'vue'
  import BacktestConfigInner from './BacktestConfig/BacktestConfigInner.vue'
  import type { BacktestResult } from '@/api/quant/backtrader'

  defineOptions({ name: 'BacktestConfig' })

  defineProps<{
    assetType?: 'stock' | 'futures' | 'options'
    forcedDataSource?: string | null
  }>()

  const emit = defineEmits<{
    'backtest-start': [payload: { taskId: string }]
    'backtest-complete': [result: BacktestResult | Record<string, unknown>]
    'config-change': [
      payload: {
        params: Record<string, any>
        selectedSymbols: string[]
        dataSource: string
        strategyId: string
      }
    ]
  }>()

  const innerRef = ref<InstanceType<typeof BacktestConfigInner> | null>(null)

  function applyFactorPreset(
    preset: Parameters<InstanceType<typeof BacktestConfigInner>['applyFactorPreset']>[0]
  ) {
    innerRef.value?.applyFactorPreset(preset)
  }

  function cancelActiveBacktest() {
    return innerRef.value?.cancelActiveBacktest()
  }

  defineExpose({ cancelActiveBacktest, applyFactorPreset })
</script>

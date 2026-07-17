<template>
  <div class="grain-futures-section-content" style="display: contents">
    <div v-if="grainFutures.length === 0" class="grain-futures-section__empty">
      暂无谷物期货数据
    </div>

    <template v-else>
      <div
        v-for="grain in grainFutures"
        :key="grain.symbol"
        class="grain-futures-section__symbol-card"
      >
        <ChartTableCard
          :title="`${grain.symbolName} (${grain.symbol}) — OHLC K线 + 收盘价`"
          :option="getGrainOption(grain)"
          :meta="CLIMATE_META.grainFutures"
          :latest-value="getLatestClose(grain)"
          height="380px"
          :hide-interpretation="true"
        />
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  /**
   * GrainFuturesSection — 谷物期货 OHLC K线 + 收盘价折线
   *
   * 每个品种（玉米/小麦/大豆）一张 OHLC 图 + 收盘价折线叠加。
   * 不再自行包裹 ChainSection，由父 Composite 统一包裹。
   */
  defineOptions({ name: 'GrainFuturesSection' })

  import { computed } from 'vue'
  import { buildCandlestickChart } from '@/utils/cattle-global/echarts-builder'
  import { CLIMATE_META } from '@/utils/cattle-global/country-aggregator'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import type { ClimateData, GrainFuturesSeries } from '@/types/cattle-global'
  import type { EChartsCoreOption } from 'echarts/core'

  const props = defineProps<{ data: ClimateData; open: boolean }>()

  const grainFutures = computed<GrainFuturesSeries[]>(() => {
    return props.data?.grainFutures ?? []
  })

  function getLatestClose(grain: GrainFuturesSeries): number | null {
    const arr = grain.closeLine
    if (!arr?.length) return null
    return arr[arr.length - 1].value
  }

  function getGrainOption(grain: GrainFuturesSeries): EChartsCoreOption {
    return buildCandlestickChart(
      grain.ohlc,
      grain.closeLine,
      CLIMATE_META.grainFutures,
      '美分/蒲式耳',
      undefined
    )
  }
</script>

<style scoped>
  .grain-futures-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .grain-futures-section__symbol-card {
    margin-bottom: 16px;
  }

  .grain-futures-section__empty {
    padding: 24px;
    font-size: 0.84rem;
    color: var(--text-muted);
    text-align: center;
  }
</style>

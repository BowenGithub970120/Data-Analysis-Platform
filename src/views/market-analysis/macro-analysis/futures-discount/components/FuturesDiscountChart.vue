<template>
  <div class="fd-chart-container">
    <!-- 浮动面板 -->
    <div class="chart-floating-panel">
      <div class="panel-left">
        <span class="panel-stat panel-stat--latest">
          <i class="panel-dot" />最新价差:
          <strong :class="store.latestSpread >= 0 ? 'text-green' : 'text-red'">
            {{ store.latestSpread > 0 ? '+' : '' }}{{ store.latestSpread.toFixed(2) }} 元/吨
          </strong>
        </span>
        <span class="panel-stat">
          平均价差:
          <strong :class="store.avgSpread >= 0 ? 'text-green' : 'text-red'">
            {{ store.avgSpread > 0 ? '+' : '' }}{{ store.avgSpread.toFixed(2) }} 元/吨
          </strong>
        </span>
        <span class="panel-stat">
          平均价差率:
          <strong :class="store.avgSpreadRate >= 0 ? 'text-green' : 'text-red'">
            {{ store.avgSpreadRate > 0 ? '+' : '' }}{{ store.avgSpreadRate.toFixed(2) }}%
          </strong>
        </span>
      </div>
      <ElButton
        class="panel-config-btn"
        size="small"
        type="primary"
        @click="store.settingsPanelVisible = true"
      >
        <i class="ri:settings-3-line" style="margin-right: 4px" />参数配置
      </ElButton>
    </div>

    <div ref="chartRef" class="fd-chart" :style="{ height: '450px' }" />
    <div v-if="!points.length" class="fd-chart-placeholder">
      <span>暂无数据，请通过右上角「参数配置」选择品类并执行计算</span>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, watch, onMounted, nextTick } from 'vue'
  import { useChart } from '@/hooks'
  import { useFuturesDiscountStore } from '@/store/modules/futures-discount/main'
  import { useFuturesDiscountChartOptions } from '../composables/useFuturesDiscountChartOptions'

  defineOptions({ name: 'FuturesDiscountChart' })

  const store = useFuturesDiscountStore()
  const points = computed(() => store.result)
  const futuresPart = computed(() => store.futuresPart)
  const spotPart = computed(() => store.spotPart)

  const { chartRef, initChart, getChartInstance } = useChart()
  const { chartOption } = useFuturesDiscountChartOptions(points, futuresPart, spotPart)

  async function getDataURL() {
    const instance = getChartInstance()
    if (!instance) return null
    return instance.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#fff' })
  }

  defineExpose({ getDataURL })

  watch(
    chartOption,
    (val) => {
      nextTick(() => {
        initChart(val)
      })
    },
    { deep: true }
  )

  onMounted(() => {
    nextTick(() => {
      initChart(chartOption.value)
    })
  })
</script>

<style scoped lang="scss">
  .fd-chart-container {
    position: relative;
    background: #fff;
    border-radius: 8px;
    padding: 16px;
    min-height: 480px;
  }

  .chart-floating-panel {
    position: absolute;
    top: 0px;
    right: 16px;
    z-index: 10;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 6px 12px;
    background: rgba(255, 255, 255, 0.95);
    border: 1px solid #e4e7ed;
    border-radius: 6px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
    font-size: 13px;
    color: #606266;

    .panel-stat {
      .text-green {
        color: #67c23a;
      }
      .text-red {
        color: #f56c6c;
      }
    }

    .panel-stat--latest {
      .panel-dot {
        display: inline-block;
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: #8b5cf6;
        margin-right: 4px;
      }
    }
  }

  .fd-chart {
    width: 100%;
    height: 450px;
  }

  .fd-chart-placeholder {
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    color: #c0c4cc;
    font-size: 14px;
    pointer-events: none;
  }
</style>

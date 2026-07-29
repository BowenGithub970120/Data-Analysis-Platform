<template>
  <div
    class="macro-panel-card console-card console-card--clickable"
    @click="goToMacro"
  >
    <div class="console-card__header">
      <span class="console-card__title">宏观关联指标</span>
      <span class="console-card__desc">BDI · CME · CPI</span>
    </div>
    <div class="macro-panel-card__list">
      <div v-for="item in indicators" :key="item.key" class="macro-indicator">
        <span class="macro-indicator__label">{{ item.label }}</span>
        <div class="macro-indicator__bar">
          <div
            class="macro-indicator__fill"
            :style="{ width: item.barWidth + '%', background: item.color }"
          />
        </div>
        <span class="macro-indicator__value">{{ item.displayValue }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'MacroIndicatorPanel' })

  import { ref, onMounted } from 'vue'
  import { useRouter } from 'vue-router'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const shippingApi = createRawApi('/api/v1/cattle-global/shipping')
  const cmeApi = createRawApi('/api/v1/market-data/overseas/cepea')
  const macroApi = createRawApi('/api/v1/macro-analysis')

  interface Indicator {
    key: string
    label: string
    displayValue: string
    barWidth: number
    color: string
  }

  const indicators = ref<Indicator[]>([
    { key: 'bdi', label: 'BDI', displayValue: '--', barWidth: 0, color: '#378add' },
    { key: 'cme', label: 'CME', displayValue: '--', barWidth: 0, color: '#10b981' },
    { key: 'cpi', label: 'CPI', displayValue: '--', barWidth: 0, color: '#f59e0b' },
  ])

  async function fetchBdi() {
    try {
      const res = await shippingApi.get<{ data?: { routes?: Array<Record<string, unknown>> } }>(
        '/getLatestPrices',
        { source: 'BDI' }
      )
      const routes = res?.data?.routes || []
      const bdi = routes.find((r) => String(r.route_name || '').includes('BDI'))
      const val = Number(bdi?.['index_value' as keyof typeof bdi] || 0)
      if (val) {
        indicators.value[0] = {
          key: 'bdi', label: 'BDI',
          displayValue: val.toFixed(0),
          barWidth: Math.min(100, (val / 3000) * 100),
          color: '#378add',
        }
      }
    } catch { /* 降级 */ }
  }

  async function fetchCme() {
    try {
      const res = await cmeApi.get<{ data?: Array<Record<string, unknown>> }>('/cme/prices', { limit: '1' })
      const rows = res?.data || []
      if (rows.length > 0) {
        const val = Number(rows[0]['close' as keyof typeof rows[0]] || rows[0]['settle' as keyof typeof rows[0]] || 0)
        if (val) {
          indicators.value[1] = {
            key: 'cme', label: 'CME',
            displayValue: val.toFixed(1),
            barWidth: Math.min(100, (val / 300) * 100),
            color: '#10b981',
          }
        }
      }
    } catch { /* 降级 */ }
  }

  async function fetchCpi() {
    try {
      const res = await macroApi.get<{ data?: { report?: { forecast_points?: Array<Record<string, unknown>> } } }>('/cached-result')
      const points = res?.data?.report?.forecast_points || []
      if (points.length > 0) {
        const last = points[points.length - 1]
        const val = Number(last['forecast' as keyof typeof last] || 0)
        indicators.value[2] = {
          key: 'cpi', label: 'CPI',
          displayValue: val.toFixed(1) + '%',
          barWidth: Math.min(100, Math.abs(val) * 50),
          color: '#f59e0b',
        }
      }
    } catch { /* 降级 */ }
  }

  function goToMacro() {
    router.push({ path: '/market-analysis/macro-analysis', query: { tab: 'cpi' } })
  }

  onMounted(() => {
    fetchBdi()
    fetchCme()
    fetchCpi()
  })
</script>

<style lang="scss" scoped>
  .macro-panel-card {
    display: flex;
    flex-direction: column;
    gap: 8px;

    &__list {
      display: flex;
      flex-direction: column;
      gap: 20px;
      flex: 1;
      justify-content: center;
    }
  }

  .macro-indicator {
    display: flex;
    align-items: center;
    gap: 8px;

    &__label {
      font-size: 13px;
      font-weight: 600;
      color: var(--text-primary);
      width: 40px;
      flex-shrink: 0;
    }

    &__bar {
      flex: 1;
      height: 6px;
      background: var(--el-fill-color-light, #f0f2f5);
      border-radius: var(--radius-full, 999px);
      overflow: hidden;
    }

    &__fill {
      height: 100%;
      border-radius: var(--radius-full, 999px);
      transition: width 0.5s ease;
    }

    &__value {
      font-size: 14px;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      color: var(--text-primary);
      width: 60px;
      text-align: right;
    }
  }
</style>

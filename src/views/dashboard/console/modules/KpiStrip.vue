<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function buildDelta(kpi: KpiItem): { text: string; cls: string } {
    if (kpi.value === null) return { text: '暂无数据', cls: '' }
    if (kpi.yoy_pct !== null && kpi.yoy_pct !== undefined) {
      const cls = kpi.yoy_direction === 'up' ? 'is-up' : 'is-down'
      return { text: `${Math.abs(kpi.yoy_pct)}% YoY`, cls }
    }
    if (kpi.direction) {
      return { text: kpi.note || '—', cls: kpi.direction === 'up' ? 'is-up' : 'is-down' }
    }
    return { text: kpi.note || '—', cls: '' }
  }

  const cards = computed<KpiCard[]>(() => {
    const k = props.summary.kpi
    const go = (path: string, query?: Record<string, string>) => () =>
      router.push({ path, query })

    return [
      {
        key: 'production',
        label: '全球牛肉产量',
        value: k.global_production.value,
        unit: k.global_production.unit,
        deltaText: buildDelta(k.global_production).text,
        deltaClass: buildDelta(k.global_production).cls,
        source: k.global_production.source,
        onClick: go('/market-analysis/cattle-global', { tab: 'global' }),
      },
      {
        key: 'trade',
        label: '全球贸易量',
        value: k.global_trade.value,
        unit: k.global_trade.unit,
        deltaText: buildDelta(k.global_trade).text,
        deltaClass: buildDelta(k.global_trade).cls,
        source: k.global_trade.source,
        onClick: go('/market-analysis/cattle-global', { tab: 'global' }),
      },
      {
        key: 'import',
        label: '中国进口量',
        value: k.china_import.value,
        unit: k.china_import.unit,
        deltaText: buildDelta(k.china_import).text,
        deltaClass: buildDelta(k.china_import).cls,
        source: k.china_import.source,
        onClick: go('/market-analysis/macro-analysis', { tab: 'beef-import' }),
      },
      {
        key: 'cpi',
        label: 'CPI 预测',
        value: k.cpi_forecast.value,
        unit: k.cpi_forecast.unit,
        deltaText: buildDelta(k.cpi_forecast).text,
        deltaClass: buildDelta(k.cpi_forecast).cls,
        source: k.cpi_forecast.source,
        onClick: go('/market-analysis/macro-analysis', { tab: 'cpi' }),
      },
      {
        key: 'cattle',
        label: '活牛价格指数',
        value: k.live_cattle_index.value,
        unit: k.live_cattle_index.unit,
        deltaText: buildDelta(k.live_cattle_index).text,
        deltaClass: buildDelta(k.live_cattle_index).cls,
        source: k.live_cattle_index.source,
        onClick: go('/market-analysis/cattle-global', { tab: 'brazil' }),
      },
    ]
  })
</script>

<style lang="scss" scoped>
  .kpi-strip {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 12px;
  }

  .kpi-card {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 14px 16px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-xs);
    cursor: pointer;
    transition: border-color 0.2s, box-shadow 0.2s, transform 0.1s;

    &:hover {
      border-color: var(--art-primary);
      box-shadow: var(--shadow-sm);
      transform: translateY(-1px);
    }

    &__top {
      display: flex;
      align-items: center;
      justify-content: space-between;
    }

    &__label {
      font-size: 13px;
      color: var(--text-secondary);
      line-height: 18px;
    }

    &__arrow {
      font-size: 14px;
    }

    &__value-row {
      display: flex;
      align-items: baseline;
      gap: 4px;
    }

    &__value {
      font-size: 26px;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      color: var(--text-primary);
      line-height: 1.2;

      &.is-null {
        font-weight: 400;
        color: var(--text-muted);
      }
    }

    &__unit {
      font-size: 12px;
      color: var(--text-muted);
    }

    &__bottom {
      display: flex;
      align-items: center;
      justify-content: space-between;
    }

    &__delta {
      font-size: 12px;
      font-weight: 500;
      font-variant-numeric: tabular-nums;
      color: var(--text-muted);

      &.is-up {
        color: var(--art-success);
      }

      &.is-down {
        color: var(--art-error);
      }
    }

    &__source {
      font-size: 11px;
      color: var(--text-faint);
    }
  }
</style>
<template>
<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit:<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function buildDelta(kpi: KpiItem): { text: string; cls: string } {
    if (kpi.value === null) return {<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function buildDelta(kpi: KpiItem): { text: string; cls: string } {
    if (kpi.value === null) return { text: '暂无数据', cls: '' }
    if (kpi.yoy_pct !== null && kpi.yoy_pct !== undefined)<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function buildDelta(kpi: KpiItem): { text: string; cls: string } {
    if (kpi.value === null) return { text: '暂无数据', cls: '' }
    if (kpi.yoy_pct !== null && kpi.yoy_pct !== undefined) {
      const cls = kpi.yoy_direction === 'up' ? 'is-up' : 'is-down'
      return { text: `${<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function buildDelta(kpi: KpiItem): { text: string; cls: string } {
    if (kpi.value === null) return { text: '暂无数据', cls: '' }
    if (kpi.yoy_pct !== null && kpi.yoy_pct !== undefined) {
      const cls = kpi.yoy_direction === 'up' ? 'is-up' : 'is-down'
      return { text: `${Math.abs(kpi.yoy_pct)}% YoY`, cls }
    }
    if (kpi.direction) {
      return { text: k<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function buildDelta(kpi: KpiItem): { text: string; cls: string } {
    if (kpi.value === null) return { text: '暂无数据', cls: '' }
    if (kpi.yoy_pct !== null && kpi.yoy_pct !== undefined) {
      const cls = kpi.yoy_direction === 'up' ? 'is-up' : 'is-down'
      return { text: `${Math.abs(kpi.yoy_pct)}% YoY`, cls }
    }
    if (kpi.direction) {
      return { text: kpi.note || '—', cls: kpi.direction === 'up' ? 'is-up' : 'is-down' }
    }
    return<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function buildDelta(kpi: KpiItem): { text: string; cls: string } {
    if (kpi.value === null) return { text: '暂无数据', cls: '' }
    if (kpi.yoy_pct !== null && kpi.yoy_pct !== undefined) {
      const cls = kpi.yoy_direction === 'up' ? 'is-up' : 'is-down'
      return { text: `${Math.abs(kpi.yoy_pct)}% YoY`, cls }
    }
    if (kpi.direction) {
      return { text: kpi.note || '—', cls: kpi.direction === 'up' ? 'is-up' : 'is-down' }
    }
    return { text: kpi.note || '—', cls: '' }
  }

  const cards = computed<KpiCard[]>(() => {
    const<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function buildDelta(kpi: KpiItem): { text: string; cls: string } {
    if (kpi.value === null) return { text: '暂无数据', cls: '' }
    if (kpi.yoy_pct !== null && kpi.yoy_pct !== undefined) {
      const cls = kpi.yoy_direction === 'up' ? 'is-up' : 'is-down'
      return { text: `${Math.abs(kpi.yoy_pct)}% YoY`, cls }
    }
    if (kpi.direction) {
      return { text: kpi.note || '—', cls: kpi.direction === 'up' ? 'is-up' : 'is-down' }
    }
    return { text: kpi.note || '—', cls: '' }
  }

  const cards = computed<KpiCard[]>(() => {
    const k = props.summary.kpi
    const go = (path: string, query?: Record<string, string>) => () =>
      router.push({<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function buildDelta(kpi: KpiItem): { text: string; cls: string } {
    if (kpi.value === null) return { text: '暂无数据', cls: '' }
    if (kpi.yoy_pct !== null && kpi.yoy_pct !== undefined) {
      const cls = kpi.yoy_direction === 'up' ? 'is-up' : 'is-down'
      return { text: `${Math.abs(kpi.yoy_pct)}% YoY`, cls }
    }
    if (kpi.direction) {
      return { text: kpi.note || '—', cls: kpi.direction === 'up' ? 'is-up' : 'is-down' }
    }
    return { text: kpi.note || '—', cls: '' }
  }

  const cards = computed<KpiCard[]>(() => {
    const k = props.summary.kpi
    const go = (path: string, query?: Record<string, string>) => () =>
      router.push({ path, query })

    return [
      {
        key: 'production',
        label: '全球牛肉产量',
        value: k.global_production.value<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function buildDelta(kpi: KpiItem): { text: string; cls: string } {
    if (kpi.value === null) return { text: '暂无数据', cls: '' }
    if (kpi.yoy_pct !== null && kpi.yoy_pct !== undefined) {
      const cls = kpi.yoy_direction === 'up' ? 'is-up' : 'is-down'
      return { text: `${Math.abs(kpi.yoy_pct)}% YoY`, cls }
    }
    if (kpi.direction) {
      return { text: kpi.note || '—', cls: kpi.direction === 'up' ? 'is-up' : 'is-down' }
    }
    return { text: kpi.note || '—', cls: '' }
  }

  const cards = computed<KpiCard[]>(() => {
    const k = props.summary.kpi
    const go = (path: string, query?: Record<string, string>) => () =>
      router.push({ path, query })

    return [
      {
        key: 'production',
        label: '全球牛肉产量',
        value: k.global_production.value,
        unit: k.global_production.unit,
        deltaText: buildDelta(k.global_production).text,
        deltaClass: buildDelta(k.global_production<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function buildDelta(kpi: KpiItem): { text: string; cls: string } {
    if (kpi.value === null) return { text: '暂无数据', cls: '' }
    if (kpi.yoy_pct !== null && kpi.yoy_pct !== undefined) {
      const cls = kpi.yoy_direction === 'up' ? 'is-up' : 'is-down'
      return { text: `${Math.abs(kpi.yoy_pct)}% YoY`, cls }
    }
    if (kpi.direction) {
      return { text: kpi.note || '—', cls: kpi.direction === 'up' ? 'is-up' : 'is-down' }
    }
    return { text: kpi.note || '—', cls: '' }
  }

  const cards = computed<KpiCard[]>(() => {
    const k = props.summary.kpi
    const go = (path: string, query?: Record<string, string>) => () =>
      router.push({ path, query })

    return [
      {
        key: 'production',
        label: '全球牛肉产量',
        value: k.global_production.value,
        unit: k.global_production.unit,
        deltaText: buildDelta(k.global_production).text,
        deltaClass: buildDelta(k.global_production).cls,
        source: k.global_production.source,
        onClick: go('/market-analysis/cattle-global', { tab: 'global' }),
<template>
  <div class="kpi-strip">
    <div
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :data-key="card.key"
      @click="card.onClick?.()"
    >
      <span class="kpi-card__accent" />
      <div class="kpi-card__inner">
        <div class="kpi-card__top">
          <i
            class="kpi-card__icon"
            :class="
              card.key === 'production'
                ? 'ri-global-line'
                : card.key === 'trade'
                ? 'ri-ship-2-line'
                : card.key === 'import'
                ? 'ri-shopping-cart-2-line'
                : card.key === 'cpi'
                ? 'ri-line-chart-line'
                : 'ri-coins-line'
            "
          />
          <span class="kpi-card__label">{{ card.label }}</span>
        </div>
        <div class="kpi-card__value-row">
          <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
            {{ card.value !== null ? card.value : '--' }}
          </span>
          <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
        </div>
        <div class="kpi-card__bottom">
          <span class="kpi-card__delta" :class="card.deltaClass">
            <i
              v-if="card.deltaClass === 'is-up'"
              class="ri-arrow-up-s-fill"
            />
            <i
              v-else-if="card.deltaClass === 'is-down'"
              class="ri-arrow-down-s-fill"
            />
            {{ card.deltaText }}
          </span>
          <span class="kpi-card__source">{{ card.source }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function buildDelta(kpi: KpiItem): { text: string; cls: string } {
    if (kpi.value === null) return { text: '暂无数据', cls: '' }
    if (kpi.yoy_pct !== null && kpi.yoy_pct !== undefined) {
      const cls = kpi.yoy_direction === 'up' ? 'is-up' : 'is-down'
      return { text: `${Math.abs(kpi.yoy_pct)}% YoY`, cls }
    }
    if (kpi.direction) {
      return { text: kpi.note || '—', cls: kpi.direction === 'up' ? 'is-up' : 'is-down' }
    }
    return { text: kpi.note || '—', cls: '' }
  }

  const cards = computed<KpiCard[]>(() => {
    const k = props.summary.kpi
    const go = (path: string, query?: Record<string, string>) => () =>
      router.push({ path, query })

    return [
      {
        key: 'production',
        label: '全球牛肉产量',
        value: k.global_production.value,
        unit: k.global_production.unit,
        deltaText: buildDelta(k.global_production).text,
        deltaClass: buildDelta(k.global_production).cls,
        source: k.global_production.source,
        onClick: go('/market-analysis/cattle-global', { tab: 'global' }),
      },
      {
        key: 'trade',
        label: '全球贸易量',
        value: k.global_trade.value,
        unit: k.global
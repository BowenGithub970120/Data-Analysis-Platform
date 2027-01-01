<template>
  <div class="diag-layout">
    <!-- 左：按 MAPE 排序的国家列表 -->
    <aside class="country-list">
      <div class="country-list__head">按 MAPE 排序 · 点击切换</div>
      <button
        v-for="row in countryList"
        :key="row.key"
        type="button"
        class="country-row"
        :class="{ 'is-active': selectedKey === row.key }"
        @click="selectedKey = row.key"
      >
        <em>{{ row.label }}</em>
        <span v-if="row.mapeGrade" class="badge" :class="`is-${row.mapeGrade}`">
          {{ row.mape === null ? '—' : `${row.mape.toFixed(1)}%` }}
        </span>
        <span v-else class="badge">—</span>
      </button>

      <template v-if="topDownRow">
        <div class="country-list__head">对照</div>
        <button
          type="button"
          class="country-row"
          :class="{ 'is-active': selectedKey === TOP_DOWN_KEY }"
          @click="selectedKey = TOP_DOWN_KEY"
        >
          <em>Top-Down 基准</em>
          <span v-if="topDownRow.mapeGrade" class="badge" :class="`is-${topDownRow.mapeGrade}`">
            {{ topDownRow.mape === null ? '—' : `${topDownRow.mape.toFixed(1)}%` }}
          </span>
          <span v-else class="badge">—</span>
        </button>
      </template>

      <div v-if="!countryList.length" class="country-list__head">暂无分国诊断数据</div>
    </aside>

    <!-- 右：候选模型精度 + 残差/ACF + 因子贡献 -->
    <div class="diag-main">
      <section class="panel">
        <div class="panel-head">
          <div class="panel-head__title">
            <strong>{{ currentTitle }} · 候选模型精度对比</strong>
            <span>{{ candidates.length }} 个候选模型回测 MAPE，最优模型高亮</span>
          </div>
          <div class="panel-head__tools">
            <span class="model-tag">{{ currentModelName }}</span>
          </div>
        </div>
        <div class="panel-body">
          <div v-if="candidates.length" class="model-bar-list">
            <div
              v-for="item in candidates"
              :key="item.model_name"
              class="model-bar-row"
              :class="{ 'is-best': item.is_optimal }"
            >
              <em>{{ item.model_name }}</em>
              <div class="model-bar-track">
                <i
                  :class="{ 'is-best': item.is_optimal }"
                  :style="{ width: barWidth(item.backtest_mape) }"
                ></i>
              </div>
              <strong>{{
                item.backtest_mape === null ? '—' : `${item.backtest_mape.toFixed(2)}%`
              }}</strong>
            </div>
          </div>
          <div v-else class="notice">
            <span>该国家本次训练未返回候选模型评估结果。</span>
          </div>
        </div>
      </section>

      <template v-if="diagnosticsMap">
        <InsightDiagnosticCharts :diagnostics-map="diagnosticsMap" compact />
      </template>
      <section v-else-if="selectedKey !== TOP_DOWN_KEY" class="panel">
        <div class="panel-body">
          <div class="notice">
            <span>该国家暂无残差与自相关诊断数据（时间序列族模型才会产出）。</span>
          </div>
        </div>
      </section>

      <FactorAnalysisPanel />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref, watch } from 'vue'
  import type {
    MarketInsightModelResultRow,
    ModelDiagnosticsMap
  } from '@/api/market/market-insight'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { useInsightFormatters } from '../composables/useInsightFormatters'
  import { COUNTRY_SUMMARY_LABELS } from '../composables/useInsightState'
  import InsightDiagnosticCharts from './InsightDiagnosticCharts.vue'
  import FactorAnalysisPanel from './FactorAnalysisPanel.vue'

  const TOP_DOWN_KEY = '__top_down__'

  const store = useMarketInsightStore()
  const { getMapeGrade } = useInsightFormatters()

  const selectedKey = ref<string>('')

  const countryList = computed(() =>
    Object.values(store.countryModelDetailMap)
      .map((detail) => ({
        key: detail.country_key,
        label:
          detail.country_label || COUNTRY_SUMMARY_LABELS[detail.country_key] || detail.country_key,
        mape: detail.backtest_mape ?? null,
        mapeGrade: getMapeGrade(detail.backtest_mape)
      }))
      .sort((a, b) => (a.mape ?? Number.POSITIVE_INFINITY) - (b.mape ?? Number.POSITIVE_INFINITY))
  )

  const topDownRow = computed(() => {
    const detail = store.topDownModelDetail
    if (!detail) return null
    return {
      key: TOP_DOWN_KEY,
      label: 'Top-Down 基准',
      mape: detail.backtest_mape ?? null,
      mapeGrade: getMapeGrade(detail.backtest_mape)
    }
  })

  // 首次有数据时默认选中 MAPE 最优的国家
  watch(
    () => countryList.value.map((item) => item.key).join(','),
    () => {
      if (selectedKey.value) return
      selectedKey.value = countryList.value[0]?.key ?? TOP_DOWN_KEY
    },
    { immediate: true }
  )

  const currentTitle = computed(() => {
    if (selectedKey.value === TOP_DOWN_KEY) return 'Top-Down 基准'
    const detail = store.countryModelDetailMap[selectedKey.value]
    return detail?.country_label || COUNTRY_SUMMARY_LABELS[selectedKey.value] || '分国模型'
  })

  const currentModelName = computed(() => {
    if (selectedKey.value === TOP_DOWN_KEY) return store.topDownModelDetail?.model_name || '—'
    return store.countryModelDetailMap[selectedKey.value]?.model_name || '—'
  })

  /** 当前国家的候选模型评估结果（Top-Down 走 all_models_results） */
  interface CandidateModel {
    model_name: string
    backtest_mape: number | null
    is_optimal: boolean
  }

  const candidates = computed<CandidateModel[]>(() => {
    if (selectedKey.value === TOP_DOWN_KEY) {
      const results = store.topDownModelDetail?.all_models_results ?? []
      return results.map((item) => ({
        model_name: item.model_name,
        backtest_mape: item.backtest_mape,
        is_optimal: item.is_optimal
      }))
    }
    const list = (store.countryAllModelsMap[selectedKey.value] ??
      []) as MarketInsightModelResultRow[]
    return list
      .map((item) => ({
        model_name: item.model_name,
        backtest_mape: item.backtest_mape ?? null,
        is_optimal: Boolean(item.is_optimal)
      }))
      .sort(
        (a, b) =>
          (a.backtest_mape ?? Number.POSITIVE_INFINITY) -
          (b.backtest_mape ?? Number.POSITIVE_INFINITY)
      )
  })

  const maxMape = computed(() =>
    candidates.value.reduce((max, item) => Math.max(max, item.backtest_mape ?? 0), 15)
  )
  const barWidth = (mape: number | null) => {
    if (mape === null) return '0%'
    return `${Math.min(100, (mape / maxMape.value) * 100)}%`
  }

  const diagnosticsMap = computed<ModelDiagnosticsMap | null>(() => {
    if (selectedKey.value === TOP_DOWN_KEY) return null
    const data = store.countryDiagnosticsMap[selectedKey.value]
    return data ? { [selectedKey.value]: data } : null
  })
</script>

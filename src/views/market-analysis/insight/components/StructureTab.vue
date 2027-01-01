<template>
  <div class="pane-stack">
    <div class="grid-2">
      <!-- 分国预测与校准 -->
      <section class="panel">
        <div class="panel-head">
          <div class="panel-head__title">
            <strong>分国预测与校准</strong>
            <span>每个国家的独立模型结果，含调和后调整幅度</span>
          </div>
          <div class="panel-head__tools">
            <div class="seg">
              <button
                v-for="option in algorithmOptions"
                :key="option.value"
                type="button"
                :class="{ 'is-on': store.reconciliationAlgorithm === option.value }"
                @click="store.reconciliationAlgorithm = option.value"
              >
                {{ option.short }}
              </button>
            </div>
          </div>
        </div>
        <div class="panel-body panel-body--tight">
          <table v-if="countryRows.length" class="dt">
            <thead>
              <tr>
                <th>国家</th>
                <th>模型</th>
                <th class="is-num">原始预测</th>
                <th class="is-num">校准后</th>
                <th class="is-num">调整</th>
                <th class="is-num">MAPE</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in countryRows" :key="row.key">
                <td>{{ row.label }}</td>
                <td
                  ><span class="model-tag">{{ row.model }}</span></td
                >
                <td class="is-num">{{ formatInteger(row.raw) }}</td>
                <td class="is-num">{{
                  row.reconciled === null ? '—' : formatInteger(row.reconciled)
                }}</td>
                <td class="is-num">
                  <span
                    v-if="row.adjustPct !== null"
                    class="delta"
                    :class="row.adjustPct >= 0 ? 'is-pos' : 'is-neg'"
                  >
                    {{ row.adjustPct >= 0 ? '+' : '−' }}{{ Math.abs(row.adjustPct).toFixed(1) }}%
                  </span>
                  <span v-else>—</span>
                </td>
                <td class="is-num">
                  <span v-if="mapaGradeClass(row.mape)" :class="mapaGradeClass(row.mape)">
                    {{ row.mape === null ? '—' : `${row.mape.toFixed(2)}%` }}
                  </span>
                  <span v-else>—</span>
                </td>
              </tr>
              <tr class="is-sum">
                <td>合计</td>
                <td>—</td>
                <td class="is-num">{{ formatInteger(sumRaw) }}</td>
                <td class="is-num">{{ formatInteger(sumReconciled) }}</td>
                <td class="is-num">
                  {{
                    sumAdjustPct === null
                      ? '—'
                      : `${sumAdjustPct >= 0 ? '+' : '−'}${Math.abs(sumAdjustPct).toFixed(1)}%`
                  }}
                </td>
                <td class="is-num">{{
                  bottomUpWeightedMape === null ? '—' : `${bottomUpWeightedMape.toFixed(2)}%`
                }}</td>
              </tr>
            </tbody>
          </table>
          <div v-else class="notice">
            <span>暂无分国预测结果，请先完成分国模型训练。</span>
          </div>
          <div v-if="countryRows.length" class="notice">
            <span>合计取后端 {{ aggregationLabel }} 口径，可能与各国简单相加存在差异。</span>
          </div>
        </div>
      </section>

      <div class="panel-stack">
        <!-- 校准调整幅度 -->
        <section class="panel">
          <div class="panel-head">
            <div class="panel-head__title">
              <strong>校准调整幅度</strong>
              <span>正向为上调，负向为下调</span>
            </div>
          </div>
          <div class="panel-body">
            <div v-if="adjustRows.length" class="adjust-list">
              <div v-for="row in adjustRows" :key="row.key" class="adjust-row">
                <em>{{ row.label }}</em>
                <div class="adjust-track">
                  <i
                    :class="row.adjustPct >= 0 ? 'is-up' : 'is-down'"
                    :style="adjustBarStyle(row.adjustPct)"
                  ></i>
                </div>
                <span class="adjust-value" :class="row.adjustPct >= 0 ? 'is-up' : 'is-down'">
                  {{ row.adjustPct >= 0 ? '+' : '−' }}{{ Math.abs(row.adjustPct).toFixed(1) }}%
                </span>
              </div>
            </div>
            <div v-else class="notice">
              <span>{{ reconciliationNotice }}</span>
            </div>
          </div>
        </section>

        <!-- OLS 权重 -->
        <section class="panel">
          <div class="panel-head">
            <div class="panel-head__title">
              <strong>OLS 权重分配</strong>
              <span>切到 OLS 算法时展示</span>
            </div>
          </div>
          <div class="panel-body panel-body--tight">
            <div v-if="olsWeights.length" class="adjust-list">
              <div v-for="item in olsWeights" :key="item.key" class="adjust-row">
                <em>{{ item.label }}</em>
                <div class="adjust-track">
                  <i class="is-down" :style="{ width: `${item.weight * 100}%` }"></i>
                </div>
                <span class="adjust-value">{{ (item.weight * 100).toFixed(1) }}%</span>
              </div>
            </div>
            <div v-else class="notice">
              <span
                >当前算法为 <strong>{{ algorithmLabel }}</strong
                >，无显式权重。</span
              >
            </div>
          </div>
        </section>
      </div>
    </div>

    <!-- 模型覆盖情况 -->
    <section class="panel">
      <div class="panel-head">
        <div class="panel-head__title">
          <strong>模型覆盖情况</strong>
          <span>本次训练各国参与评估的候选模型数量与最优模型</span>
        </div>
      </div>
      <div class="panel-body panel-body--tight">
        <table v-if="coverageRows.length" class="dt">
          <thead>
            <tr>
              <th>国家</th>
              <th class="is-center">候选模型</th>
              <th>最优模型</th>
              <th class="is-num">最优 MAPE</th>
              <th class="is-num">次优 MAPE</th>
              <th>状态</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in coverageRows" :key="row.key">
              <td>{{ row.label }}</td>
              <td class="is-center">{{ row.candidateCount }}</td>
              <td
                ><span class="model-tag">{{ row.bestModel }}</span></td
              >
              <td class="is-num">
                <span v-if="mapaGradeClass(row.bestMape)" :class="mapaGradeClass(row.bestMape)">
                  {{ row.bestMape === null ? '—' : `${row.bestMape.toFixed(2)}%` }}
                </span>
                <span v-else>—</span>
              </td>
              <td class="is-num">{{
                row.secondMape === null ? '—' : `${row.secondMape.toFixed(2)}%`
              }}</td>
              <td>
                <span class="status" :class="row.status === 'success' ? '' : 'is-warn'">
                  {{ row.status === 'success' ? '成功' : '未成功' }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-else class="notice">
          <span>暂无模型覆盖数据，本次训练可能未运行分国 Bottom-Up。</span>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { MarketInsightModelResultRow } from '@/api/market/market-insight'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { useInsightComputed } from '../composables/useInsightComputed'
  import { useInsightFormatters } from '../composables/useInsightFormatters'
  import {
    COUNTRY_NAME_TO_KEY,
    COUNTRY_SUMMARY_LABELS,
    RECONCILIATION_ALGORITHMS
  } from '../composables/useInsightState'

  const store = useMarketInsightStore()
  const { formatInteger, getMapeGrade, buildMonthRangeFromList } = useInsightFormatters()

  const { bottomUpWeightedMape } = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: () => Math.max(1, store.forecastHorizon || 1)
  })

  const COUNTRY_ORDER = [
    'brazil',
    'argentina',
    'uruguay',
    'australia',
    'new_zealand',
    'usa',
    'other_countries'
  ]

  const algorithmOptions = (
    [
      { value: 'mint', short: 'MinT' },
      { value: 'ols', short: 'OLS' },
      { value: 'proportional', short: '比例' }
    ] as const
  ).map((option) => ({ ...option }))

  const activeReconciliation = computed(
    () => store.reconciliationResults?.[store.reconciliationAlgorithm] ?? null
  )
  const algorithmLabel = computed(
    () => RECONCILIATION_ALGORITHMS[store.reconciliationAlgorithm]?.label || '层次调和'
  )
  const reconciliationNotice = computed(() => {
    const result = activeReconciliation.value
    if (!result) return '本次训练未返回层次调和结果，分国预测未做校准。'
    if (result.status !== 'success') return result.skip_reason || '层次调和已跳过。'
    return '各国校准幅度接近 0，无需额外调整。'
  })

  /** 中文别名 → 校准后预测值（按英文 key 归位） */
  const reconciledByKey = computed<Record<string, number>>(() => {
    const result = activeReconciliation.value
    const mapped: Record<string, number> = {}
    if (!result || result.status !== 'success') return mapped
    for (const [name, value] of Object.entries(result.reconciled_forecasts || {})) {
      const key = COUNTRY_NAME_TO_KEY[name] ?? name
      mapped[key] = Number(value)
    }
    return mapped
  })

  const countryRows = computed(() =>
    COUNTRY_ORDER.filter((key) => store.countryModelDetailMap[key]).map((key) => {
      const detail = store.countryModelDetailMap[key]
      const reconciled = reconciledByKey.value[key] ?? null
      const raw = detail.forecast_value ?? 0
      return {
        key,
        label: detail.country_label || COUNTRY_SUMMARY_LABELS[key] || key,
        model: detail.model_name || '—',
        raw,
        reconciled,
        adjustPct: reconciled !== null && raw > 0 ? ((reconciled - raw) / raw) * 100 : null,
        mape: detail.backtest_mape ?? null
      }
    })
  )

  const adjustRows = computed(() =>
    countryRows.value.filter(
      (row): row is typeof row & { adjustPct: number } => row.adjustPct !== null
    )
  )
  const maxAbsAdjust = computed(() =>
    adjustRows.value.reduce((max, row) => Math.max(max, Math.abs(row.adjustPct)), 0)
  )
  const adjustBarStyle = (value: number) => {
    const denominator = Math.max(maxAbsAdjust.value, 0.1)
    return { width: `${(Math.abs(value) / denominator) * 100}%` }
  }

  // 合计优先取后端 Bottom-Up 聚合值（加权平均策略下与各国简单相加不同）
  const sumRaw = computed(
    () => store.bottomUpTotalForecast ?? countryRows.value.reduce((sum, row) => sum + row.raw, 0)
  )
  const sumReconciled = computed(() => {
    const reconciledTotal = activeReconciliation.value?.reconciled_total
    if (activeReconciliation.value?.status === 'success' && reconciledTotal != null) {
      return Number(reconciledTotal)
    }
    const values = countryRows.value
      .map((row) => row.reconciled)
      .filter((value): value is number => value !== null)
    if (!values.length) return null
    return values.reduce((sum, value) => sum + value, 0)
  })
  const sumAdjustPct = computed(() => {
    const reconciled = sumReconciled.value
    if (reconciled === null || !sumRaw.value) return null
    return ((reconciled - sumRaw.value) / sumRaw.value) * 100
  })

  const olsWeights = computed(() => {
    const result = activeReconciliation.value
    if (!result || result.algorithm !== 'ols' || !result.ols_weights) return []
    return Object.entries(result.ols_weights)
      .map(([name, weight]) => {
        const key = COUNTRY_NAME_TO_KEY[name] ?? name
        return {
          key,
          label: COUNTRY_SUMMARY_LABELS[key] || name,
          weight: Number(weight) || 0
        }
      })
      .sort((a, b) => b.weight - a.weight)
  })

  const coverageRows = computed(() =>
    COUNTRY_ORDER.filter((key) => store.countryModelDetailMap[key]).map((key) => {
      const detail = store.countryModelDetailMap[key]
      const candidates = (store.countryAllModelsMap[key] ?? []) as MarketInsightModelResultRow[]
      const sorted = candidates
        .slice()
        .sort(
          (a, b) =>
            (a.backtest_mape ?? Number.POSITIVE_INFINITY) -
            (b.backtest_mape ?? Number.POSITIVE_INFINITY)
        )
      return {
        key,
        label: detail.country_label || COUNTRY_SUMMARY_LABELS[key] || key,
        candidateCount: candidates.length,
        bestModel: sorted[0]?.model_name || detail.model_name || '—',
        bestMape: sorted[0]?.backtest_mape ?? detail.backtest_mape ?? null,
        secondMape: sorted[1]?.backtest_mape ?? null,
        status: detail.status
      }
    })
  )

  const aggregationLabel = computed(() =>
    store.bottomUpAggregation === 'weighted_avg' ? '加权平均（Bottom-Up）' : '直接加总（SUM）'
  )

  const mapaGradeClass = (mape: number | null) => {
    const grade = getMapeGrade(mape)
    return grade ? `badge is-${grade}` : ''
  }
</script>

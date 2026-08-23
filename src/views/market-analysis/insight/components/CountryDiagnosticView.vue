<template>
  <!-- 国别诊断容器：国别选择器 + 诊断图表 -->
  <div class="country-diagnostic-view">
    <!-- 无数据占位 -->
    <ElCard v-if="!hasAnyDiagnostics" shadow="never" class="art-custom-card mb-4">
      <ElEmpty description="暂无国别诊断数据，请先完成分国模型训练。">
        <ElButton type="primary" @click="$emit('openSettings')"> 打开设置面板 </ElButton>
      </ElEmpty>
    </ElCard>

    <template v-else>
      <!-- 国别选择器 -->
      <div class="diagnostic-country-bar mb-3">
        <span class="diagnostic-country-bar__label">查看国别诊断：</span>
        <ElSelect
          v-model="diag.selectedCountry.value"
          placeholder="选择国家"
          style="width: 220px"
          size="default"
        >
          <ElOption
            v-for="opt in countryOptions"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </ElSelect>

        <!-- 快速切换标签 -->
        <div class="diagnostic-country-bar__chips">
          <ElTag
            v-for="opt in quickChips"
            :key="opt.value"
            :type="diag.selectedCountry.value === opt.value ? 'primary' : 'info'"
            :effect="diag.selectedCountry.value === opt.value ? 'dark' : 'plain'"
            size="small"
            class="diagnostic-chip"
            @click="diag.selectCountry(opt.value)"
          >
            {{ opt.label }}
          </ElTag>
        </div>
      </div>

      <!-- 单国诊断视图 -->
      <template v-if="diag.selectedCountry.value !== 'summary'">
        <div class="diagnostic-country-header mb-2">
          <span class="diagnostic-country-header__name">
            {{ diag.selectedCountryLabel }}
          </span>
          <ElTag size="small" type="primary" effect="plain">
            模型：{{ diag.currentModelName }}
          </ElTag>
        </div>

        <!-- 所有模型对比表格 -->
        <ElCard
          v-if="currentCountryAllModels.length > 0"
          shadow="never"
          class="art-custom-card mb-4"
        >
          <template #header>
            <div class="panel-header">
              <span>所有模型对比（{{ currentCountryAllModels.length }} 个模型）</span>
            </div>
          </template>
          <table class="country-mape-table">
            <thead>
              <tr>
                <th>模型</th>
                <th>MAPE</th>
                <th>MAE</th>
                <th>RMSE</th>
                <th>状态</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="(m, _idx) in currentCountryAllModels"
                :key="m.model_name"
                :class="{ 'country-mape-row--active': m.is_optimal }"
              >
                <td>
                  <code>{{ m.model_name }}</code>
                  <ElTag v-if="m.is_optimal" size="small" type="success" effect="plain">最优</ElTag>
                </td>
                <td>
                  <span
                    v-if="m.backtest_mape !== null"
                    class="mape-value"
                    :class="
                      getMapeGrade(m.backtest_mape)
                        ? `mape-badge mape-badge--${getMapeGrade(m.backtest_mape)}`
                        : ''
                    "
                  >
                    {{ m.backtest_mape.toFixed(2) }}%
                  </span>
                  <span v-else class="mape-value--na">—</span>
                </td>
                <td>{{ m.backtest_mae !== null ? formatTon(m.backtest_mae) : '—' }}</td>
                <td>{{ m.backtest_rmse !== null ? formatTon(m.backtest_rmse) : '—' }}</td>
                <td>
                  <ElTag
                    :type="m.status === 'success' ? 'success' : 'warning'"
                    size="small"
                    effect="plain"
                  >
                    {{ m.status === 'success' ? '成功' : m.status }}
                  </ElTag>
                </td>
              </tr>
            </tbody>
          </table>
        </ElCard>

        <InsightDiagnosticCharts
          v-if="singleCountryMap && Object.keys(singleCountryMap).length > 0"
          :diagnostics-map="singleCountryMap"
          @drilldown="handleDrilldown"
        />
        <ElCard v-else shadow="never" class="art-custom-card mb-4">
          <ElEmpty description="该国家暂无诊断数据" :image-size="60" />
        </ElCard>
      </template>

      <!-- 汇总视图 -->
      <template v-else>
        <ElCard shadow="never" class="art-custom-card mb-4">
          <template #header>
            <div class="panel-header">
              <span>汇总诊断概览</span>
              <ElTag size="small" type="success" effect="plain">
                加权 MAPE：{{ weightedMapeDisplay }}
              </ElTag>
            </div>
          </template>

          <!-- 各国家 MAPE 对比表 -->
          <table class="country-mape-table">
            <thead>
              <tr>
                <th class="country-mape-table__country">国家</th>
                <th class="country-mape-table__model">模型</th>
                <th class="country-mape-table__mape">MAPE</th>
                <th class="country-mape-table__forecast">预测值</th>
                <th class="country-mape-table__status">状态</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="item in diag.countryMapeList.value"
                :key="item.key"
                class="country-mape-row"
                :class="{ 'country-mape-row--active': item.key === diag.selectedCountry.value }"
                @click="diag.selectCountry(item.key)"
              >
                <td class="country-mape-table__country">{{ item.label }}</td>
                <td class="country-mape-table__model">
                  <code>{{ item.modelName }}</code>
                </td>
                <td class="country-mape-table__mape">
                  <span
                    v-if="item.mape !== null"
                    class="mape-value"
                    :class="
                      getMapeGrade(item.mape)
                        ? `mape-badge mape-badge--${getMapeGrade(item.mape)}`
                        : ''
                    "
                  >
                    {{ item.mape.toFixed(2) }}%
                  </span>
                  <span v-else class="mape-value--na">—</span>
                </td>
                <td class="country-mape-table__forecast">
                  {{ item.forecastValue !== null ? formatTon(item.forecastValue) : '—' }}
                </td>
                <td class="country-mape-table__status">
                  <ElTag
                    :type="item.status === 'success' ? 'success' : 'warning'"
                    size="small"
                    effect="plain"
                  >
                    {{ item.status === 'success' ? '成功' : item.status }}
                  </ElTag>
                </td>
              </tr>
            </tbody>
          </table>
        </ElCard>

        <!-- 总量独立预测基准（Top-Down） -->
        <ElCard
          v-if="store.topDownModelDetail && store.topDownModelDetail.status === 'success'"
          shadow="never"
          class="art-custom-card mb-4"
        >
          <template #header>
            <div class="flex items-center justify-between">
              <span class="font-semibold text-sm">总量独立预测基准（Top-Down）</span>
              <ElTag size="small" :type="tdMapeGradeType" effect="dark">
                MAPE: {{ tdMapeDisplay }}
              </ElTag>
            </div>
          </template>

          <!-- 基本信息 -->
          <div class="grid grid-cols-3 gap-3 mb-4 text-sm">
            <div>
              <span class="text-gray-500">选用模型</span>
              <div class="font-semibold">{{ store.topDownModelDetail.model_name }}</div>
            </div>
            <div>
              <span class="text-gray-500">预测值</span>
              <div class="font-semibold">{{
                formatTon(store.topDownModelDetail.forecast_value)
              }}</div>
            </div>
            <div>
              <span class="text-gray-500">状态</span>
              <div>
                <ElTag
                  :type="store.topDownModelDetail.status === 'success' ? 'success' : 'danger'"
                  size="small"
                  effect="plain"
                >
                  {{ store.topDownModelDetail.status === 'success' ? '成功' : '失败' }}
                </ElTag>
              </div>
            </div>
          </div>

          <!-- 所有模型对比表 -->
          <div
            v-if="
              store.topDownModelDetail.all_models_results &&
              store.topDownModelDetail.all_models_results.length > 0
            "
          >
            <div class="text-xs text-gray-500 mb-2">所有模型评估结果</div>
            <el-table
              :data="store.topDownModelDetail.all_models_results"
              size="small"
              stripe
              border
              max-height="300"
              style="width: 100%"
            >
              <el-table-column prop="model_name" label="模型" min-width="160" />
              <el-table-column label="MAPE" width="90" align="right">
                <template #default="{ row }">
                  <span
                    v-if="row.backtest_mape != null"
                    :class="
                      getMapeGrade(row.backtest_mape)
                        ? `mape-badge mape-badge--${getMapeGrade(row.backtest_mape)}`
                        : ''
                    "
                  >
                    {{ row.backtest_mape.toFixed(2) }}%
                  </span>
                  <span v-else class="text-gray-400">—</span>
                </template>
              </el-table-column>
              <el-table-column label="MAE" width="110" align="right">
                <template #default="{ row }">
                  {{ row.backtest_mae != null ? formatTon(row.backtest_mae) : '—' }}
                </template>
              </el-table-column>
              <el-table-column label="RMSE" width="110" align="right">
                <template #default="{ row }">
                  {{ row.backtest_rmse != null ? formatTon(row.backtest_rmse) : '—' }}
                </template>
              </el-table-column>
              <el-table-column label="最优" width="60" align="center">
                <template #default="{ row }">
                  <ElTag v-if="row.is_optimal" type="success" size="small" effect="dark"
                    >最优</ElTag
                  >
                  <span v-else class="text-gray-300">—</span>
                </template>
              </el-table-column>
            </el-table>
          </div>

          <!-- 失败信息 -->
          <ElAlert
            v-if="store.topDownModelDetail.error_message"
            :title="'建模失败: ' + store.topDownModelDetail.error_message"
            type="warning"
            :closable="false"
            show-icon
            class="mt-2"
          />
        </ElCard>

        <!-- Top-Down 失败时的降级提示 -->
        <ElCard
          v-else-if="store.topDownModelDetail && store.topDownModelDetail.status === 'failed'"
          shadow="never"
          class="art-custom-card mb-4"
        >
          <template #header>
            <span class="font-semibold text-sm">总量独立预测基准（Top-Down）</span>
          </template>
          <ElAlert
            :title="'总量独立建模失败: ' + (store.topDownModelDetail.error_message || '未知错误')"
            type="warning"
            :closable="false"
            show-icon
          />
        </ElCard>

        <!-- 层次调和统计卡片 -->
        <ElCard v-if="store.reconciliationResults" class="art-custom-card mb-4">
          <template #header>
            <div class="flex items-center justify-between">
              <span class="font-semibold text-sm">层次调和统计</span>
              <el-radio-group v-model="store.reconciliationAlgorithm" size="small">
                <el-radio-button value="ols">OLS</el-radio-button>
                <el-radio-button value="proportional">比例</el-radio-button>
                <el-radio-button value="mint">MinT</el-radio-button>
              </el-radio-group>
            </div>
          </template>

          <div v-if="currentDiagReconciliation && currentDiagReconciliation.status === 'success'">
            <!-- 校准后总量 vs 原始 -->
            <div class="grid grid-cols-3 gap-4 mb-4">
              <div class="stat-item">
                <div class="stat-label">Bottom-Up总量</div>
                <div class="stat-value">{{ formatTon(store.bottomUpTotalForecast) }}</div>
              </div>
              <div class="stat-item">
                <div class="stat-label">Top-Down总量</div>
                <div class="stat-value">{{ formatTon(store.topDownTotalForecast) }}</div>
              </div>
              <div class="stat-item stat-item--reconciled">
                <div class="stat-label">校准后总量 ({{ currentDiagReconciliation.algorithm }})</div>
                <div class="stat-value stat-value--reconciled">
                  {{ formatTon(currentDiagReconciliation.reconciled_total) }}
                </div>
              </div>
            </div>

            <!-- 各国校准前后对比表 -->
            <el-table
              :data="reconciliationCountryRows"
              size="small"
              stripe
              border
              max-height="400"
              style="width: 100%"
            >
              <el-table-column prop="country" label="国家" min-width="120" />
              <el-table-column label="原始预测" width="130" align="right">
                <template #default="{ row }">{{ formatTon(row.original) }}</template>
              </el-table-column>
              <el-table-column label="校准后预测" width="130" align="right">
                <template #default="{ row }">
                  <span class="reconciled-value">{{ formatTon(row.reconciled) }}</span>
                </template>
              </el-table-column>
              <el-table-column label="调整幅度" width="110" align="right">
                <template #default="{ row }">
                  <span
                    :style="{
                      color:
                        row.changePercent > 0
                          ? 'var(--art-error, #dc2626)'
                          : 'var(--art-success, #16a34a)'
                    }"
                  >
                    {{ row.changePercent > 0 ? '+' : '' }}{{ row.changePercent.toFixed(1) }}%
                  </span>
                </template>
              </el-table-column>
            </el-table>

            <!-- OLS权重展示 -->
            <div
              v-if="
                currentDiagReconciliation.algorithm === 'ols' &&
                currentDiagReconciliation.ols_weights
              "
              class="mt-4"
            >
              <div class="text-sm text-gray-500 mb-2">OLS权重分配：</div>
              <div class="flex flex-wrap gap-2">
                <el-tag
                  v-for="(weight, country) in currentDiagReconciliation.ols_weights"
                  :key="country"
                  size="small"
                >
                  {{ COUNTRY_SUMMARY_LABELS[country] || country }}: {{ (weight * 100).toFixed(1) }}%
                </el-tag>
              </div>
            </div>
          </div>

          <ElAlert
            v-else-if="currentDiagReconciliation && currentDiagReconciliation.status === 'skipped'"
            title="层次调和已跳过"
            :description="
              currentDiagReconciliation.skip_reason || 'Top-Down基准不可用，无法执行调和'
            "
            type="warning"
            show-icon
            :closable="false"
          />
        </ElCard>

        <!-- 多国诊断叠加图（复用 InsightDiagnosticCharts） -->
        <InsightDiagnosticCharts
          v-if="allDiagnosticsMap && Object.keys(allDiagnosticsMap).length > 0"
          :diagnostics-map="allDiagnosticsMap"
          @drilldown="handleDrilldown"
        />
      </template>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import {
    ElAlert,
    ElButton,
    ElCard,
    ElEmpty,
    ElOption,
    ElSelect,
    ElTable,
    ElTableColumn,
    ElTag
  } from 'element-plus'
  import type { ModelDiagnosticsMap } from '@/api/market/market-insight'
  import { useCountryDiagnostics } from '../composables/useCountryDiagnostics'
  import { useInsightFormatters } from '../composables/useInsightFormatters'
  import { COUNTRY_SUMMARY_LABELS, COUNTRY_KEYS } from '../composables/useInsightState'
  import InsightDiagnosticCharts from './InsightDiagnosticCharts.vue'
  import { useMarketInsightStore } from '@/store/modules/market-insight'

  const emit = defineEmits<{
    openSettings: []
    drilldown: [payload: { chartType: string; dataPoint: Record<string, unknown> }]
  }>()

  const store = useMarketInsightStore()
  const diag = useCountryDiagnostics()
  const { formatTon, getMapeGrade } = useInsightFormatters()

  // ── 是否有诊断数据 ────────────────────────────────────────────────
  const hasAnyDiagnostics = diag.hasAnyDiagnostics

  // ── 所有模型对比数据 ────────────────────────────────────────────
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const allModelsMap = computed<Record<string, any[]>>(() => {
    return store.countryAllModelsMap ?? {}
  })

  // ── 快速切换标签（前 5 国 + 汇总） ──────────────────────────────────
  const quickChips = computed(() => {
    const chips = COUNTRY_KEYS.slice(0, 5).map((key) => ({
      value: key,
      label: COUNTRY_SUMMARY_LABELS[key] || key
    }))
    chips.unshift({ value: 'summary', label: '汇总' })
    return chips
  })

  // ── 下拉选项 ────────────────────────────────────────────────────
  const countryOptions = computed(() => {
    const opts = [{ value: 'summary' as string, label: '汇总（全部国家）' }]
    COUNTRY_KEYS.forEach((key) => {
      const detail = store.countryModelDetailMap?.[key]
      const mapeVal = detail?.backtest_mape
      const mapeSuffix = mapeVal != null ? ` (MAPE: ${mapeVal.toFixed(2)}%)` : ' (无数据)'
      opts.push({
        value: key,
        label: `${COUNTRY_SUMMARY_LABELS[key] || key}${mapeSuffix}`
      })
    })
    return opts
  })

  // ── 单国诊断数据 ────────────────────────────────────────────────
  const singleCountryMap = computed<ModelDiagnosticsMap>(() => {
    const data = diag.currentDiagnostics.value
    return data ? { [diag.selectedCountry.value]: data } : {}
  })

  // ── 单国所有模型对比数据 ──────────────────────────────────────────
  const currentCountryAllModels = computed(() => {
    if (diag.selectedCountry.value === 'summary') return []
    return allModelsMap.value[diag.selectedCountry.value] ?? []
  })

  // ── 全量诊断数据（汇总视图用） ────────────────────────────────────
  const allDiagnosticsMap = computed<ModelDiagnosticsMap>(() => {
    return store.countryDiagnosticsMap ?? {}
  })

  // ── 加权 MAPE 显示 ──────────────────────────────────────────────
  const weightedMapeDisplay = computed(() => {
    const wm = diag.weightedMape.value
    return wm !== null ? `${(wm * 100).toFixed(2)}%` : '—'
  })

  // ── Top-Down 模型详情 computed ──────────────────────────────────
  const tdMapeDisplay = computed(() => {
    const mape = store.topDownModelDetail?.backtest_mape
    return mape != null ? `${mape.toFixed(2)}%` : '—'
  })

  const tdMapeGradeType = computed(() => {
    const mape = store.topDownModelDetail?.backtest_mape
    if (mape == null) return 'info'
    if (mape < 10) return 'success'
    if (mape < 20) return 'primary'
    if (mape < 25) return 'warning'
    return 'danger'
  })

  // ── 层次调和统计 ────────────────────────────────────────────────
  const currentDiagReconciliation = computed(() => {
    if (!store.reconciliationResults) return null
    return store.reconciliationResults[store.reconciliationAlgorithm] ?? null
  })

  const reconciliationCountryRows = computed(() => {
    if (!currentDiagReconciliation.value || currentDiagReconciliation.value.status !== 'success')
      return []

    const reconciled = currentDiagReconciliation.value.reconciled_forecasts
    const countries = Object.keys(reconciled).sort(
      (a, b) => (reconciled[b] ?? 0) - (reconciled[a] ?? 0)
    )

    return countries.map((country) => {
      const original = store.countryModelDetailMap?.[country]?.forecast_value ?? 0
      const recValue = reconciled[country] ?? 0
      const changePercent = original > 0 ? ((recValue - original) / original) * 100 : 0
      const countryLabel = COUNTRY_SUMMARY_LABELS[country] || country
      return {
        country: countryLabel,
        countryKey: country,
        original,
        reconciled: recValue,
        changePercent
      }
    })
  })

  // ── 下钻事件 ────────────────────────────────────────────────────
  const handleDrilldown = (payload: { chartType: string; dataPoint: Record<string, unknown> }) => {
    emit('drilldown', payload)
  }
</script>

<style lang="scss" scoped>
  .country-diagnostic-view {
    // container
  }

  .diagnostic-country-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;

    &__label {
      font-size: 13px;
      font-weight: 500;
      color: var(--el-text-color-regular);
      white-space: nowrap;
    }

    &__chips {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
    }
  }

  .diagnostic-chip {
    cursor: pointer;
    transition: all 0.2s;

    &:hover {
      opacity: 0.8;
    }
  }

  .diagnostic-country-header {
    display: flex;
    gap: 8px;
    align-items: center;

    &__name {
      font-size: 15px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }
  }

  .panel-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 14px;
    font-weight: 600;
  }

  .country-mape-table {
    width: 100%;
    font-size: 13px;
    border-collapse: collapse;

    th {
      padding: 8px 12px;
      font-size: 12px;
      font-weight: 500;
      color: var(--el-text-color-secondary);
      text-align: left;
      border-bottom: 1px solid var(--el-border-color-light);
    }

    td {
      padding: 8px 12px;
      border-bottom: 1px solid var(--el-border-color-lighter);
    }

    &__country {
      width: 20%;
      font-weight: 500;
    }

    &__model {
      width: 20%;

      code {
        padding: 1px 6px;
        font-size: 12px;
        color: var(--el-color-primary);
        background: var(--el-color-primary-light-9);
        border-radius: var(--radius-xs);
      }
    }

    &__mape {
      width: 15%;
    }

    &__forecast {
      width: 25%;
      font-variant-numeric: tabular-nums;
      text-align: right;
    }

    &__status {
      width: 20%;
    }
  }

  .country-mape-row {
    cursor: pointer;
    transition: background 0.15s;

    &:hover {
      background: var(--el-fill-color-light);
    }

    &--active {
      background: var(--el-color-primary-light-9);
    }
  }

  .mape-value {
    font-weight: 600;
    font-variant-numeric: tabular-nums;

    &--na {
      color: var(--el-text-color-placeholder);
    }
  }

  // ── MAPE 置信度分级徽章 ──────────────────────────────────────────
  .mape-badge {
    display: inline-block;
    padding: 1px 6px;
    font-size: 12px;
    font-weight: 600;
    line-height: 1.5;
    border-radius: var(--radius-xs);

    &--excellent {
      color: #16a34a;
      background: #dcfce7;

      html.dark & {
        background: rgb(22 163 74 / 18%);
      }
    }

    &--good {
      color: #2563eb;
      background: #dbeafe;

      html.dark & {
        background: rgb(37 99 235 / 18%);
      }
    }

    &--fair {
      color: #ca8a04;
      background: #fef9c3;

      html.dark & {
        background: rgb(202 138 4 / 18%);
      }
    }

    &--poor {
      color: #dc2626;
      background: #fee2e2;

      html.dark & {
        background: rgb(220 38 38 / 18%);
      }
    }
  }

  // ── 层次调和统计样式 ────────────────────────────────────────────
  .stat-item {
    padding: 8px;
    background: var(--el-fill-color-light);
    border-radius: 8px;

    &--reconciled {
      background: rgb(16 185 129 / 8%);
    }
  }

  .stat-label {
    margin-bottom: 4px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }

  .stat-value {
    font-size: 16px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--el-text-color-primary);

    &--reconciled {
      color: #10b981;
    }
  }

  .reconciled-value {
    color: #10b981;
  }
</style>

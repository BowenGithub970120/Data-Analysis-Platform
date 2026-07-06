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
                v-for="(m, idx) in currentCountryAllModels"
                :key="m.model_name"
                :class="{ 'country-mape-row--active': m.is_optimal }"
              >
                <td>
                  <code>{{ m.model_name }}</code>
                  <ElTag v-if="m.is_optimal" size="small" type="success" effect="plain">最优</ElTag>
                </td>
                <td>
                  <span v-if="m.backtest_mape !== null" class="mape-value">
                    {{ (m.backtest_mape * 100).toFixed(1) }}%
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
                  <span v-if="item.mape !== null" class="mape-value">
                    {{ (item.mape * 100).toFixed(1) }}%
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
  import { ElButton, ElCard, ElEmpty, ElOption, ElSelect, ElTag } from 'element-plus'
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
  const { formatTon } = useInsightFormatters()

  // ── 是否有诊断数据 ────────────────────────────────────────────────
  const hasAnyDiagnostics = diag.hasAnyDiagnostics

  // ── 所有模型对比数据 ────────────────────────────────────────────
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
      const mapeSuffix =
        detail?.backtest_mape != null
          ? ` (MAPE: ${(detail.backtest_mape * 100).toFixed(1)}%)`
          : ' (无数据)'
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
    return wm !== null ? `${(wm * 100).toFixed(1)}%` : '—'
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
</style>

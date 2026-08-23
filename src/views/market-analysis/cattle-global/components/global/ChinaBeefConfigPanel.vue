<!--
  ChinaBeefConfigPanel — 中国牛肉供需平衡表配置面板

  包含三个配置区域：
    1. 理论淘汰比率（THEORETICAL_CULL_RATES）
    2. 胴体重（kg/头）
    3. 预测增长率（2027-2029E，%）
  以及"应用"/"重置"操作按钮。
-->
<template>
  <div class="china-beef-config">
    <!-- 理论淘汰比率 -->
    <div class="config-section">
      <h4>理论淘汰比率 (THEORETICAL_CULL_RATES)</h4>
      <div class="config-table-scroll">
        <table class="config-table">
          <thead>
            <tr>
              <th>比率</th>
              <th v-for="year in configYears" :key="year">
                {{ year }}{{ isForecastYear(year) ? 'E' : '' }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(rateData, rateName) in localTheoreticalCullRates" :key="rateName">
              <td class="config-label">
                <span class="config-label__name">{{ RATE_LABELS[rateName] || rateName }}</span>
                <span v-if="RATE_FORMULAS[rateName]" class="config-label__formula">{{
                  RATE_FORMULAS[rateName]
                }}</span>
              </td>
              <td v-for="year in configYears" :key="year">
                <input
                  type="number"
                  step="0.1"
                  min="0"
                  max="100"
                  :value="rateData[year] != null ? (rateData[year] * 100).toFixed(1) : ''"
                  class="config-input"
                  @input="
                    (e: Event) =>
                      $emit(
                        'update:rate',
                        rateName,
                        year,
                        parseFloat((e.target as HTMLInputElement).value)
                      )
                  "
                />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 胴体重（kg/头） -->
    <div class="config-section">
      <h4>胴体重（kg/头）</h4>
      <div class="config-table-scroll">
        <table class="config-table">
          <thead>
            <tr>
              <th>参数</th>
              <th v-for="year in configYears" :key="year">
                {{ year }}{{ isForecastYear(year) ? 'E' : '' }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td class="config-label">
                <span class="config-label__name">胴体重</span>
                <span class="config-label__formula">总屠宰量千头 × 胴体重 / 1000</span>
              </td>
              <td v-for="year in configYears" :key="year">
                <input
                  type="number"
                  step="0.1"
                  min="0"
                  :value="localCarcassWeights[year]"
                  class="config-input"
                  @input="
                    (e: Event) =>
                      $emit(
                        'update:carcassWeight',
                        year,
                        parseFloat((e.target as HTMLInputElement).value)
                      )
                  "
                />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 预测增长率（2027-2029E，%） -->
    <div class="config-section">
      <h4>预测增长率（2027-2029E，%）</h4>
      <div class="config-table-scroll">
        <table class="config-table">
          <thead>
            <tr>
              <th>指标</th>
              <th v-for="year in FORECAST_YEARS" :key="year">{{ year }}E</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(label, key) in GROWTH_LABELS" :key="key">
              <td class="config-label">
                <span class="config-label__name">{{ label }}</span>
              </td>
              <td v-for="year in FORECAST_YEARS" :key="year">
                <input
                  :value="localForecastGrowthRates[key][year]"
                  type="number"
                  step="0.1"
                  class="config-input"
                  @input="
                    (e: Event) =>
                      $emit(
                        'update:rate',
                        key,
                        year,
                        parseFloat((e.target as HTMLInputElement).value)
                      )
                  "
                />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 操作按钮 -->
    <div class="config-actions">
      <button class="config-btn config-btn--apply" @click="$emit('apply')">应用</button>
      <button class="config-btn config-btn--reset" @click="$emit('reset')">重置</button>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * ChinaBeefConfigPanel — 配置面板子组件
   *
   * Props:
   *   - configYears: 配置年份列表
   *   - localTheoreticalCullRates: 理论淘汰比率编辑副本
   *   - localCarcassWeights: 胴体重编辑副本
   *   - localForecastGrowthRates: 预测增长率编辑副本
   *   - isForecastYear: 判断年份是否为预测年份的函数
   *
   * Emits:
   *   - update:rate(rateName, year, displayValue): 比率值变更
   *   - update:carcassWeight(year, value): 胴体重变更
   *   - apply: 应用配置
   *   - reset: 重置配置
   */
  import { RATE_LABELS, GROWTH_LABELS, FORECAST_YEARS, RATE_FORMULAS } from './useChinaBeefConfig'

  defineOptions({ name: 'ChinaBeefConfigPanel' })

  defineProps<{
    configYears: readonly string[]
    localTheoreticalCullRates: Record<string, Record<string, number>>
    localCarcassWeights: Record<string, number>
    localForecastGrowthRates: Record<string, Record<string, number>>
    isForecastYear: (year: string) => boolean
  }>()

  defineEmits<{
    'update:rate': [rateName: string, year: string, displayValue: number]
    'update:carcassWeight': [year: string, value: number]
    apply: []
    reset: []
  }>()
</script>

<style scoped lang="scss">
  .china-beef-config {
    display: flex;
    flex-direction: column;
    gap: 16px;
    padding: 12px;
    background: var(--bg-secondary, #f5f7fa);
    border: 1px solid var(--default-border);
    border-radius: 6px;
  }

  .config-section {
    h4 {
      margin: 0 0 8px;
      font-size: 13px;
      font-weight: 600;
    }
  }

  .config-table-scroll {
    overflow-x: auto;
  }

  .config-table {
    width: 100%;
    font-size: 11px;
    border-collapse: collapse;

    th,
    td {
      padding: 3px 6px;
      text-align: center;
      border: 1px solid var(--default-border);
    }

    th {
      font-weight: 600;
      white-space: nowrap;
      background: var(--bg-primary, #fff);
    }
  }

  .config-label {
    min-width: 140px;
    font-weight: 500;
    text-align: left !important;
    white-space: nowrap;

    &__name {
      display: block;
      font-size: 11px;
      line-height: 1.3;
    }

    &__formula {
      display: block;
      margin-top: 1px;
      font-size: 9px;
      font-weight: 400;
      line-height: 1.3;
      color: var(--text-muted, #999);
    }
  }

  .config-input {
    width: 58px;
    padding: 2px 4px;
    font-size: 11px;
    font-variant-numeric: tabular-nums;
    text-align: center;
    background: var(--bg-primary, #fff);
    border: 1px solid var(--default-border);
    border-radius: 3px;

    &:focus {
      border-color: var(--art-primary, #5b8def);
      outline: none;
    }
  }

  .config-actions {
    display: flex;
    gap: 8px;
    justify-content: flex-end;
  }

  .config-btn {
    padding: 6px 16px;
    font-size: 12px;
    cursor: pointer;
    border: none;
    border-radius: 4px;

    &--apply {
      color: #fff;
      background: var(--art-primary, #5b8def);
    }

    &--reset {
      color: var(--text-secondary);
      background: var(--bg-primary, #fff);
      border: 1px solid var(--default-border);
    }
  }
</style>

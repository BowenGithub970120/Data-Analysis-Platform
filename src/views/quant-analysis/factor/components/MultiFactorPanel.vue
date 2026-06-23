<template>
  <div class="fa-module fa-module--stacked">
    <div class="grid grid-cols-12 gap-4">
      <!-- 左侧：参数 + 操作面板 -->
      <div class="col-span-12 lg:col-span-3">
        <div class="glass-card p-4">
          <h3 class="fa-panel-title mb-4">截面因子参数</h3>
          <div class="space-y-4">
            <!-- 多标的 -->
            <div>
              <label class="quant-label">{{ multiSymbolLabel }}</label>
              <el-select
                v-model="alphaParams.symbols"
                multiple
                filterable
                collapse-tags
                collapse-tags-tooltip
                size="default"
                class="w-full"
                :placeholder="`选择${symbolPickerLabel}`"
                :loading="symbolPickerLoading"
              >
                <el-option
                  v-for="item in symbolSelectOptions"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
            </div>
            <!-- 因子 -->
            <div>
              <label class="quant-label">因子</label>
              <el-select v-model="alphaParams.factorName" size="default" class="w-full">
                <el-option v-for="f in factorList" :key="f.value" :label="f.label" :value="f.value">
                  <div
                    style="
                      display: flex;
                      justify-content: space-between;
                      gap: 12px;
                      align-items: center;
                    "
                  >
                    <span>{{ f.label }}</span>
                    <span style="font-size: 11px; color: var(--el-text-color-placeholder)">{{
                      f.category
                    }}</span>
                  </div>
                </el-option>
              </el-select>
            </div>
            <!-- K线周期 -->
            <div>
              <label class="quant-label">K线周期</label>
              <el-select v-model="alphaParams.period" size="default" class="w-full">
                <el-option label="日线" value="1d" />
                <el-option label="周线" value="1w" />
              </el-select>
            </div>
            <!-- 历史K线数 -->
            <div>
              <label class="quant-label">历史K线数</label>
              <el-input-number
                v-model="alphaParams.count"
                :min="60"
                :max="500"
                :step="10"
                size="default"
                class="w-full"
                controls-position="right"
              />
            </div>
            <!-- 分组数 -->
            <div>
              <label class="quant-label">分组数 (Quantiles)</label>
              <el-select v-model="alphaParams.quantiles" size="default" class="w-full">
                <el-option label="3 组" :value="3" />
                <el-option label="5 组" :value="5" />
                <el-option label="10 组" :value="10" />
              </el-select>
            </div>
            <!-- 前向收益期 -->
            <div>
              <label class="quant-label">前向收益期</label>
              <div class="flex gap-2 flex-wrap">
                <el-checkbox-group v-model="alphaParams.periods" size="small">
                  <el-checkbox :label="1" value="1">1日</el-checkbox>
                  <el-checkbox :label="5" value="5">5日</el-checkbox>
                  <el-checkbox :label="10" value="10">10日</el-checkbox>
                  <el-checkbox :label="20" value="20">20日</el-checkbox>
                </el-checkbox-group>
              </div>
            </div>
            <!-- 分析开关 -->
            <div>
              <label class="quant-label">分析开关</label>
              <div class="fa-alpha-switches">
                <label class="fa-alpha-switch-item">
                  <span>demeaned 去均值</span>
                  <el-switch v-model="alphaParams.demeaned" />
                </label>
                <label class="fa-alpha-switch-item">
                  <span>group_adjust 组内调整</span>
                  <el-switch v-model="alphaParams.group_adjust" />
                </label>
                <label class="fa-alpha-switch-item">
                  <span>zero_aware 零值感知</span>
                  <el-switch v-model="alphaParams.zero_aware" />
                </label>
              </div>
            </div>
            <!-- 操作按钮 -->
            <div class="fa-alpha-action-col">
              <el-button
                type="primary"
                class="fa-alpha-action-btn"
                :loading="alphaLoading"
                @click="runTearSheet"
              >
                <i
                  :class="alphaLoading ? 'ri-loader-4-line animate-spin' : 'ri-play-circle-line'"
                ></i>
                运行截面分析
              </el-button>
              <el-button
                type="success"
                plain
                class="fa-alpha-action-btn"
                :disabled="alphaLoading"
                @click="checkAlphaStatus"
              >
                <i class="ri-checkbox-indeterminate-line"></i> 引擎状态检查
              </el-button>
              <el-button
                type="warning"
                plain
                class="fa-alpha-action-btn"
                :disabled="!alphalensResult"
                @click="handleSaveAndGoBacktest"
              >
                <i class="ri-rocket-line"></i> 导出到回测
              </el-button>
            </div>
          </div>
        </div>

        <!-- 结果摘要卡片 -->
        <div v-if="alphalensResult" class="glass-card p-4 mt-4 space-y-3 fa-alpha-summary-card">
          <h3 class="fa-panel-title">分析摘要</h3>
          <div v-if="alphalensResult.prepare?.summary" class="space-y-2 text-xs">
            <div class="flex justify-between">
              <span class="text-text-muted">观测值</span>
              <strong>{{ formatNum(alphalensResult.prepare.summary.n_observations) }}</strong>
            </div>
            <div class="flex justify-between">
              <span class="text-text-muted">资产数</span>
              <strong>{{ formatNum(alphalensResult.prepare.summary.n_assets) }}</strong>
            </div>
            <div class="flex justify-between">
              <span class="text-text-muted">交易日</span>
              <strong>{{ formatNum(alphalensResult.prepare.summary.n_dates) }}</strong>
            </div>
            <div class="flex justify-between">
              <span class="text-text-muted">参数组合</span>
              <strong>Q{{ alphaParams.quantiles }} / {{ alphaParams.periods.join(',') }}日</strong>
            </div>
          </div>
        </div>
      </div>

      <!-- 右侧：图表区域 -->
      <div class="col-span-12 lg:col-span-9">
        <!-- IC 统计概览条 -->
        <div v-if="icSummaryCards.length > 0" class="glass-card p-4 mb-4">
          <h3 class="fa-panel-title mb-3">Spearman Rank IC 统计</h3>
          <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <div
              v-for="(card, idx) in icSummaryCards"
              :key="idx"
              class="rounded-lg p-3 text-center"
              :class="card.bgClass"
            >
              <div class="text-xs opacity-70">{{ card.label }}</div>
              <div class="text-lg font-bold mt-1">{{ card.value }}</div>
              <div class="text-xs mt-1" :class="card.hintClass || ''">{{ card.hint }}</div>
            </div>
          </div>
        </div>

        <!-- 图表 Tab 切换 -->
        <div v-if="alphalensResult" class="glass-card p-4">
          <el-tabs v-model="alphaChartTab" class="factor-tabs">
            <el-tab-pane label="IC 时序" name="ic-ts">
              <div ref="alphaIcChartRef" style="height: 380px" />
            </el-tab-pane>
            <el-tab-pane label="分层收益" name="q-ret">
              <div ref="alphaQuantileRetRef" style="height: 380px" />
            </el-tab-pane>
            <el-tab-pane label="Alpha/Beta" name="ab">
              <div class="overflow-x-auto">
                <table v-if="abTableData.length > 0" class="w-full text-sm">
                  <thead>
                    <tr class="border-b border-gray-200 dark:border-gray-700">
                      <th class="text-left py-2 px-3">周期</th>
                      <th class="text-right py-2 px-3">年化 Alpha(%)</th>
                      <th class="text-right py-2 px-3">Beta</th>
                      <th class="text-right py-2 px-3">t-stat(α)</th>
                      <th class="text-right py-2 px-3">R²</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr
                      v-for="(row, i) in abTableData"
                      :key="i"
                      class="border-b border-gray-100 dark:border-gray-800 hover:bg-gray-50 dark:hover:bg-gray-800/50"
                    >
                      <td class="py-2 px-3 font-medium">{{ row.period }}</td>
                      <td
                        class="text-right py-2 px-3"
                        :class="Number(row.alpha) >= 0 ? 'text-green-500' : 'text-red-500'"
                        >{{ row.alpha }}</td
                      >
                      <td class="text-right py-2 px-3">{{ row.beta }}</td>
                      <td class="text-right py-2 px-3">{{ row.tstat }}</td>
                      <td class="text-right py-2 px-3">{{ row.r2 }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </el-tab-pane>
            <el-tab-pane label="累计收益曲线" name="cumret">
              <div ref="alphaCumRetRef" style="height: 380px" />
            </el-tab-pane>
            <el-tab-pane label="换手率" name="turnover">
              <div ref="alphaTurnoverRef" style="height: 380px" />
            </el-tab-pane>
            <el-tab-pane label="FAC 自相关" name="fac">
              <div ref="alphaFACRef" style="height: 380px" />
            </el-tab-pane>
          </el-tabs>
        </div>

        <!-- 空状态 -->
        <div
          v-else-if="!alphaLoading && !alphalensResult"
          class="fa-coming glass-card"
          style="min-height: 400px"
        >
          <i class="ri-bar-chart-grouped-line fa-coming__icon" />
          <p class="fa-coming__title">Alphalens 截面因子分析</p>
          <p class="fa-coming__desc">
            使用真实多标的行情 + 真实因子序列运行 Alphalens 截面分析。
          </p>
          <el-button type="primary" @click="runTearSheet">
            <i class="ri-play-circle-line"></i> 加载演示数据并运行分析
          </el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { watch, onBeforeUnmount, nextTick } from 'vue'
  import { useMultiFactor } from '../composables/analysis/useMultiFactor'

  const {
    alphaParams,
    alphaChartTab,
    alphaLoading,
    symbolPickerLoading,
    alphalensResult,
    alphaIcChartRef,
    alphaQuantileRetRef,
    alphaCumRetRef,
    alphaTurnoverRef,
    alphaFACRef,
    factorList,
    symbolSelectOptions,
    symbolPickerLabel,
    multiSymbolLabel,
    icSummaryCards,
    abTableData,
    runTearSheet,
    checkAlphaStatus,
    handleSaveAndGoBacktest,
    renderAlphaCharts,
    handleResize,
    disposeCharts,
    formatNum
  } = useMultiFactor()

  // 监听 Tab 切换时 resize 图表
  watch(alphaChartTab, async () => {
    await nextTick()
    handleResize()
  })

  onBeforeUnmount(() => {
    disposeCharts()
  })

  defineOptions({ name: 'MultiFactorPanel' })
</script>

<style lang="scss" scoped>
  @use '../factor-common';
  @use '../../quant-common' as *;

  .fa-module--stacked {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .fa-alpha-switches {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .fa-alpha-switch-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 12px;
    border-radius: 12px;
    border: 1px solid rgba(59, 130, 246, 0.12);
    background: rgba(248, 250, 252, 0.72);
    color: var(--art-gray-700);
    font-size: 12px;
  }

  .fa-alpha-action-col {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .fa-alpha-action-btn {
    width: 100%;
    margin: 0 !important;
    justify-content: center;
  }

  .text-text-muted {
    color: var(--el-text-color-placeholder, #a1a9bb);
  }

  .text-green-500 {
    color: var(--el-color-success, var(--art-success));
  }

  .text-red-500 {
    color: var(--el-color-danger, var(--art-error));
  }

  :deep(.factor-tabs .el-tabs__header) {
    margin-bottom: 16px;
  }

  :deep(.factor-tabs .el-tabs__item) {
    font-size: 13px;
  }
</style>
